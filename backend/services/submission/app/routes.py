"""HTTP layer for the Submission Service.

Written by the Exam Engine / Coding services (internal); read by Evaluation and
Audit. Not candidate-facing directly."""
from __future__ import annotations

from flask import Blueprint, current_app, request
from pydantic import ValidationError

from lare_common.auth_context import require_roles
from lare_common.errors import BadRequest
from lare_common.responses import ok

from .schemas import AnswerIn, FinalizeIn
from .service import SubmissionService

bp = Blueprint("submission", __name__)

# Internal writers/readers run as company/recruiter/service context.
WRITE = ("super_admin", "company_admin", "recruiter", "trainer")
READ = ("super_admin", "company_admin", "recruiter", "trainer")


def _svc() -> SubmissionService:
    return current_app.extensions["svc"]


def _db():
    return current_app.extensions["db"]


def _parse(model, payload):
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


@bp.post("/drive/v1/submissions/<sid>/answer")
@require_roles(*WRITE)
def answer(sid):
    data = _parse(AnswerIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().write_answer(s, sid, data))


@bp.post("/drive/v1/submissions/<sid>/final")
@require_roles(*WRITE)
def final(sid):
    data = _parse(FinalizeIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().finalize(s, sid, data.answers))


@bp.get("/drive/v1/submissions/<sid>/latest")
@require_roles(*READ)
def latest(sid):
    with _db().session() as s:
        return ok(_svc().latest(s, sid))


@bp.get("/drive/v1/submissions/<sid>/export")
@require_roles(*READ)
def export(sid):
    with _db().session() as s:
        return ok(_svc().export(s, sid))


# ---------- recruiters see only their drives' answers (DPDP) ----------
from lare_common import privacy as _privacy  # noqa: E402
from lare_common.service_client import ServiceClient as _SC  # noqa: E402


def _session_owner(s, sid):
    try:
        r = _SC("drive-submission", default_roles=["super_admin"]).get(
            "drive-exam", f"/drive/v1/internal/exam-sessions/{sid}/owner") or {}
        d = r.get("data") or {}
        return d.get("drive_id"), d.get("candidate_id")
    except Exception:  # noqa: BLE001 — unknown: refuse
        return None, None


_privacy.install_recruiter_scope(bp, {"sid": _session_owner})
