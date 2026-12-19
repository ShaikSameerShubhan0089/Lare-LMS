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


# ---------------------------------------------------------------- research (Phase 4)
from flask import Response  # noqa: E402

from . import accreditation as _acc  # noqa: E402
from . import research as _rs  # noqa: E402
from .schemas import (  # noqa: E402
    AiReviewIn, LibraryIn, LibraryPatchIn, PaperAuthorIn, PaperCommentIn, PaperGuideIn, PaperIn, PaperRefsIn,
    PaperReviewIn, PaperSaveIn, PaperSubmitIn, PublicationIn, PublicationPatchIn, VenueIn,
)

RS = "/lms/v1/research"
_RS_ALL = ("student", *_rs.STAFF_VIEW)


def _file(data: bytes, name: str, mime: str) -> Response:
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in name)[:150]
    return Response(data, mimetype=mime, headers={"Content-Disposition": f'attachment; filename="{safe}"',
                                                  "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


def _int(v, default=None):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


@bp.get(RS + "/search")
@require_roles(*_RS_ALL)
def rs_search():
    a = request.args
    with _db().session() as s:
        return ok(_rs.search(s, current_identity().user_id, a.get("q", ""), _int(a.get("year_from")),
                             a.get("oa") in ("1", "true"), _int(a.get("page"), 1)))


@bp.get(RS + "/library")
@require_roles(*_RS_ALL)
def rs_library():
    with _db().session() as s:
        return ok(_rs.library(s, current_identity().user_id, request.args.get("q"), request.args.get("tag")))


@bp.post(RS + "/library")
@require_roles(*_RS_ALL)
def rs_library_save():
    data = _parse(LibraryIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_rs.save_item(s, current_identity().user_id, data))


@bp.get(RS + "/library/bibtex")
@require_roles(*_RS_ALL)
def rs_library_bibtex():
    with _db().session() as s:
        items = _rs.library(s, current_identity().user_id, None, request.args.get("tag"))["items"]
        return _file(_rs.bibtex(items).encode("utf-8"), "library.bib", "application/x-bibtex")


@bp.patch(RS + "/library/<iid>")
@require_roles(*_RS_ALL)
def rs_library_patch(iid):
    data = _parse(LibraryPatchIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.patch_item(s, current_identity().user_id, iid, data))


@bp.delete(RS + "/library/<iid>")
@require_roles(*_RS_ALL)
def rs_library_delete(iid):
    with _db().session() as s:
        return ok(_rs.delete_item(s, current_identity().user_id, iid))


@bp.post(RS + "/library/<iid>/summarise")
@require_roles(*_RS_ALL)
def rs_library_summarise(iid):
    with _db().session() as s:
        return ok(_rs.summarise_item(s, current_identity().user_id, iid))


@bp.get(RS + "/templates")
@require_roles(*_RS_ALL)
def rs_templates():
    return ok([{"key": k, "label": v["label"], "sections": [{"key": a, "title": b, "target_words": c}
                                                             for a, b, c in v["sections"]]}
               for k, v in _rs.TEMPLATES.items()])


@bp.get(RS + "/papers")
@require_roles(*_RS_ALL)
def rs_papers():
    with _db().session() as s:
        return ok(_rs.list_papers(s, current_identity(), request.args.get("status")))


@bp.post(RS + "/papers")
@require_roles("student")
def rs_paper_create():
    data = _parse(PaperIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_rs.create_paper(s, current_identity(), data))


@bp.get(RS + "/papers/<pid>")
@require_roles(*_RS_ALL)
def rs_paper(pid):
    with _db().session() as s:
        return ok(_rs.get_paper(s, current_identity(), pid))


@bp.put(RS + "/papers/<pid>")
@require_roles("student")
def rs_paper_save(pid):
    data = _parse(PaperSaveIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.save_paper(s, current_identity(), pid, data))


@bp.delete(RS + "/papers/<pid>")
@require_roles("student")
def rs_paper_delete(pid):
    with _db().session() as s:
        return ok(_rs.delete_paper(s, current_identity(), pid))


@bp.post(RS + "/papers/<pid>/references")
@require_roles("student")
def rs_paper_refs(pid):
    data = _parse(PaperRefsIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.add_from_library(s, current_identity(), pid, data.item_ids))


@bp.post(RS + "/papers/<pid>/authors")
@require_roles("student")
def rs_paper_author(pid):
    data = _parse(PaperAuthorIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.add_author(s, current_identity(), pid, data.roll_no))


@bp.delete(RS + "/papers/<pid>/authors/<uid>")
@require_roles("student")
def rs_paper_author_remove(pid, uid):
    with _db().session() as s:
        return ok(_rs.remove_author(s, current_identity(), pid, uid))


@bp.post(RS + "/papers/<pid>/submit")
@require_roles("student")
def rs_paper_submit(pid):
    data = _parse(PaperSubmitIn, request.get_json(silent=True) or {})
    with _db().session() as s:
        return ok(_rs.submit_paper(s, current_identity(), pid, data.note))


@bp.post(RS + "/papers/<pid>/reopen")
@require_roles("student")
def rs_paper_reopen(pid):
    with _db().session() as s:
        return ok(_rs.reopen_paper(s, current_identity(), pid))


@bp.post(RS + "/papers/<pid>/guide")
@require_roles(*_rs.GUIDES)
def rs_paper_guide(pid):
    data = _parse(PaperGuideIn, request.get_json(silent=True) or {})
    with _db().session() as s:
        return ok(_rs.take_up(s, current_identity(), pid, data.name))


@bp.post(RS + "/papers/<pid>/review")
@require_roles(*_rs.GUIDES)
def rs_paper_review(pid):
    data = _parse(PaperReviewIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.review_paper(s, current_identity(), pid, data.decision, data.note, data.name))


@bp.post(RS + "/papers/<pid>/comments")
@require_roles(*_RS_ALL)
def rs_paper_comment(pid):
    data = _parse(PaperCommentIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_rs.add_comment(s, current_identity(), pid, data))


@bp.post(RS + "/papers/<pid>/comments/<cid>/resolve")
@require_roles(*_RS_ALL)
def rs_paper_comment_resolve(pid, cid):
    resolved = (request.get_json(silent=True) or {}).get("resolved", True) is not False
    with _db().session() as s:
        return ok(_rs.resolve_comment(s, current_identity(), pid, cid, resolved))


@bp.get(RS + "/papers/<pid>/versions/<int:n>")
@require_roles(*_RS_ALL)
def rs_paper_version(pid, n):
    with _db().session() as s:
        return ok(_rs.version(s, current_identity(), pid, n))


@bp.post(RS + "/papers/<pid>/ai-review")
@require_roles(*_RS_ALL)
def rs_paper_ai_review(pid):
    data = _parse(AiReviewIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.ai_review(s, current_identity(), pid, data.section_key))


@bp.get(RS + "/papers/<pid>/export")
@require_roles(*_RS_ALL)
def rs_paper_export(pid):
    fmt = request.args.get("format", "docx")
    with _db().session() as s:
        if fmt == "tex":
            data, name = _rs.export_latex(s, current_identity(), pid)
            return _file(data, name, "application/x-tex")
        if fmt != "docx":
            raise BadRequest("Format must be docx or tex", code="bad_format")
        data, name = _rs.export_docx(s, current_identity(), pid)
        return _file(data, name, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@bp.post(RS + "/papers/<pid>/publications")
@require_roles(*_RS_ALL)
def rs_publication_add(pid):
    data = _parse(PublicationIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_rs.add_publication(s, current_identity(), pid, data))


@bp.patch(RS + "/publications/<xid>")
@require_roles(*_RS_ALL)
def rs_publication_patch(xid):
    data = _parse(PublicationPatchIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.update_publication(s, current_identity(), xid, data))


@bp.get(RS + "/venues")
@require_roles(*_RS_ALL)
def rs_venues():
    with _db().session() as s:
        return ok(_rs.list_venues(s, current_identity(), request.args.get("q")))


@bp.post(RS + "/venues")
@require_roles(*_rs.GUIDES)
def rs_venue_create():
    data = _parse(VenueIn, request.get_json(silent=True))
    if not data.name:
        raise BadRequest("Give the venue's name", code="name_required")
    with _db().session() as s:
        return created(_rs.create_venue(s, current_identity(), data))


@bp.patch(RS + "/venues/<vid>")
@require_roles(*_rs.GUIDES)
def rs_venue_patch(vid):
    data = _parse(VenueIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_rs.patch_venue(s, current_identity(), vid, data))


@bp.delete(RS + "/venues/<vid>")
@require_roles(*_rs.GUIDES)
def rs_venue_delete(vid):
    with _db().session() as s:
        return ok(_rs.delete_venue(s, current_identity(), vid))


@bp.get(RS + "/overview")
@require_roles(*_rs.STAFF_VIEW)
def rs_overview():
    with _db().session() as s:
        return ok(_rs.overview(s, current_identity(), request.args.get("college_id")))


# ---------------------------------------------------------------- NAAC / NBA export
ACC = "/lms/v1/accreditation"
_ACC_PERMS = ("analytics.platform.view", "analytics.college.view")


@bp.get(ACC + "/summary")
@require_permission(*_ACC_PERMS)
def acc_summary():
    a = request.args
    with _db().session() as s:
        return ok(_acc.summary(s, current_identity(), a.get("college_id"), a.get("from"), a.get("to")))


@bp.get(ACC + "/export")
@require_permission(*_ACC_PERMS)
def acc_export():
    a = request.args
    with _db().session() as s:
        data, name = _acc.workbook(s, current_identity(), a.get("college_id"), a.get("from"), a.get("to"))
        return _file(data, name, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
