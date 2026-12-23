"""The IQAC workshop file (dossier) for an event."""
from __future__ import annotations

from lare_common.errors import BadRequest
from lare_common.responses import ok

from .. import dossier
from ._common import P, body, bp, ctx, file_response, session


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
