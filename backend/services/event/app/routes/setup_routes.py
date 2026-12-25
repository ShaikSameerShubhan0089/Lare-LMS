"""Events, sessions, rubric, roles, staff, roster, onboarding, public pages."""
from __future__ import annotations

from flask import request

from lare_common.errors import BadRequest, Forbidden
from lare_common.responses import created, ok

from .. import roster, setup
from ..core import get_event, iso
from ..models import Event, EventSession
from ..schemas import (
    AssetIn, ClaimStartIn, ClaimVerifyIn, CloneIn, ConfirmIn, CoordinatorsIn, DecisionIn, EventIn,
    EventPatch, NameConfirmIn, NotListedIn, PhotoCaptionIn, PhotoIn, RoleIn, RosterEditIn, RosterRowIn, RubricIn,
    WalkinStartIn, WalkinVerifyIn,
    SessionPatch, SessionsIn, StaffIn, StaffPatch,
)
from ._common import P, body, bp, ctx, ctx_for, ident, optional_identity, parse, session


# ---------------------------------------------------------------- events
@bp.get(P + "/events")
def list_events():
    i = ident()
    with session() as s:
        setup.mark_staff_active(s, i.user_id)
        return ok(setup.list_events(s, i.user_id, i.roles, i.college_ids))


@bp.get(P + "/me/creatable")
def my_creatable():
    """Colleges and activity types the signed-in person may create."""
    i = ident()
    with session() as s:
        return ok(setup.creatable(s, i.user_id, i.roles, i.college_ids))


@bp.get(P + "/colleges/<college_id>/approvals")
def college_approvals(college_id):
    i = ident()
    with session() as s:
        return ok(setup.approvals(s, i.user_id, i.roles, i.college_ids, college_id,
                                  request.args.get("status") or "pending"))


@bp.post(P + "/events/<eid>/approval")
def decide_approval(eid):
    from ..schemas import ApprovalIn
    data = parse(ApprovalIn)
    with session() as s:
        c = ctx(s, eid)
        ev = setup.decide_approval(s, c, data.decision, data.note)
        return ok(setup.event_out(s, ev, c))


@bp.post(P + "/events/<eid>/resubmit")
def resubmit(eid):
    with session() as s:
        c = ctx(s, eid)
        ev = setup.resubmit(s, c)
        return ok(setup.event_out(s, ev, c))


@bp.post(P + "/events")
def create_event():
    i = ident()
    data = parse(EventIn)
    with session() as s:
        ev = setup.create_event(s, i.user_id, i.roles, data, i.college_ids)
        return created(setup.event_out(s, ev, ctx(s, ev.id)))


@bp.get(P + "/events/<eid>")
def get_event_route(eid):
    with session() as s:
        c = ctx(s, eid)
        return ok(setup.event_out(s, c.event, c))


@bp.patch(P + "/events/<eid>")
def update_event(eid):
    data = parse(EventPatch)
    with session() as s:
        c = ctx(s, eid)
        ev = setup.update_event(s, c, data)
        return ok(setup.event_out(s, ev, c))


@bp.delete(P + "/events/<eid>")
def delete_event(eid):
    with session() as s:
        setup.delete_event(s, ctx(s, eid), body().get("reason"))
        return ok({"deleted": True})


@bp.post(P + "/events/<eid>/clone")
def clone_event(eid):
    data = parse(CloneIn)
    with session() as s:
        c = ctx(s, eid)
        ev = setup.clone_event(s, c, data)
        return created(setup.event_out(s, ev))


# ---------------------------------------------------------------- sessions
@bp.get(P + "/events/<eid>/sessions")
def list_sessions(eid):
    with session() as s:
        return ok(setup.list_sessions(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/sessions")
def add_sessions(eid):
    data = parse(SessionsIn)
    with session() as s:
        return created(setup.add_sessions(s, ctx(s, eid), data))


@bp.patch(P + "/sessions/<sid>")
def update_session(sid):
    data = parse(SessionPatch)
    with session() as s:
        c, _ = ctx_for(s, EventSession, sid)
        return ok(setup.update_session(s, c, sid, data))


@bp.delete(P + "/sessions/<sid>")
def delete_session(sid):
    with session() as s:
        c, _ = ctx_for(s, EventSession, sid)
        setup.delete_session(s, c, sid)
        return ok({"deleted": True})


# ---------------------------------------------------------------- rubric
@bp.get(P + "/events/<eid>/rubric")
def get_rubric(eid):
    with session() as s:
        ctx(s, eid)
        return ok(setup.rubric(s, eid))


@bp.put(P + "/events/<eid>/rubric")
def set_rubric(eid):
    data = parse(RubricIn)
    with session() as s:
        return ok(setup.set_rubric(s, ctx(s, eid), data))


# ---------------------------------------------------------------- roles & staff
@bp.get(P + "/events/<eid>/roles")
def list_roles(eid):
    with session() as s:
        return ok(setup.roles(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/roles")
def assign_role(eid):
    data = parse(RoleIn)
    with session() as s:
        return created(setup.assign_role(s, ctx(s, eid), data))


@bp.delete(P + "/events/<eid>/roles/<rid>")
def remove_role(eid, rid):
    with session() as s:
        setup.remove_role(s, ctx(s, eid), rid)
        return ok({"removed": True})


@bp.post(P + "/events/<eid>/coordinators")
def assign_coordinators(eid):
    data = parse(CoordinatorsIn)
    with session() as s:
        return created(setup.assign_coordinators(s, ctx(s, eid), data.staff_ids))


@bp.get(P + "/colleges/<college_id>/staff")
def list_staff(college_id):
    i = ident()
    with session() as s:
        return ok(setup.list_staff(s, i.roles, college_id, i.user_id, i.college_ids, i.branch_ids))


@bp.get(P + "/colleges/<college_id>/staff/scope")
def staff_scope(college_id):
    """What the caller may do in the staff directory and the departments they pick from."""
    i = ident()
    with session() as s:
        return ok(setup.staff_scope_out(s, i.user_id, i.roles, college_id, i.college_ids, i.branch_ids))


@bp.post(P + "/colleges/<college_id>/staff")
def add_staff(college_id):
    """One by one (`staff: [...]`) or a CSV upload (`csv_text`)."""
    i = ident()
    b = body()
    if b.get("csv_text"):
        try:
            rows = setup.parse_staff_csv(b["csv_text"])
        except Exception as e:  # noqa: BLE001
            raise BadRequest(f"CSV could not be read: {e}", code="BAD_FILE") from e
    else:
        rows = [parse(StaffIn, r) for r in (b.get("staff") or [b])]
    if not rows:
        raise BadRequest("No staff rows", code="EMPTY_FILE")
    with session() as s:
        return created(setup.add_staff(s, i.user_id, i.roles, college_id, rows, b.get("college_name"), i.college_ids,
                                       i.branch_ids))


@bp.patch(P + "/staff/<staff_id>")
def update_staff(staff_id):
    i = ident()
    data = parse(StaffPatch)
    with session() as s:
        return ok(setup.update_staff(s, i.user_id, i.roles, staff_id, data, i.college_ids, i.branch_ids))


@bp.get(P + "/staff/me/events")
def staff_my_events():
    i = ident()
    from .. import reports
    with session() as s:
        setup.mark_staff_active(s, i.user_id)
        return ok(reports.staff_events(s, i.user_id, i.roles))


# ---------------------------------------------------------------- signatures & photos
@bp.get(P + "/cert-assets")
def list_assets():
    i = ident()
    if not set(i.roles) & {"super_admin", "company_admin"}:
        raise Forbidden("Admins only", code="FORBIDDEN_ROLE")
    with session() as s:
        return ok(setup.list_assets(s))


@bp.post(P + "/cert-assets")
def add_asset():
    i = ident()
    data = parse(AssetIn)
    with session() as s:
        return created(setup.add_asset(s, i.user_id, i.roles, data))


@bp.delete(P + "/cert-assets/<aid>")
def remove_asset(aid):
    i = ident()
    with session() as s:
        setup.remove_asset(s, i.user_id, i.roles, aid)
        return ok({"removed": True})


@bp.get(P + "/events/<eid>/photos")
def list_photos(eid):
    with session() as s:
        return ok(setup.list_photos(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/photos")
def add_photo(eid):
    data = parse(PhotoIn)
    with session() as s:
        return created(setup.add_photo(s, ctx(s, eid), data))


@bp.patch(P + "/events/<eid>/photos/<pid>")
def caption_photo(eid, pid):
    data = parse(PhotoCaptionIn)
    with session() as s:
        return ok(setup.caption_photo(s, ctx(s, eid), pid, data.caption))


@bp.delete(P + "/events/<eid>/photos/<pid>")
def delete_photo(eid, pid):
    with session() as s:
        setup.delete_photo(s, ctx(s, eid), pid)
        return ok({"deleted": True})


# ---------------------------------------------------------------- roster
@bp.post(P + "/events/<eid>/roster/preview")
def roster_preview(eid):
    with session() as s:
        return ok(roster.preview(s, ctx(s, eid), body()))


@bp.post(P + "/events/<eid>/roster/commit")
def roster_commit(eid):
    with session() as s:
        return created(roster.commit(s, ctx(s, eid), body()))


@bp.post(P + "/events/<eid>/roster/approve")
def roster_approve(eid):
    with session() as s:
        return ok(roster.approve_roster(s, ctx(s, eid), body().get("reason")))


@bp.get(P + "/events/<eid>/roster")
def roster_list(eid):
    with session() as s:
        return ok(roster.list_roster(s, ctx(s, eid), request.args.get("q"), request.args.get("status")))


@bp.post(P + "/events/<eid>/roster/students")
def roster_add(eid):
    data = parse(RosterRowIn)
    with session() as s:
        return created(roster.add_student(s, ctx(s, eid), data, body().get("reason")))


@bp.patch(P + "/events/<eid>/roster/students/<stid>")
def roster_edit(eid, stid):
    data = parse(RosterEditIn)
    with session() as s:
        return ok(roster.edit_student(s, ctx(s, eid), stid, data))


@bp.delete(P + "/events/<eid>/roster/students/<stid>")
def roster_remove(eid, stid):
    with session() as s:
        return ok(roster.remove_enrollment(s, ctx(s, eid), stid, body().get("reason")))


@bp.post(P + "/events/<eid>/roster/bulk-active")
def roster_bulk_active(eid):
    b = body()
    ids = b.get("student_ids") or []
    if not isinstance(ids, list) or not ids:
        raise BadRequest("Choose students", code="NO_STUDENTS")
    with session() as s:
        return ok(roster.bulk_set_active(s, ctx(s, eid), ids, bool(b.get("active")), b.get("reason"),
                                         b.get("confirm")))


@bp.get(P + "/events/<eid>/students/search")
def student_search(eid):
    with session() as s:
        return ok(roster.search_students(s, ctx(s, eid), request.args.get("q", "")))


@bp.get(P + "/events/<eid>/name-corrections")
def name_corrections(eid):
    with session() as s:
        return ok(roster.list_name_corrections(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/name-corrections/<nid>/decision")
def name_decision(eid, nid):
    data = parse(DecisionIn)
    with session() as s:
        return ok(roster.decide_name(s, ctx(s, eid), nid, data))


@bp.get(P + "/events/<eid>/enrollment-requests")
def enrollment_requests(eid):
    with session() as s:
        return ok(roster.list_requests(s, ctx(s, eid)))


@bp.post(P + "/enrollment-requests/<rid>/decision")
def enrollment_decision(rid):
    from ..models import EnrollmentRequest
    data = parse(DecisionIn)
    with session() as s:
        c, _ = ctx_for(s, EnrollmentRequest, rid)
        return ok(roster.decide_request(s, c, rid, data))


# ---------------------------------------------------------------- the student's own entry
@bp.get(P + "/events/<eid>/me")
def my_entry(eid):
    with session() as s:
        return ok(roster.my_profile(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/me/consent")
def my_consent(eid):
    with session() as s:
        return ok(roster.give_consent(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/me/name")
def my_name(eid):
    data = parse(NameConfirmIn)
    with session() as s:
        return ok(roster.confirm_name(s, ctx(s, eid), data))


# ---------------------------------------------------------------- invite link (public + signed in)
def _event_by_code(s, code: str) -> Event:
    from sqlalchemy import select
    ev = s.execute(select(Event).where(Event.invite_code == code.strip().upper(),
                                       Event.deleted_at.is_(None))).scalar_one_or_none()
    if not ev:
        from lare_common.errors import NotFound
        raise NotFound("Invite link not valid", code="EVENT_NOT_FOUND")
    return ev


@bp.get(P + "/public/events/<code>")
def public_event(code):
    with session() as s:
        return ok(setup.public_page(s, code))


def _student_caller(who):
    """The signed-in account a roster entry may be linked to: a student's own.
    A staff member testing the invite link in their browser is treated as
    signed out, so the student gets an account of their own."""
    if who and set(who.roles or []) <= {"student", "candidate"}:
        return who.user_id
    return None


@bp.post(P + "/public/events/<code>/claim/start")
def claim_start(code):
    data = parse(ClaimStartIn)
    who = optional_identity()
    with session() as s:
        return ok(roster.claim_start(s, _event_by_code(s, code), data.roll_no, _student_caller(who)))


@bp.post(P + "/public/events/<code>/claim/verify")
def claim_verify(code):
    """FR-ONB-2 (POST /events/{id}/enroll/claim in the SRS). Signed in: links the
    roster entry to this account. Signed out: signs the student in as well."""
    data = parse(ClaimVerifyIn)
    who = optional_identity()
    with session() as s:
        return ok(roster.claim_verify(s, _event_by_code(s, code), data.roll_no, data.code,
                                      _student_caller(who)))


@bp.post(P + "/public/events/<code>/walkin/start")
def walkin_start(code):
    """A student not on the roster registers themselves (events with walk-in on,
    such as workshops at colleges without an MOU)."""
    data = parse(WalkinStartIn)
    who = optional_identity()
    with session() as s:
        return ok(roster.walkin_start(s, _event_by_code(s, code), data, _student_caller(who)))


@bp.post(P + "/public/events/<code>/walkin/verify")
def walkin_verify(code):
    data = parse(WalkinVerifyIn)
    who = optional_identity()
    with session() as s:
        return ok(roster.walkin_verify(s, _event_by_code(s, code), data.email, data.code,
                                       _student_caller(who)))


@bp.get(P + "/invite/<code>/status")
def invite_status(code):
    """For a signed-in visitor of the invite link: am I in, or waiting?"""
    i = ident()
    with session() as s:
        ev = _event_by_code(s, code)
        c = ctx(s, ev.id, need_role=False)
        return ok({"event_id": ev.id, "enrolled": c.is_student, "staff": c.is_staff,
                   "request": roster.my_listing_request(s, ev, i.user_id)})


@bp.post(P + "/invite/<code>/not-listed")
def not_listed(code):
    i = ident()
    data = parse(NotListedIn)
    with session() as s:
        return created(roster.request_listing(s, _event_by_code(s, code), i.user_id, data))


@bp.get(P + "/openapi.json")
def openapi():
    from flask import current_app

    from ..openapi import build
    return ok(build(current_app))
