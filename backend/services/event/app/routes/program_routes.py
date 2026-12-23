"""Offline programs: planner, trainer tools, session feedback, impact report."""
from __future__ import annotations

from lare_common.responses import created, ok

from .. import programs
from ..schemas import (
    BatchesIn, FeedbackIn, MaterialIn, PollIn, PollStatusIn, PublishIn, SessionPlanIn, VoteIn,
)
from ._common import P, bp, ctx, file_response, parse, session

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@bp.get(P + "/events/<eid>/plan")
def program_plan(eid):
    with session() as s:
        return ok(programs.plan(s, ctx(s, eid)))


@bp.patch(P + "/events/<eid>/plan/sessions/<sid>")
def program_set_session(eid, sid):
    data = parse(SessionPlanIn)
    with session() as s:
        return ok(programs.set_session(s, ctx(s, eid), sid, data))


@bp.get(P + "/events/<eid>/plan/batches")
def program_batch_roster(eid):
    with session() as s:
        return ok(programs.batch_roster(s, ctx(s, eid)))


@bp.put(P + "/events/<eid>/plan/batches")
def program_set_batches(eid):
    data = parse(BatchesIn)
    with session() as s:
        return ok(programs.set_batches(s, ctx(s, eid), data))


@bp.post(P + "/events/<eid>/plan/publish")
def program_publish(eid):
    data = parse(PublishIn)
    with session() as s:
        return ok(programs.publish(s, ctx(s, eid), data.published))


@bp.get(P + "/events/<eid>/me/schedule")
def program_my_schedule(eid):
    with session() as s:
        return ok(programs.my_schedule(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/trainer")
def program_trainer(eid):
    with session() as s:
        return ok(programs.trainer_sessions(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/trainer/sessions/<sid>")
def program_session_detail(eid, sid):
    with session() as s:
        return ok(programs.session_detail(s, ctx(s, eid), sid))


@bp.post(P + "/events/<eid>/sessions/<sid>/materials")
def program_add_material(eid, sid):
    data = parse(MaterialIn)
    with session() as s:
        return created(programs.add_material(s, ctx(s, eid), sid, data))


@bp.delete(P + "/events/<eid>/materials/<mid>")
def program_delete_material(eid, mid):
    with session() as s:
        return ok(programs.delete_material(s, ctx(s, eid), mid))


@bp.post(P + "/events/<eid>/sessions/<sid>/polls")
def program_create_poll(eid, sid):
    data = parse(PollIn)
    with session() as s:
        return created(programs.create_poll(s, ctx(s, eid), sid, data))


@bp.patch(P + "/events/<eid>/polls/<pid>")
def program_poll_status(eid, pid):
    data = parse(PollStatusIn)
    with session() as s:
        return ok(programs.close_poll(s, ctx(s, eid), pid, data.status))


@bp.post(P + "/events/<eid>/polls/<pid>/vote")
def program_vote(eid, pid):
    data = parse(VoteIn)
    with session() as s:
        return ok(programs.vote(s, ctx(s, eid), pid, data.option))


@bp.post(P + "/events/<eid>/sessions/<sid>/feedback")
def program_feedback(eid, sid):
    data = parse(FeedbackIn)
    with session() as s:
        return created(programs.give_feedback(s, ctx(s, eid), sid, data))


@bp.get(P + "/events/<eid>/sessions/<sid>/feedback")
def program_feedback_summary(eid, sid):
    with session() as s:
        return ok(programs.feedback_summary(s, ctx(s, eid), sid))


@bp.get(P + "/events/<eid>/impact")
def program_impact(eid):
    with session() as s:
        return ok(programs.impact(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/impact/export")
def program_impact_export(eid):
    with session() as s:
        data, name = programs.impact_workbook(s, ctx(s, eid))
    return file_response(data, name, XLSX)
