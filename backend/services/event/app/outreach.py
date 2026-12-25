"""Workshops at colleges that have not signed the MOU (outreach).

LARE outreach staff (sign-in role ``outreach``) and LARE admins add such a
college with its Principal (mandatory), then its Dean, HODs, cell chairpersons
and faculty coordinators through the usual staff directory, set its letterhead
and run its workshops and events with the full event management. The college's
people see only Workshops & Events; its students join through the invite link
(walk-in) or from a roster the organisers upload.

When the MOU is signed a super admin converts the college: the partner college
is created in the institution records with the same id and department ids, so
its events, staff, students and reports carry over and outreach staff step back.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import clients
from .core import OUTREACH_ROLE, OUTREACH_STAFF, PLATFORM_ADMIN, audit, iso, now, outreach_branch_id
from .models import CollegeBrand, CollegeStaff, Enrollment, Event, OutreachCollege, Student

FIELDS = ("name", "short_name", "address", "city", "state", "website", "notes")


def _staff(platform_roles) -> bool:
    return bool(OUTREACH_STAFF & set(platform_roles or []))


def _require_staff(platform_roles) -> None:
    if not _staff(platform_roles):
        raise Forbidden("Only LARE outreach staff and admins manage colleges without an MOU", code="FORBIDDEN_ROLE")


def _get(s: Session, cid: str) -> OutreachCollege:
    oc = s.get(OutreachCollege, cid)
    if not oc:
        raise NotFound("College not found", code="COLLEGE_NOT_FOUND")
    return oc


def _clean_depts(depts) -> list[str]:
    out = []
    for d in depts or []:
        d = str(d or "").strip().upper()[:32]
        if d and d not in out:
            out.append(d)
    return out


def college_out(s: Session, oc: OutreachCollege, full: bool = False) -> dict:
    d = {"id": oc.id, **{k: getattr(oc, k) for k in FIELDS}, "departments": list(oc.departments or []),
         "status": oc.status, "mou_ref": oc.mou_ref, "created_at": iso(oc.created_at),
         "converted_at": iso(oc.converted_at),
         "events": s.execute(select(func.count(Event.id)).where(Event.college_id == oc.id,
                                                                Event.deleted_at.is_(None))).scalar_one(),
         "students": s.execute(select(func.count(Student.id)).where(Student.college_id == oc.id,
                                                                    Student.deleted_at.is_(None))).scalar_one()}
    heads = list(s.execute(select(CollegeStaff).where(CollegeStaff.college_id == oc.id,
                                                      CollegeStaff.head_role.is_not(None),
                                                      CollegeStaff.status != "deactivated")).scalars())
    d["principal"] = next(({"name": h.full_name, "email": h.college_email} for h in heads
                           if h.head_role == "principal"), None)
    if full:
        evs = s.execute(select(Event).where(Event.college_id == oc.id, Event.deleted_at.is_(None))
                        .order_by(Event.start_date.desc())).scalars()
        d["event_list"] = [{"id": e.id, "name": e.name, "type": e.type, "start_date": e.start_date,
                            "end_date": e.end_date, "state": e.state,
                            "students": s.execute(select(func.count(Enrollment.id)).where(
                                Enrollment.event_id == e.id, Enrollment.status.in_(("claimed", "active")))).scalar_one()}
                           for e in evs]
    return d


def list_colleges(s: Session, user_id: str, platform_roles, college_ids) -> list[dict]:
    q = select(OutreachCollege).order_by(OutreachCollege.status, OutreachCollege.name)
    if not _staff(platform_roles):
        q = q.where(OutreachCollege.id.in_(list(college_ids or [])))
    return [college_out(s, oc) for oc in s.execute(q).scalars()]


def get_college(s: Session, user_id: str, platform_roles, college_ids, cid: str) -> dict:
    oc = _get(s, cid)
    if not (_staff(platform_roles) or cid in (college_ids or [])):
        raise Forbidden("Not your college", code="FORBIDDEN_COLLEGE")
    out = college_out(s, oc, full=True)
    out["can_edit"] = _staff(platform_roles) and oc.status == "outreach"
    out["can_convert"] = "super_admin" in (platform_roles or []) and oc.status == "outreach"
    return out


def create_college(s: Session, user_id: str, platform_roles, data) -> dict:
    """The college and its Principal, in one step: no college runs without one."""
    _require_staff(platform_roles)
    name = data.name.strip()
    if s.execute(select(OutreachCollege.id).where(func.lower(OutreachCollege.name) == name.lower(),
                                                  OutreachCollege.status == "outreach")).first():
        raise BadRequest("A college with this name is already in outreach", code="COLLEGE_EXISTS")
    oc = OutreachCollege(name=name, short_name=data.short_name, address=data.address, city=data.city,
                         state=data.state, website=data.website, notes=data.notes,
                         departments=_clean_depts(data.departments), created_by=user_id)
    s.add(oc)
    s.flush()
    # The letterhead starts from what we know; the college can refine it in Poster Studio.
    if not s.execute(select(CollegeBrand.id).where(CollegeBrand.college_id == oc.id)).first():
        s.add(CollegeBrand(college_id=oc.id, college_name=name,
                           address=", ".join(x for x in (data.address, data.city, data.state) if x) or None,
                           contact=data.website or None))
    from .schemas import StaffIn
    from .setup import add_staff
    p = data.principal
    res = add_staff(s, user_id, platform_roles, oc.id,
                    [StaffIn(full_name=p.full_name, college_email=p.email, phone=p.phone,
                             designation=p.designation or "Principal", head_role="principal")],
                    college_name=name)
    if res["errors"]:
        raise BadRequest(f"Principal: {res['errors'][0]['error']}", code="BAD_PRINCIPAL")
    audit(s, user_id, None, "outreach_college", oc.id, "create", None, college_out(s, oc))
    return college_out(s, oc, full=True)


def update_college(s: Session, user_id: str, platform_roles, cid: str, data) -> dict:
    _require_staff(platform_roles)
    oc = _get(s, cid)
    if oc.status != "outreach":
        raise BadRequest("This college has signed the MOU; edit it as a partner college", code="CONVERTED")
    before = college_out(s, oc)
    for k in FIELDS:
        v = getattr(data, k, None)
        if v is None:
            continue
        v = v.strip()
        if k == "name" and len(v) < 2:
            raise BadRequest("The college needs a name", code="BAD_NAME")
        setattr(oc, k, v or None)
    if data.departments is not None:
        # Departments already used by staff stay: their sign-in role is bound to them.
        used = {(x or "").upper() for x in s.execute(select(CollegeStaff.department).where(
            CollegeStaff.college_id == cid, CollegeStaff.department.is_not(None))).scalars()}
        new = _clean_depts(data.departments)
        oc.departments = new + [d for d in (oc.departments or []) if d in used and d not in new]
    audit(s, user_id, None, "outreach_college", oc.id, "update", before, college_out(s, oc))
    return get_college(s, user_id, platform_roles, None, cid)


def convert(s: Session, user_id: str, platform_roles, cid: str, mou_ref: str | None) -> dict:
    """The MOU is signed: make it a partner college, keeping everything."""
    if "super_admin" not in (platform_roles or []):
        raise Forbidden("Only a super admin marks the MOU as signed", code="FORBIDDEN_ROLE")
    oc = _get(s, cid)
    if oc.status != "outreach":
        raise BadRequest("Already a partner college", code="CONVERTED")
    branches = [{"id": outreach_branch_id(oc.id, d), "code": d, "name": d} for d in oc.departments or []]
    try:
        clients.adopt_college(oc.id, oc.name, ", ".join(x for x in (oc.address, oc.city, oc.state) if x) or None,
                              mou_ref, branches)
    except Exception as e:  # noqa: BLE001
        raise BadRequest("The college records could not be created; nothing was changed. Try again.",
                         code="CONVERT_FAILED") from e
    oc.status, oc.converted_at, oc.converted_by, oc.mou_ref = "converted", now(), user_id, mou_ref
    audit(s, user_id, None, "outreach_college", oc.id, "convert", None, {"mou_ref": mou_ref})
    return college_out(s, oc)


def me(s: Session, user_id: str, platform_roles, college_ids) -> dict:
    """For the app shell: is this person LARE outreach staff, and do they belong
    only to colleges without an MOU (then the app shows just their workshops)?"""
    from .core import outreach_college_ids
    roles = set(platform_roles or [])
    ids = outreach_college_ids(s)
    mine = set(college_ids or [])
    own_students = set(s.execute(select(Student.college_id).where(Student.user_id == user_id,
                                                                  Student.deleted_at.is_(None))).scalars())
    belongs = mine | own_students
    only = bool(belongs) and belongs <= ids and not (PLATFORM_ADMIN & roles)
    return {"outreach_staff": bool(OUTREACH_STAFF & roles), "outreach_role": OUTREACH_ROLE in roles,
            "outreach_only": only, "college_ids": sorted(belongs & ids)}
