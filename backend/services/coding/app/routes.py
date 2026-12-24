"""HTTP layer for the Coding Assessment Service."""
from __future__ import annotations

from flask import Blueprint, current_app, request
from pydantic import ValidationError

from lare_common.auth_context import can_view_learner, current_identity, require_roles
from lare_common.errors import BadRequest, Forbidden
from lare_common.responses import created, ok

from .schemas import OpenPracticeIn, OpenSessionIn, ProblemIn, RunIn, SaveIn
from .service import CodingService

bp = Blueprint("coding", __name__)

AUTHOR = ("super_admin", "company_admin", "trainer", "recruiter")
# LMS practice is authored by trainers/admins; solved by students.
PRACTICE_STAFF = ("super_admin", "company_admin", "college_admin", "trainer")
PRACTICE_READ = ("super_admin", "company_admin", "college_admin", "trainer", "student")


def _svc() -> CodingService:
    return current_app.extensions["svc"]


def _db():
    return current_app.extensions["db"]


def _parse(model, payload):
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


@bp.post("/drive/v1/coding/problems")
@require_roles(*AUTHOR)
def create_problem():
    data = _parse(ProblemIn, request.get_json(silent=True))
    with _db().session() as s:
        p = _svc().create_problem(s, data)
        return created({"id": p.id, "title": p.title,
                        "hidden_case_count": len(p.hidden_cases)})


@bp.post("/drive/v1/coding/session")
def open_session():
    ident = current_identity()
    data = _parse(OpenSessionIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().open_session(s, ident.user_id, data))


@bp.post("/drive/v1/coding/<sid>/save")
def save(sid):
    ident = current_identity()
    data = _parse(SaveIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().save(s, sid, ident.user_id, data.code))


@bp.get("/drive/v1/coding/languages")
def languages():
    # Language version management: which toolchains are available on this host.
    return ok(_svc().languages())


@bp.post("/drive/v1/coding/run-adhoc")
def run_adhoc():
    # Run exam coding answers against their (visible) sample cases — any
    # authenticated candidate. Hidden-case grading happens on exam submit.
    current_identity()
    b = request.get_json(silent=True) or {}
    lang = b.get("language", "python")
    code = b.get("code", "")
    cases = b.get("cases") or []
    if not code.strip():
        raise BadRequest("No code to run", code="empty_code")
    return ok(_svc().run_adhoc(lang, code, cases))


@bp.post("/drive/v1/coding/<sid>/run")
def run(sid):
    ident = current_identity()
    data = _parse(RunIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().run_samples(s, sid, ident.user_id, data.code))


@bp.post("/drive/v1/coding/<sid>/submit")
def submit(sid):
    ident = current_identity()
    data = _parse(RunIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().submit(s, sid, ident.user_id, data.code))


@bp.get("/drive/v1/coding/<sid>/result")
def result(sid):
    """The candidate's own result; LARE admins; recruiters of the candidate's drives."""
    ident = current_identity()
    with _db().session() as s:
        from .models import CodingSession
        cs = s.get(CodingSession, sid)
        owner = cs.candidate_id if cs else None
        if owner != ident.user_id and not ident.has_role("super_admin", "company_admin"):
            from lare_common.privacy import recruiter_scope
            if not (ident.has_role("recruiter") and owner
                    and owner in recruiter_scope(ident.user_id).get("candidates", ())):
                raise Forbidden("Not permitted")
        return ok(_svc().result(s, sid))


# ---------------------------------------------------------------------------
# LARE Learn — coding practice (feeds the Cognitive Twin / skill map).
# Same sandbox engine as Drive coding rounds, but a separate, student-facing
# surface that records per-learner skill progress. Product-separated by URL.
# ---------------------------------------------------------------------------
@bp.get("/lms/v1/practice/problems")
@require_roles(*PRACTICE_READ)
def practice_problems():
    skill = request.args.get("skill")
    difficulty = request.args.get("difficulty")
    with _db().session() as s:
        return ok(_svc().list_practice(s, skill, difficulty))


@bp.post("/lms/v1/practice/session")
@require_roles(*PRACTICE_READ)
def practice_open():
    ident = current_identity()
    data = _parse(OpenPracticeIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().open_practice(s, ident.user_id, data))


@bp.post("/lms/v1/practice/<sid>/run")
@require_roles(*PRACTICE_READ)
def practice_run(sid):
    ident = current_identity()
    data = _parse(RunIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().run_samples(s, sid, ident.user_id, data.code))


@bp.post("/lms/v1/practice/<sid>/submit")
@require_roles(*PRACTICE_READ)
def practice_submit(sid):
    ident = current_identity()
    data = _parse(RunIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().submit(s, sid, ident.user_id, data.code))


@bp.get("/lms/v1/practice/skills/<learner_id>")
@require_roles(*PRACTICE_READ)
def practice_skills(learner_id):
    """A learner's coding skill profile (per skill + per language). Students see
    only their own; staff may view any (used by the Twin east-west call)."""
    ident = current_identity()
    if not can_view_learner(learner_id, PRACTICE_STAFF, ident):
        raise Forbidden("You can only view your own coding skills.")
    with _db().session() as s:
        return ok(_svc().practice_skills(s, learner_id))


@bp.post("/lms/v1/practice/<sid>/viva")
@require_roles(*PRACTICE_READ)
def practice_viva_start(sid):
    """Adversarial viva: after submitting, get one question that checks you can
    explain your own solution (cheat-resistant proof of competence)."""
    ident = current_identity()
    with _db().session() as s:
        return created(_svc().start_viva(s, sid, ident.user_id))


@bp.post("/lms/v1/practice/viva/<viva_id>")
@require_roles(*PRACTICE_READ)
def practice_viva_grade(viva_id):
    """Submit your explanation; the AI grades whether you truly understand it."""
    ident = current_identity()
    answer = (request.get_json(silent=True) or {}).get("answer", "")
    with _db().session() as s:
        return ok(_svc().grade_viva(s, viva_id, ident.user_id, answer))


# ---------------------------------------------------------------------------
# Practice extras: contest judge (called by the LMS contest service), editorials
# and step-by-step hints.
# ---------------------------------------------------------------------------
from . import practice_extra as _px  # noqa: E402
from .schemas import ContestOnlyIn, EditorialIn, HintIn, JudgeIn, StatementsIn  # noqa: E402

EDITORS = PRACTICE_STAFF + ("faculty", "hod")


@bp.get("/lms/v1/practice/bank")
@require_roles(*EDITORS)
def practice_bank():
    with _db().session() as s:
        return ok(_px.bank(s, request.args.get("q", "")[:100]))


@bp.post("/lms/v1/practice/statements")
@require_roles(*PRACTICE_STAFF)
def practice_statements():
    data = _parse(StatementsIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_px.statements(_svc(), s, data.problem_ids))


@bp.post("/lms/v1/practice/judge")
@require_roles(*PRACTICE_STAFF)
def practice_judge():
    data = _parse(JudgeIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_px.judge(_svc(), s, data.problem_id, data.language, data.code))


@bp.put("/lms/v1/practice/problems/<pid>/contest-only")
@require_roles(*EDITORS)
def practice_contest_only(pid):
    data = _parse(ContestOnlyIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_px.set_contest_only(s, pid, data.contest_only))


@bp.put("/lms/v1/practice/problems/<pid>/editorial")
@require_roles(*EDITORS)
def practice_put_editorial(pid):
    data = _parse(EditorialIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_px.put_editorial(s, current_identity().user_id, pid, data))


@bp.get("/lms/v1/practice/problems/<pid>/editorial")
@require_roles(*PRACTICE_READ, "faculty", "hod")
def practice_get_editorial(pid):
    ident = current_identity()
    with _db().session() as s:
        return ok(_px.get_editorial(s, ident.user_id, pid, ident.has_role(*EDITORS)))


@bp.get("/lms/v1/practice/problems/<pid>/hints")
@require_roles(*PRACTICE_READ)
def practice_hints(pid):
    with _db().session() as s:
        return ok(_px.hints(s, pid, current_identity().user_id))


@bp.post("/lms/v1/practice/<sid>/hint")
@require_roles(*PRACTICE_READ)
def practice_hint(sid):
    data = _parse(HintIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_px.hint(_svc(), s, sid, current_identity().user_id, data.level, data.code))


# ---------------------------------------------------------------- sheets, complexity, profiles
from . import practice_tracks as _pt  # noqa: E402
from .schemas import HandlesIn, SheetIn, SheetPatchIn  # noqa: E402

_SHEET_VIEW = PRACTICE_READ + ("faculty", "hod", "tpo")


@bp.get("/lms/v1/practice/sheets")
@require_roles(*_SHEET_VIEW)
def sheets_list():
    with _db().session() as s:
        return ok(_pt.list_sheets(s, current_identity()))


@bp.post("/lms/v1/practice/sheets")
@require_roles(*_pt.SHEET_STAFF)
def sheets_create():
    data = _parse(SheetIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_pt.create_sheet(s, current_identity(), data))


@bp.get("/lms/v1/practice/sheets/<sid>")
@require_roles(*_SHEET_VIEW)
def sheets_get(sid):
    with _db().session() as s:
        return ok(_pt.get_sheet(s, current_identity(), sid))


@bp.patch("/lms/v1/practice/sheets/<sid>")
@require_roles(*_pt.SHEET_STAFF)
def sheets_patch(sid):
    data = _parse(SheetPatchIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_pt.patch_sheet(s, current_identity(), sid, data))


@bp.delete("/lms/v1/practice/sheets/<sid>")
@require_roles(*_pt.SHEET_STAFF)
def sheets_delete(sid):
    with _db().session() as s:
        _pt.delete_sheet(s, current_identity(), sid)
        return ok({"deleted": True})


@bp.get("/lms/v1/practice/<sid>/complexity")
@require_roles("student", *PRACTICE_STAFF)
def practice_complexity(sid):
    with _db().session() as s:
        return ok(_pt.complexity(s, current_identity().user_id, sid))


@bp.get("/lms/v1/practice/profiles")
@require_roles("student")
def profiles_get():
    with _db().session() as s:
        return ok(_pt.profiles(s, current_identity().user_id))


@bp.put("/lms/v1/practice/profiles")
@require_roles("student")
def profiles_put():
    data = _parse(HandlesIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_pt.set_handles(s, current_identity().user_id, data))


@bp.post("/lms/v1/practice/profiles/refresh")
@require_roles("student")
def profiles_refresh():
    with _db().session() as s:
        return ok(_pt.refresh(s, current_identity().user_id))


@bp.get("/lms/v1/practice/profiles/<user_id>")
@require_roles(*PRACTICE_STAFF, "tpo", "faculty", "hod")
def profiles_of(user_id):
    if not can_view_learner(user_id, (*PRACTICE_STAFF, "tpo", "faculty", "hod")):
        raise Forbidden("Not permitted")
    with _db().session() as s:
        return ok(_pt.profiles(s, user_id))
