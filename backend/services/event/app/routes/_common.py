"""Shared route helpers. Every WEM path lives under /lms/v1/wem (the gateway
routes it to this service; /lms/v1/wem/public/* needs no sign-in)."""
from __future__ import annotations

from contextlib import contextmanager

from flask import Blueprint, Response, current_app, request
from pydantic import ValidationError

from lare_common.auth_context import current_identity
from lare_common.errors import BadRequest, NotFound

from ..core import build_ctx

P = "/lms/v1/wem"
bp = Blueprint("wem", __name__)


def db():
    return current_app.extensions["db"]


@contextmanager
def session():
    with db().session() as s:
        yield s


def ident():
    return current_identity()


def body() -> dict:
    return request.get_json(silent=True) or {}


def parse(model, payload=None):
    try:
        return model.model_validate(body() if payload is None else payload)
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


def ctx(s, event_id: str, *, need_role: bool = True):
    i = ident()
    c = build_ctx(s, event_id, i.user_id, i.roles, college_ids=i.college_ids)
    if need_role and not c.roles:
        raise NotFound("Event not found", code="EVENT_NOT_FOUND")   # don't reveal other colleges' events
    return c


def ctx_for(s, model, obj_id: str, attr: str = "event_id"):
    obj = s.get(model, obj_id)
    if obj is None:
        raise NotFound("Not found", code="NOT_FOUND")
    return ctx(s, getattr(obj, attr)), obj


def optional_identity():
    """Public routes: use the bearer token if one was sent, else anonymous."""
    if not (request.headers.get("Authorization") or request.headers.get("X-User-Id")):
        return None
    try:
        return current_identity()
    except Exception:  # noqa: BLE001
        return None


def file_response(data: bytes, filename: str, mime: str) -> Response:
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in filename)[:150]
    return Response(data, mimetype=mime, headers={
        "Content-Disposition": f'attachment; filename="{safe}"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store"})


def origin() -> str:
    from .. import clients
    return clients.APP_URL or request.headers.get("Origin") or request.host_url.rstrip("/")
