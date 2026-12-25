"""Colleges without an MOU where LARE runs workshops (outreach.py)."""
from __future__ import annotations

from lare_common.responses import created, ok

from .. import outreach
from ..schemas import OutreachCollegeIn, OutreachCollegePatch, OutreachConvertIn
from ._common import P, bp, ident, parse, session


@bp.get(P + "/outreach/me")
def outreach_me():
    i = ident()
    with session() as s:
        return ok(outreach.me(s, i.user_id, i.roles, i.college_ids))


@bp.get(P + "/outreach/colleges")
def outreach_colleges():
    i = ident()
    with session() as s:
        return ok(outreach.list_colleges(s, i.user_id, i.roles, i.college_ids))


@bp.post(P + "/outreach/colleges")
def outreach_create():
    i = ident()
    data = parse(OutreachCollegeIn)
    with session() as s:
        return created(outreach.create_college(s, i.user_id, i.roles, data))


@bp.get(P + "/outreach/colleges/<cid>")
def outreach_get(cid):
    i = ident()
    with session() as s:
        return ok(outreach.get_college(s, i.user_id, i.roles, i.college_ids, cid))


@bp.patch(P + "/outreach/colleges/<cid>")
def outreach_update(cid):
    i = ident()
    data = parse(OutreachCollegePatch)
    with session() as s:
        return ok(outreach.update_college(s, i.user_id, i.roles, cid, data))


@bp.post(P + "/outreach/colleges/<cid>/convert")
def outreach_convert(cid):
    """The MOU is signed (super admin)."""
    i = ident()
    data = parse(OutreachConvertIn)
    with session() as s:
        return ok(outreach.convert(s, i.user_id, i.roles, cid, data.mou_ref))
