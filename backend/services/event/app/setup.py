"""Event setup (FR-EVT), per-event roles, college staff (FR-STF), lifecycle."""
from __future__ import annotations

import base64
import csv
import io
import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import clients, messaging
from .core import (
    DEFAULT_RUBRIC, OUTREACH_ROLE, PLATFORM_ADMIN, STATES, Ctx, audit, branches_of, conflict, get_event, iso,
    is_outreach_college, need_reason, now, on_enter_state, outreach_college_ids, parse_dt, random_code, rules_of, runs_outreach,
    settings_of, snap, state_idx,
)
from .models import (
    Attendance, CertAsset, CollegeStaff, Enrollment, Event, EventPhoto, EventRole, EventSession,
    RubricCriterion, Score, Student, Team,
)

EVENT_FIELDS = ["name", "type", "branches", "start_date", "end_date", "venue", "description",
                "state", "rules", "settings", "quiz_assessment_id", "pre_assessment_id",
                "post_assessment_id", "college_name", "keep_data"]
RULE_TIMES = ("registration_close", "team_lock_at", "project_lock_at", "submission_open_at",
              "submission_deadline")


def _clean_rules(rules: dict) -> dict:
    out = {}
    for k, v in (rules or {}).items():
        if k in RULE_TIMES:
            out[k] = iso(parse_dt(v)) if v else None
        elif k in ("team_min", "team_max", "checkin_window_min", "retention_years", "otp_per_hour",
                   "min_attendance_pct", "similarity_threshold"):
            if v in (None, ""):
                continue   # blank keeps the current value
            try:
                out[k] = float(v) if k in ("min_attendance_pct", "similarity_threshold") else int(v)
            except (TypeError, ValueError) as e:
                raise BadRequest(f"{k} must be a number", code="BAD_RULES") from e
            if out[k] < 0 or (k in ("team_min", "team_max", "checkin_window_min") and out[k] < 1):
                raise BadRequest(f"{k} is out of range", code="BAD_RULES")
        elif k == "max_teams_per_idea":
            out[k] = int(v) if v not in (None, "", 0) else None
        elif k == "geo":
            if v and v.get("lat") is not None and v.get("lng") is not None:
                out[k] = {"lat": float(v["lat"]), "lng": float(v["lng"]),
                          "radius_m": float(v.get("radius_m") or 200)}
            else:
                out[k] = None
    if out.get("team_min") and out.get("team_max") and out["team_min"] > out["team_max"]:
        raise BadRequest("Minimum team size is above the maximum", code="BAD_RULES")
    if "min_attendance_pct" in out and not 0 <= out["min_attendance_pct"] <= 100:
        raise BadRequest("Minimum attendance must be 0–100", code="BAD_RULES")
    return out


def event_out(s: Session, ev: Event, c: Ctx | None = None) -> dict:
    r = rules_of(ev)
    d = {"id": ev.id, "name": ev.name, "type": ev.type, "college_id": ev.college_id,
         "college_name": ev.college_name, "branches": ev.branches or [],
         "start_date": ev.start_date, "end_date": ev.end_date, "venue": ev.venue,
         "description": ev.description, "state": ev.state, "state_index": state_idx(ev.state),
         "rules": r, "settings": settings_of(ev), "invite_code": ev.invite_code,
         "code_prefix": ev.code_prefix, "quiz_assessment_id": ev.quiz_assessment_id,
         "pre_assessment_id": ev.pre_assessment_id, "post_assessment_id": ev.post_assessment_id,
         "roster_approved_at": iso(ev.roster_approved_at), "certs_approved_at": iso(ev.certs_approved_at),
         "results_published_at": iso(ev.results_published_at), "awards": ev.awards or [],
         "keep_data": ev.keep_data, "cloned_from": ev.cloned_from,
         "approval": {"status": ev.approval_status or "approved", "by": ev.approval_by, "at": iso(ev.approval_at),
                      "note": ev.approval_note, "created_as": ev.created_as}}
    if c is not None:
        d["my_roles"] = sorted(c.roles)
        d["my_student_id"] = c.student.id if c.student else None
        if c.enrollment:
            d["my_enrollment"] = {"status": c.enrollment.status,
                                  "name_confirmed": c.enrollment.name_confirmed,
                                  "consent": c.enrollment.consent_at is not None}
    return d


def _new_invite(s: Session) -> str:
    for _ in range(20):
        code = random_code(8)
        if not s.execute(select(Event.id).where(Event.invite_code == code)).first():
            return code
    raise RuntimeError("could not allocate an invite code")


def creatable(s: Session, user_id: str, platform_roles: list[str], college_ids) -> dict:
    """Which colleges and activity types this person may create, and whether
    the Principal has to approve them."""
    from . import activity_types as AT
    from .core import institution_access
    all_types = list(AT.TYPES)
    if PLATFORM_ADMIN.intersection(platform_roles or []):
        return {"any_college": True, "colleges": [], "types": all_types, "cells": AT.cells_catalogue()}
    out = []
    if OUTREACH_ROLE in (platform_roles or []):
        from .models import OutreachCollege
        for oc in s.execute(select(OutreachCollege).where(OutreachCollege.status == "outreach")
                            .order_by(OutreachCollege.name)).scalars():
            out.append({"college_id": oc.id, "name": oc.name, "head": True, "hod": False, "departments": [],
                        "cells": [], "iqac": False, "cell_types": [], "types": all_types,
                        "needs_approval": False, "branches": None, "as": "outreach", "outreach": True})
    for cid, a in institution_access(s, user_id, platform_roles, college_ids).items():
        if a["head"]:
            out.append({**a, "types": all_types, "needs_approval": False, "branches": None, "as": "college"})
        elif a["hod"]:
            out.append({**a, "types": all_types, "needs_approval": True,
                        "branches": a["departments"] or None, "as": "hod"})
        elif a["cell_types"]:
            out.append({**a, "types": a["cell_types"], "needs_approval": True, "branches": None, "as": "cell"})
        elif a["iqac"]:
            out.append({**a, "types": [], "needs_approval": True, "branches": None, "as": "iqac"})
    return {"any_college": False, "colleges": out, "types": all_types, "cells": AT.cells_catalogue()}


def _creator_rule(s: Session, actor: str, platform_roles: list[str], college_ids, data) -> tuple[str | None, str | None]:
    """(approval_status, created_as) for a new event, or Forbidden."""
    from . import activity_types as AT
    from .core import institution_access
    if PLATFORM_ADMIN.intersection(platform_roles or []) or runs_outreach(s, platform_roles, data.college_id):
        return None, "LARE"
    a = institution_access(s, actor, platform_roles, college_ids).get(data.college_id)
    if not a:
        raise Forbidden("You can create activities only for your own college", code="FORBIDDEN_COLLEGE")
    if a["head"]:
        return None, "College"
    if a["hod"]:
        if a["departments"]:
            mine = {d.strip().lower() for d in a["departments"]}
            given = [b.strip() for b in data.branches if b.strip()]
            if not given:
                data.branches = list(a["departments"])
            elif any(b.lower() not in mine for b in given):
                raise Forbidden("An HOD creates activities for their own department only", code="FORBIDDEN_DEPARTMENT",
                                details={"departments": a["departments"]})
        return "pending", f"HOD ({', '.join(a['departments'])})" if a["departments"] else "HOD"
    if data.type in a["cell_types"]:
        cells = [AT.CELLS[k][0] for k in a["cells"] if data.type in AT.CELLS[k][1]]
        return "pending", ", ".join(cells)
    if a["cells"]:
        raise Forbidden("Your cell cannot create this type of activity", code="FORBIDDEN_TYPE",
                        details={"types": a["cell_types"]})
    raise Forbidden("Only the Principal, Dean, an HOD or a cell chairperson creates activities", code="FORBIDDEN_ROLE")


def create_event(s: Session, actor: str, platform_roles: list[str], data, college_ids=None) -> Event:
    approval, created_as = _creator_rule(s, actor, platform_roles, college_ids, data)
    if is_outreach_college(s, data.college_id):
        from .models import OutreachCollege
        data.college_name = s.get(OutreachCollege, data.college_id).name
        # Students of a college without an MOU are not in the LMS yet: let them
        # register themselves through the invite link unless the organisers say no.
        data.settings = {"walkin": True, **(data.settings or {})}
    prefix = (data.code_prefix or re.sub(r"[^A-Z0-9]", "", data.name.upper())[:6] or "EVT")
    ev = Event(college_id=data.college_id, college_name=data.college_name, name=data.name.strip(),
               type=data.type, branches=[b.strip() for b in data.branches if b.strip()],
               start_date=data.start_date, end_date=data.end_date, venue=data.venue,
               description=data.description, rules=_clean_rules(data.rules),
               settings={**(data.settings or {})}, invite_code=_new_invite(s),
               code_prefix=prefix.upper(), created_by=actor, approval_status=approval, created_as=created_as)
    s.add(ev)
    s.flush()
    for i, (key, name, mx, scope) in enumerate(DEFAULT_RUBRIC):
        s.add(RubricCriterion(event_id=ev.id, key=key, name=name, max_marks=mx, scope=scope, sort_order=i))
    s.add(EventRole(event_id=ev.id, user_id=actor, role="admin",
                    display_name=_display(s, actor)))
    messaging.ensure_event_channels(s, ev)
    messaging.on_staff_role(s, ev, actor, _display(s, actor), "admin")
    audit(s, actor, ev.id, "event", ev.id, "create", None, snap(ev, EVENT_FIELDS))
    return ev


def _display(s: Session, user_id: str) -> str | None:
    from .core import user_label
    return user_label(s, "", user_id)


def update_event(s: Session, c: Ctx, data) -> Event:
    c.require("admin")
    ev = c.event
    if ev.state == "closed" and data.state is None:
        raise conflict("EVENT_CLOSED", "The event is closed and read-only")
    before = snap(ev, EVENT_FIELDS)
    for f in ("name", "type", "start_date", "end_date", "venue", "description", "college_name",
              "quiz_assessment_id", "keep_data"):
        v = getattr(data, f)
        if v is not None:
            setattr(ev, f, v)
    # Pre/post test ids: "" clears, None leaves unchanged.
    for f in ("pre_assessment_id", "post_assessment_id"):
        v = getattr(data, f)
        if v is not None:
            setattr(ev, f, v.strip() or None)
    if data.branches is not None:
        ev.branches = [b.strip() for b in data.branches if b.strip()]
    if data.rules is not None:
        ev.rules = {**(ev.rules or {}), **_clean_rules(data.rules)}
    if data.settings is not None:
        ev.settings = {**(ev.settings or {}), **data.settings}
    if ev.end_date < ev.start_date:
        raise BadRequest("end_date is before start_date", code="BAD_DATES")
    if data.state is not None and data.state != ev.state:
        set_state(s, c, data.state, data.reason)
    audit(s, c.user_id, ev.id, "event", ev.id, "update", before, snap(ev, EVENT_FIELDS), data.reason)
    return ev


def set_state(s: Session, c: Ctx, target: str, reason: str | None) -> None:
    """The admin moves the event forward (any number of steps) or back one step
    with a reason. Certificates are only issued after the HOD approves."""
    c.require("admin")
    ev = c.event
    if target not in STATES:
        raise BadRequest("Unknown state", code="BAD_STATE", details={"states": STATES})
    cur, nxt = state_idx(ev.state), state_idx(target)
    if nxt < cur:
        if cur - nxt > 1:
            raise conflict("STATE_BACK_TOO_FAR", "An event can move back only one step at a time")
        need_reason(reason)
    if cur == 0 and nxt > 0 and (ev.approval_status or "approved") != "approved":
        raise conflict("NOT_APPROVED", "The Principal has to approve this activity before it starts")
    if target == "registration_open" and not ev.roster_approved_at and settings_of(ev).get("require_roster_approval"):
        raise conflict("ROSTER_NOT_APPROVED", "The HOD must approve the roster first")
    if target == "results_published" and cur < state_idx("judging"):
        raise conflict("NOT_JUDGED", "Publish results after judging")
    before = ev.state
    for st in STATES[cur + 1: nxt + 1] if nxt > cur else [target]:
        ev.state = st
        on_enter_state(s, ev, st)
    if target == "results_published" and not ev.results_published_at:
        ev.results_published_at = now()
    audit(s, c.user_id, ev.id, "event", ev.id, "state", {"state": before}, {"state": target}, reason)


# ---------------------------------------------------------------- approval
def decide_approval(s: Session, c: Ctx, decision: str, note: str | None) -> Event:
    """The Principal, Dean or college admin approves or sends back an activity
    an HOD or a cell chairperson created. Approval fills the permission letter."""
    if not (c.has("head") or c.is_super):
        raise Forbidden("Only the Principal, Dean or college admin approve activities", code="FORBIDDEN_ROLE")
    ev = c.event
    if (ev.approval_status or "approved") != "pending":
        raise conflict("NOT_PENDING", "This activity is not waiting for approval")
    if decision not in ("approve", "reject"):
        raise BadRequest("Decision must be approve or reject", code="BAD_DECISION")
    if decision == "reject":
        need_reason(note)
    before = {"approval_status": ev.approval_status}
    ev.approval_status = "approved" if decision == "approve" else "rejected"
    ev.approval_by = c.user_id
    ev.approval_at = now()
    ev.approval_note = (note or "").strip()[:1000] or None
    if decision == "approve":
        from .models import EventDossier
        dz = s.execute(select(EventDossier).where(EventDossier.event_id == ev.id)).scalar_one_or_none()
        if dz is None:
            dz = EventDossier(event_id=ev.id, data={})
            s.add(dz)
        data = dict(dz.data or {})
        perm = dict(data.get("permission") or {})
        perm.setdefault("approved_on", ev.approval_at.astimezone(timezone(timedelta(hours=5, minutes=30))).date().isoformat())
        if not perm.get("approved_by"):
            from .core import user_label
            perm["approved_by"] = user_label(s, ev.id, c.user_id) or "Principal"
        data["permission"] = perm
        dz.data = data
    audit(s, c.user_id, ev.id, "event", ev.id, "approval", before, {"approval_status": ev.approval_status}, note)
    return ev


def resubmit(s: Session, c: Ctx) -> Event:
    c.require("admin")
    ev = c.event
    if ev.approval_status != "rejected":
        raise conflict("NOT_REJECTED", "Only an activity that was sent back can be resubmitted")
    ev.approval_status = "pending"
    audit(s, c.user_id, ev.id, "event", ev.id, "approval", {"approval_status": "rejected"},
          {"approval_status": "pending"}, "resubmitted")
    return ev


def approvals(s: Session, user_id: str, platform_roles: list[str], college_ids, college_id: str,
              status: str = "pending") -> list[dict]:
    from .core import HEAD_ROLES
    if not (PLATFORM_ADMIN.intersection(platform_roles or []) or
            (college_id in (college_ids or []) and HEAD_ROLES.intersection(platform_roles or []))):
        raise Forbidden("Only the Principal, Dean or college admin see approvals", code="FORBIDDEN_ROLE")
    q = select(Event).where(Event.college_id == college_id, Event.deleted_at.is_(None))
    if status == "pending":
        q = q.where(Event.approval_status == "pending")
    else:
        q = q.where(Event.approval_status.in_(("approved", "rejected", "pending")))
    from .core import user_label
    from . import activity_types as AT
    return [{**event_out(s, ev), "type_label": AT.get(ev.type)["label"],
             "created_by_name": user_label(s, ev.id, ev.created_by) if ev.created_by else None}
            for ev in s.execute(q.order_by(Event.start_date)).scalars()]


def delete_event(s: Session, c: Ctx, reason: str | None) -> None:
    c.require("admin")
    r = need_reason(reason)
    if c.event.state not in ("draft",):
        raise conflict("EVENT_NOT_DRAFT", "Only a Draft event can be deleted; close it instead")
    c.event.deleted_at = now()
    audit(s, c.user_id, c.event.id, "event", c.event.id, "delete", {"state": c.event.state}, None, r)


def list_events(s: Session, user_id: str, platform_roles: list[str], college_ids=None) -> list[dict]:
    from .core import institution_access
    q = select(Event).where(Event.deleted_at.is_(None))
    acc = institution_access(s, user_id, platform_roles, college_ids)
    if not PLATFORM_ADMIN.intersection(platform_roles or []):
        role_ids = select(EventRole.event_id).where(EventRole.user_id == user_id)
        stud = select(Enrollment.event_id).join(Student, Student.id == Enrollment.student_id).where(
            Student.user_id == user_id, Enrollment.status.in_(("claimed", "active")))
        hod_colleges = [st for st in s.execute(select(CollegeStaff).where(
            CollegeStaff.user_id == user_id, CollegeStaff.is_hod.is_(True),
            CollegeStaff.status != "deactivated")).scalars()]
        conds = [Event.id.in_(role_ids), Event.id.in_(stud)]
        for st in hod_colleges:
            conds.append(Event.college_id == st.college_id)
        if OUTREACH_ROLE in (platform_roles or []):
            conds.append(Event.college_id.in_(outreach_college_ids(s)))
        for cid, a in acc.items():
            if a["head"] or a["iqac"]:
                conds.append(Event.college_id == cid)
            elif a["cell_types"]:
                conds.append((Event.college_id == cid) & Event.type.in_(a["cell_types"]))
        q = q.where(or_(*conds))
    rows = list(s.execute(q.order_by(Event.start_date.desc())).scalars())
    from .core import build_ctx
    out = []
    for ev in rows:
        c = build_ctx(s, ev.id, user_id, platform_roles, college_ids=college_ids)
        if not c.roles:
            continue   # e.g. an HOD of another department
        d = event_out(s, ev, c)
        d["counts"] = {
            "enrolled": s.execute(select(func.count(Enrollment.id)).where(
                Enrollment.event_id == ev.id, Enrollment.status.in_(("claimed", "active")))).scalar_one(),
            "roster": s.execute(select(func.count(Enrollment.id)).where(
                Enrollment.event_id == ev.id, Enrollment.status != "removed")).scalar_one(),
            "teams": s.execute(select(func.count(Team.id)).where(
                Team.event_id == ev.id, Team.deleted_at.is_(None), Team.status != "dissolved")).scalar_one(),
        }
        out.append(d)
    return out


def clone_event(s: Session, c: Ctx, data) -> Event:
    """FR-EVT-5: keep sessions, rules and rubric; not students or teams."""
    c.require("admin")
    src = c.event
    if data.college_id and data.college_id != src.college_id and not c.is_super:
        raise Forbidden("Copy the activity within your own college", code="FORBIDDEN_COLLEGE")
    delta = date.fromisoformat(data.start_date) - date.fromisoformat(src.start_date)
    end = (date.fromisoformat(src.end_date) + delta).isoformat()
    rules = dict(src.rules or {})
    for k in RULE_TIMES:
        if rules.get(k):
            rules[k] = iso(parse_dt(rules[k]) + delta)
    ev = Event(college_id=data.college_id or src.college_id,
               college_name=data.college_name or src.college_name, name=data.name, type=src.type,
               branches=list(src.branches or []), start_date=data.start_date, end_date=end,
               venue=src.venue, description=src.description, rules=rules,
               settings=dict(src.settings or {}), invite_code=_new_invite(s),
               code_prefix=src.code_prefix, cloned_from=src.id, created_by=c.user_id,
               # a copy made by an HOD or cell chairperson needs the Principal's approval again
               approval_status=None if (c.is_super or c.has("head")) else "pending", created_as=src.created_as)
    s.add(ev)
    s.flush()
    for cr in s.execute(select(RubricCriterion).where(RubricCriterion.event_id == src.id)).scalars():
        s.add(RubricCriterion(event_id=ev.id, key=cr.key, name=cr.name, max_marks=cr.max_marks,
                              scope=cr.scope, sort_order=cr.sort_order))
    for se in s.execute(select(EventSession).where(EventSession.event_id == src.id,
                                                   EventSession.status != "cancelled")).scalars():
        s.add(EventSession(event_id=ev.id, day_no=se.day_no, code=se.code, name=se.name,
                           starts_at=se.starts_at + delta, ends_at=se.ends_at + delta,
                           trainer_id=se.trainer_id, is_demo=se.is_demo))
    s.add(EventRole(event_id=ev.id, user_id=c.user_id, role="admin", display_name=_display(s, c.user_id)))
    messaging.ensure_event_channels(s, ev)
    messaging.on_staff_role(s, ev, c.user_id, _display(s, c.user_id), "admin")
    audit(s, c.user_id, ev.id, "event", ev.id, "clone", {"from": src.id}, snap(ev, EVENT_FIELDS))
    return ev


# ---------------------------------------------------------------- sessions
def session_out(se: EventSession) -> dict:
    return {"id": se.id, "event_id": se.event_id, "day_no": se.day_no, "code": se.code,
            "name": se.name, "starts_at": iso(se.starts_at), "ends_at": iso(se.ends_at),
            "trainer_id": se.trainer_id, "room": se.room, "batch": se.batch,
            "status": se.status, "is_demo": se.is_demo,
            "opened_at": iso(se.opened_at), "closed_at": iso(se.closed_at)}


def list_sessions(s: Session, c: Ctx) -> list[dict]:
    rows = s.execute(select(EventSession).where(EventSession.event_id == c.event.id)
                     .order_by(EventSession.starts_at)).scalars()
    return [session_out(x) for x in rows]


def add_sessions(s: Session, c: Ctx, data) -> list[dict]:
    c.require("admin")
    ev = c.event
    made = []
    if data.template:
        t = data.template
        n = t.days * len(t.slots)
        if n >= 10 and t.confirm != n:
            raise conflict("CONFIRM_REQUIRED", f"This creates {n} sessions. Confirm to continue.",
                           {"count": n})
        tz = timezone(timedelta(minutes=t.tz_offset_min))
        d0 = date.fromisoformat(ev.start_date)
        for day in range(1, t.days + 1):
            d = d0 + timedelta(days=day - 1)
            for slot in t.slots:
                sh, sm = map(int, slot.start.split(":"))
                eh, em = map(int, slot.end.split(":"))
                st = datetime(d.year, d.month, d.day, sh, sm, tzinfo=tz)
                en = datetime(d.year, d.month, d.day, eh, em, tzinfo=tz)
                if en <= st:
                    raise BadRequest(f"Slot {slot.code} ends before it starts", code="BAD_SLOT")
                se = EventSession(event_id=ev.id, day_no=day, code=slot.code, name=slot.name,
                                  starts_at=st.astimezone(timezone.utc), ends_at=en.astimezone(timezone.utc),
                                  trainer_id=t.trainer_id, is_demo=bool(t.demo_last_day and day == t.days))
                s.add(se)
                made.append(se)
    for x in data.sessions or []:
        st, en = parse_dt(x.starts_at), parse_dt(x.ends_at)
        if en <= st:
            raise BadRequest("A session must end after it starts", code="BAD_SLOT")
        se = EventSession(event_id=ev.id, day_no=x.day_no, code=x.code, name=x.name, starts_at=st,
                          ends_at=en, trainer_id=x.trainer_id, is_demo=x.is_demo)
        s.add(se)
        made.append(se)
    if not made:
        raise BadRequest("Give sessions or a template", code="NO_SESSIONS")
    s.flush()
    audit(s, c.user_id, ev.id, "session", None, "create", None, {"count": len(made)})
    return [session_out(x) for x in made]


def update_session(s: Session, c: Ctx, session_id: str, data) -> dict:
    c.require("admin")
    se = s.get(EventSession, session_id)
    if not se or se.event_id != c.event.id:
        raise NotFound("Session not found", code="SESSION_NOT_FOUND")
    before = session_out(se)
    for f in ("code", "name", "trainer_id", "is_demo"):
        v = getattr(data, f)
        if v is not None:
            setattr(se, f, v)
    if data.starts_at:
        se.starts_at = parse_dt(data.starts_at)
    if data.ends_at:
        se.ends_at = parse_dt(data.ends_at)
    if data.status == "cancelled":
        need_reason(data.reason)
        se.status = "cancelled"   # not counted in percentages (BR-10)
    elif data.status == "planned" and se.status == "cancelled":
        se.status = "planned"
    audit(s, c.user_id, c.event.id, "session", se.id, "update", before, session_out(se), data.reason)
    return session_out(se)


def delete_session(s: Session, c: Ctx, session_id: str) -> None:
    c.require("admin")
    se = s.get(EventSession, session_id)
    if not se or se.event_id != c.event.id:
        raise NotFound("Session not found", code="SESSION_NOT_FOUND")
    if s.execute(select(Attendance.id).where(Attendance.session_id == se.id)).first():
        raise conflict("SESSION_HAS_ATTENDANCE", "This session has attendance; cancel it instead")
    audit(s, c.user_id, c.event.id, "session", se.id, "delete", session_out(se), None)
    s.delete(se)


# ---------------------------------------------------------------- rubric
def rubric(s: Session, event_id: str) -> list[dict]:
    rows = s.execute(select(RubricCriterion).where(RubricCriterion.event_id == event_id)
                     .order_by(RubricCriterion.sort_order)).scalars()
    return [{"id": r.id, "key": r.key, "name": r.name, "max_marks": r.max_marks, "scope": r.scope,
             "sort_order": r.sort_order} for r in rows]


def set_rubric(s: Session, c: Ctx, data) -> list[dict]:
    c.require("admin")
    ev = c.event
    if s.execute(select(Score.id).where(Score.event_id == ev.id)).first():
        raise conflict("RUBRIC_HAS_SCORES", "Marks are already entered; the rubric is fixed")
    before = rubric(s, ev.id)
    for r in s.execute(select(RubricCriterion).where(RubricCriterion.event_id == ev.id)).scalars():
        s.delete(r)
    s.flush()
    for i, cr in enumerate(data.criteria):
        s.add(RubricCriterion(event_id=ev.id, key=cr.key or "custom", name=cr.name,
                              max_marks=cr.max_marks, scope=cr.scope, sort_order=i))
    s.flush()
    after = rubric(s, ev.id)
    audit(s, c.user_id, ev.id, "rubric", ev.id, "replace", {"criteria": before}, {"criteria": after})
    return after


# ---------------------------------------------------------------- roles
def roles(s: Session, c: Ctx) -> list[dict]:
    if not c.is_staff:
        raise Forbidden("Staff only", code="FORBIDDEN_ROLE")
    rows = s.execute(select(EventRole).where(EventRole.event_id == c.event.id)
                     .order_by(EventRole.role, EventRole.display_name)).scalars()
    return [{"id": r.id, "user_id": r.user_id, "role": r.role, "display_name": r.display_name,
             "email": r.email if c.is_admin else None} for r in rows]


def assign_role(s: Session, c: Ctx, data) -> dict:
    c.require("admin")
    ev = c.event
    r = s.execute(select(EventRole).where(EventRole.event_id == ev.id, EventRole.user_id == data.user_id,
                                          EventRole.role == data.role)).scalar_one_or_none()
    if not r:
        r = EventRole(event_id=ev.id, user_id=data.user_id, role=data.role,
                      display_name=data.display_name, email=data.email)
        s.add(r)
    else:
        r.display_name = data.display_name or r.display_name
        r.email = data.email or r.email
    s.flush()
    messaging.on_staff_role(s, ev, data.user_id, r.display_name, data.role)
    messaging.notify(s, data.user_id, ev.id, f"You are now {data.role.replace('_', ' ')} of {ev.name}",
                     None, f"/wem/events/{ev.id}")
    audit(s, c.user_id, ev.id, "event_role", r.id, "assign", None,
          {"user_id": data.user_id, "role": data.role})
    return {"id": r.id, "user_id": r.user_id, "role": r.role, "display_name": r.display_name}


def remove_role(s: Session, c: Ctx, role_id: str) -> None:
    c.require("admin")
    r = s.get(EventRole, role_id)
    if not r or r.event_id != c.event.id:
        raise NotFound("Role not found", code="ROLE_NOT_FOUND")
    if r.role == "admin" and s.execute(select(func.count(EventRole.id)).where(
            EventRole.event_id == c.event.id, EventRole.role == "admin")).scalar_one() <= 1 \
            and not c.is_super:
        raise conflict("LAST_ADMIN", "An event needs at least one Event Admin")
    audit(s, c.user_id, c.event.id, "event_role", r.id, "remove",
          {"user_id": r.user_id, "role": r.role}, None)
    uid = r.user_id
    if r.role == "mentor":
        for t in s.execute(select(Team).where(Team.event_id == c.event.id, Team.mentor_user_id == uid)).scalars():
            t.mentor_user_id = None
            messaging.sync_team_channel(s, c.event, t)
    if r.role == "industry_mentor":
        for t in s.execute(select(Team).where(Team.event_id == c.event.id, Team.industry_mentor_id == uid)).scalars():
            t.industry_mentor_id = None
    s.delete(r)
    s.flush()
    messaging.on_staff_removed(s, c.event, uid)


# ---------------------------------------------------------------- staff
def staff_out(st: CollegeStaff, full: bool = True) -> dict:
    return {"id": st.id, "user_id": st.user_id, "college_id": st.college_id, "full_name": st.full_name,
            "college_email": st.college_email if full else None, "phone": st.phone if full else None,
            "department": st.department, "branch_id": st.branch_id, "designation": st.designation,
            "is_hod": st.is_hod, "cells": list(st.cells or []), "is_iqac": bool(st.is_iqac), "status": st.status,
            "head_role": st.head_role}


# Who manages the staff directory:
#   * LARE admins: every college;
#   * the Principal, Dean and college admin: their own college, including who is
#     HOD, which cells each person chairs and the IQAC coordinator;
#   * an HOD: the faculty of their own department only (add, edit, deactivate);
#     appointing HODs, cell chairpersons and the IQAC coordinator stays with the heads.
HEADS_ONLY = "Only the Principal, Dean or college admin appoint HODs, cell chairpersons and the IQAC coordinator"


def _dept_key(text: str | None, branches: list[dict] | None) -> str:
    """One key per department, whether it was written as its code or its name."""
    t = (text or "").strip().lower()
    for b in branches or []:
        if t and t in {(b.get("code") or "").strip().lower(), (b.get("name") or "").strip().lower()}:
            return b["id"]
    return t


def _resolve_department(text: str | None, branches: list[dict] | None) -> tuple[str | None, str | None]:
    """(department label, branch id) for a department as typed. The label is the
    department's code so that events, HOD reach and the directory agree."""
    t = (text or "").strip()
    if not t:
        return None, None
    if branches is None:  # institution records not readable: keep it as typed
        return t, None
    for b in branches:
        if t.lower() in {(b.get("code") or "").strip().lower(), (b.get("name") or "").strip().lower()}:
            return (b.get("code") or b.get("name")), b["id"]
    if not branches:  # the college has not set up its departments yet
        return t, None
    raise BadRequest(f"Unknown department '{t}'. Use one of: {', '.join(b.get('code') or b.get('name') for b in branches)}",
                     code="UNKNOWN_DEPARTMENT", details={"departments": [b.get("code") or b.get("name") for b in branches]})


def staff_scope(s: Session, user_id: str, platform_roles: list[str], college_id: str, college_ids=None,
                branch_ids=None, branches: list[dict] | None | bool = False) -> dict | None:
    """{"head": True} for LARE admins and the college's heads, {"head": False,
    "departments": [...], "keys": {...}} for an HOD, else None. An HOD's
    departments come from the staff directory and from their sign-in role's
    department binding."""
    from .core import HEAD_ROLES
    roles = set(platform_roles or [])
    if PLATFORM_ADMIN & roles or runs_outreach(s, roles, college_id):
        return {"head": True}
    if college_id not in (college_ids or []):
        return None
    if HEAD_ROLES & roles:
        return {"head": True}
    mine = [st.department for st in s.execute(select(CollegeStaff).where(
        CollegeStaff.user_id == user_id, CollegeStaff.college_id == college_id,
        CollegeStaff.is_hod.is_(True), CollegeStaff.status != "deactivated")).scalars() if st.department]
    if "hod" not in roles and not mine:
        return None
    if branches is False:
        branches = branches_of(s, college_id)
    for b in branches or []:
        if "hod" in roles and b["id"] in (branch_ids or []):
            mine.append(b.get("code") or b.get("name"))
    depts = list(dict.fromkeys(mine))
    if not depts:
        return None
    return {"head": False, "departments": depts, "keys": {_dept_key(d, branches) for d in depts},
            "branches": branches}


def staff_scope_out(s: Session, user_id: str, platform_roles: list[str], college_id: str, college_ids=None,
                    branch_ids=None) -> dict:
    """What the caller may do in the staff directory, and the college's departments."""
    branches = branches_of(s, college_id)
    sc = staff_scope(s, user_id, platform_roles, college_id, college_ids, branch_ids, branches)
    if not sc:
        raise Forbidden("Only the Principal, Dean, college admin or an HOD manage the college staff", code="FORBIDDEN_ROLE")
    depts = [{"id": b["id"], "code": b.get("code"), "name": b.get("name")} for b in branches or []]
    if not sc["head"]:
        depts = [d for d in depts if d["id"] in sc["keys"]] or [{"id": None, "code": x, "name": x} for x in sc["departments"]]
    return {"head": sc["head"], "departments": depts}


def _require_scope(s, user_id, platform_roles, college_id, college_ids, branch_ids) -> dict:
    sc = staff_scope(s, user_id, platform_roles, college_id, college_ids, branch_ids)
    if not sc:
        raise Forbidden("Only the Principal, Dean, college admin or an HOD (for their own department) "
                        "manage the college staff", code="FORBIDDEN_ROLE")
    return sc


def list_staff(s: Session, platform_roles: list[str], college_id: str, user_id: str, college_ids=None,
               branch_ids=None) -> list[dict]:
    sc = staff_scope(s, user_id, platform_roles, college_id, college_ids, branch_ids)
    if not sc:
        # Event admins (not platform) can see staff of colleges where they run events.
        mine = s.execute(select(EventRole.id).join(Event, Event.id == EventRole.event_id).where(
            EventRole.user_id == user_id, EventRole.role == "admin",
            Event.college_id == college_id)).first()
        if not mine:
            raise Forbidden("Not permitted", code="FORBIDDEN_ROLE")
    rows = s.execute(select(CollegeStaff).where(CollegeStaff.college_id == college_id)
                     .order_by(CollegeStaff.full_name)).scalars()
    if sc and sc["head"]:
        return [staff_out(x) for x in rows]
    # An HOD sees everyone (to pick coordinators), contact details only for their department.
    keys = sc["keys"] if sc else set()
    out = []
    for x in rows:
        own = _dept_key(x.department, sc["branches"] if sc else None) in keys
        out.append({**staff_out(x, full=own), "can_edit": own and not x.is_hod})
    return out


def add_staff(s: Session, actor: str, platform_roles: list[str], college_id: str,
              rows: list, college_name: str | None = None, college_ids=None, branch_ids=None) -> dict:
    sc = _require_scope(s, actor, platform_roles, college_id, college_ids, branch_ids)
    branches = sc.get("branches", False)
    if branches is False:
        branches = branches_of(s, college_id)
    made, errors = [], []
    seen = set()
    for i, row in enumerate(rows, start=1):
        email = row.college_email.strip().lower()
        if "@" not in email:
            errors.append({"row": i, "error": "invalid email"})
            continue
        if email in seen:
            errors.append({"row": i, "error": "duplicate email in file"})
            continue
        seen.add(email)
        dept = row.department
        head_role = getattr(row, "head_role", None)
        if head_role and not is_outreach_college(s, college_id):
            errors.append({"row": i, "error": "A partner college's Principal and Dean are added in User Management",
                           "email": email})
            continue
        if not sc["head"]:
            if row.is_hod or row.is_iqac or row.cells or head_role:
                errors.append({"row": i, "error": HEADS_ONLY, "email": email})
                continue
            if not (dept or "").strip() and len(sc["departments"]) == 1:
                dept = sc["departments"][0]
        try:
            dept, branch_id = _resolve_department(dept, branches)
        except BadRequest as e:
            errors.append({"row": i, "error": e.message, "email": email})
            continue
        if not sc["head"] and _dept_key(dept, branches) not in sc["keys"]:
            errors.append({"row": i, "error": f"An HOD adds staff to their own department only ({', '.join(sc['departments'])})",
                           "email": email})
            continue
        if row.is_hod and not dept:
            errors.append({"row": i, "error": "An HOD needs a department", "email": email})
            continue
        st = s.execute(select(CollegeStaff).where(CollegeStaff.college_id == college_id,
                                                  CollegeStaff.college_email == email)).scalar_one_or_none()
        if st:
            errors.append({"row": i, "error": "already added", "email": email})
            continue
        st = CollegeStaff(college_id=college_id, full_name=row.full_name.strip(), college_email=email,
                          phone=row.phone, department=dept, branch_id=branch_id,
                          designation=row.designation, is_hod=row.is_hod, status="invited",
                          cells=_clean_cells(getattr(row, "cells", None)), is_iqac=bool(getattr(row, "is_iqac", False)),
                          head_role=head_role)
        st.user_id = clients.ensure_staff_account(email, st.full_name,
                                                  head_role or ("hod" if st.is_hod else "faculty"),
                                                  college_id, branch_id=None if head_role else branch_id)
        s.add(st)
        s.flush()
        if st.user_id:
            from .models import UserPref
            if not s.execute(select(UserPref).where(UserPref.user_id == st.user_id)).first():
                s.add(UserPref(user_id=st.user_id, display_name=st.full_name))
        clients.send_email(email, "wem_staff_invite", {
            "name": st.full_name, "college": college_name or "", "email": email,
            "link": f"{clients.APP_URL}/learn/login"})
        audit(s, actor, None, "staff", st.id, "create", None, staff_out(st))
        made.append(staff_out(st))
    return {"created": made, "errors": errors}


def parse_staff_csv(raw: str) -> list:
    from .schemas import StaffIn
    rdr = csv.DictReader(io.StringIO(raw))
    rows = []
    for r in rdr:
        r = {(k or "").strip().lower().replace(" ", "_"): (v or "").strip() for k, v in r.items()}
        rows.append(StaffIn(
            full_name=r.get("full_name") or r.get("name") or "",
            college_email=r.get("college_email") or r.get("email") or "",
            phone=r.get("phone") or None, department=r.get("department") or None,
            designation=r.get("designation") or None,
            is_hod=(r.get("is_hod") or r.get("hod") or "").lower() in ("yes", "y", "true", "1"),
            cells=[x.strip().lower() for x in (r.get("cells") or "").replace(";", ",").split(",") if x.strip()],
            is_iqac=(r.get("is_iqac") or r.get("iqac") or "").lower() in ("yes", "y", "true", "1")))
    return rows


def _clean_cells(cells) -> list[str]:
    from . import activity_types as AT
    if not cells:
        return []
    bad = [c for c in cells if c not in AT.CELLS]
    if bad:
        raise BadRequest(f"Unknown cell: {bad[0]}", code="BAD_CELL", details={"cells": list(AT.CELLS)})
    return list(dict.fromkeys(cells))


def update_staff(s: Session, actor: str, platform_roles: list[str], staff_id: str, data, college_ids=None,
                 branch_ids=None) -> dict:
    st = s.get(CollegeStaff, staff_id)
    if not st:
        raise NotFound("Staff not found", code="STAFF_NOT_FOUND")
    sc = _require_scope(s, actor, platform_roles, st.college_id, college_ids, branch_ids)
    branches = sc.get("branches", False)
    if not sc["head"]:
        if st.is_hod or _dept_key(st.department, branches) not in sc["keys"]:
            raise Forbidden("An HOD edits the faculty of their own department only", code="FORBIDDEN_DEPARTMENT")
        if any(getattr(data, f, None) is not None for f in ("is_hod", "is_iqac", "cells", "department")):
            raise Forbidden(HEADS_ONLY + ", and move staff between departments", code="FORBIDDEN_ROLE")
    before = staff_out(st)
    was = (bool(st.is_hod), st.branch_id)
    if data.department is not None:
        if branches is False:
            branches = branches_of(s, st.college_id)
        st.department, st.branch_id = _resolve_department(data.department, branches)
    for f in ("full_name", "phone", "designation", "is_hod", "is_iqac"):
        v = getattr(data, f, None)
        if v is not None:
            setattr(st, f, v)
    if st.is_hod and not st.department:
        raise BadRequest("An HOD needs a department", code="DEPARTMENT_REQUIRED")
    if getattr(data, "cells", None) is not None:
        st.cells = _clean_cells(data.cells)
    if (bool(st.is_hod), st.branch_id) != was and st.user_id and st.status != "deactivated":
        # The sign-in role follows the directory: HOD of this department, or back to faculty.
        clients.sync_staff_role(st.college_email, st.college_id, bool(st.is_hod), st.branch_id)
    if data.status and data.status != st.status:
        if data.status == "deactivated":
            need_reason(data.reason)
            if st.user_id:
                clients.set_account_status(st.user_id, "disabled")
                # Their event roles end; past actions stay in the audit log.
                for r in s.execute(select(EventRole).where(EventRole.user_id == st.user_id)).scalars():
                    ev = s.get(Event, r.event_id)
                    s.delete(r)
                    s.flush()
                    if ev:
                        messaging.on_staff_removed(s, ev, st.user_id)
        elif st.user_id:
            clients.set_account_status(st.user_id, "active")
        st.status = data.status
    audit(s, actor, None, "staff", st.id, "update", before, staff_out(st), data.reason)
    return staff_out(st)


def assign_coordinators(s: Session, c: Ctx, staff_ids: list[str]) -> list[dict]:
    c.require("admin")
    from .schemas import RoleIn
    out = []
    for sid in staff_ids:
        st = s.get(CollegeStaff, sid)
        if not st or st.college_id != c.event.college_id or not st.user_id:
            raise BadRequest("Staff member not found for this college", code="STAFF_NOT_FOUND")
        if st.status == "deactivated":
            raise conflict("STAFF_DEACTIVATED", f"{st.full_name} is deactivated")
        out.append(assign_role(s, c, RoleIn(user_id=st.user_id, role="event_coordinator",
                                            display_name=st.full_name, email=st.college_email)))
    return out


def mark_staff_active(s: Session, user_id: str) -> None:
    for st in s.execute(select(CollegeStaff).where(CollegeStaff.user_id == user_id,
                                                   CollegeStaff.status == "invited")).scalars():
        st.status = "active"


# ---------------------------------------------------------------- images (signatures, photos)
def decode_image(data_url: str, max_bytes: int) -> tuple[bytes, str, int, int]:
    m = re.match(r"^data:(image/(?:png|jpeg|jpg));base64,(.+)$", data_url.strip(), re.S)
    if not m:
        raise BadRequest("Upload a PNG or JPEG image", code="BAD_IMAGE")
    raw = base64.b64decode(m.group(2), validate=False)
    if len(raw) > max_bytes:
        raise BadRequest(f"Image is larger than {max_bytes // 1024} KB", code="IMAGE_TOO_LARGE")
    from .pdfgen import image_size
    mime = "image/png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"
    w, h = image_size(raw)
    return raw, mime, w, h


def add_asset(s: Session, actor: str, platform_roles: list[str], data) -> dict:
    if "super_admin" not in (platform_roles or []):
        raise Forbidden("Only the Super Admin uploads director signatures", code="FORBIDDEN_ROLE")
    raw, mime, w, h = decode_image(data.data_url, 1_500_000)
    a = CertAsset(kind="signature", name=data.name, title=data.title, mime=mime, width=w, height=h,
                  data=raw, sort_order=data.sort_order, uploaded_by=actor)
    s.add(a)
    s.flush()
    audit(s, actor, None, "cert_asset", a.id, "create", None, {"name": a.name, "title": a.title})
    return asset_out(a)


def asset_out(a: CertAsset, with_data: bool = True) -> dict:
    d = {"id": a.id, "name": a.name, "title": a.title, "mime": a.mime, "width": a.width,
         "height": a.height, "active": a.active, "sort_order": a.sort_order}
    if with_data:
        d["data_url"] = f"data:{a.mime};base64," + base64.b64encode(a.data).decode()
    return d


def list_assets(s: Session) -> list[dict]:
    return [asset_out(a) for a in s.execute(select(CertAsset).where(CertAsset.active.is_(True))
                                            .order_by(CertAsset.sort_order)).scalars()]


def remove_asset(s: Session, actor: str, platform_roles: list[str], asset_id: str) -> None:
    if "super_admin" not in (platform_roles or []):
        raise Forbidden("Only the Super Admin manages signatures", code="FORBIDDEN_ROLE")
    a = s.get(CertAsset, asset_id)
    if a:
        a.active = False
        audit(s, actor, None, "cert_asset", a.id, "deactivate", {"name": a.name}, None)


def add_photo(s: Session, c: Ctx, data) -> dict:
    section = getattr(data, "section", None)
    # Coordinators add any photo; the HOD helps with the workshop file and a
    # trainer adds the photos of the days they taught.
    if section == "day" and c.has("trainer", "hod"):
        pass
    elif section and c.has("hod"):
        pass
    else:
        c.require("admin", "event_coordinator")
    if section:
        from . import activity_types
        from .models import EventDossier
        dz = s.execute(select(EventDossier).where(EventDossier.event_id == c.event.id)).scalar_one_or_none()
        tpl = ((dz.data or {}).get("template") if dz else None) or c.event.type
        if section not in activity_types.photo_sections(tpl):
            raise BadRequest("This file has no such part", code="BAD_SECTION")
    day_no = getattr(data, "day_no", None) if section == "day" else None
    if section == "day" and not day_no:
        raise BadRequest("Pick the day this photo belongs to", code="DAY_REQUIRED")
    raw, mime, w, h = decode_image(data.data_url, 3_000_000)
    p = EventPhoto(event_id=c.event.id, caption=data.caption, mime=mime, width=w, height=h,
                   data=raw, uploaded_by=c.user_id, section=section, day_no=day_no)
    s.add(p)
    s.flush()
    return {"id": p.id, "caption": p.caption, "section": p.section, "day_no": p.day_no}


def list_photos(s: Session, c: Ctx) -> list[dict]:
    if not c.is_staff:
        raise Forbidden("Staff only", code="FORBIDDEN_ROLE")
    return [{"id": p.id, "caption": p.caption, "section": p.section, "day_no": p.day_no,
             "data_url": f"data:{p.mime};base64," + base64.b64encode(p.data).decode()}
            for p in s.execute(select(EventPhoto).where(EventPhoto.event_id == c.event.id)).scalars()]


def caption_photo(s: Session, c: Ctx, photo_id: str, caption: str | None) -> dict:
    """The caption printed under the photo in the activity file."""
    p = s.get(EventPhoto, photo_id)
    if not p or p.event_id != c.event.id:
        raise NotFound("Photo not found", code="PHOTO_NOT_FOUND")
    if not (p.uploaded_by == c.user_id and c.is_staff):
        c.require("admin", "event_coordinator", "hod")
    p.caption = (caption or "").strip() or None
    return {"id": p.id, "caption": p.caption, "section": p.section, "day_no": p.day_no}


def delete_photo(s: Session, c: Ctx, photo_id: str) -> None:
    p = s.get(EventPhoto, photo_id)
    if not (p and p.uploaded_by == c.user_id and c.is_staff):
        c.require("admin", "event_coordinator")
    if p and p.event_id == c.event.id:
        s.delete(p)


# ---------------------------------------------------------------- public page
def public_page(s: Session, invite_code: str) -> dict:
    ev = s.execute(select(Event).where(Event.invite_code == invite_code.strip().upper(),
                                       Event.deleted_at.is_(None))).scalar_one_or_none()
    if not ev:
        raise NotFound("Event not found", code="EVENT_NOT_FOUND")
    from .core import advance_due
    advance_due(s, ev)
    from .models import Channel, Message
    ann = s.execute(select(Channel).where(Channel.event_id == ev.id,
                                          Channel.type == "announcements")).scalar_one_or_none()
    news = []
    if ann:
        for m in s.execute(select(Message).where(Message.channel_id == ann.id, Message.hidden_at.is_(None),
                                                 Message.parent_message_id.is_(None))
                           .order_by(Message.created_at.desc()).limit(20)).scalars():
            news.append({"body": m.body, "body_te": m.body_te, "at": iso(m.created_at),
                         "by": m.sender_name})
    r = rules_of(ev)
    sessions = s.execute(select(EventSession).where(EventSession.event_id == ev.id,
                                                    EventSession.status != "cancelled")
                         .order_by(EventSession.starts_at)).scalars()
    return {"id": ev.id, "name": ev.name, "type": ev.type, "college_name": ev.college_name,
            "start_date": ev.start_date, "end_date": ev.end_date, "venue": ev.venue,
            "description": ev.description, "state": ev.state, "invite_code": ev.invite_code,
            "branches": ev.branches or [],
            "walkin": bool(settings_of(ev).get("walkin")),
            "departments": [b.get("code") or b.get("name") for b in branches_of(s, ev.college_id) or []]
            if settings_of(ev).get("walkin") else [],
            "rules": {k: r.get(k) for k in ("team_min", "team_max", "team_lock_at", "project_lock_at",
                                            "submission_deadline", "min_attendance_pct",
                                            "checkin_window_min")},
            "schedule": [{"day_no": x.day_no, "code": x.code, "name": x.name,
                          "starts_at": iso(x.starts_at), "ends_at": iso(x.ends_at),
                          "is_demo": x.is_demo} for x in sessions],
            "announcements": news}
