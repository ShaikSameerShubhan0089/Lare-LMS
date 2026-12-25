"""HTTP layer for the Institution Service."""
from __future__ import annotations

import time

import jwt
from flask import Blueprint, current_app, request
from pydantic import ValidationError

ACCESS_GRANT_TTL = 12 * 3600  # 12h, matches the access-session lifetime


def _mint_grant(user_id: str, cohort_id: str) -> str:
    """Short-lived LMS access grant, signed with the shared internal secret so
    the Gateway can verify it statelessly for student /lms/* routes."""
    now = int(time.time())
    secret = current_app.config["LARE"].access_grant_secret
    return jwt.encode(
        {"sub": user_id, "cohort_id": cohort_id, "scope": "lms_access",
         "iat": now, "exp": now + ACCESS_GRANT_TTL},
        secret, algorithm="HS256")

from lare_common.auth_context import current_identity, current_scope, require_roles
from lare_common.errors import BadRequest, Forbidden
from lare_common.responses import created, ok

from .schemas import (
    AcademicYearIn, AccessCodeIn, AccessCodeStatusIn, AccessValidateIn, AssignmentIn,
    BranchIn, CohortIn, CollegeIn, ConfigIn, ScheduleSlotIn,
)
from .models import AccessCode, Cohort
from .service import InstitutionService

bp = Blueprint("institution", __name__)

MANAGE = ("super_admin", "company_admin")
MANAGE_COLLEGE = ("super_admin", "company_admin", "college_admin")
READ = ("super_admin", "company_admin", "college_admin", "trainer",
        "principal", "dean", "hod", "faculty", "tpo")
# Access IDs: the college coordinator and the placement officer
# (tpo holds institution.access.manage by default).
ACCESS = (*MANAGE_COLLEGE, "tpo")


def _guard(cid: str | None) -> None:
    """Every college-level route acts only on a college in the caller's scope."""
    if not current_scope().allows_college(cid):
        raise Forbidden("Outside your college scope")


def _svc() -> InstitutionService:
    return current_app.extensions["svc"]


def _db():
    return current_app.extensions["db"]


def _parse(model, payload):
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


# ---------- colleges ----------
@bp.post("/lms/v1/colleges")
@require_roles(*MANAGE)
def create_college():
    data = _parse(CollegeIn, request.get_json(silent=True))
    with _db().session() as s:
        c = _svc().create_college(s, data)
        return created(_svc().college_out(c))


@bp.post("/lms/v1/internal/colleges/adopt")
@require_roles("super_admin")
def adopt_college():
    """Called by the events service when a college without an MOU signs it."""
    with _db().session() as s:
        c = _svc().adopt_college(s, request.get_json(silent=True) or {})
        return created(_svc().college_out(c))


@bp.get("/lms/v1/colleges")
@require_roles(*READ)
def list_colleges():
    limit = min(int(request.args.get("limit", 50)), 200)
    scope = current_scope()
    with _db().session() as s:
        return ok([_svc().college_out(c) for c in _svc().list_colleges(s, limit, scope)])


@bp.get("/lms/v1/colleges/<cid>")
@require_roles(*READ)
def get_college(cid):
    _guard(cid)
    with _db().session() as s:
        return ok(_svc().college_out(_svc().get_college(s, cid)))


# ---------- branches ----------
@bp.post("/lms/v1/colleges/<cid>/branches")
@require_roles(*MANAGE_COLLEGE)
def add_branch(cid):
    _guard(cid)
    data = _parse(BranchIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().branch_out(_svc().add_branch(s, cid, data)))


@bp.get("/lms/v1/colleges/<cid>/branches")
@require_roles(*READ)
def list_branches(cid):
    _guard(cid)
    with _db().session() as s:
        return ok([_svc().branch_out(b) for b in _svc().list_branches(s, cid)])


# ---------- calendar ----------
@bp.post("/lms/v1/colleges/<cid>/calendar")
@require_roles(*MANAGE_COLLEGE)
def add_year(cid):
    _guard(cid)
    data = _parse(AcademicYearIn, request.get_json(silent=True))
    with _db().session() as s:
        ay = _svc().add_academic_year(s, cid, data)
        return created({"id": ay.id, "year_no": ay.year_no})


@bp.get("/lms/v1/colleges/<cid>/calendar")
@require_roles(*READ)
def list_calendar(cid):
    _guard(cid)
    with _db().session() as s:
        return ok(_svc().list_calendar(s, cid))


# ---------- cohorts ----------
@bp.post("/lms/v1/colleges/<cid>/cohorts")
@require_roles(*MANAGE_COLLEGE)
def add_cohort(cid):
    _guard(cid)
    data = _parse(CohortIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().cohort_out(_svc().add_cohort(s, cid, data)))


@bp.get("/lms/v1/colleges/<cid>/cohorts")
@require_roles(*READ)
def list_cohorts(cid):
    _guard(cid)
    with _db().session() as s:
        return ok([_svc().cohort_out(c) for c in _svc().list_cohorts(s, cid)])


# ---------- schedule ----------
@bp.post("/lms/v1/colleges/<cid>/schedule")
@require_roles(*MANAGE_COLLEGE)
def add_slot(cid):
    _guard(cid)
    data = _parse(ScheduleSlotIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().slot_out(_svc().add_slot(s, cid, data)))


@bp.get("/lms/v1/colleges/<cid>/schedule")
@require_roles(*READ)
def list_schedule(cid):
    _guard(cid)
    with _db().session() as s:
        return ok([_svc().slot_out(sl) for sl in _svc().list_schedule(s, cid)])


# ---------- assignments & config ----------
@bp.post("/lms/v1/colleges/<cid>/assignments")
@require_roles(*MANAGE_COLLEGE)
def assign(cid):
    _guard(cid)
    data = _parse(AssignmentIn, request.get_json(silent=True))
    with _db().session() as s:
        a = _svc().assign(s, cid, data)
        return created({"id": a.id, "user_id": a.user_id, "role": a.role})


@bp.get("/lms/v1/colleges/<cid>/config")
@require_roles(*READ)
def get_config(cid):
    _guard(cid)
    with _db().session() as s:
        c = _svc().get_college(s, cid)
        return ok({"passing_threshold": c.passing_threshold,
                   "min_cohort_size": c.min_cohort_size})


@bp.put("/lms/v1/colleges/<cid>/config")
@require_roles(*MANAGE_COLLEGE)
def put_config(cid):
    _guard(cid)
    data = _parse(ConfigIn, request.get_json(silent=True))
    with _db().session() as s:
        c = _svc().update_config(s, cid, data)
        return ok({"passing_threshold": c.passing_threshold,
                   "min_cohort_size": c.min_cohort_size})


# ---------- Access Gate ----------
def _guard_code(s, code_id: str) -> None:
    ac = s.get(AccessCode, code_id)
    if ac is not None:
        _guard(ac.college_id)



@bp.post("/lms/v1/access/codes")
@require_roles(*ACCESS)
def create_access_code():
    data = _parse(AccessCodeIn, request.get_json(silent=True))
    with _db().session() as s:
        cohort = s.get(Cohort, data.cohort_id)
        if cohort is not None:
            _guard(cohort.college_id)
        ac = _svc().create_access_code(s, data, current_identity().user_id)
        return created(_svc().access_code_out(ac))


@bp.get("/lms/v1/access/codes")
@require_roles(*READ)
def list_access_codes():
    cohort_id = request.args.get("cohort_id")
    scope = current_scope()
    with _db().session() as s:
        rows = [ac for ac in _svc().list_access_codes(s, cohort_id)
                if scope.allows_college(ac.college_id)]
        return ok([_svc().access_code_out(ac) for ac in rows])


@bp.post("/lms/v1/access/codes/<cid>/status")
@require_roles(*ACCESS)
def set_access_status(cid):
    data = _parse(AccessCodeStatusIn, request.get_json(silent=True))
    with _db().session() as s:
        _guard_code(s, cid)
        return ok(_svc().access_code_out(_svc().set_access_status(s, cid, data.status)))


@bp.post("/lms/v1/access/codes/<cid>/regenerate")
@require_roles(*ACCESS)
def regenerate_access_code(cid):
    with _db().session() as s:
        _guard_code(s, cid)
        return ok(_svc().access_code_out(_svc().regenerate_access_code(s, cid)))


@bp.post("/lms/v1/access/validate")
def validate_access():
    """Student presents the group Access ID (any logged-in LMS user)."""
    data = _parse(AccessValidateIn, request.get_json(silent=True))
    uid = current_identity().user_id
    with _db().session() as s:
        result = _svc().validate_access(s, data.code, uid)
    result["grant"] = _mint_grant(uid, result["cohort_id"])
    return ok(result)


@bp.get("/lms/v1/access/me")
def my_access():
    """Whether this user has a valid access session (else the SPA shows the gate)."""
    with _db().session() as s:
        sess = _svc().access_session(s, current_identity().user_id)
        return ok({"granted": bool(sess), "access": sess})


@bp.post("/lms/v1/access/exit")
def exit_access():
    with _db().session() as s:
        _svc().clear_access_session(s, current_identity().user_id)
        return ok({"cleared": True})
