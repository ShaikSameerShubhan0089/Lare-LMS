"""In-process service registry (the monolith).

When the monolith loads several services into one process it registers each
Flask app here under its internal key (the keys of ``internal.SERVICE_URLS``).
The Gateway and ``ServiceClient`` then call a registered service directly,
through WSGI, instead of making an HTTP request to another port. Services that
are not registered (e.g. the sandboxed code runner, which stays a separate
process) are still reached over HTTP, unchanged.

Errors are raised as ``urllib.error.HTTPError`` exactly as the HTTP path does,
so callers that inspect status codes behave the same in both modes.
"""
from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message

_APPS: dict = {}


def register(key: str, app) -> None:
    _APPS[key] = app


def get(key: str):
    return _APPS.get(key)


def registered() -> list[str]:
    return sorted(_APPS)


def call(key: str, method: str, path: str, payload: dict | None,
         headers: dict) -> dict | None:
    """Invoke a registered service in-process; mirrors ServiceClient._request."""
    app = _APPS[key]
    client = app.test_client()
    resp = client.open(path, method=method, headers=headers,
                       data=json.dumps(payload) if payload is not None else None)
    body = resp.get_data()
    if resp.status_code >= 400:
        hdrs = Message()
        for k, v in resp.headers.items():
            hdrs[k] = v
        raise urllib.error.HTTPError(f"inproc://{key}{path}", resp.status_code,
                                     resp.status, hdrs, io.BytesIO(body))
    return json.loads(body) if body else None
