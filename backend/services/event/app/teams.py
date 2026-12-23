"""Teams (FR-TEAM). Created in the app; members accept from their own login; one
team per student per event — enforced by a partial unique index (P2, P3)."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import messaging
from .core import (
    MEMBER_ROLES, Ctx, active_team_of, audit, conflict, get_team, is_leader, iso, need_reason, now,
    random_code, require_leader, require_team_access, rules_of, student_name, team_members,
    teams_open, user_label,
)
from .models import Enrollment, EventRole, Project, Student, Team, TeamInvite, TeamMember


def _size(s: Session, team_id: str) -> int:
    return s.execute(select(func.count(TeamMember.id)).where(
        TeamMember.team_id == team_id, TeamMember.left_at.is_(None))).scalar_one()


def team_out(s: Session, t: Team, c: Ctx | None = None, detail: bool = True) -> dict:
    r = rules_of(c.event) if c else {"team_min": 3, "team_max": 5}
    members = team_members(s, t.id)
    d = {"id": t.id, "event_id": t.event_id, "code": t.code, "name": t.name, "status": t.status,
         "leader_student_id": t.leader_student_id, "size": len(members),
         "min": r["team_min"], "max": r["team_max"], "mentor_user_id": t.mentor_user_id,
         "mentor_name": user_label(s, t.event_id, t.mentor_user_id) if t.mentor_user_id else None}
    p = s.execute(select(Project.status, Project.title).where(Project.team_id == t.id)).first()
    d["project_status"] = p[0] if p else None
    d["project_title"] = p[1] if p else None
    if detail:
        out = []
        for m in members:
            st = s.get(Student, m.student_id)
            out.append({"student_id": m.student_id, "name": student_name(st) if st else "?",
                        "roll_no": st.roll_no if st else None, "branch": st.branch if st else None,
                        "role": m.role, "is_leader": m.student_id == t.leader_student_id,
                        "user_id": st.user_id if st else None, "joined_at": iso(m.joined_at)})
        d["members"] = out
        if c and (is_leader(c, t) or c.is_admin):
            d["join_code"] = t.join_code
            d["invites"] = [{"id": i.id, "student_id": i.student_id, "status": i.status,
                             "name": student_name(s.get(Student, i.student_id))}
                            for i in s.execute(select(TeamInvite).where(
                                TeamInvite.team_id == t.id, TeamInvite.status == "pending")).scalars()]
    return d


def list_teams(s: Session, c: Ctx) -> list[dict]:
    q = select(Team).where(Team.event_id == c.event.id, Team.deleted_at.is_(None))
    if not c.has("admin", "hod", "event_coordinator", "trainer"):
        if "mentor" in c.roles or "judge" in c.roles or "industry_mentor" in c.roles:
            from .models import JudgeAssignment
            judged = select(JudgeAssignment.team_id).where(JudgeAssignment.judge_user_id == c.user_id)
            q = q.where((Team.mentor_user_id == c.user_id) | (Team.industry_mentor_id == c.user_id)
                        | (Team.id.in_(judged)))
        elif c.student:
            mine = active_team_of(s, c.event.id, c.student.id)
            return [team_out(s, mine, c)] if mine else []
        else:
            raise Forbidden("Not permitted", code="FORBIDDEN_ROLE")
    return [team_out(s, t, c) for t in s.execute(q.order_by(Team.seq)).scalars()]


def get(s: Session, c: Ctx, team_id: str) -> dict:
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    return team_out(s, t, c)


def _need_consent(c: Ctx) -> None:
    c.require_student()
    if not c.enrollment.consent_at:
        raise Forbidden("Please accept the data-use consent first", code="CONSENT_REQUIRED")


def _teams_must_be_open(c: Ctx) -> None:
    if not teams_open(c.event):
        raise conflict("TEAMS_LOCKED", "Teams are locked; only an admin can change them now")


def _next_seq(s: Session, event_id: str) -> int:
    return (s.execute(select(func.max(Team.seq)).where(Team.event_id == event_id)).scalar_one() or 0) + 1


def _new_team(s: Session, c: Ctx, name: str | None, leader_id: str | None) -> Team:
    # Codes are given in order and never reused (BR-5): seq counts dissolved teams too.
    for _ in range(5):
        seq = _next_seq(s, c.event.id)
        t = Team(event_id=c.event.id, seq=seq, code=f"T-{seq:02d}", name=(name or "").strip() or None,
                 leader_student_id=leader_id, join_code=random_code(6))
        try:
            with s.begin_nested():
                s.add(t)
                s.flush()
            return t
        except IntegrityError:
            continue
    raise conflict("TRY_AGAIN", "Could not create the team; try again")


def _add_member(s: Session, t: Team, student_id: str, role: str | None) -> TeamMember:
    m = TeamMember(team_id=t.id, event_id=t.event_id, student_id=student_id, role=role)
    try:
        with s.begin_nested():
            s.add(m)
            s.flush()
    except IntegrityError as e:
        raise conflict("ALREADY_IN_TEAM", "This student is already in a team") from e
    return m


def _cancel_invites_for(s: Session, event_id: str, student_id: str) -> None:
    for i in s.execute(select(TeamInvite).where(TeamInvite.event_id == event_id,
                                                TeamInvite.student_id == student_id,
                                                TeamInvite.status == "pending")).scalars():
        i.status = "cancelled"


def create_team(s: Session, c: Ctx, data) -> dict:
    _need_consent(c)
    _teams_must_be_open(c)
    st = c.student
    if active_team_of(s, c.event.id, st.id):
        raise conflict("ALREADY_IN_TEAM", "You are already in a team for this event")
    t = _new_team(s, c, data.name, st.id)
    _add_member(s, t, st.id, "Team Lead")
    _cancel_invites_for(s, c.event.id, st.id)
    messaging.sync_team_channel(s, c.event, t)
    audit(s, c.user_id, c.event.id, "team", t.id, "create", None, {"code": t.code, "leader": st.id})
    return team_out(s, t, c)


def invite(s: Session, c: Ctx, team_id: str, data) -> dict:
    t = get_team(s, team_id)
    require_leader(c, t)
    _teams_must_be_open(c)
    if not data.student_id:
        return {"join_code": t.join_code}
    if t.status != "forming":
        raise conflict("TEAM_LOCKED", "The team is locked")
    r = rules_of(c.event)
    if _size(s, t.id) >= r["team_max"]:
        raise conflict("TEAM_FULL", f"The team already has {r['team_max']} members")
    target = s.get(Student, data.student_id)
    en = s.execute(select(Enrollment).where(Enrollment.event_id == c.event.id,
                                            Enrollment.student_id == data.student_id)).scalar_one_or_none() if target else None
    if not target or not en or en.status not in ("claimed", "active"):
        raise NotFound("That student has not joined this event yet", code="STUDENT_NOT_ENROLLED")
    if active_team_of(s, c.event.id, target.id):
        raise conflict("ALREADY_IN_TEAM", f"{student_name(target)} is already in a team")
    inv = s.execute(select(TeamInvite).where(TeamInvite.team_id == t.id, TeamInvite.student_id == target.id,
                                             TeamInvite.status == "pending")).scalar_one_or_none()
    if not inv:
        inv = TeamInvite(team_id=t.id, event_id=c.event.id, student_id=target.id, invited_by=c.user_id)
        s.add(inv)
        s.flush()
        messaging.notify(s, target.user_id, c.event.id,
                         f"{student_name(c.student)} invited you to team {t.code}", None,
                         f"/wem/events/{c.event.id}?tab=team", kind="invite")
    return {"id": inv.id, "status": inv.status, "student_id": target.id}


def my_invites(s: Session, c: Ctx) -> list[dict]:
    st = c.require_student()
    out = []
    for i in s.execute(select(TeamInvite).where(TeamInvite.event_id == c.event.id,
                                                TeamInvite.student_id == st.id,
                                                TeamInvite.status == "pending")).scalars():
        t = s.get(Team, i.team_id)
        leader = s.get(Student, t.leader_student_id) if t and t.leader_student_id else None
        out.append({"id": i.id, "team_id": i.team_id, "team_code": t.code if t else None,
                    "team_name": t.name if t else None, "size": _size(s, i.team_id),
                    "leader": student_name(leader) if leader else None})
    return out


def _join(s: Session, c: Ctx, t: Team) -> dict:
    _need_consent(c)
    _teams_must_be_open(c)
    st = c.student
    if active_team_of(s, c.event.id, st.id):
        raise conflict("ALREADY_IN_TEAM", "You are already in a team for this event")
    if t.status != "forming" or t.deleted_at:
        raise conflict("TEAM_LOCKED", "This team is not taking members")
    r = rules_of(c.event)
    if _size(s, t.id) >= r["team_max"]:
        raise conflict("TEAM_FULL", f"The team already has {r['team_max']} members")
    _add_member(s, t, st.id, None)
    _cancel_invites_for(s, c.event.id, st.id)
    messaging.sync_team_channel(s, c.event, t)
    leader = s.get(Student, t.leader_student_id) if t.leader_student_id else None
    if leader:
        messaging.notify(s, leader.user_id, c.event.id, f"{student_name(st)} joined {t.code}", None,
                         f"/wem/events/{c.event.id}?tab=team")
    audit(s, c.user_id, c.event.id, "team_member", t.id, "join", None, {"student_id": st.id, "team": t.code})
    return team_out(s, t, c)


def accept_invite(s: Session, c: Ctx, invite_id: str) -> dict:
    st = c.require_student()
    inv = s.get(TeamInvite, invite_id)
    if not inv or inv.student_id != st.id or inv.event_id != c.event.id:
        raise NotFound("Invite not found", code="INVITE_NOT_FOUND")
    if inv.status != "pending":
        raise conflict("INVITE_CLOSED", "This invite is no longer open")
    out = _join(s, c, get_team(s, inv.team_id))
    inv.status = "accepted"
    return out


def decline_invite(s: Session, c: Ctx, invite_id: str) -> dict:
    st = c.require_student()
    inv = s.get(TeamInvite, invite_id)
    if not inv or inv.student_id != st.id:
        raise NotFound("Invite not found", code="INVITE_NOT_FOUND")
    if inv.status == "pending":
        inv.status = "declined"
    return {"id": inv.id, "status": inv.status}


def cancel_invite(s: Session, c: Ctx, invite_id: str) -> dict:
    inv = s.get(TeamInvite, invite_id)
    if not inv:
        raise NotFound("Invite not found", code="INVITE_NOT_FOUND")
    require_leader(c, get_team(s, inv.team_id))
    if inv.status == "pending":
        inv.status = "cancelled"
    return {"id": inv.id, "status": inv.status}


def join_by_code(s: Session, c: Ctx, code: str) -> dict:
    t = s.execute(select(Team).where(Team.event_id == c.event.id,
                                     Team.join_code == code.strip().upper())).scalar_one_or_none()
    if not t:
        raise NotFound("No team with that join code", code="BAD_JOIN_CODE")
    return _join(s, c, t)


def remove_member(s: Session, c: Ctx, team_id: str, student_id: str, reason: str | None) -> dict:
    """Leader removes, member leaves (until the lock date); admin any time with a reason."""
    t = get_team(s, team_id)
    if t.event_id != c.event.id:
        raise NotFound("Team not found", code="TEAM_NOT_FOUND")
    m = s.execute(select(TeamMember).where(TeamMember.team_id == t.id, TeamMember.student_id == student_id,
                                           TeamMember.left_at.is_(None))).scalar_one_or_none()
    if not m:
        raise NotFound("Not a member of this team", code="NOT_A_MEMBER")
    self_leave = bool(c.student and c.student.id == student_id)
    student_ok = (teams_open(c.event) and t.status == "forming"
                  and (self_leave or is_leader(c, t)))
    admin_path = not student_ok
    r = None
    if admin_path:
        if not c.is_admin:
            if not teams_open(c.event):
                raise conflict("TEAMS_LOCKED", "Teams are locked; only an admin can change them now")
            if t.status != "forming":
                raise conflict("TEAM_LOCKED", "The team is locked; ask the admin")
            require_leader(c, t)
        r = need_reason(reason)
    others = [x for x in team_members(s, t.id) if x.student_id != student_id]
    if student_id == t.leader_student_id:
        if others and not admin_path:
            raise conflict("TRANSFER_FIRST", "Transfer leadership before leaving the team")
        t.leader_student_id = others[0].student_id if others else None
    m.left_at = now()
    if not others:
        t.status = "dissolved"   # the code is never reused (BR-5)
    s.flush()
    messaging.sync_team_channel(s, c.event, t)
    audit(s, c.user_id, c.event.id, "team_member", t.id, "leave" if self_leave else "remove",
          {"student_id": student_id, "team": t.code}, None, r)
    return team_out(s, t, c)


def transfer_leader(s: Session, c: Ctx, team_id: str, student_id: str, reason: str | None = None) -> dict:
    t = get_team(s, team_id)
    if c.is_admin and not is_leader(c, t):
        need_reason(reason)
    else:
        require_leader(c, t)
        _teams_must_be_open(c)
    if not any(m.student_id == student_id for m in team_members(s, t.id)):
        raise BadRequest("That student is not in the team", code="NOT_A_MEMBER")
    before = {"leader": t.leader_student_id}
    t.leader_student_id = student_id
    for m in team_members(s, t.id):
        if m.student_id == student_id:
            m.role = "Team Lead"
        elif m.role == "Team Lead":
            m.role = None
    audit(s, c.user_id, c.event.id, "team", t.id, "transfer_leader", before, {"leader": student_id}, reason)
    return team_out(s, t, c)


def set_member_role(s: Session, c: Ctx, team_id: str, student_id: str, role: str) -> dict:
    """FR-TEAM-8: members set their roles; the leader may set anyone's."""
    t = get_team(s, team_id)
    if not (c.is_admin or is_leader(c, t) or (c.student and c.student.id == student_id)):
        raise Forbidden("You can only set your own role", code="NOT_TEAM_LEADER")
    if role not in MEMBER_ROLES:
        raise BadRequest("Unknown role", code="BAD_ROLE", details={"roles": MEMBER_ROLES})
    m = s.execute(select(TeamMember).where(TeamMember.team_id == t.id, TeamMember.student_id == student_id,
                                           TeamMember.left_at.is_(None))).scalar_one_or_none()
    if not m:
        raise NotFound("Not a member of this team", code="NOT_A_MEMBER")
    m.role = role
    return team_out(s, t, c)


def lock_team(s: Session, c: Ctx, team_id: str, unlock: bool = False, reason: str | None = None) -> dict:
    """FR-TEAM-4: a team below the minimum cannot be locked."""
    t = get_team(s, team_id)
    if not (c.is_admin or is_leader(c, t)):
        raise Forbidden("Only the Team Leader or admin can lock the team", code="NOT_TEAM_LEADER")
    if unlock:
        c.require("admin")
        need_reason(reason)
        t.status = "forming"
    else:
        r = rules_of(c.event)
        n = _size(s, t.id)
        if n < r["team_min"]:
            raise conflict("TEAM_TOO_SMALL", f"A team needs at least {r['team_min']} members (has {n})")
        if n > r["team_max"]:
            raise conflict("TEAM_FULL", f"A team can have at most {r['team_max']} members")
        t.status = "locked"
    audit(s, c.user_id, c.event.id, "team", t.id, "unlock" if unlock else "lock", None,
          {"status": t.status}, reason)
    return team_out(s, t, c)


def set_name(s: Session, c: Ctx, team_id: str, name: str | None) -> dict:
    t = get_team(s, team_id)
    if not (c.is_admin or is_leader(c, t)):
        raise Forbidden("Only the Team Leader can rename the team", code="NOT_TEAM_LEADER")
    t.name = (name or "").strip()[:128] or None
    messaging.sync_team_channel(s, c.event, t)
    return team_out(s, t, c)


def admin_move(s: Session, c: Ctx, team_id: str, data) -> dict:
    """FR-TEAM-6: move / merge / split with a reason, in one transaction. Attendance
    and individual marks belong to the student, so they go with them."""
    c.require("admin")
    reason = need_reason(data.reason)
    src = get_team(s, team_id)
    if src.event_id != c.event.id:
        raise NotFound("Team not found", code="TEAM_NOT_FOUND")
    mx = rules_of(c.event)["team_max"]
    before = team_out(s, src, c)
    if data.action == "move":
        if not data.student_id or not data.to_team_id:
            raise BadRequest("student_id and to_team_id are required", code="MISSING_FIELDS")
        dst = get_team(s, data.to_team_id)
        if dst.event_id != c.event.id or dst.id == src.id or dst.status == "dissolved":
            raise BadRequest("Choose another team of this event", code="BAD_TARGET")
        if _size(s, dst.id) >= mx:
            raise conflict("TEAM_FULL", f"{dst.code} already has {mx} members")
        m = s.execute(select(TeamMember).where(TeamMember.team_id == src.id,
                                               TeamMember.student_id == data.student_id,
                                               TeamMember.left_at.is_(None))).scalar_one_or_none()
        if not m:
            raise NotFound("Not a member of this team", code="NOT_A_MEMBER")
        m.left_at = now()
        s.flush()
        _add_member(s, dst, data.student_id, None)
        _fix_leader(s, src)
        _fix_leader(s, dst)
        changed = [src, dst]
    elif data.action == "merge":
        dst = get_team(s, data.to_team_id or "")
        if dst.event_id != c.event.id or dst.id == src.id or dst.status == "dissolved":
            raise BadRequest("Choose another team of this event", code="BAD_TARGET")
        moving = team_members(s, src.id)
        if _size(s, dst.id) + len(moving) > mx:
            raise conflict("TEAM_FULL", f"Together the teams would exceed {mx} members")
        for m in moving:
            m.left_at = now()
        s.flush()
        for m in moving:
            _add_member(s, dst, m.student_id, m.role if m.role != "Team Lead" else None)
        src.status, src.leader_student_id = "dissolved", None
        _fix_leader(s, dst)
        changed = [src, dst]
    else:  # split
        ids = list(dict.fromkeys(data.student_ids or []))
        current = {m.student_id: m for m in team_members(s, src.id)}
        if not ids or any(i not in current for i in ids) or len(ids) >= len(current):
            raise BadRequest("Choose some (not all) members of the team to split off", code="BAD_SPLIT")
        new = _new_team(s, c, None, ids[0])
        new.status = src.status if src.status != "dissolved" else "forming"
        for i in ids:
            current[i].left_at = now()
        s.flush()
        for i in ids:
            _add_member(s, new, i, current[i].role if i != ids[0] else "Team Lead")
        _fix_leader(s, src)
        _fix_leader(s, new)
        changed = [src, new]
    for t in changed:
        messaging.sync_team_channel(s, c.event, t)
    audit(s, c.user_id, c.event.id, "team", src.id, data.action, before,
          {"teams": [team_out(s, t, c, detail=True) for t in changed]}, reason)
    return {"teams": [team_out(s, t, c) for t in changed]}


def _fix_leader(s: Session, t: Team) -> None:
    ms = team_members(s, t.id)
    ids = [m.student_id for m in ms]
    if t.leader_student_id not in ids:
        t.leader_student_id = ids[0] if ids else None
        for m in ms:
            if m.student_id == t.leader_student_id:
                m.role = "Team Lead"
    if not ids and t.status != "dissolved":
        t.status = "dissolved"


def dissolve(s: Session, c: Ctx, team_id: str, reason: str | None) -> dict:
    c.require("admin")
    r = need_reason(reason)
    t = get_team(s, team_id)
    before = team_out(s, t, c)
    for m in team_members(s, t.id):
        m.left_at = now()
    t.status, t.leader_student_id = "dissolved", None
    s.flush()
    messaging.sync_team_channel(s, c.event, t)
    audit(s, c.user_id, c.event.id, "team", t.id, "dissolve", before, {"status": "dissolved"}, r)
    return {"id": t.id, "status": t.status}


def set_mentor(s: Session, c: Ctx, team_id: str, user_id: str | None) -> dict:
    c.require("admin")
    t = get_team(s, team_id)
    if user_id and not s.execute(select(EventRole.id).where(
            EventRole.event_id == c.event.id, EventRole.user_id == user_id,
            EventRole.role == "mentor")).first():
        raise BadRequest("Give that person the Mentor role first", code="NOT_A_MENTOR")
    before = {"mentor_user_id": t.mentor_user_id}
    t.mentor_user_id = user_id
    p = s.execute(select(Project).where(Project.team_id == t.id)).scalar_one_or_none()
    if p:
        p.mentor_id = user_id
    messaging.sync_team_channel(s, c.event, t)
    if user_id:
        messaging.notify(s, user_id, c.event.id, f"You are mentoring {t.code}", None,
                         f"/wem/events/{c.event.id}/manage?tab=teams")
    audit(s, c.user_id, c.event.id, "team", t.id, "mentor", before, {"mentor_user_id": user_id})
    return team_out(s, t, c)


def unplaced(s: Session, c: Ctx) -> dict:
    """FR-TEAM-7: students with no team, teams below the minimum, and suggestions."""
    c.require("admin", "event_coordinator", "hod")
    r = rules_of(c.event)
    in_team = {sid for (sid,) in s.execute(select(TeamMember.student_id).where(
        TeamMember.event_id == c.event.id, TeamMember.left_at.is_(None)))}
    students = [st for st in s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id)
                                       .where(Enrollment.event_id == c.event.id,
                                              Enrollment.status.in_(("claimed", "active")),
                                              Student.active.is_(True))).scalars()
                if st.id not in in_team]
    teams = [t for t in s.execute(select(Team).where(Team.event_id == c.event.id, Team.deleted_at.is_(None),
                                                     Team.status != "dissolved").order_by(Team.seq)).scalars()]
    sizes = {t.id: _size(s, t.id) for t in teams}
    branch = {}
    for t in teams:
        bs = [s.get(Student, m.student_id).branch for m in team_members(s, t.id)]
        branch[t.id] = max(set(bs), key=bs.count) if bs else None
    small = [team_out(s, t, c, detail=False) for t in teams if sizes[t.id] < r["team_min"]]
    suggestions = []
    for st in students:
        cands = [t for t in teams if sizes[t.id] < r["team_max"]]
        if not cands:
            break
        cands.sort(key=lambda t: (sizes[t.id] >= r["team_min"], branch[t.id] != st.branch, sizes[t.id]))
        best = cands[0]
        sizes[best.id] += 1
        suggestions.append({"student_id": st.id, "name": student_name(st), "roll_no": st.roll_no,
                            "team_id": best.id, "team_code": best.code})
    return {"students": [{"id": st.id, "name": student_name(st), "roll_no": st.roll_no,
                          "branch": st.branch} for st in students],
            "small_teams": small, "suggestions": suggestions}


def place(s: Session, c: Ctx, student_id: str, team_id: str, reason: str | None) -> dict:
    """Admin places an unplaced student into a team (after the lock date too)."""
    c.require("admin")
    r = need_reason(reason)
    t = get_team(s, team_id)
    if t.event_id != c.event.id or t.status == "dissolved":
        raise BadRequest("Choose a team of this event", code="BAD_TARGET")
    if _size(s, t.id) >= rules_of(c.event)["team_max"]:
        raise conflict("TEAM_FULL", f"{t.code} is full")
    en = s.execute(select(Enrollment).where(Enrollment.event_id == c.event.id,
                                            Enrollment.student_id == student_id)).scalar_one_or_none()
    if not en or en.status not in ("claimed", "active"):
        raise conflict("STUDENT_NOT_ENROLLED", "The student has not claimed their roster entry")
    _add_member(s, t, student_id, None)
    _cancel_invites_for(s, c.event.id, student_id)
    _fix_leader(s, t)
    messaging.sync_team_channel(s, c.event, t)
    audit(s, c.user_id, c.event.id, "team_member", t.id, "place", None,
          {"student_id": student_id, "team": t.code}, r)
    return team_out(s, t, c)
