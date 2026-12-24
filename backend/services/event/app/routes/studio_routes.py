"""Design studio: college letterhead and logo, photo library, posters.
Every route checks that the caller works at (or for) that college."""
from __future__ import annotations

from flask import request

from lare_common.errors import BadRequest
from lare_common.responses import ok

from .. import studio
from ._common import P, body, bp, file_response, ident, session


def _who():
    i = ident()
    return i.user_id, i.roles, i.college_ids


def _dict() -> dict:
    d = body()
    if not isinstance(d, dict):
        raise BadRequest("Send a JSON object", code="BAD_BODY")
    return d


@bp.get(P + "/studio")
def studio_home():
    with session() as s:
        return ok({**studio.colleges(s, *_who()), **studio.catalogue()})


@bp.get(P + "/studio/colleges/<cid>/brand")
def studio_brand(cid):
    with session() as s:
        return ok(studio.get_brand(s, *_who(), cid))


@bp.put(P + "/studio/colleges/<cid>/brand")
def studio_brand_save(cid):
    data = _dict()
    with session() as s:
        return ok(studio.save_brand(s, *_who(), cid, data))


@bp.get(P + "/studio/colleges/<cid>/assets")
def studio_assets(cid):
    with session() as s:
        return ok(studio.list_assets(s, *_who(), cid))


@bp.post(P + "/studio/colleges/<cid>/assets")
def studio_asset_add(cid):
    data = _dict()
    with session() as s:
        return ok(studio.add_asset(s, *_who(), cid, data), status=201)


@bp.get(P + "/studio/assets/<aid>")
def studio_asset(aid):
    with session() as s:
        return ok(studio.get_asset(s, *_who(), aid))


@bp.delete(P + "/studio/assets/<aid>")
def studio_asset_delete(aid):
    with session() as s:
        studio.delete_asset(s, *_who(), aid)
        return ok({"deleted": True})


@bp.get(P + "/studio/colleges/<cid>/posters")
def studio_posters(cid):
    with session() as s:
        return ok(studio.list_posters(s, *_who(), cid, request.args.get("event_id")))


@bp.post(P + "/studio/colleges/<cid>/posters")
def studio_poster_create(cid):
    data = _dict()
    with session() as s:
        return ok(studio.create_poster(s, *_who(), cid, data), status=201)


@bp.post(P + "/studio/colleges/<cid>/design")
def studio_design(cid):
    """A ready layout (built-in style, or the AI) to open in the editor; nothing is saved."""
    data = _dict()
    with session() as s:
        return ok(studio.design(s, *_who(), cid, data))


@bp.get(P + "/studio/posters/<pid>")
def studio_poster(pid):
    with session() as s:
        return ok(studio.get_poster(s, *_who(), pid))


@bp.put(P + "/studio/posters/<pid>")
def studio_poster_save(pid):
    data = _dict()
    with session() as s:
        return ok(studio.update_poster(s, *_who(), pid, data))


@bp.delete(P + "/studio/posters/<pid>")
def studio_poster_delete(pid):
    with session() as s:
        studio.delete_poster(s, *_who(), pid)
        return ok({"deleted": True})


@bp.post(P + "/studio/posters/<pid>/copy")
def studio_poster_copy(pid):
    with session() as s:
        return ok(studio.copy_poster(s, *_who(), pid), status=201)


@bp.get(P + "/studio/qr")
def studio_qr():
    ident()
    return ok(studio.qr_matrix(request.args.get("text", "")))


@bp.post(P + "/studio/colleges/<cid>/pdf")
def studio_pdf(cid):
    data = _dict()
    with session() as s:
        pdf, name = studio.poster_pdf(s, *_who(), cid, data)
    return file_response(pdf, name, "application/pdf")
