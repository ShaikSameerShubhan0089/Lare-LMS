"""Project track: idea bank, allocation, reviews, deployment, code review,
showcase, diagrams and the report text check."""
from __future__ import annotations

from flask import request

from lare_common.responses import created, ok

from .. import project_track as pt
from ..schemas import (
    AllocationIn, CodeReviewIn, DeployCheckIn, DiagramIn, IdeaIn, MilestoneIn, RefineIn, ReviewMarkIn,
    ShowcaseDecisionIn, ShowcaseIn,
)
from ._common import P, bp, ctx, ident, optional_identity, parse, session


# ---- idea bank (not tied to an event)
@bp.get(P + "/ideas")
def ideas_list():
    a = request.args
    with session() as s:
        return ok(pt.list_ideas(s, ident(), a.get("q"), a.get("domain"), a.get("difficulty"), a.get("source")))


@bp.post(P + "/ideas")
def ideas_create():
    data = parse(IdeaIn)
    with session() as s:
        return created(pt.create_idea(s, ident(), data))


@bp.patch(P + "/ideas/<iid>")
def ideas_patch(iid):
    data = parse(IdeaIn)
    with session() as s:
        return ok(pt.patch_idea(s, ident(), iid, data))


@bp.delete(P + "/ideas/<iid>")
def ideas_delete(iid):
    with session() as s:
        pt.delete_idea(s, ident(), iid)
        return ok({"deleted": True})


@bp.post(P + "/ideas/refine")
def ideas_refine():
    data = parse(RefineIn)
    with session() as s:
        return ok(pt.refine(s, ident(), data.idea_id, data.text, data.interests))


@bp.post(P + "/ideas/<iid>/adopt")
def ideas_adopt(iid):
    with session() as s:
        return ok(pt.adopt(s, ident(), iid))


# ---- allocation
@bp.get(P + "/events/<eid>/allocation")
def alloc_get(eid):
    with session() as s:
        return ok(pt.allocation(s, ctx(s, eid)))


@bp.put(P + "/events/<eid>/allocation/<tid>")
def alloc_set(eid, tid):
    data = parse(AllocationIn)
    with session() as s:
        return ok(pt.set_allocation(s, ctx(s, eid), tid, data))


@bp.post(P + "/events/<eid>/allocation/auto")
def alloc_auto(eid):
    with session() as s:
        return ok(pt.auto_allocate(s, ctx(s, eid)))


# ---- reviews
@bp.get(P + "/events/<eid>/reviews")
def reviews_get(eid):
    with session() as s:
        return ok(pt.reviews(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/reviews/defaults")
def reviews_defaults(eid):
    with session() as s:
        return created(pt.default_milestones(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/reviews")
def reviews_create(eid):
    data = parse(MilestoneIn)
    with session() as s:
        return created(pt.save_milestone(s, ctx(s, eid), None, data))


@bp.patch(P + "/events/<eid>/reviews/<mid>")
def reviews_patch(eid, mid):
    data = parse(MilestoneIn)
    with session() as s:
        return ok(pt.save_milestone(s, ctx(s, eid), mid, data))


@bp.delete(P + "/events/<eid>/reviews/<mid>")
def reviews_delete(eid, mid):
    with session() as s:
        pt.delete_milestone(s, ctx(s, eid), mid)
        return ok({"deleted": True})


@bp.put(P + "/events/<eid>/reviews/<mid>/teams/<tid>")
def reviews_mark(eid, mid, tid):
    data = parse(ReviewMarkIn)
    with session() as s:
        return ok(pt.mark(s, ctx(s, eid), mid, tid, data))


# ---- team tools
@bp.get(P + "/events/<eid>/teams/<tid>/deploy")
def deploy_get(eid, tid):
    with session() as s:
        return ok(pt.deploy_history(s, ctx(s, eid), tid))


@bp.post(P + "/events/<eid>/teams/<tid>/deploy")
def deploy_check(eid, tid):
    data = parse(DeployCheckIn)
    with session() as s:
        return created(pt.check_deploy(s, ctx(s, eid), tid, data.url))


@bp.get(P + "/events/<eid>/teams/<tid>/code-reviews")
def code_reviews(eid, tid):
    with session() as s:
        return ok(pt.code_reviews(s, ctx(s, eid), tid))


@bp.post(P + "/events/<eid>/teams/<tid>/code-reviews")
def code_review(eid, tid):
    data = parse(CodeReviewIn)
    with session() as s:
        return created(pt.code_review(s, ctx(s, eid), tid, data))


@bp.get(P + "/events/<eid>/teams/<tid>/showcase")
def showcase_team(eid, tid):
    with session() as s:
        return ok(pt.team_showcase(s, ctx(s, eid), tid))


@bp.put(P + "/events/<eid>/teams/<tid>/showcase")
def showcase_submit(eid, tid):
    data = parse(ShowcaseIn)
    with session() as s:
        return ok(pt.submit_showcase(s, ctx(s, eid), tid, data))


@bp.get(P + "/events/<eid>/showcase")
def showcase_queue(eid):
    with session() as s:
        return ok(pt.showcase_queue(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/showcase/<sid>")
def showcase_decide(eid, sid):
    data = parse(ShowcaseDecisionIn)
    with session() as s:
        return ok(pt.decide_showcase(s, ctx(s, eid), sid, data.status))


@bp.get(P + "/public/showcase")
def showcase_public():
    a = request.args
    me = optional_identity() if a.get("mine") == "1" else None
    with session() as s:
        return ok(pt.public_showcase(s, a.get("q"), a.get("tag"), a.get("college"), me.user_id if me else None))


@bp.get(P + "/events/<eid>/teams/<tid>/diagrams")
def diagrams_list(eid, tid):
    with session() as s:
        return ok(pt.diagrams(s, ctx(s, eid), tid))


@bp.post(P + "/events/<eid>/teams/<tid>/diagrams")
def diagrams_create(eid, tid):
    data = parse(DiagramIn)
    with session() as s:
        return created(pt.save_diagram(s, ctx(s, eid), tid, None, data))


@bp.put(P + "/events/<eid>/teams/<tid>/diagrams/<did>")
def diagrams_update(eid, tid, did):
    data = parse(DiagramIn)
    with session() as s:
        return ok(pt.save_diagram(s, ctx(s, eid), tid, did, data))


@bp.delete(P + "/events/<eid>/teams/<tid>/diagrams/<did>")
def diagrams_delete(eid, tid, did):
    with session() as s:
        pt.delete_diagram(s, ctx(s, eid), tid, did)
        return ok({"deleted": True})


@bp.get(P + "/events/<eid>/teams/<tid>/reports/<kind>/check")
def report_check(eid, tid, kind):
    with session() as s:
        return ok(pt.report_check(s, ctx(s, eid), tid, kind))
