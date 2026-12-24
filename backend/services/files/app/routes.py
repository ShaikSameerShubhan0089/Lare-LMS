"""HTTP layer for the File & Storage Service.

Upload/download endpoints are authenticated by the signed token itself (the
pre-signed URL model), so they don't require a platform JWT."""
from __future__ import annotations

from urllib.parse import quote

from flask import Blueprint, Response, current_app, request
from pydantic import ValidationError

from lare_common.auth_context import current_identity
from lare_common.errors import BadRequest
from lare_common.responses import created, ok

from .schemas import UploadUrlIn
from .service import FilesService

bp = Blueprint("files", __name__)


def _svc() -> FilesService:
    return current_app.extensions["svc"]


def _db():
    return current_app.extensions["db"]


def _parse(model, payload):
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


@bp.post("/files/v1/upload-url")
def upload_url():
    ident = current_identity()
    data = _parse(UploadUrlIn, request.get_json(silent=True))
    with _db().session() as s:
        return created(_svc().create_upload_url(s, ident.user_id, data))


# Token-authenticated (pre-signed) — no platform JWT required.
@bp.put("/files/v1/upload/<token>")
def upload(token):
    with _db().session() as s:
        return ok(_svc().store_upload(s, token, request.get_data()))


@bp.post("/files/v1/<file_id>/complete")
def complete(file_id):
    ident = current_identity()
    with _db().session() as s:
        return ok(_svc().complete(s, ident.user_id, file_id))


@bp.get("/files/v1/<file_id>/download-url")
def download_url(file_id):
    ident = current_identity()
    with _db().session() as s:
        return ok(_svc().create_download_url(s, ident, file_id))


# Only these types are shown in the browser; every other upload is downloaded,
# never rendered on the site's own origin (an uploaded HTML or SVG page would
# run its scripts as whoever opened the link).
INLINE_MIME = {"application/pdf", "image/png", "image/jpeg"}


# Token-authenticated (pre-signed) — no platform JWT required.
@bp.get("/files/v1/download/<token>")
def download(token):
    with _db().session() as s:
        data, mime, filename = _svc().read_download(s, token)
    inline = (mime or "").lower() in INLINE_MIME
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    # Anything not shown inline is downloaded and, if a browser renders it all
    # the same, runs in a sandbox with no script. PDFs get no policy: browsers
    # refuse to show a PDF under one, and their viewer runs apart from the site.
    if not inline:
        headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
    elif mime != "application/pdf":
        headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self'"
    # Quoted ASCII fallback + RFC 5987 UTF-8 form; never raw user input in a
    # header (quotes / CR-LF could break or inject header fields).
    name = filename or "download"
    ascii_name = "".join(c if c.isascii() and c.isprintable() and c not in '"\\' else "_"
                         for c in name)[:150] or "download"
    headers["Content-Disposition"] = (
        f'{"inline" if inline else "attachment"}; filename="{ascii_name}"; '
        f"filename*=UTF-8''{quote(name[:150])}")
    return Response(data, mimetype=mime if inline else "application/octet-stream", headers=headers)


@bp.get("/files/v1/<file_id>/meta")
def meta(file_id):
    ident = current_identity()
    with _db().session() as s:
        return ok(_svc().meta(s, ident, file_id))


@bp.delete("/files/v1/<file_id>")
def delete(file_id):
    ident = current_identity()
    with _db().session() as s:
        return ok(_svc().delete(s, ident.user_id, file_id))


# DPDP erasure: the auth service asks this service to erase a person's identifying data.
from lare_common.privacy import register_eraser as _register_eraser  # noqa: E402

from . import privacy_erase as _privacy_erase  # noqa: E402

_register_eraser(bp, "/internal/privacy/erase", _privacy_erase.erase)
