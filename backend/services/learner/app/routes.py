"""HTTP layer for the Learner Service."""
from __future__ import annotations

from flask import Blueprint, current_app, request
from pydantic import ValidationError

from lare_common.auth_context import (
    current_identity, current_scope, require_permission, require_roles,
)
from lare_common.errors import BadRequest, Forbidden
from lare_common.responses import created, ok

from .schemas import ImportIn, LearnerIn, ProjectIn, PromoteIn, StreamIn
from .service import LearnerService

bp = Blueprint("learner", __name__)

MANAGE = ("super_admin", "company_admin", "college_admin")
READ = ("super_admin", "company_admin", "college_admin", "trainer")


def _svc() -> LearnerService:
    return current_app.extensions["svc"]


def _db():
    return current_app.extensions["db"]


def _parse(model, payload):
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


@bp.post("/lms/v1/learners")
@require_roles(*MANAGE)
def create():
    data = _parse(LearnerIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().out(_svc().create(s, data)))


@bp.get("/lms/v1/learners")
@require_roles(*READ)
def list_learners():
    college_id = request.args.get("college_id")
    limit = min(int(request.args.get("limit", 50)), 500)
    scope = current_scope()
    with _db().session() as s:
        return ok([_svc().out(l) for l in _svc().list(s, college_id, limit, scope)])


ANALYTICS_VIEW = ("analytics.platform.view", "analytics.college.view",
                  "analytics.branch.view", "analytics.section.view",
                  "analytics.student.view")


@bp.get("/lms/v1/learners/me")
def my_learner():
    # The caller's own learner record (college, batch, branch, year). Other
    # services call this with the student's user id to target content at them.
    ident = current_identity()
    with _db().session() as s:
        lr = _svc().by_user(s, ident.user_id)
        return ok(_svc().out(lr) if lr else None)


@bp.get("/lms/v1/students/me/home")
def student_home():
    # A student's own dashboard + year-wise roadmap. Keyed to the caller.
    ident = current_identity()
    with _db().session() as s:
        return ok(_svc().student_home(s, ident.user_id))


@bp.get("/lms/v1/students/modules/<mid>/resources")
def student_module_resources(mid):
    current_identity()  # any authenticated learner
    with _db().session() as s:
        return ok(_svc().module_resources(s, mid))


@bp.get("/lms/v1/placement/rollup")
@require_permission(*ANALYTICS_VIEW)
def placement_rollup():
    level = request.args.get("level", "platform")
    parent_id = request.args.get("parent_id") or None
    scope = current_scope()
    with _db().session() as s:
        return ok(_svc().placement_rollup(s, scope, level, parent_id))


@bp.get("/lms/v1/roster/rollup")
@require_permission(*ANALYTICS_VIEW)
def roster_rollup():
    # Hierarchical drill-down: Platform → College → Branch → Section → Student,
    # aggregated from the real roster and clipped to the caller's data scope.
    level = request.args.get("level", "platform")
    parent_id = request.args.get("parent_id") or None
    scope = current_scope()
    with _db().session() as s:
        return ok(_svc().rollup(s, scope, level, parent_id))


@bp.post("/lms/v1/learners/import")
@require_roles(*MANAGE)
def bulk_import():
    data = _parse(ImportIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().bulk_import(s, data))


@bp.post("/lms/v1/learners/<lid>/verify")
@require_roles(*MANAGE)
def verify(lid):
    with _db().session() as s:
        return ok(_svc().out(_svc().verify(s, lid)))


@bp.get("/lms/v1/learners/<lid>/stream")
@require_roles(*READ)
def get_stream(lid):
    with _db().session() as s:
        sel = _svc().get_stream(s, lid)
        return ok(None if not sel else {"stream": sel.stream, "rationale": sel.rationale,
                                        "mentor_user_id": sel.mentor_user_id})


@bp.put("/lms/v1/learners/<lid>/stream")
@require_roles(*READ)  # trainers/mentors record the counselled choice
def set_stream(lid):
    data = _parse(StreamIn, request.get_json(silent=True))
    with _db().session() as s:
        sel = _svc().set_stream(s, lid, data)
        return ok({"stream": sel.stream, "rationale": sel.rationale})


@bp.get("/lms/v1/learners/<lid>/projects")
def list_projects(lid):
    current_identity()
    with _db().session() as s:
        return ok([_svc().project_out(p) for p in _svc().list_projects(s, lid)])


@bp.post("/lms/v1/learners/<lid>/projects")
def add_project(lid):
    ident = current_identity()
    data = _parse(ProjectIn, request.get_json(silent=True))
    with _db().session() as s:
        lr = _svc().get(s, lid)
        # Students may add projects only to their own portfolio.
        if ident.has_role("student") and not ident.has_role(*READ) and lr.user_id != ident.user_id:
            raise Forbidden("Cannot edit another learner's portfolio")
        return created(_svc().project_out(_svc().add_project(s, lid, data)))


@bp.post("/lms/v1/learners/<lid>/promote")
@require_roles(*MANAGE)
def promote(lid):
    data = _parse(PromoteIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().out(_svc().promote(s, lid, data)))


@bp.get("/lms/v1/learners/<lid>/profile")
def profile(lid):
    ident = current_identity()
    with _db().session() as s:
        lr = _svc().get(s, lid)
        # Staff see any learner in scope; a student sees only their own profile.
        if not ident.has_role(*READ) and lr.user_id != ident.user_id:
            raise Forbidden("Not permitted to view this profile")
        return ok(_svc().profile(s, lid))


# ---------------------------------------------------------------- resume builder
from . import resume as _resume  # noqa: E402
from .schemas import ResumeIn  # noqa: E402


@bp.get("/lms/v1/learners/me/resume")
@require_roles("student")
def my_resume():
    with _db().session() as s:
        return ok(_resume.get(s, current_identity().user_id))


@bp.put("/lms/v1/learners/me/resume")
@require_roles("student")
def save_my_resume():
    data = _parse(ResumeIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_resume.save(s, current_identity().user_id, data))


@bp.post("/lms/v1/learners/me/resume/projects")
@require_roles("student")
def add_my_project():
    data = _parse(ProjectIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_resume.add_project(s, current_identity().user_id, data))


@bp.delete("/lms/v1/learners/me/resume/projects/<pid>")
@require_roles("student")
def delete_my_project(pid):
    with _db().session() as s:
        _resume.delete_project(s, current_identity().user_id, pid)
        return ok({"deleted": pid})


# ---------------------------------------------------------------- placement prep (phase 3)
from . import interview_prep as _iv  # noqa: E402
from . import placement_prep as _pp  # noqa: E402
from . import readiness as _rd  # noqa: E402
from .schemas import (  # noqa: E402
    CommAttemptIn, DecisionIn, ExperienceIn, GdIn, GdPatchIn, GdScoreIn, GdTranscriptIn, InterviewAnswerIn,
    InterviewStartIn, PackIn,
)

PP = "/lms/v1/placement"
VIEW_PACKS = (*_pp.PACK_STAFF, "student", "faculty", "hod")
VIEW_GD = (*_pp.GD_STAFF, "student")


@bp.get(PP + "/readiness/me")
@require_roles("student")
def my_readiness():
    with _db().session() as s:
        return ok(_rd.mine(s, current_identity().user_id))


@bp.get(PP + "/readiness")
@require_permission(*ANALYTICS_VIEW)
def readiness_board():
    a = request.args
    with _db().session() as s:
        return ok(_rd.board(s, current_scope(), a.get("college_id") or None, a.get("year", type=int),
                            a.get("pack_id") or None, a.get("q") or None))


# mock interviews
@bp.post(PP + "/mock-interviews")
@require_roles("student")
def start_mock():
    data = _parse(InterviewStartIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_iv.start_interview(s, current_identity().user_id, data))


@bp.get(PP + "/mock-interviews")
@require_roles("student")
def my_mocks():
    with _db().session() as s:
        return ok(_iv.list_interviews(s, current_identity().user_id))


@bp.get(PP + "/mock-interviews/<mid>")
@require_roles("student")
def get_mock(mid):
    with _db().session() as s:
        return ok(_iv.get_interview(s, current_identity().user_id, mid))


@bp.post(PP + "/mock-interviews/<mid>/answer")
@require_roles("student")
def answer_mock(mid):
    data = _parse(InterviewAnswerIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_iv.answer(s, current_identity().user_id, mid, data))


@bp.post(PP + "/mock-interviews/<mid>/finish")
@require_roles("student")
def finish_mock(mid):
    with _db().session() as s:
        return ok(_iv.finish_interview(s, current_identity().user_id, mid))


# communication lab
@bp.get(PP + "/comm/exercises")
@require_roles("student")
def comm_exercises():
    return ok(_iv.exercises())


@bp.post(PP + "/comm/attempts")
@require_roles("student")
def comm_attempt():
    data = _parse(CommAttemptIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_iv.comm_attempt(s, current_identity().user_id, data))


@bp.get(PP + "/comm/attempts")
@require_roles("student")
def comm_history():
    with _db().session() as s:
        return ok(_iv.comm_history(s, current_identity().user_id))


# company packs and experiences
@bp.get(PP + "/packs")
@require_roles(*VIEW_PACKS)
def list_packs():
    with _db().session() as s:
        return ok(_pp.list_packs(s, current_identity()))


@bp.post(PP + "/packs")
@require_roles(*_pp.PACK_STAFF)
def create_pack():
    data = _parse(PackIn, request.get_json(silent=True))
    if not data.name:
        raise BadRequest("Give the company name", code="name_required")
    with _db().session() as s:
        return created(_pp.create_pack(s, current_identity(), data))


@bp.get(PP + "/packs/<pid>")
@require_roles(*VIEW_PACKS)
def get_pack(pid):
    with _db().session() as s:
        return ok(_pp.get_pack(s, current_identity(), pid))


@bp.patch(PP + "/packs/<pid>")
@require_roles(*_pp.PACK_STAFF)
def patch_pack(pid):
    data = _parse(PackIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_pp.patch_pack(s, current_identity(), pid, data))


@bp.delete(PP + "/packs/<pid>")
@require_roles(*_pp.PACK_STAFF)
def delete_pack(pid):
    with _db().session() as s:
        _pp.delete_pack(s, current_identity(), pid)
        return ok({"deleted": True})


@bp.post(PP + "/packs/<pid>/experiences")
@require_roles("student")
def add_experience(pid):
    data = _parse(ExperienceIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_pp.add_experience(s, current_identity(), pid, data))


@bp.get(PP + "/experiences/pending")
@require_roles(*_pp.PACK_STAFF)
def pending_experiences():
    with _db().session() as s:
        return ok(_pp.pending_experiences(s, current_identity()))


@bp.post(PP + "/experiences/<eid>/decide")
@require_roles(*_pp.PACK_STAFF)
def decide_experience(eid):
    data = _parse(DecisionIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_pp.decide_experience(s, current_identity(), eid, data.decision))


# group discussions
@bp.get(PP + "/gd/topics")
@require_roles(*_pp.GD_STAFF)
def gd_topics():
    return ok(_pp.topics())


@bp.get(PP + "/gd")
@require_roles(*VIEW_GD)
def list_gd():
    with _db().session() as s:
        return ok(_pp.list_gd(s, current_identity()))


@bp.post(PP + "/gd")
@require_roles(*_pp.GD_STAFF)
def create_gd():
    data = _parse(GdIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_pp.create_gd(s, current_identity(), data))


@bp.patch(PP + "/gd/<gid>")
@require_roles(*_pp.GD_STAFF)
def patch_gd(gid):
    data = _parse(GdPatchIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_pp.patch_gd(s, current_identity(), gid, data))


@bp.post(PP + "/gd/<gid>/join")
@require_roles("student")
def join_gd(gid):
    with _db().session() as s:
        return ok(_pp.join_gd(s, current_identity(), gid))


@bp.delete(PP + "/gd/<gid>/join")
@require_roles("student")
def leave_gd(gid):
    with _db().session() as s:
        return ok(_pp.leave_gd(s, current_identity(), gid))


@bp.post(PP + "/gd/<gid>/transcript")
@require_roles("student")
def gd_transcript(gid):
    data = _parse(GdTranscriptIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_pp.post_transcript(s, current_identity(), gid, data))


@bp.post(PP + "/gd/<gid>/ai-score")
@require_roles(*_pp.GD_STAFF)
def gd_ai_score(gid):
    with _db().session() as s:
        return ok(_pp.ai_score_gd(s, current_identity(), gid))


@bp.post(PP + "/gd/<gid>/participants/<pid>/score")
@require_roles(*_pp.GD_STAFF)
def gd_score(gid, pid):
    data = _parse(GdScoreIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_pp.score_participant(s, current_identity(), gid, pid, data))


@bp.post(PP + "/gd/<gid>/complete")
@require_roles(*_pp.GD_STAFF)
def gd_complete(gid):
    with _db().session() as s:
        return ok(_pp.complete_gd(s, current_identity(), gid))
