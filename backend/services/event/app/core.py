"""Shared building blocks: per-event roles, lifecycle, audit, helpers.

Roles in WEM are given per event (SRS §2): the same faculty member can mentor one
event and judge another. ``Ctx`` resolves, for one request, which roles the
caller holds in the event being touched; every service function checks it.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import ApiError, BadRequest, Conflict, Forbidden, NotFound

from .models import (
    AuditEntry, CollegeStaff, Enrollment, Event, EventRole, Student, Team, TeamMember,
)

log = logging.getLogger("lare-wem")

PLATFORM_ADMIN = {"super_admin", "company_admin"}
EVENT_ROLES = ("admin", "hod", "event_coordinator", "trainer", "mentor", "judge", "industry_mentor")
STAFF = {"admin", "hod", "event_coordinator", "trainer", "mentor", "judge",
         # institution roles: the college's heads, the IQAC coordinator, cell chairpersons
         "head", "iqac", "cell_chair"}
# Principal, Dean and college admin run the college: they create any activity,
# approve what HODs and cell chairpersons create, and see every activity file.
HEAD_ROLES = {"principal", "dean", "college_admin"}
# LARE outreach staff run workshops at colleges that have not signed an MOU,
# and only there (outreach.py). LARE admins run those colleges too.
OUTREACH_ROLE = "outreach"
OUTREACH_STAFF = PLATFORM_ADMIN | {OUTREACH_ROLE}

STATES = ["draft", "registration_open", "teams_locked", "projects_open", "in_progress",
          "submission_open", "judging", "results_published", "closed"]

DEFAULT_RULES = {
    "team_min": 3, "team_max": 5,
    "registration_close": None, "team_lock_at": None, "project_lock_at": None,
    "submission_open_at": None, "submission_deadline": None,
    "min_attendance_pct": 75, "checkin_window_min": 15,
    "similarity_threshold": 0.45, "max_teams_per_idea": None,
    "geo": None,                 # {"lat", "lng", "radius_m"}
    "retention_years": 3, "otp_per_hour": 5,
}
DEFAULT_SETTINGS = {"student_dm": True}
DEFAULT_RUBRIC = [
    ("quiz", "Quiz", 20, "individual"), ("app", "Working app", 30, "team"),
    ("ai", "AI quality", 20, "team"), ("process", "Team process", 10, "team"),
    ("demo", "Demo", 20, "team"),
]
MEMBER_ROLES = ["Team Lead", "AI/Prompt Engineer", "Backend and Database",
                "Frontend and Documentation", "Testing"]


# ---------------------------------------------------------------- errors
class Gone(ApiError):
    status_code = 410
    code = "GONE"


def conflict(code: str, msg: str, details=None):
    return Conflict(msg, code=code, details=details)


def need_reason(reason: str | None) -> str:
    """Every admin change to a team, attendance or marks needs a reason (§2)."""
    r = (reason or "").strip()
    if len(r) < 3:
        raise BadRequest("A reason is required for this change", code="REASON_REQUIRED")
    return r[:512]


# ---------------------------------------------------------------- time
def now() -> datetime:
    return datetime.now(tz=timezone.utc)


def parse_dt(v) -> datetime | None:
    if not v:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError as e:
        raise BadRequest(f"Invalid date/time: {v}", code="BAD_DATETIME") from e
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def iso(d: datetime | None) -> str | None:
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.isoformat()


def aware(d: datetime | None) -> datetime | None:
    if d is not None and d.tzinfo is None:
        return d.replace(tzinfo=timezone.utc)
    return d


# ---------------------------------------------------------------- small utils
_ROLL_OK = re.compile(r"^[A-Z0-9/-]+$")


def norm_roll(raw: str) -> str:
    """Capitals, no spaces (BR-2). Never 'fixes' an O to a 0 — that is flagged."""
    return re.sub(r"\s+", "", str(raw or "")).upper()


def roll_o_flag(roll: str) -> bool:
    """A letter O in a digit position: between digits, or followed by digits at the
    end of a numeric run (e.g. 22A91A05O3, 2O1)."""
    return bool(re.search(r"(?<=\d)O(?=\d)|(?<=\d)O$|^O(?=\d)", roll))


def mask_email(e: str | None) -> str | None:
    if not e or "@" not in e:
        return e
    user, dom = e.split("@", 1)
    return (user[:2] + "***@" + dom) if len(user) > 2 else ("***@" + dom)


def mask_phone(p: str | None) -> str | None:
    if not p:
        return p
    digits = re.sub(r"\D", "", p)
    return ("******" + digits[-4:]) if len(digits) >= 4 else "****"


def hash_code(code: str) -> str:
    key = (current_app.config["LARE"].JWT_SECRET or "wem").encode()
    return hmac.new(key, code.encode(), hashlib.sha256).hexdigest()


def random_code(n: int = 6, alphabet: str = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789") -> str:
    return "".join(secrets.choice(alphabet) for _ in range(n))


def otp6() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


# ---------------------------------------------------------------- audit
def audit(s: Session, actor: str, event_id: str | None, entity: str, entity_id,
          action: str, before=None, after=None, reason: str | None = None) -> None:
    """Write the audit row in the SAME transaction as the change (NFR-5), and
    mirror it to the platform's hash-chained audit log via the event bus."""
    s.add(AuditEntry(event_id=event_id, actor_user_id=actor, entity=entity,
                     entity_id=str(entity_id) if entity_id else None, action=action,
                     before=before, after=after, reason=reason))
    try:
        bus = current_app.extensions.get("bus")
        if bus:
            bus.publish(f"wem.{entity}.{action}", {
                "actor_id": actor, "actor_type": "user", "wem_event_id": event_id,
                "entity_type": f"wem_{entity}", "entity_id": str(entity_id) if entity_id else None,
                "before": before, "after": after, "reason": reason})
    except Exception:  # noqa: BLE001 — the local, transactional row is authoritative
        log.debug("audit bus publish failed", exc_info=True)


def snap(obj, fields: list[str]) -> dict:
    out = {}
    for f in fields:
        v = getattr(obj, f, None)
        out[f] = iso(v) if isinstance(v, datetime) else v
    return out


# ---------------------------------------------------------------- lifecycle
def rules_of(ev: Event) -> dict:
    return {**DEFAULT_RULES, **(ev.rules or {})}


def settings_of(ev: Event) -> dict:
    return {**DEFAULT_SETTINGS, **(ev.settings or {})}


def state_idx(state: str) -> int:
    return STATES.index(state) if state in STATES else 0


def advance_due(s: Session, ev: Event, actor: str = "system") -> bool:
    """Move the event forward when a configured time has passed (§3). Never
    leaves Draft on its own and never moves backwards. Returns True if moved."""
    if ev.state in ("draft", "results_published", "closed") or ev.deleted_at:
        return False
    r = rules_of(ev)
    t = now()
    moved = False
    while True:
        nxt = None
        st = ev.state
        if st == "registration_open" and parse_dt(r.get("team_lock_at")) and t >= parse_dt(r["team_lock_at"]):
            nxt = "teams_locked"
        elif st == "teams_locked":
            nxt = "projects_open"   # nothing to wait for between the two
        elif st == "projects_open" and parse_dt(r.get("project_lock_at")) and t >= parse_dt(r["project_lock_at"]):
            nxt = "in_progress"
        elif st == "in_progress" and parse_dt(r.get("submission_open_at")) and t >= parse_dt(r["submission_open_at"]):
            nxt = "submission_open"
        elif st == "submission_open" and parse_dt(r.get("submission_deadline")) and t >= parse_dt(r["submission_deadline"]):
            nxt = "judging"
        if not nxt:
            break
        before = ev.state
        ev.state = nxt
        on_enter_state(s, ev, nxt)
        audit(s, actor, ev.id, "event", ev.id, "state_auto", {"state": before}, {"state": nxt},
              "configured time reached")
        moved = True
    return moved


def on_enter_state(s: Session, ev: Event, state: str) -> None:
    """Side effects of entering a state."""
    if state == "teams_locked":
        lock_ready_teams(s, ev)


def lock_ready_teams(s: Session, ev: Event) -> int:
    """At the lock date every team that meets the minimum is locked; smaller teams
    stay 'forming' and are listed for the admin to place (FR-TEAM-7)."""
    r = rules_of(ev)
    n = 0
    for t in s.execute(select(Team).where(Team.event_id == ev.id, Team.status == "forming",
                                          Team.deleted_at.is_(None))).scalars():
        size = s.execute(select(func.count(TeamMember.id)).where(
            TeamMember.team_id == t.id, TeamMember.left_at.is_(None))).scalar_one()
        if size >= r["team_min"]:
            t.status = "locked"
            n += 1
    return n


def teams_open(ev: Event) -> bool:
    """Students may change teams until the lock date (BR-6)."""
    r = rules_of(ev)
    lock = parse_dt(r.get("team_lock_at"))
    if ev.state not in ("registration_open",):
        return False
    return not (lock and now() >= lock)


def projects_open(ev: Event) -> bool:
    r = rules_of(ev)
    lock = parse_dt(r.get("project_lock_at"))
    if state_idx(ev.state) < state_idx("registration_open") or state_idx(ev.state) > state_idx("projects_open"):
        return False
    return not (lock and now() >= lock)


# ---------------------------------------------------------------- context
@dataclass
class Ctx:
    event: Event
    user_id: str
    platform_roles: list[str]
    roles: set[str] = field(default_factory=set)
    student: Student | None = None
    enrollment: Enrollment | None = None

    @property
    def is_super(self) -> bool:
        return bool(PLATFORM_ADMIN.intersection(self.platform_roles))

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles

    @property
    def is_staff(self) -> bool:
        return bool(STAFF.intersection(self.roles))

    @property
    def is_student(self) -> bool:
        return "student" in self.roles

    def has(self, *roles: str) -> bool:
        """A cell chairperson stands in for the HOD on their cell's activities."""
        mine = self.roles | ({"hod"} if "cell_chair" in self.roles else set())
        return bool(set(roles).intersection(mine))

    def require(self, *roles: str) -> None:
        if not self.has(*roles):
            raise Forbidden("You do not have the role needed for this action",
                            code="FORBIDDEN_ROLE", details={"needs": list(roles)})

    def require_student(self) -> Student:
        if not self.student or not self.enrollment or self.enrollment.status not in ("claimed", "active"):
            raise Forbidden("Only enrolled students of this event can do this", code="NOT_ENROLLED")
        return self.student

    @property
    def sees_pii(self) -> bool:
        """Phone and email are visible only to admins and the student (NFR-11)."""
        return self.is_admin


def outreach_college_ids(s: Session) -> set[str]:
    """Colleges without an MOU where LARE runs workshops (not yet converted)."""
    from .models import OutreachCollege
    return set(s.execute(select(OutreachCollege.id).where(OutreachCollege.status == "outreach")).scalars())


def is_outreach_college(s: Session, college_id: str | None) -> bool:
    from .models import OutreachCollege
    oc = s.get(OutreachCollege, college_id) if college_id else None
    return bool(oc and oc.status == "outreach")


def runs_outreach(s: Session, platform_roles, college_id: str | None) -> bool:
    """An outreach person, at a college without an MOU: they act as LARE does."""
    return OUTREACH_ROLE in set(platform_roles or []) and is_outreach_college(s, college_id)


def branches_of(s: Session, college_id: str) -> list[dict] | None:
    """The college's departments: from the institution records, or for a college
    without an MOU from its outreach record (ids are stable, so the partner
    college gets the same department ids when the MOU is signed)."""
    from .models import OutreachCollege
    oc = s.get(OutreachCollege, college_id)
    if oc:
        return [{"id": outreach_branch_id(oc.id, d), "code": d, "name": d} for d in oc.departments or []]
    from . import clients
    return clients.college_branches(college_id)


def outreach_branch_id(college_id: str, dept: str) -> str:
    return f"{college_id[:24]}-{re.sub(r'[^a-z0-9]', '', dept.lower())[:10]}"


def get_event(s: Session, event_id: str) -> Event:
    ev = s.get(Event, event_id)
    if not ev or ev.deleted_at:
        raise NotFound("Event not found", code="EVENT_NOT_FOUND")
    return ev


def institution_access(s: Session, user_id: str, platform_roles, college_ids) -> dict[str, dict]:
    """What a person may do at each college, from their sign-in roles (Principal,
    Dean, college admin, HOD) and the college staff directory (HOD department,
    cells chaired, IQAC coordinator)."""
    from . import activity_types as AT
    roles = set(platform_roles or [])
    out: dict[str, dict] = {}

    def entry(cid):
        return out.setdefault(cid, {"college_id": cid, "head": False, "hod": False, "departments": [],
                                    "cells": [], "iqac": False})
    for cid in college_ids or []:
        e = entry(cid)
        e["head"] = bool(HEAD_ROLES & roles)
        e["hod"] = "hod" in roles
    for st in s.execute(select(CollegeStaff).where(CollegeStaff.user_id == user_id,
                                                   CollegeStaff.status != "deactivated")).scalars():
        e = entry(st.college_id)
        if st.is_hod:
            e["hod"] = True
            if st.department and st.department not in e["departments"]:
                e["departments"].append(st.department)
        for cell in st.cells or []:
            if cell in AT.CELLS and cell not in e["cells"]:
                e["cells"].append(cell)
        e["iqac"] = e["iqac"] or bool(st.is_iqac)
    for e in out.values():
        e["cell_types"] = sorted(AT.cell_types(e["cells"]))
    return out


def build_ctx(s: Session, event_id: str, user_id: str, platform_roles: list[str],
              *, advance: bool = True, college_ids=None) -> Ctx:
    ev = get_event(s, event_id)
    if advance:
        advance_due(s, ev)
    c = Ctx(event=ev, user_id=user_id, platform_roles=list(platform_roles or []))
    if c.is_super:
        c.roles.add("admin")
        c.roles.add("super")
    elif runs_outreach(s, platform_roles, ev.college_id):
        c.roles.add("admin")
    for (role,) in s.execute(select(EventRole.role).where(
            EventRole.event_id == ev.id, EventRole.user_id == user_id)):
        c.roles.add(role)
    if "hod" not in c.roles and is_hod_for(s, ev, user_id):
        c.roles.add("hod")
    acc = institution_access(s, user_id, platform_roles, college_ids).get(ev.college_id)
    if acc:
        if acc["head"]:
            c.roles.add("head")
        if acc["iqac"]:
            c.roles.add("iqac")
        if ev.type in acc["cell_types"]:
            c.roles.add("cell_chair")
    st = s.execute(select(Student).where(Student.user_id == user_id,
                                         Student.college_id == ev.college_id,
                                         Student.deleted_at.is_(None))).scalar_one_or_none()
    if st:
        c.student = st
        c.enrollment = s.execute(select(Enrollment).where(
            Enrollment.event_id == ev.id, Enrollment.student_id == st.id)).scalar_one_or_none()
        if c.enrollment and c.enrollment.status in ("claimed", "active") and st.active:
            c.roles.add("student")
    return c


def is_hod_for(s: Session, ev: Event, user_id: str) -> bool:
    """The HOD of the event's department gets read access automatically (FR-STF-3)."""
    staff = s.execute(select(CollegeStaff).where(
        CollegeStaff.user_id == user_id, CollegeStaff.college_id == ev.college_id,
        CollegeStaff.is_hod.is_(True), CollegeStaff.status != "deactivated")).scalars().all()
    if not staff:
        return False
    branches = {str(b).strip().lower() for b in (ev.branches or [])}
    if not branches:
        return True
    return any((st.department or "").strip().lower() in branches for st in staff)


def active_team_of(s: Session, event_id: str, student_id: str) -> Team | None:
    m = s.execute(select(TeamMember).where(
        TeamMember.event_id == event_id, TeamMember.student_id == student_id,
        TeamMember.left_at.is_(None))).scalar_one_or_none()
    return s.get(Team, m.team_id) if m else None


def team_members(s: Session, team_id: str) -> list[TeamMember]:
    return list(s.execute(select(TeamMember).where(
        TeamMember.team_id == team_id, TeamMember.left_at.is_(None))
        .order_by(TeamMember.joined_at)).scalars())


def get_team(s: Session, team_id: str) -> Team:
    t = s.get(Team, team_id)
    if not t or t.deleted_at:
        raise NotFound("Team not found", code="TEAM_NOT_FOUND")
    return t


def can_see_team(s: Session, c: Ctx, team: Team) -> bool:
    """A student sees only their own team; a mentor only assigned teams; a judge
    only assigned teams during judging; admin/HOD/coordinator/trainer see all."""
    if c.has("admin", "hod", "event_coordinator", "trainer"):
        return True
    if "mentor" in c.roles and team.mentor_user_id == c.user_id:
        return True
    if "industry_mentor" in c.roles and team.industry_mentor_id == c.user_id:
        return True
    if "judge" in c.roles:
        from .models import JudgeAssignment
        if s.execute(select(JudgeAssignment.id).where(
                JudgeAssignment.team_id == team.id,
                JudgeAssignment.judge_user_id == c.user_id)).first():
            return True
    if c.student:
        mine = active_team_of(s, c.event.id, c.student.id)
        return bool(mine and mine.id == team.id)
    return False


def require_team_access(s: Session, c: Ctx, team: Team) -> None:
    if team.event_id != c.event.id or not can_see_team(s, c, team):
        raise Forbidden("You cannot see this team", code="TEAM_FORBIDDEN")


def is_leader(c: Ctx, team: Team) -> bool:
    return bool(c.student and team.leader_student_id == c.student.id)


def require_leader(c: Ctx, team: Team) -> None:
    if not is_leader(c, team):
        raise Forbidden("Only the Team Leader can do this", code="NOT_TEAM_LEADER")


def student_name(st: Student) -> str:
    return st.confirmed_name or st.full_name


def student_out(st: Student, c: Ctx | None = None, *, pii: bool | None = None) -> dict:
    show = pii if pii is not None else bool(c and (c.sees_pii or (c.student and c.student.id == st.id)))
    return {
        "id": st.id, "roll_no": st.roll_no, "full_name": st.full_name,
        "name": student_name(st), "confirmed_name": st.confirmed_name,
        "branch": st.branch, "year": st.year, "section": st.section,
        "email": st.email if show else mask_email(st.email),
        "phone": st.phone if show else mask_phone(st.phone),
        "claimed": bool(st.user_id), "active": st.active,
    }


def user_label(s: Session, event_id: str, user_id: str) -> str:
    r = s.execute(select(EventRole.display_name).where(
        EventRole.event_id == event_id, EventRole.user_id == user_id,
        EventRole.display_name.is_not(None))).first()
    if r and r[0]:
        return r[0]
    st = s.execute(select(Student).where(Student.user_id == user_id)).scalar_one_or_none()
    if st:
        return student_name(st)
    from .models import UserPref
    p = s.execute(select(UserPref).where(UserPref.user_id == user_id)).scalar_one_or_none()
    if p and p.display_name:
        return p.display_name
    staff = s.execute(select(CollegeStaff).where(CollegeStaff.user_id == user_id)).scalars().first()
    if staff:
        return staff.full_name
    return "LARE staff"


def bump_deadline(base: datetime, minutes: int) -> datetime:
    return base + timedelta(minutes=minutes)
