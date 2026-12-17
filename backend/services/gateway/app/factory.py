"""API Gateway app: verify identity, strip spoofed headers, inject trusted
context, rate-limit, and reverse-proxy to the resolved upstream service."""
from __future__ import annotations

import io
import json

import jwt
import requests
from flask import Flask, g, jsonify, request
from flask_cors import CORS

from lare_common import inproc
from lare_common.config import assert_production_safe
from lare_common.errors import register_error_handlers
from lare_common.responses import error_payload
from lare_common.security import decode_token

from .config import GatewayConfig
from .proxy import forward, forward_inproc
from .ratelimit import RateLimiter
from .routing import Router


def build_app() -> Flask:
    cfg = GatewayConfig()
    assert_production_safe(cfg)
    app = Flask(cfg.SERVICE_NAME)
    app.config["LARE"] = cfg
    CORS(app, origins=cfg.CORS_ORIGINS, supports_credentials=True)
    register_error_handlers(app)

    router = Router(cfg)
    limiter = RateLimiter()

    def _client_ip() -> str:
        # X-Real-IP is overwritten by our nginx with the connecting address, so a
        # client cannot choose it. X-Forwarded-For is client-appendable and must
        # never key the limiter (rotating it would bypass login rate limits).
        return request.headers.get("X-Real-IP") or request.remote_addr or "?"

    def _peek_json():
        """Parse a small anonymous JSON body WITHOUT consuming it: the proxy
        streams wsgi.input on to the service, so put an unread copy back."""
        if not request.is_json or (request.content_length or 0) > 65536:
            return None
        raw = request.get_data(cache=True)
        request.environ["wsgi.input"] = io.BytesIO(raw)
        request.environ["CONTENT_LENGTH"] = str(len(raw))
        try:
            return json.loads(raw or b"null")
        except ValueError:
            return None

    def _client_keys() -> list[tuple[str, int]]:
        """(key, limit-per-minute) pairs that must ALL allow the request.

        Signed-in traffic is limited per user. Anonymous traffic (sign-in,
        walk-in registration, codes) is limited per IP + the email it names:
        a campus drive puts hundreds of students behind ONE public IP, so a
        plain per-IP limit would lock a whole college out at sign-in. A much
        higher per-IP ceiling still caps a single abusive source, and password
        / code guessing stays capped per account by Auth itself.
        """
        ident = getattr(g, "identity_claims", None)
        if ident:
            return [(f"user:{ident['sub']}", 0)]  # 0 = use the route's limit
        ip = _client_ip()
        keys = [(f"ip:{ip}", cfg.PUBLIC_IP_LIMIT_PER_MIN)]
        body = _peek_json()
        who = ""
        if isinstance(body, dict):
            who = str(body.get("email") or body.get("student_id") or "").strip().lower()[:254]
        if who:
            keys.append((f"ipwho:{ip}:{who}", 0))
        else:
            keys.append((f"ipanon:{ip}", 0))
        return keys

    @app.get("/health")
    def health():
        return jsonify({"service": cfg.SERVICE_NAME, "status": "ok"})

    @app.get("/ready")
    def ready():
        # Aggregate upstream readiness. Internal only: it fans out to every
        # service, so a public caller could use it to tie up gateway threads and
        # map the internal topology. Requires an east-west service token.
        from lare_common.internal import verify_service_token
        try:
            verify_service_token(request.headers.get("X-Internal-Token", ""))
        except Exception:  # noqa: BLE001
            return jsonify(error_payload("route_not_found", "Unknown route")), 404
        results = {}
        for key, base in cfg.UPSTREAMS.items():
            if inproc.get(key) is not None:  # loaded in this process
                results[key] = True
                continue
            try:
                r = requests.get(base.rstrip("/") + "/health", timeout=1.5)
                results[key] = r.ok
            except requests.RequestException:
                results[key] = False
        return jsonify({"service": cfg.SERVICE_NAME, "upstreams": results})

    @app.route("/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
    def gateway(path: str):
        full = "/" + path

        # Resolve upstream first (unknown route -> 404 without leaking topology).
        upstream_key = router.resolve_key(full)
        upstream = router.resolve(full)
        if upstream is None:
            return jsonify(error_payload("route_not_found", "Unknown route")), 404

        # Rate limit (exam paths get a higher ceiling).
        limit = cfg.EXAM_RATE_LIMIT_PER_MIN if "/exam" in full else cfg.RATE_LIMIT_PER_MIN

        injected: dict[str, str] = {}
        if not router.is_public(full):
            # Verify the access token (offline). Dev = HS256; prod = RS256/JWKS.
            auth = request.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                return jsonify(error_payload("unauthorized", "Authentication required")), 401
            try:
                claims = decode_token(
                    auth[7:],
                    alg=cfg.JWT_ALG,
                    verify_key=cfg.verify_key,
                    issuer=cfg.JWT_ISSUER,
                    audience=cfg.JWT_AUDIENCE,
                )
            except Exception:  # noqa: BLE001
                return jsonify(error_payload("unauthorized", "Invalid or expired token")), 401
            if claims.get("type") != "access":
                return jsonify(error_payload("unauthorized", "Not an access token")), 401

            # Product isolation: a LARE Learn session may reach only /lms/* (+ the
            # shared platform routes); a LARE Hire session only /drive/*. The two
            # are separate accounts, so a token minted for one product must not act
            # in the other. Tokens issued before this rollout have no product claim
            # — those are allowed through (they age out as users re-log in).
            needed_product = ("learn" if full.startswith("/lms/")
                              else "hire" if full.startswith("/drive/") else None)
            token_product = claims.get("product")
            if needed_product and token_product and token_product != needed_product:
                return jsonify(error_payload(
                    "wrong_product",
                    "This account cannot access the other product")), 403

            g.identity_claims = claims
            injected = {
                "X-User-Id": claims["sub"],
                "X-Roles": ",".join(claims.get("roles", [])),
                "X-Permissions": ",".join(claims.get("permissions", [])),
                "X-Scope-Level": claims.get("scope_level", "self"),
                "X-Branch-Ids": ",".join(claims.get("branch_ids", [])),
                "X-Cohort-Ids": ",".join(claims.get("cohort_ids", [])),
                "X-Tenant-Id": claims.get("tenant_id", "lare"),
                "X-College-Ids": ",".join(claims.get("college_ids", [])),
                "X-Product": token_product or "",
            }

            # LMS Access Gate — a student must have validated their class Access
            # ID this session (a short-lived grant) to reach the learning
            # environment. Staff/admins are exempt; the access endpoints (where
            # the code is validated) are exempt so the gate can be passed.
            roles = claims.get("roles", [])
            if ("student" in roles and full.startswith("/lms/v1/")
                    and not full.startswith("/lms/v1/access")
                    and not full.startswith("/lms/v1/wem")):   # events have their own enrolment
                grant = request.headers.get("X-Access-Grant", "")
                cohort_id = ""
                valid = False
                if grant:
                    try:
                        gclaims = jwt.decode(grant, cfg.access_grant_secret, algorithms=["HS256"])
                        if (gclaims.get("scope") == "lms_access"
                                and gclaims.get("sub") == claims.get("sub")):
                            valid = True
                            cohort_id = gclaims.get("cohort_id", "")
                    except Exception:  # noqa: BLE001 — invalid/expired grant
                        valid = False
                if not valid:
                    return jsonify(error_payload(
                        "access_gate_required",
                        "Enter your class Access ID to continue")), 403
                injected["X-Cohort-Id"] = cohort_id

            # Drive Access Gate — a candidate must present a valid Drive Access ID
            # this session to reach a recruitment drive. Recruiters/admins are
            # exempt; the access endpoints and public attend flow are exempt.
            if ("student" in roles and full.startswith("/drive/v1/")
                    and not full.startswith("/drive/v1/access")
                    and not full.startswith("/drive/v1/attend")):
                grant = request.headers.get("X-Access-Grant", "")
                drive_id = ""
                valid = False
                if grant:
                    try:
                        gclaims = jwt.decode(grant, cfg.access_grant_secret, algorithms=["HS256"])
                        if (gclaims.get("scope") == "drive_access"
                                and gclaims.get("sub") == claims.get("sub")):
                            valid = True
                            drive_id = gclaims.get("drive_id", "")
                    except Exception:  # noqa: BLE001
                        valid = False
                if not valid:
                    return jsonify(error_payload(
                        "access_gate_required",
                        "Enter your Drive Access ID to continue")), 403
                injected["X-Drive-Id"] = drive_id

        if not all(limiter.allow(key, cap or limit) for key, cap in _client_keys()):
            return jsonify(error_payload("rate_limited", "Too many requests")), 429

        # Always attach a request id for tracing.
        rid = request.headers.get("X-Request-Id") or g.get("request_id", "")
        if rid:
            injected["X-Request-Id"] = rid

        timeout = cfg.PROXY_TIMEOUT
        if any(full.startswith(p) for p in cfg.SLOW_ROUTES):
            timeout = cfg.SLOW_TIMEOUT
        local_app = inproc.get(upstream_key)
        if local_app is not None:  # monolith: the service lives in this process
            return forward_inproc(local_app, full, injected=injected)
        try:
            return forward(upstream, full, injected=injected, timeout=timeout)
        except requests.Timeout:
            return jsonify(error_payload("upstream_timeout", "Upstream timed out")), 504
        except requests.ConnectionError:
            return jsonify(error_payload("upstream_unavailable", "Service unavailable")), 503

    @app.after_request
    def _hdrs(resp):
        resp.headers["X-Service"] = cfg.SERVICE_NAME
        return resp

    return app
