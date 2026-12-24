"""HTTP layer for the Assessment Service."""
from __future__ import annotations

from flask import Blueprint, current_app, request
from pydantic import ValidationError

from lare_common.auth_context import current_identity, require_roles
from lare_common.errors import BadRequest, Forbidden
from lare_common.responses import created, ok

from .schemas import (
    AssessmentIn, CareerIn, DrillAnswerIn, DrillStartIn, GradeIn, LessonIn,
    StartIn, SubmitIn, TeachRequestIn, TeachRespondIn, WorldAnswerIn, WorldIn,
)
from .service import AssessmentService

bp = Blueprint("assessment", __name__)

AUTHOR = ("super_admin", "company_admin", "trainer")
READ = ("super_admin", "company_admin", "college_admin", "trainer", "student")


def _svc() -> AssessmentService:
    return current_app.extensions["svc"]


def _db():
    return current_app.extensions["db"]


def _parse(model, payload):
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


@bp.post("/lms/v1/assessments")
@require_roles(*AUTHOR)
def create():
    data = _parse(AssessmentIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().out(_svc().create(s, data)))


@bp.get("/lms/v1/assessments")
@require_roles(*READ)
def list_assessments():
    year = request.args.get("year_no")
    with _db().session() as s:
        rows = _svc().list(s, int(year) if year else None)
        return ok([_svc().list_out(s, a) for a in rows])


@bp.get("/lms/v1/assessments/summary")
@require_roles(*READ)
def summary():
    learner_id = request.args.get("learner_id")
    if not learner_id:
        raise BadRequest("learner_id is required", code="learner_id_required")
    with _db().session() as s:
        return ok(_svc().summary(s, learner_id))


STAFF_LMS = ("super_admin", "company_admin", "college_admin", "trainer")


@bp.get("/lms/v1/assessments/twin/<learner_id>")
@require_roles(*READ)
def twin(learner_id):
    """LMS Cognitive Twin skill profile. A student sees only their own; staff
    (trainers/admins) may view any learner's."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own skill map.")
    with _db().session() as s:
        return ok(_svc().skill_profile(s, learner_id))


@bp.get("/lms/v1/assessments/coach/<learner_id>")
@require_roles(*READ)
def coach(learner_id):
    """The learner's persistent AI study plan. Reuses the stored plan unless the
    profile changed or ?force=1 is passed (regenerate)."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own coach.")
    force = request.args.get("force") in ("1", "true", "yes")
    with _db().session() as s:
        return ok(_svc().coach(s, learner_id, force=force))


@bp.post("/lms/v1/assessments/coach/<learner_id>/progress")
@require_roles(*READ)
def coach_progress(learner_id):
    """Mark a plan day done/undone — persisted progress against the plan."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only update your own plan.")
    b = request.get_json(silent=True) or {}
    day = b.get("day")
    if not day:
        raise BadRequest("day is required", code="day_required")
    with _db().session() as s:
        return ok(_svc().set_day_progress(s, learner_id, day, bool(b.get("done", True))))


@bp.post("/lms/v1/assessments/coach/nudge-due")
@require_roles("super_admin", "company_admin")
def coach_nudge_due():
    """Scheduled auto-nudger: nudge every learner whose plan is due (not touched
    in N days and not finished). Called by a daily cron / systemd timer. Returns
    how many were nudged. Idempotent within the window via last_nudged_at."""
    days = int((request.get_json(silent=True) or {}).get("days", 3))
    bus = current_app.extensions.get("bus")
    sent = 0
    with _db().session() as s:
        due = _svc().due_nudges(s, days=days)
    for learner_id in due:
        with _db().session() as s:
            payload = _svc().nudge_payload(s, learner_id)
        if not payload.get("has_plan"):
            continue
        if bus:
            bus.publish("coach.nudge", payload)
        with _db().session() as s:
            _svc().mark_nudged(s, learner_id)
        sent += 1
    return ok({"due": len(due), "nudged": sent})


@bp.post("/lms/v1/assessments/nudge/<learner_id>")
@require_roles(*READ)
def nudge(learner_id):
    """Send the learner their weakest area + plan via in-app + email (the coach
    nudge). A student may nudge themselves; staff may nudge any learner."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only nudge yourself.")
    with _db().session() as s:
        payload = _svc().nudge_payload(s, learner_id)
    if not payload.get("has_plan"):
        return ok({"sent": False, "message": "Take an assessment first to get a plan."})
    bus = current_app.extensions.get("bus")
    if bus:
        bus.publish("coach.nudge", payload)
    with _db().session() as s:
        _svc().mark_nudged(s, learner_id)
    return ok({"sent": True, "emailed": bool(payload.get("email"))})


# ---------------------------------------------------------------------------
# Career readiness — the LMS Skills-to-Opportunity map (Learn-domain only).
# ---------------------------------------------------------------------------
@bp.get("/lms/v1/careers")
@require_roles(*READ)
def list_careers():
    with _db().session() as s:
        return ok([_svc().career_out(c) for c in _svc().list_careers(s)])


@bp.post("/lms/v1/careers")
@require_roles(*AUTHOR)
def create_career():
    data = _parse(CareerIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().career_out(_svc().create_career(s, data)))


@bp.delete("/lms/v1/careers/<cid>")
@require_roles(*AUTHOR)
def delete_career(cid):
    with _db().session() as s:
        return ok(_svc().delete_career(s, cid))


@bp.get("/lms/v1/careers/readiness/<learner_id>")
@require_roles(*READ)
def career_readiness(learner_id):
    """Ranked career-role readiness for the learner. Students see their own;
    staff may view any."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own readiness.")
    with _db().session() as s:
        return ok(_svc().career_readiness(s, learner_id))


# ---------------------------------------------------------------------------
# Embodied Practice Worlds — browser workplace simulations.
# ---------------------------------------------------------------------------
@bp.get("/lms/v1/worlds")
@require_roles(*READ)
def list_worlds():
    with _db().session() as s:
        return ok(_svc().list_worlds(s))


@bp.post("/lms/v1/worlds")
@require_roles(*AUTHOR)
def create_world():
    data = _parse(WorldIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().world_card(_svc().create_world(s, data)))


@bp.post("/lms/v1/worlds/<world_id>/start")
@require_roles(*READ)
def start_world(world_id):
    ident = current_identity()
    with _db().session() as s:
        return created(_svc().start_world(s, ident.user_id, world_id))


@bp.post("/lms/v1/worlds/runs/<run_id>/answer")
@require_roles(*READ)
def answer_world(run_id):
    ident = current_identity()
    data = _parse(WorldAnswerIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().answer_world(s, ident.user_id, run_id,
                                      data.step_id, data.choice))


# ---------------------------------------------------------------------------
# Generative Learning Fabric — on-demand AI micro-lessons.
# ---------------------------------------------------------------------------
@bp.post("/lms/v1/micro-lessons/<learner_id>/generate")
@require_roles(*READ)
def generate_lesson(learner_id):
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only generate your own lessons.")
    data = _parse(LessonIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().generate_lesson(s, learner_id, data.topic, data.force))


@bp.post("/lms/v1/micro-lessons/author-blocks")
@require_roles(*AUTHOR)
def author_blocks():
    """Generate lesson blocks for a trainer/admin to review + save into a
    curriculum lesson (the Curriculum Studio 'AI generate material' button)."""
    data = _parse(LessonIn, request.get_json(silent=True))
    with _db().session():
        return ok(_svc().author_blocks(data.topic))


@bp.get("/lms/v1/micro-lessons/<learner_id>")
@require_roles(*READ)
def list_lessons(learner_id):
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own lessons.")
    with _db().session() as s:
        return ok(_svc().list_lessons(s, learner_id))


# ---------------------------------------------------------------------------
# Human Knowledge Mesh — AI-matched peer teach-back.
# ---------------------------------------------------------------------------
@bp.get("/lms/v1/mesh/<learner_id>")
@require_roles(*READ)
def mesh_overview(learner_id):
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own mesh.")
    with _db().session() as s:
        return ok(_svc().mesh_overview(s, learner_id))


@bp.get("/lms/v1/mesh/<learner_id>/sessions")
@require_roles(*READ)
def mesh_sessions(learner_id):
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own sessions.")
    with _db().session() as s:
        return ok(_svc().my_teach_sessions(s, learner_id))


@bp.post("/lms/v1/mesh/request")
@require_roles(*READ)
def mesh_request():
    ident = current_identity()
    data = _parse(TeachRequestIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().request_teach(s, ident.user_id, data.topic,
                                            data.mentor_id, data.note))


@bp.post("/lms/v1/mesh/<session_id>/respond")
@require_roles(*READ)
def mesh_respond(session_id):
    ident = current_identity()
    data = _parse(TeachRespondIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().respond_teach(s, session_id, ident.user_id, data.accept))


@bp.post("/lms/v1/mesh/<session_id>/complete")
@require_roles(*READ)
def mesh_complete(session_id):
    ident = current_identity()
    with _db().session() as s:
        return ok(_svc().complete_teach(s, session_id, ident.user_id))


# ---------------------------------------------------------------------------
# Flow layer — adaptive MCQ drill that keeps the learner in their flow zone.
# ---------------------------------------------------------------------------
@bp.post("/lms/v1/drill/start")
@require_roles(*READ)
def drill_start():
    ident = current_identity()
    data = _parse(DrillStartIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().start_drill(s, ident.user_id, data.topic, data.target))


@bp.post("/lms/v1/drill/<drill_id>/answer")
@require_roles(*READ)
def drill_answer(drill_id):
    ident = current_identity()
    data = _parse(DrillAnswerIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().answer_drill(s, ident.user_id, drill_id,
                                      data.item_id, data.option, data.elapsed_ms))


# ---------------------------------------------------------------------------
# Sovereign Learning Wallet — a signed, learner-owned, verifiable credential.
# ---------------------------------------------------------------------------
@bp.get("/lms/v1/wallet/<learner_id>")
@require_roles(*READ)
def get_wallet(learner_id):
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own wallet.")
    with _db().session() as s:
        cred = _svc().get_wallet(s, learner_id)
    return ok(cred or {"credential": None})


@bp.post("/lms/v1/wallet/<learner_id>/issue")
@require_roles(*READ)
def issue_wallet(learner_id):
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only issue your own wallet.")
    with _db().session() as s:
        return created(_svc().issue_wallet(s, learner_id))


@bp.post("/lms/v1/wallet/<learner_id>/revoke")
@require_roles(*READ)
def revoke_wallet(learner_id):
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only revoke your own wallet.")
    with _db().session() as s:
        return ok(_svc().revoke_wallet(s, learner_id))


@bp.get("/lms/v1/wallet/<learner_id>/export.pdf")
@require_roles(*READ)
def export_wallet_pdf(learner_id):
    from flask import Response
    from lare_common.exports import to_pdf
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only export your own wallet.")
    with _db().session() as s:
        cred = _svc().get_wallet(s, learner_id)
        if not cred:
            raise BadRequest("Issue your wallet first", code="no_wallet")
        lines = _svc().wallet_pdf_lines(cred)
    pdf = to_pdf("LARE Verified Competence Wallet", lines)
    return Response(pdf, mimetype="application/pdf", headers={
        "Content-Disposition": "attachment; filename=lare-wallet.pdf"})


@bp.get("/verify/wallet/<verify_id>")
def verify_wallet(verify_id):
    """PUBLIC (no auth) — anyone can confirm a shared wallet credential."""
    with _db().session() as s:
        return ok(_svc().verify_wallet(s, verify_id))


# ---------------------------------------------------------------------------
# Lifelong Reinforcement — forgetting-aware spaced review (Keep Sharp).
# ---------------------------------------------------------------------------
@bp.get("/lms/v1/reviews/<learner_id>")
@require_roles(*READ)
def review_queue(learner_id):
    """Skills due for a maintenance review (worst retention first)."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only view your own reviews.")
    with _db().session() as s:
        return ok(_svc().review_queue(s, learner_id))


@bp.post("/lms/v1/reviews/<learner_id>/activity")
@require_roles(*READ)
def review_activity(learner_id):
    """Record real practice of a skill (e.g. answering an in-lesson check) so it
    enters/refreshes the learner's forgetting-curve review schedule."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only record your own activity.")
    b = request.get_json(silent=True) or {}
    skill = (b.get("skill") or "").strip()
    if not skill:
        raise BadRequest("skill is required", code="skill_required")
    with _db().session() as s:
        _svc().record_activity(s, learner_id, skill, float(b.get("mastery", 0) or 0),
                               good=bool(b.get("good", False)),
                               source=b.get("source", "written"))
    return ok({"recorded": True, "skill": skill})


@bp.post("/lms/v1/reviews/<learner_id>/review")
@require_roles(*READ)
def do_review(learner_id):
    """Self-check outcome for a skill: 'good' (recalled) or 'rusty'. Reschedules."""
    ident = current_identity()
    if not ident.has_role(*STAFF_LMS) and learner_id != ident.user_id:
        raise Forbidden("You can only review your own skills.")
    b = request.get_json(silent=True) or {}
    skill = b.get("skill")
    outcome = "good" if b.get("outcome") == "good" else "rusty"
    if not skill:
        raise BadRequest("skill is required", code="skill_required")
    with _db().session() as s:
        return ok(_svc().mark_reviewed(s, learner_id, skill, outcome))


@bp.get("/lms/v1/assessments/<aid>")
@require_roles(*READ)
def get_assessment(aid):
    ident = current_identity()
    with _db().session() as s:
        a = _svc().get(s, aid)
        return ok({**_svc().out(a),
                   "items": _svc().delivery_items(s, a, ident.user_id)})


@bp.post("/lms/v1/assessments/<aid>/attempts")
def start(aid):
    ident = current_identity()
    data = _parse(StartIn, request.get_json(silent=True))
    # Students start their own attempt; staff may start on behalf (e.g. proctored).
    learner_id = data.learner_id or ident.user_id
    with _db().session() as s:
        return created(_svc().start(s, aid, learner_id))


@bp.post("/lms/v1/attempts/<attempt_id>/submit")
def submit(attempt_id):
    ident = current_identity()
    data = _parse(SubmitIn, request.get_json(silent=True))
    with _db().session() as s:
        result = _svc().submit(s, attempt_id, ident.user_id, data.answers)
    # Feed the scorecard (Progress) and XP (Gamification) via the event bus.
    bus = current_app.extensions.get("bus")
    if bus and result.get("percentage") is not None and not result.get("pending_grading"):
        bus.publish("assessment.scored", {
            "learner_id": result.get("learner_id") or ident.user_id,
            "assessment_id": result.get("assessment_id"),
            "score": result.get("percentage"), "passed": result.get("passed"),
            "category": data.category if hasattr(data, "category") else None,
        })
    return ok(result)


@bp.post("/lms/v1/answers/<answer_id>/grade")
@require_roles(*AUTHOR)
def grade(answer_id):
    ident = current_identity()
    data = _parse(GradeIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().grade_answer(s, answer_id, data.score, ident.user_id))


# ---------------------------------------------------------------- assignments
from . import assignments as _asg  # noqa: E402
from .schemas import (  # noqa: E402
    AssignmentIn, AssignmentPatchIn, GradeSubmissionIn, SubmissionIn,
)


@bp.post("/lms/v1/assignments")
@require_roles(*_asg.SETTERS)
def assignment_create():
    data = _parse(AssignmentIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_asg.out(_asg.create(s, current_identity(), data)))


@bp.get("/lms/v1/assignments")
@require_roles(*_asg.SETTERS)
def assignment_list():
    with _db().session() as s:
        return ok(_asg.list_for_staff(s, current_identity()))


@bp.patch("/lms/v1/assignments/<aid>")
@require_roles(*_asg.SETTERS)
def assignment_patch(aid):
    data = _parse(AssignmentPatchIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_asg.out(_asg.patch(s, current_identity(), aid, data)))


@bp.get("/lms/v1/assignments/<aid>/submissions")
@require_roles(*_asg.SETTERS)
def assignment_submissions(aid):
    with _db().session() as s:
        return ok(_asg.submissions(s, current_identity(), aid))


@bp.post("/lms/v1/assignment-submissions/<sub_id>/grade")
@require_roles(*_asg.SETTERS)
def assignment_grade(sub_id):
    data = _parse(GradeSubmissionIn, request.get_json(silent=True))
    with _db().session() as s:
        x = _asg.grade(s, current_identity(), sub_id, data)
        a = s.get(_asg.Assignment, x.assignment_id)
        result, event = _asg.sub_out(x), {
            "learner_id": x.learner_id, "title": a.title, "kind": a.kind,
            "marks": f"{x.marks:g}" if x.marks is not None else "", "max_marks": f"{a.max_marks:g}"}
    bus = current_app.extensions.get("bus")
    if bus:
        try:
            bus.publish("assignment.returned" if x.status == "returned" else "assignment.graded", event)
        except Exception:  # noqa: BLE001 — a notification must never undo a grade
            pass
    return ok(result)


@bp.get("/lms/v1/my/assignments")
@require_roles("student")
def my_assignments():
    with _db().session() as s:
        return ok(_asg.list_for_student(s, current_identity().user_id))


@bp.get("/lms/v1/my/assignments/<aid>")
@require_roles("student")
def my_assignment(aid):
    with _db().session() as s:
        return ok(_asg.detail_for_student(s, current_identity().user_id, aid))


@bp.post("/lms/v1/my/assignments/<aid>/submit")
@require_roles("student")
def my_assignment_submit(aid):
    data = _parse(SubmissionIn, request.get_json(silent=True))
    name = (request.get_json(silent=True) or {}).get("name")
    with _db().session() as s:
        return created(_asg.sub_out(_asg.submit(s, current_identity().user_id, name, aid, data)))


# ---------------------------------------------------------------- aptitude ladder
from . import aptitude as _apt  # noqa: E402
from .schemas import AptitudeStartIn  # noqa: E402


@bp.get("/lms/v1/aptitude")
@require_roles("student")
def aptitude_ladder():
    with _db().session() as s:
        return ok(_apt.ladder(s, current_identity().user_id))


@bp.post("/lms/v1/aptitude/topics/<key>/start")
@require_roles("student")
def aptitude_start(key):
    data = _parse(AptitudeStartIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_apt.start(s, _svc(), current_identity(), key, data.level))


@bp.post("/lms/v1/aptitude/drills/<drill_id>/answer")
@require_roles("student")
def aptitude_answer(drill_id):
    data = _parse(DrillAnswerIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_apt.answer(s, _svc(), current_identity(), drill_id,
                              data.item_id, data.option, data.elapsed_ms))


@bp.get("/lms/v1/aptitude/summary")
@require_roles(*_apt.STAFF)
def aptitude_summary():
    with _db().session() as s:
        return ok(_apt.summary(s, current_identity()))


# ---------------------------------------------------------------- coding contests & ratings
from . import contests as _con  # noqa: E402
from .schemas import ContestIn, ContestPatchIn, ContestSubmitIn, FlagDecisionIn  # noqa: E402

_CONTEST_VIEW = (*_con.SETTERS, "tpo", "student")


@bp.post("/lms/v1/contests")
@require_roles(*_con.SETTERS)
def contest_create():
    data = _parse(ContestIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_con.out(_con.create(s, current_identity(), data)))


@bp.get("/lms/v1/contests")
@require_roles(*_CONTEST_VIEW)
def contest_list():
    ident = current_identity()
    with _db().session() as s:
        if ident.has_role(*_con.SETTERS, "tpo"):
            return ok(_con.list_for_staff(s, ident))
        return ok(_con.list_for_student(s, ident))


@bp.get("/lms/v1/contests/ratings")
@require_roles(*_CONTEST_VIEW)
def contest_ratings():
    with _db().session() as s:
        return ok(_con.ratings_board(s, current_identity(), request.args.get("scope", "college")))


@bp.get("/lms/v1/contests/<cid>")
@require_roles(*_CONTEST_VIEW)
def contest_detail(cid):
    with _db().session() as s:
        return ok(_con.detail(s, current_identity(), cid))


@bp.patch("/lms/v1/contests/<cid>")
@require_roles(*_con.SETTERS)
def contest_patch(cid):
    data = _parse(ContestPatchIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_con.out(_con.patch(s, current_identity(), cid, data)))


@bp.post("/lms/v1/contests/<cid>/join")
@require_roles("student")
def contest_join(cid):
    with _db().session() as s:
        return ok(_con.join(s, current_identity(), cid))


@bp.post("/lms/v1/contests/<cid>/submit")
@require_roles("student")
def contest_submit(cid):
    data = _parse(ContestSubmitIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_con.submit(s, current_identity(), cid, data))


@bp.get("/lms/v1/contests/<cid>/leaderboard")
@require_roles(*_CONTEST_VIEW)
def contest_leaderboard(cid):
    with _db().session() as s:
        return ok(_con.leaderboard(s, current_identity(), cid))


@bp.post("/lms/v1/contests/<cid>/release-problems")
@require_roles(*_con.SETTERS)
def contest_release(cid):
    with _db().session() as s:
        return ok(_con.release_problems(s, current_identity(), cid))


@bp.post("/lms/v1/contests/<cid>/ratings")
@require_roles(*_con.SETTERS)
def contest_apply_ratings(cid):
    force = bool((request.get_json(silent=True) or {}).get("force"))
    with _db().session() as s:
        return ok(_con.apply_ratings(s, current_identity(), cid, force))


@bp.post("/lms/v1/contests/<cid>/plagiarism")
@require_roles(*_con.SETTERS)
def contest_plagiarism_run(cid):
    th = (request.get_json(silent=True) or {}).get("threshold")
    th = float(th) if isinstance(th, (int, float)) and 0.3 <= float(th) <= 1 else None
    with _db().session() as s:
        return ok(_con.run_plagiarism(s, current_identity(), cid, th))


@bp.get("/lms/v1/contests/<cid>/plagiarism")
@require_roles(*_con.SETTERS)
def contest_plagiarism_list(cid):
    with _db().session() as s:
        return ok(_con.flags(s, current_identity(), cid))


@bp.post("/lms/v1/contests/flags/<fid>")
@require_roles(*_con.SETTERS)
def contest_flag_decide(fid):
    data = _parse(FlagDecisionIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_con.decide_flag(s, current_identity(), fid, data.decision))


# ---------------------------------------------------------------- inter-college league
from . import league as _lg  # noqa: E402
from .schemas import LeagueContestIn, LeagueIn, LeaguePatchIn  # noqa: E402

_LEAGUE_VIEW = (*_con.SETTERS, "tpo", "principal", "dean", "student")


@bp.get("/lms/v1/leagues")
@require_roles(*_LEAGUE_VIEW)
def league_list():
    with _db().session() as s:
        return ok(_lg.list_leagues(s, current_identity()))


@bp.post("/lms/v1/leagues")
@require_roles(*_lg.PLATFORM)
def league_create():
    data = _parse(LeagueIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_lg.create(s, current_identity(), data))


@bp.get("/lms/v1/leagues/<lid>")
@require_roles(*_LEAGUE_VIEW)
def league_detail(lid):
    with _db().session() as s:
        return ok(_lg.detail(s, current_identity(), lid))


@bp.patch("/lms/v1/leagues/<lid>")
@require_roles(*_lg.PLATFORM)
def league_patch(lid):
    data = _parse(LeaguePatchIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_lg.patch(s, lid, data))


@bp.post("/lms/v1/leagues/<lid>/contests")
@require_roles(*_lg.PLATFORM)
def league_attach(lid):
    data = _parse(LeagueContestIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_lg.attach(s, lid, data.contest_id))


@bp.delete("/lms/v1/leagues/<lid>/contests/<cid>")
@require_roles(*_lg.PLATFORM)
def league_detach(lid, cid):
    with _db().session() as s:
        return ok(_lg.detach(s, lid, cid))


# ---------------------------------------------------------------- aptitude practice
from . import aptitude_extra as _ax  # noqa: E402
from .schemas import AptSubmitIn, SpeedStartIn, TopicVideoIn, WritingIn  # noqa: E402

AX = "/lms/v1/aptitude/practice"
_AX_VIEW = ("student", *_apt.STAFF)


@bp.get(AX)
@require_roles(*_AX_VIEW)
def ax_catalog():
    return ok(_ax.catalog())


@bp.get(AX + "/topics/<key>")
@require_roles(*_AX_VIEW)
def ax_concept(key):
    with _db().session() as s:
        return ok(_ax.concept(s, current_identity(), key))


@bp.post(AX + "/topics/<key>/videos")
@require_roles(*_apt.STAFF)
def ax_add_video(key):
    data = _parse(TopicVideoIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_ax.add_video(s, current_identity(), key, data))


@bp.delete(AX + "/videos/<vid>")
@require_roles(*_apt.STAFF)
def ax_delete_video(vid):
    with _db().session() as s:
        _ax.delete_video(s, current_identity(), vid)
        return ok({"deleted": True})


@bp.post(AX + "/speed")
@require_roles("student")
def ax_speed():
    data = _parse(SpeedStartIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_ax.start_speed(s, _svc(), current_identity(), data.topic, data.count, data.difficulty))


@bp.post(AX + "/mocks/<pattern>")
@require_roles("student")
def ax_mock(pattern):
    with _db().session() as s:
        return created(_ax.start_mock(s, _svc(), current_identity(), pattern))


@bp.post(AX + "/weekly")
@require_roles("student")
def ax_weekly():
    with _db().session() as s:
        return created(_ax.start_weekly(s, _svc(), current_identity()))


@bp.post(AX + "/errors/retry")
@require_roles("student")
def ax_errors_retry():
    topic = (request.get_json(silent=True) or {}).get("topic")
    with _db().session() as s:
        return created(_ax.start_errors(s, current_identity(), topic if isinstance(topic, str) else None))


@bp.get(AX + "/errors")
@require_roles("student")
def ax_errors():
    with _db().session() as s:
        return ok(_ax.error_log(s, current_identity()))


@bp.get(AX + "/tests/<tid>")
@require_roles("student")
def ax_get_test(tid):
    with _db().session() as s:
        return ok(_ax.get_test(s, current_identity(), tid))


@bp.post(AX + "/tests/<tid>/submit")
@require_roles("student")
def ax_submit(tid):
    data = _parse(AptSubmitIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_ax.submit(s, current_identity(), tid, data.answers))


@bp.get(AX + "/history")
@require_roles("student")
def ax_history():
    with _db().session() as s:
        return ok(_ax.history(s, current_identity(), request.args.get("kind") or None))


@bp.get(AX + "/leaderboard")
@require_roles(*_AX_VIEW)
def ax_leaderboard():
    scope = "college" if request.args.get("scope") == "college" else "national"
    with _db().session() as s:
        return ok(_ax.leaderboard(s, current_identity(), request.args.get("week") or None, scope))


@bp.get(AX + "/companies")
@require_roles("student")
def ax_companies():
    with _db().session() as s:
        return ok(_ax.company_readiness(s, current_identity()))


@bp.post(AX + "/writing")
@require_roles("student")
def ax_writing():
    data = _parse(WritingIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_ax.grade_writing(s, current_identity(), data.task, data.text))


@bp.get(AX + "/writing")
@require_roles("student")
def ax_writing_history():
    with _db().session() as s:
        return ok(_ax.writing_history(s, current_identity()))


# DPDP erasure: the auth service asks this service to erase a person's identifying data.
from lare_common.privacy import register_eraser as _register_eraser  # noqa: E402

from . import privacy_erase as _privacy_erase  # noqa: E402

_register_eraser(bp, "/internal/privacy/erase", _privacy_erase.erase)
