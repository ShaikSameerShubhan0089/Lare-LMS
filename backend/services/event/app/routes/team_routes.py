"""Teams (FR-TEAM), projects (FR-PROJ), workspace and submissions (FR-WS, FR-SUB)."""
from __future__ import annotations

from flask import request

from lare_common.errors import BadRequest
from lare_common.responses import created, ok

from .. import project_docs, projects, sprints, teams, workspace
from ..models import Project, Team, TeamInvite
from ..schemas import (
    CharterIn, CommentIn, DocIn, GithubUserIn, InviteIn, JoinIn, MemberRoleIn, ProjectIn, ReopenIn,
    ReportCommentIn, ReportGuideIn, ReportReviewIn, ReportSaveIn, ReviewIn, SprintIn, SprintPatchIn, SubmissionIn, TaskIn, TaskPatchIn, TeamIn, TeamMoveIn, TrackerIn,
    TransferIn,
)
from ._common import P, body, bp, ctx, ctx_for, file_response, parse, session


def _team_ctx(s, tid):
    return ctx_for(s, Team, tid)


# ---------------------------------------------------------------- teams
@bp.get(P + "/events/<eid>/teams")
def list_teams(eid):
    with session() as s:
        return ok(teams.list_teams(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/teams")
def create_team(eid):
    data = parse(TeamIn)
    with session() as s:
        return created(teams.create_team(s, ctx(s, eid), data))


@bp.post(P + "/events/<eid>/teams/join")
def join_team(eid):
    data = parse(JoinIn)
    with session() as s:
        return ok(teams.join_by_code(s, ctx(s, eid), data.join_code))


@bp.get(P + "/events/<eid>/invites")
def my_invites(eid):
    with session() as s:
        return ok(teams.my_invites(s, ctx(s, eid)))


@bp.post(P + "/invites/<iid>/<action>")
def invite_action(iid, action):
    fn = {"accept": teams.accept_invite, "decline": teams.decline_invite,
          "cancel": teams.cancel_invite}.get(action)
    if fn is None:
        raise BadRequest("Unknown action", code="BAD_ACTION")
    with session() as s:
        c, _ = ctx_for(s, TeamInvite, iid)
        return ok(fn(s, c, iid))


@bp.get(P + "/events/<eid>/unplaced")
def unplaced(eid):
    with session() as s:
        return ok(teams.unplaced(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/unplaced/<stid>/place")
def place(eid, stid):
    b = body()
    if not b.get("team_id"):
        raise BadRequest("team_id is required", code="TEAM_REQUIRED")
    with session() as s:
        return ok(teams.place(s, ctx(s, eid), stid, b["team_id"], b.get("reason")))


@bp.get(P + "/teams/<tid>")
def get_team(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.get(s, c, tid))


@bp.patch(P + "/teams/<tid>")
def rename_team(tid):
    data = parse(TeamIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.set_name(s, c, tid, data.name))


@bp.post(P + "/teams/<tid>/invites")
def invite(tid):
    data = parse(InviteIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return created(teams.invite(s, c, tid, data))


@bp.delete(P + "/teams/<tid>/members/<stid>")
def remove_member(tid, stid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.remove_member(s, c, tid, stid, body().get("reason")))


@bp.post(P + "/teams/<tid>/leader")
def transfer_leader(tid):
    data = parse(TransferIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.transfer_leader(s, c, tid, data.student_id, body().get("reason")))


@bp.put(P + "/teams/<tid>/members/<stid>/role")
def member_role(tid, stid):
    data = parse(MemberRoleIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.set_member_role(s, c, tid, stid, data.role))


@bp.post(P + "/teams/<tid>/lock")
def lock_team(tid):
    b = body()
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.lock_team(s, c, tid, unlock=bool(b.get("unlock")), reason=b.get("reason")))


@bp.post(P + "/teams/<tid>/admin")
def admin_move(tid):
    data = parse(TeamMoveIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.admin_move(s, c, tid, data))


@bp.delete(P + "/teams/<tid>")
def dissolve(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.dissolve(s, c, tid, body().get("reason")))


@bp.put(P + "/teams/<tid>/mentor")
def set_mentor(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(teams.set_mentor(s, c, tid, body().get("user_id")))


# ---------------------------------------------------------------- projects
@bp.get(P + "/teams/<tid>/project")
def get_project(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(projects.get(s, c, tid))


@bp.put(P + "/teams/<tid>/project")
def submit_project(tid):
    data = parse(ProjectIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(projects.submit(s, c, tid, data))


@bp.post(P + "/teams/<tid>/project/check")
def check_project(tid):
    b = body()
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(projects.check(s, c, tid, str(b.get("title") or ""), str(b.get("problem") or "")))


@bp.post(P + "/teams/<tid>/project/focuses")
def project_focuses(tid):
    b = body()
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(projects.suggest_focuses(s, c, tid, str(b.get("title") or ""), str(b.get("problem") or "")))


@bp.post(P + "/projects/<pid>/review")
def review_project(pid):
    data = parse(ReviewIn)
    with session() as s:
        c, _ = ctx_for(s, Project, pid)
        return ok(projects.review(s, c, pid, data))


@bp.get(P + "/events/<eid>/projects")
def project_board(eid):
    with session() as s:
        return ok(projects.board(s, ctx(s, eid)))


# ---------------------------------------------------------------- workspace
@bp.get(P + "/teams/<tid>/workspace")
def get_workspace(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(workspace.workspace(s, c, tid))


@bp.put(P + "/teams/<tid>/charter")
def update_charter(tid):
    data = parse(CharterIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(workspace.update_charter(s, c, tid, data))


@bp.post(P + "/teams/<tid>/charter/complete")
def complete_charter(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(workspace.complete_charter(s, c, tid, body().get("complete", True) is not False))


@bp.put(P + "/teams/<tid>/tracker/<int:day>")
def update_tracker(tid, day):
    data = parse(TrackerIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(workspace.update_tracker(s, c, tid, day, data))


@bp.post(P + "/teams/<tid>/docs")
def add_doc(tid):
    data = parse(DocIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return created(workspace.add_doc(s, c, tid, data))


@bp.get(P + "/teams/<tid>/docs/<did>/download")
def doc_download(tid, did):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(workspace.doc_download(s, c, tid, did))


@bp.delete(P + "/teams/<tid>/docs/<did>")
def delete_doc(tid, did):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        workspace.delete_doc(s, c, tid, did)
        return ok({"deleted": True})


@bp.post(P + "/teams/<tid>/comments")
def add_comment(tid):
    data = parse(CommentIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return created(workspace.add_comment(s, c, tid, data))


@bp.get(P + "/github")
def github_info():
    return ok(workspace.github_info(request.args.get("url")))


# ---------------------------------------------------------------- submissions
@bp.post(P + "/teams/<tid>/submissions")
def submit(tid):
    data = parse(SubmissionIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return created(workspace.submit(s, c, tid, data))


@bp.post(P + "/teams/<tid>/submissions/reopen")
def reopen(tid):
    data = parse(ReopenIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(workspace.reopen(s, c, tid, data))


@bp.get(P + "/events/<eid>/submissions")
def submissions_board(eid):
    with session() as s:
        return ok(workspace.submissions_board(s, ctx(s, eid)))


# ---------------------------------------------------------------- sprint board & GitHub activity
@bp.get(P + "/teams/<tid>/board")
def sprint_board(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(sprints.board(s, c, tid))


@bp.post(P + "/teams/<tid>/sprints")
def create_sprint(tid):
    data = parse(SprintIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return created(sprints.create_sprint(s, c, tid, data))


@bp.patch(P + "/teams/<tid>/sprints/<sid>")
def patch_sprint(tid, sid):
    data = parse(SprintPatchIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(sprints.patch_sprint(s, c, tid, sid, data))


@bp.delete(P + "/teams/<tid>/sprints/<sid>")
def delete_sprint(tid, sid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(sprints.delete_sprint(s, c, tid, sid))


@bp.post(P + "/teams/<tid>/tasks")
def create_task(tid):
    data = parse(TaskIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return created(sprints.create_task(s, c, tid, data))


@bp.patch(P + "/teams/<tid>/tasks/<task_id>")
def patch_task(tid, task_id):
    data = parse(TaskPatchIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(sprints.patch_task(s, c, tid, task_id, data))


@bp.delete(P + "/teams/<tid>/tasks/<task_id>")
def delete_task(tid, task_id):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(sprints.delete_task(s, c, tid, task_id))


@bp.get(P + "/teams/<tid>/github-activity")
def github_activity(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(sprints.github_activity(s, c, tid, refresh=request.args.get("refresh") == "1"))


@bp.put(P + "/events/<eid>/me/github")
def set_github_username(eid):
    data = parse(GithubUserIn)
    with session() as s:
        return ok(sprints.set_github_username(s, ctx(s, eid), data.username))


# ---------------------------------------------------------------- project report documents
@bp.get(P + "/teams/<tid>/reports")
def report_catalog(tid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.catalog(s, c, tid))


@bp.get(P + "/teams/<tid>/reports/<kind>")
def report_get(tid, kind):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.get(s, c, tid, kind))


@bp.put(P + "/teams/<tid>/reports/<kind>")
def report_save(tid, kind):
    data = parse(ReportSaveIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.save(s, c, tid, kind, data))


@bp.post(P + "/teams/<tid>/reports/<kind>/submit")
def report_submit(tid, kind):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.submit(s, c, tid, kind))


@bp.post(P + "/teams/<tid>/reports/<kind>/review")
def report_review(tid, kind):
    data = parse(ReportReviewIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.review(s, c, tid, kind, data))


@bp.post(P + "/teams/<tid>/reports/<kind>/comments")
def report_comment(tid, kind):
    data = parse(ReportCommentIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return created(project_docs.add_comment(s, c, tid, kind, data))


@bp.post(P + "/teams/<tid>/reports/<kind>/comments/<cid>/resolve")
def report_comment_resolve(tid, kind, cid):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.resolve_comment(s, c, tid, kind, cid, body().get("resolved", True) is not False))


@bp.get(P + "/teams/<tid>/reports/<kind>/versions/<int:n>")
def report_version(tid, kind, n):
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.version(s, c, tid, kind, n))


@bp.post(P + "/teams/<tid>/reports/<kind>/guide")
def report_guide(tid, kind):
    data = parse(ReportGuideIn)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        return ok(project_docs.guide(s, c, tid, kind, data.section_key))


@bp.get(P + "/teams/<tid>/reports/<kind>/export")
def report_export(tid, kind):
    fmt = request.args.get("format", "docx")
    if fmt not in ("docx", "pdf"):
        raise BadRequest("Format must be docx or pdf", code="BAD_FORMAT")
    n = request.args.get("version", type=int)
    with session() as s:
        c, _ = _team_ctx(s, tid)
        if fmt == "pdf":
            data, name = project_docs.export_pdf(s, c, tid, kind, n)
            return file_response(data, name, "application/pdf")
        data, name = project_docs.export_docx(s, c, tid, kind, n)
        return file_response(data, name,
                             "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
