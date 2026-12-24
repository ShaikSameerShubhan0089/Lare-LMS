"""Privacy plumbing shared by the services (Digital Personal Data Protection Act, 2023).

* ``register_eraser`` adds the internal endpoint through which the auth service
  asks a service to erase a person's identifying data (an approved erasure
  request, or the retention job). Each service decides what "identifying"
  means for its own tables; records needed for a drive's or a college's
  integrity stay, keyed only by the now-anonymous user id.
* ``install_recruiter_scope`` limits a recruiter, on every LARE Hire service, to
  the drives they are assigned to and the candidates registered in those
  drives. LARE super admins and company admins are not limited.
"""
from __future__ import annotations

import logging
import time
from typing import Callable

from flask import current_app, request

from .errors import BadRequest, Forbidden, Unauthorized
from .internal import verify_service_token
from .responses import ok

log = logging.getLogger("lare-privacy")

ERASED_NAME = "Erased user"


def erased_email(user_id: str) -> str:
    return f"erased-{user_id or ''}@erased.invalid"


def _require_internal() -> dict:
    try:
        return verify_service_token(request.headers.get("X-Internal-Token", ""))
    except Exception as e:  # noqa: BLE001
        raise Unauthorized("invalid internal token") from e


def register_eraser(bp, path: str, erase: Callable) -> None:
    """``erase(session, user_id) -> dict`` runs in one transaction of the
    service's own database and returns counts of what it changed."""

    def _privacy_erase():
        _require_internal()
        uid = ((request.get_json(silent=True) or {}).get("user_id") or "").strip()
        if not uid:
            raise BadRequest("user_id required", code="user_id_required")
        with current_app.extensions["db"].session() as s:
            return ok(erase(s, uid) or {})

    bp.add_url_rule(path, endpoint="privacy_erase", view_func=_privacy_erase, methods=["POST"])


# ---------------------------------------------------------------- recruiters
UNLIMITED = ("super_admin", "company_admin")
_CACHE: dict[str, tuple[float, dict]] = {}
TTL = 20.0


def restricted(ident) -> bool:
    """A recruiter who is not also a LARE admin is limited to their drives."""
    return ident is not None and ident.has_role("recruiter") and not ident.has_role(*UNLIMITED)


def recruiter_scope(user_id: str, local: Callable | None = None) -> dict:
    """{"drives": set, "candidates": set} for a recruiter: the drives they are
    assigned to and the user ids of candidates registered in them. The drive
    service answers it locally; the other services ask it (cached ~20 s)."""
    hit = _CACHE.get(user_id)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    if local is not None:
        raw = local(user_id)
    else:
        from .service_client import ServiceClient
        try:
            resp = ServiceClient("lare-privacy", default_roles=["super_admin"], timeout=10).get(
                "drive-core", f"/drive/v1/internal/recruiter-scope/{user_id}")
            raw = (resp or {}).get("data") or {}
        except Exception:  # noqa: BLE001 — fail closed: no scope, nothing visible
            log.warning("recruiter scope lookup failed for %s", user_id, exc_info=True)
            raw = {}
    sc = {"drives": set(raw.get("drives") or []), "candidates": set(raw.get("candidates") or [])}
    _CACHE[user_id] = (time.time(), sc)
    return sc


def forget_scope(user_id: str | None = None) -> None:
    if user_id:
        _CACHE.pop(user_id, None)
    else:
        _CACHE.clear()


def install_recruiter_scope(bp, kinds: dict[str, object], *, local: Callable | None = None,
                            skip: Callable | None = None, adding: tuple[str, ...] = ()) -> None:
    """Before every request of ``bp``, check the ids a restricted recruiter
    names. ``kinds`` maps a path or query parameter to "drive", "candidate", or
    a function ``(session, value) -> (drive_id | None, candidate_id | None)``
    that resolves the service's own ids (an exam, a session, an interview…).
    An id that resolves to nothing the recruiter may see is refused.
    ``adding`` names endpoints that bring a new candidate into a drive (the
    path's drive is still checked; the body's candidate is not yet in it)."""
    from .auth_context import current_identity

    @bp.before_request
    def _recruiter_scope():
        if request.method == "OPTIONS" or "/internal/" in request.path:
            return None
        if skip is not None and skip():
            return None
        try:
            ident = current_identity()
        except Exception:  # noqa: BLE001 — unauthenticated routes decide for themselves
            return None
        if not restricted(ident):
            return None
        values = dict(request.view_args or {})
        body = request.get_json(silent=True) if request.is_json else None
        adds = request.endpoint and request.endpoint.rsplit(".", 1)[-1] in adding
        for k in kinds:
            if adds and kinds[k] == "candidate":
                continue
            v = request.args.get(k)
            if v is None and isinstance(body, dict):
                v = body.get(k)
            if isinstance(v, str) and v and k not in values:
                values[k] = v
        checks = []
        for key, value in values.items():
            kind = kinds.get(key)
            if not kind or value in (None, ""):
                continue
            if kind in ("drive", "candidate"):
                checks.append((kind, value, None))
            else:
                with current_app.extensions["db"].session() as s:
                    checks.append(("resolved", value, kind(s, value)))
        if not checks:
            return None

        def allowed(sc):
            for kind, value, res in checks:
                if kind == "drive" and value not in sc["drives"]:
                    return False
                if kind == "candidate" and value not in sc["candidates"]:
                    return False
                if kind == "resolved":
                    drive_id, cand = res
                    if not ((drive_id and drive_id in sc["drives"]) or (cand and cand in sc["candidates"])):
                        return False
            return True

        if allowed(recruiter_scope(ident.user_id, local)):
            return None
        forget_scope(ident.user_id)  # newly assigned or registered: look again once
        if allowed(recruiter_scope(ident.user_id, local)):
            return None
        raise Forbidden("This belongs to a drive you are not assigned to", code="drive_not_assigned")


def install_list_filter(bp, rules: dict[str, tuple[str, str | None]], *, local: Callable | None = None) -> None:
    """Trim list responses for a restricted recruiter. ``rules`` maps an
    endpoint name to ("drive", field) or ("candidate", field) for a list of
    dicts, or ("candidate_keys", None) for a dict keyed by candidate user id."""
    import json

    from .auth_context import current_identity

    @bp.after_request
    def _recruiter_lists(resp):
        rule = rules.get(request.endpoint or "")
        if not rule or resp.status_code != 200:
            return resp
        try:
            ident = current_identity()
        except Exception:  # noqa: BLE001
            return resp
        if not restricted(ident):
            return resp
        sc = recruiter_scope(ident.user_id, local)
        body = json.loads(resp.get_data() or b"{}")
        data = body.get("data")
        kind, field = rule
        if kind == "candidate_keys" and isinstance(data, dict):
            body["data"] = {k: v for k, v in data.items() if k in sc["candidates"]}
        elif isinstance(data, list):
            allowed = sc["drives"] if kind == "drive" else sc["candidates"]
            body["data"] = [x for x in data if isinstance(x, dict) and x.get(field) in allowed]
        resp.set_data(json.dumps(body))
        return resp


# ---------------------------------------------------------------- erasure helpers
def scrub(s, model, where, values: dict) -> int:
    """Overwrite identifying columns of the rows matching ``where``."""
    from sqlalchemy import select
    n = 0
    for row in s.execute(select(model).where(where)).scalars():
        for k, v in values.items():
            setattr(row, k, v(row) if callable(v) else v)
        n += 1
    return n


def drop(s, model, where) -> int:
    from sqlalchemy import select
    n = 0
    for row in s.execute(select(model).where(where)).scalars():
        s.delete(row)
        n += 1
    return n
