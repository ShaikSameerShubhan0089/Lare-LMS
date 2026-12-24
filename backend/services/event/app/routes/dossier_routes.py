"""The IQAC workshop file (dossier) for an event."""
from __future__ import annotations

from lare_common.errors import BadRequest
from lare_common.responses import ok

from .. import dossier
from flask import request

from ..schemas import VerifyIn
from ._common import P, body, bp, ctx, file_response, ident, parse, session


@bp.get(P + "/events/<eid>/dossier")
def get_dossier(eid):
    with session() as s:
        return ok(dossier.get(s, ctx(s, eid)))


@bp.put(P + "/events/<eid>/dossier")
def save_dossier(eid):
    data = body()
    if not isinstance(data, dict):
        raise BadRequest("Send the parts to save", code="BAD_BODY")
    with session() as s:
        return ok(dossier.save(s, ctx(s, eid), data))


@bp.get(P + "/events/<eid>/dossier.pdf")
def dossier_pdf(eid):
    with session() as s:
        data, name = dossier.build_pdf(s, ctx(s, eid))
    return file_response(data, name, "application/pdf")


@bp.get(P + "/events/<eid>/dossier.docx")
def dossier_docx(eid):
    with session() as s:
        data, name = dossier.build_docx(s, ctx(s, eid))
    return file_response(data, name, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@bp.post(P + "/events/<eid>/dossier/verify")
def verify_dossier(eid):
    data = parse(VerifyIn)
    with session() as s:
        return ok(dossier.verify(s, ctx(s, eid), data.verified, data.note))


@bp.get(P + "/colleges/<college_id>/activity-files")
def activity_register(college_id):
    """The IQAC's register of every activity of the college and its file."""
    i = ident()
    with session() as s:
        return ok(dossier.register(s, i.user_id, i.roles, i.college_ids, college_id,
                                   request.args.get("from"), request.args.get("to")))
