"""Attendance (FR-ATT), judging and quiz (FR-EVAL), certificates (FR-CERT)."""
from __future__ import annotations

from lare_common.responses import created, ok

from .. import attendance, certs, crt_tests, evaluation
from ..models import AttendanceCorrection, Certificate, EventSession, Team
from ..schemas import (
    AwardsIn, BulkMarkIn, CheckinIn, CorrectionIn, DecisionIn, GenerateCertsIn, JudgeAssignIn, MarkIn,
    ModerateIn, RevokeIn, ScoresIn,
)
from ._common import P, body, bp, ctx, ctx_for, file_response, origin, parse, session


def _sess_ctx(s, sid):
    return ctx_for(s, EventSession, sid)


# ---------------------------------------------------------------- attendance
@bp.post(P + "/sessions/<sid>/open")
def open_session(sid):
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.open_session(s, c, sid))


@bp.get(P + "/sessions/<sid>/qr")
def session_qr(sid):
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.qr(s, c, sid, origin()))


@bp.post(P + "/sessions/<sid>/close")
def close_session(sid):
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.close_session(s, c, sid))


@bp.post(P + "/sessions/<sid>/checkin")
def checkin(sid):
    data = parse(CheckinIn)
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.checkin(s, c, sid, data))


@bp.get(P + "/sessions/<sid>/live")
def live(sid):
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.live(s, c, sid))


@bp.put(P + "/sessions/<sid>/attendance/<stid>")
def mark(sid, stid):
    data = parse(MarkIn)
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.mark(s, c, sid, stid, data))


@bp.post(P + "/sessions/<sid>/attendance/bulk")
def bulk_mark(sid):
    data = parse(BulkMarkIn)
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.bulk_mark(s, c, sid, data))


@bp.post(P + "/sessions/<sid>/attendance/import")
def import_attendance(sid):
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return ok(attendance.import_csv(s, c, sid, body()))


@bp.post(P + "/sessions/<sid>/corrections")
def request_correction(sid):
    data = parse(CorrectionIn)
    with session() as s:
        c, _ = _sess_ctx(s, sid)
        return created(attendance.request_correction(s, c, sid, data.reason))


@bp.get(P + "/events/<eid>/corrections")
def list_corrections(eid):
    with session() as s:
        return ok(attendance.list_corrections(s, ctx(s, eid)))


@bp.post(P + "/corrections/<cid>/decision")
def decide_correction(cid):
    data = parse(DecisionIn)
    with session() as s:
        c, _ = ctx_for(s, AttendanceCorrection, cid)
        return ok(attendance.decide_correction(s, c, cid, data))


@bp.get(P + "/events/<eid>/me/attendance")
def my_attendance(eid):
    with session() as s:
        return ok(attendance.my_attendance(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/today")
def today_sessions(eid):
    with session() as s:
        return ok(attendance.today_sessions(s, ctx(s, eid)))


# ---------------------------------------------------------------- judging
@bp.post(P + "/events/<eid>/judges")
def assign_judge(eid):
    data = parse(JudgeAssignIn)
    with session() as s:
        return ok(evaluation.assign_judge(s, ctx(s, eid), data))


@bp.get(P + "/events/<eid>/judges")
def judge_assignments(eid):
    with session() as s:
        return ok(evaluation.assignments(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/judging")
def my_judging(eid):
    with session() as s:
        return ok(evaluation.my_judging(s, ctx(s, eid)))


@bp.post(P + "/teams/<tid>/scores")
def score(tid):
    data = parse(ScoresIn)
    with session() as s:
        c, _ = ctx_for(s, Team, tid)
        return ok(evaluation.score(s, c, tid, data))


@bp.post(P + "/events/<eid>/moderate")
def moderate(eid):
    data = parse(ModerateIn)
    with session() as s:
        return ok(evaluation.moderate(s, ctx(s, eid), data))


@bp.post(P + "/events/<eid>/process-marks")
def fill_process(eid):
    with session() as s:
        return ok(evaluation.fill_process(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/results")
def results(eid):
    with session() as s:
        c = ctx(s, eid)
        c.require("admin", "hod", "event_coordinator")
        return ok(evaluation.results(s, c.event, include_unpublished=True))


@bp.get(P + "/events/<eid>/leaderboard")
def leaderboard(eid):
    with session() as s:
        return ok(evaluation.leaderboard(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/me/marks")
def my_marks(eid):
    with session() as s:
        return ok(evaluation.my_marks(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/publish")
def publish(eid):
    with session() as s:
        return ok(evaluation.publish(s, ctx(s, eid), force=bool(body().get("force"))))


# ---------------------------------------------------------------- quiz
@bp.get(P + "/events/<eid>/quiz")
def quiz_status(eid):
    with session() as s:
        return ok(evaluation.quiz_status(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/quiz/start")
def quiz_start(eid):
    with session() as s:
        return ok(evaluation.quiz_start(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/quiz/submit")
def quiz_submit(eid):
    answers = body().get("answers") or {}
    with session() as s:
        return ok(evaluation.quiz_submit(s, ctx(s, eid), answers if isinstance(answers, dict) else {}))


# ---------------------------------------------------------------- pre/post tests (CRT)
@bp.get(P + "/events/<eid>/tests")
def tests_status(eid):
    with session() as s:
        return ok(crt_tests.status(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/tests/<kind>/start")
def tests_start(eid, kind):
    with session() as s:
        return ok(crt_tests.start(s, ctx(s, eid), kind))


@bp.post(P + "/events/<eid>/tests/<kind>/submit")
def tests_submit(eid, kind):
    answers = body().get("answers") or {}
    with session() as s:
        return ok(crt_tests.submit(s, ctx(s, eid), kind, answers if isinstance(answers, dict) else {}))


@bp.get(P + "/events/<eid>/tests/report")
def tests_report(eid):
    with session() as s:
        return ok(crt_tests.report(s, ctx(s, eid)))


# ---------------------------------------------------------------- certificates
@bp.get(P + "/events/<eid>/certificates")
def cert_overview(eid):
    with session() as s:
        return ok(certs.overview(s, ctx(s, eid)))


@bp.put(P + "/events/<eid>/awards")
def set_awards(eid):
    data = parse(AwardsIn)
    with session() as s:
        return ok(certs.set_awards(s, ctx(s, eid), data.awards))


@bp.post(P + "/events/<eid>/certificates/approve")
def approve_certs(eid):
    with session() as s:
        return ok(certs.approve(s, ctx(s, eid), body().get("reason")))


@bp.post(P + "/events/<eid>/certificates/generate")
def generate_certs(eid):
    data = parse(GenerateCertsIn)
    with session() as s:
        return created(certs.generate(s, ctx(s, eid), data))


@bp.get(P + "/events/<eid>/certificates.zip")
def certs_zip(eid):
    with session() as s:
        data, name = certs.zip_all(s, ctx(s, eid))
        return file_response(data, name, "application/zip")


@bp.get(P + "/events/<eid>/me/certificates")
def my_certs(eid):
    with session() as s:
        return ok(certs.mine(s, ctx(s, eid)))


@bp.get(P + "/certificates/<cid>/pdf")
def cert_pdf(cid):
    with session() as s:
        c, _ = ctx_for(s, Certificate, cid)
        data, name = certs.download(s, c, cid)
        return file_response(data, name, "application/pdf")


@bp.post(P + "/certificates/<cid>/revoke")
def revoke_cert(cid):
    data = parse(RevokeIn)
    with session() as s:
        c, _ = ctx_for(s, Certificate, cid)
        return ok(certs.revoke(s, c, cid, data.reason))


@bp.get(P + "/public/verify/<number>")
def verify_cert(number):
    with session() as s:
        return ok(certs.verify(s, number))
