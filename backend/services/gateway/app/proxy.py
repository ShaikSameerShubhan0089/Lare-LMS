"""Reverse-proxy engine: forwards a verified request to the resolved upstream."""
from __future__ import annotations

import requests
import requests.adapters
from flask import Response, request

from lare_common.internal import mint_service_token

# Hop-by-hop headers must not be forwarded (RFC 7230).
HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "content-length", "host",
}


# Headers only the platform itself may set. Anything a client sends with one of
# these prefixes is dropped before forwarding:
#   identity     x-user-*, x-roles, x-tenant-*, x-college-*,
#                x-permissions, x-scope-*, x-branch-*
#   access gate  x-product, x-cohort-*, x-drive-*  (set only from a verified grant)
#   east-west    x-internal-token  (service-to-service trust anchor)
TRUSTED_PREFIXES = (
    "x-user", "x-roles", "x-tenant", "x-college",
    "x-product", "x-cohort", "x-drive",
    "x-permissions", "x-scope", "x-branch",
    "x-internal",
)

# One pooled session for every upstream call: keeps TCP connections to the
# services alive instead of opening a new one per proxied request.
_session = requests.Session()
_session.mount("http://", requests.adapters.HTTPAdapter(pool_connections=64, pool_maxsize=64))


def forward(upstream_base: str, path: str, *, injected: dict, timeout: int) -> Response:
    url = upstream_base.rstrip("/") + path

    # Build outbound headers: drop hop-by-hop + any client-sent trusted header,
    # then add the ones the gateway itself verified.
    out_headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in HOP_BY_HOP and not k.lower().startswith(TRUSTED_PREFIXES)
    }
    out_headers.update(injected)
    # Network hop (e.g. to the code runner on its own servers): prove the
    # request came through the gateway. Runners started with
    # REQUIRE_INTERNAL_TOKEN=1 refuse anything without it.
    out_headers["X-Internal-Token"] = mint_service_token("gateway")

    upstream = _session.request(
        method=request.method,
        url=url,
        params=request.args,
        data=request.get_data(),
        headers=out_headers,
        cookies=request.cookies,
        stream=True,          # stream to support SSE / large bodies
        timeout=timeout,
        allow_redirects=False,
    )

    resp_headers = [
        (k, v) for k, v in upstream.raw.headers.items()
        if k.lower() not in HOP_BY_HOP
    ]

    return Response(
        upstream.iter_content(chunk_size=8192),
        status=upstream.status_code,
        headers=resp_headers,
        content_type=upstream.headers.get("Content-Type"),
    )


def forward_inproc(target_app, path: str, *, injected: dict) -> Response:
    """Hand the request to a service loaded in this process (the monolith).

    Same contract as ``forward``: client-sent trusted headers are dropped and the
    verified ones injected, but the request goes straight to the service's WSGI
    app: no extra TCP hop, no buffering of the body (streamed from wsgi.input),
    and streaming responses (SSE) pass through as they are produced."""
    env = {k: v for k, v in request.environ.items()
           if not (k.startswith("HTTP_")
                   and k[5:].replace("_", "-").lower().startswith(TRUSTED_PREFIXES))
           and not k.startswith("werkzeug.")}
    for k, v in injected.items():
        env["HTTP_" + k.upper().replace("-", "_")] = v
    env["SCRIPT_NAME"] = ""
    env["PATH_INFO"] = path
    return Response.from_app(target_app, env, buffered=False)
