"""HTTP layer for the Auth Service."""
from __future__ import annotations

import logging

from flask import Blueprint, current_app, request
from pydantic import ValidationError
from sqlalchemy import select

from lare_common.auth_context import current_identity, require_permission, require_roles
from lare_common.errors import BadRequest, NotFound, Unauthorized
from lare_common.internal import verify_service_token
from lare_common.responses import created, ok

from .models import User
from .schemas import (
    AdminUserCreateIn, AssignRoleIn, EmailVerifyIn, LoginIn, OtpRequestIn,
    OtpVerifyIn, PasswordForgotIn, PasswordResetIn, RefreshIn, RegisterIn,
    RoleCloneIn, RoleCreateIn, RoleUpdateIn, TeachingIn,
)
from .service import AuthService

bp = Blueprint("auth", __name__)


def _svc() -> AuthService:
    return current_app.extensions["auth_service"]


def _db():
    return current_app.extensions["db"]


def _parse(model, payload):
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        raise BadRequest("Validation failed", code="validation_error",
                         details=e.errors(include_url=False)) from e


# Public JWKS for RS256 verification (prod). Empty key set under dev HS256.
@bp.get("/.well-known/jwks.json")
def jwks():
    from lare_common.security import public_jwks
    cfg = current_app.config["LARE"]
    keys = public_jwks(cfg.JWT_PUBLIC_KEY) if cfg.JWT_ALG.startswith("RS") else {"keys": []}
    from flask import jsonify
    return jsonify(keys)


@bp.post("/register")
def register():
    data = _parse(RegisterIn, request.get_json(silent=True))
    with _db().session() as s:
        user = _svc().register(s, data.email, data.password, data.full_name, data.product)
        # Self-registration on a campus platform defaults to the student role.
        _svc().assign_role(s, user.id, "student", None)
        # Issue an email-verification token (delivered via Notification in prod).
        verify_token = _svc().request_email_verification(s, user.id)
        s.flush()
        out = _svc().user_out(s, user)
    _deliver("email_verify", data.email, verify_token)
    resp = {**out}
    if current_app.config["LARE"].DEBUG:
        resp["dev_email_verify_token"] = verify_token
    return created(resp)


def _audit(action: str, entity_type: str, entity_id: str | None, **meta) -> None:
    """Emit an administrative action to the bus; the audit service appends it to
    the tamper-evident log, attributed to the acting admin. Never blocks the
    request — a missing bus (e.g. in tests) is a silent no-op."""
    try:
        bus = current_app.extensions.get("bus")
        if not bus:
            return
        actor = current_identity().user_id
        bus.publish(action, {
            "actor_id": actor, "actor_type": "user",
            "entity_type": entity_type, "entity_id": entity_id, **meta,
        })
    except Exception:  # noqa: BLE001
        pass


def _deliver(purpose: str, to: str, secret: str) -> None:
    """Best-effort out-of-band delivery of a secret via the Notification service.
    Never blocks auth; in dev the token is also returned in the response."""
    try:
        from lare_common.service_client import ServiceClient
        # /notify/v1/send is guarded by require_roles(SENDERS); present a sender
        # role so this platform-initiated security email isn't rejected (403).
        ServiceClient("auth").post("lare-notify", "/notify/v1/send", {
            "user_id": to, "template_key": purpose, "channel": "email",
            "variables": {"email": to, "code": secret, "token": secret},
        }, roles=["super_admin"])
    except Exception:  # noqa: BLE001
        pass


def _notify(user_id: str, template_key: str, variables: dict) -> None:
    """Best-effort platform email to a person (never blocks the request)."""
    try:
        from lare_common.service_client import ServiceClient
        ServiceClient("auth").post("lare-notify", "/notify/v1/send", {
            "user_id": user_id, "template_key": template_key, "channel": "email",
            "variables": variables,
        }, roles=["super_admin"])
    except Exception:  # noqa: BLE001
        logging.getLogger("lare-auth").warning("could not send %s to %s", template_key, user_id, exc_info=True)


# ---- OTP (passwordless / step-up) ----
def _require_service_token() -> None:
    # Internal-only endpoints: authenticated by the east-west service token. The
    # Gateway strips X-Internal-Token on public ingress, so it cannot be supplied
    # from outside.
    try:
        verify_service_token(request.headers.get("X-Internal-Token", ""))
    except Exception as e:  # noqa: BLE001
        raise Unauthorized("invalid internal token") from e


def _require_drive_candidate_service() -> None:
    # Walk-in drive sign-in endpoints: only the drive candidate service, which
    # has checked the Student ID / phone number, may ask.
    _require_service_token()
    claims = verify_service_token(request.headers.get("X-Internal-Token", ""))
    if claims.get("svc") not in ("drive-candidate", "candidate"):
        raise Unauthorized("not allowed for this service")


@bp.post("/internal/drive-register")
def drive_register():
    # Walk-in registration without an emailed code (new email only).
    _require_drive_candidate_service()
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip()
    if not email:
        raise BadRequest("email required", code="email_required")
    with _db().session() as s:
        return ok(_svc().drive_register(s, email, body.get("full_name")))


@bp.post("/internal/drive-session")
def drive_session():
    # Session for a walk-in the candidate service has verified (Student ID/phone).
    _require_drive_candidate_service()
    body = request.get_json(silent=True) or {}
    user_id = (body.get("user_id") or "").strip()
    if not user_id:
        raise BadRequest("user_id required", code="user_id_required")
    with _db().session() as s:
        out = _svc().drive_session(s, user_id, body.get("code"))
    if out.get("code_required"):
        # Delivered by email; never returned to the caller outside DEBUG.
        raw, email = out.pop("_code"), out.pop("email")
        _deliver("otp", email, raw)
        if current_app.config["LARE"].DEBUG:
            out["dev_code"] = raw
    return ok(out)


@bp.post("/internal/student-session")
def event_student_session():
    # Workshop & Event Management: the event service has verified the student's
    # roll-number claim code; sign that student in. Only lms-event may ask.
    _require_service_token()
    claims = verify_service_token(request.headers.get("X-Internal-Token", ""))
    if claims.get("svc") not in ("lms-event", "event"):
        raise Unauthorized("not allowed for this service")
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip()
    if "@" not in email:
        raise BadRequest("email required", code="email_required")
    with _db().session() as s:
        return ok(_svc().event_student_session(s, email, body.get("full_name")))


@bp.post("/google")
def google_login():
    body = request.get_json(silent=True) or {}
    cred = body.get("credential")
    if not isinstance(cred, str) or len(cred) < 20:
        raise BadRequest("credential required", code="credential_required")
    if (body.get("product") or "learn") != "learn":
        raise BadRequest("Google sign-in is for LARE Learn", code="wrong_product")
    with _db().session() as s:
        return ok(_svc().google_login(s, cred, body.get("device")))


@bp.post("/otp/request")
def otp_request():
    data = _parse(OtpRequestIn, request.get_json(silent=True))
    with _db().session() as s:
        code = _svc().request_otp(s, data.email, data.product)
    if code:
        _deliver("otp", data.email, code)
    resp = {"sent": True}  # uniform response (no user enumeration)
    if code and current_app.config["LARE"].DEBUG:
        resp["dev_code"] = code
    return ok(resp)


@bp.post("/otp/verify")
def otp_verify():
    data = _parse(OtpVerifyIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().verify_otp(s, data.email, data.code, data.device, data.product))


# ---- password reset ----
@bp.post("/password/forgot")
def password_forgot():
    data = _parse(PasswordForgotIn, request.get_json(silent=True))
    with _db().session() as s:
        token = _svc().request_password_reset(s, data.email, data.product)
    if token:
        _deliver("password_reset", data.email, token)
    resp = {"sent": True}
    if token and current_app.config["LARE"].DEBUG:
        resp["dev_reset_token"] = token
    return ok(resp)


@bp.post("/password/reset")
def password_reset():
    data = _parse(PasswordResetIn, request.get_json(silent=True))
    with _db().session() as s:
        _svc().reset_password(s, data.token, data.new_password)
    return ok({"reset": True})


# ---- email verification ----
@bp.post("/email/verify/request")
def email_verify_request():
    ident = current_identity()
    with _db().session() as s:
        token = _svc().request_email_verification(s, ident.user_id)
    resp = {"sent": True}
    if current_app.config["LARE"].DEBUG:
        resp["dev_email_verify_token"] = token
    return ok(resp)


@bp.post("/email/confirm")
def email_confirm():
    data = _parse(EmailVerifyIn, request.get_json(silent=True))
    with _db().session() as s:
        return ok(_svc().verify_email(s, data.token))


@bp.post("/login")
def login():
    data = _parse(LoginIn, request.get_json(silent=True))
    with _db().session() as s:
        tokens = _svc().login(s, data.email, data.password, data.device, data.product)
    return ok(tokens)


@bp.post("/refresh")
def refresh():
    data = _parse(RefreshIn, request.get_json(silent=True))
    with _db().session() as s:
        tokens = _svc().refresh(s, data.refresh_token)
    return ok(tokens)


@bp.post("/logout")
def logout():
    data = _parse(RefreshIn, request.get_json(silent=True))
    with _db().session() as s:
        _svc().logout(s, data.refresh_token)
    return ok({"logged_out": True})


@bp.get("/flags")
def flags():
    # Feature flags (req #30) for the caller's tenant — drives conditional UI.
    from lare_common.platform import all_flags
    ident = current_identity()
    return ok(all_flags(ident.tenant_id))


@bp.get("/me")
def me():
    ident = current_identity()
    with _db().session() as s:
        user = s.get(User, ident.user_id)
        if not user:
            raise NotFound("User not found", code="user_not_found")
        if user.erased_at:  # an access token issued before erasure: end the session
            raise Unauthorized("This account was erased", code="account_erased")
        # Include effective permissions + scope so the SPA can drive conditional
        # UI (which is cosmetic — the backend still enforces every action).
        return ok(_svc().user_out(s, user, with_permissions=True))


# ---- RBAC administration (granular-permission gated) ----
@bp.post("/roles/assign")
@require_permission("auth.role.assign", "auth.staff.manage")
def assign_role():
    data = _parse(AssignRoleIn, request.get_json(silent=True))
    actor = current_identity()
    with _db().session() as s:
        _svc().check_can_grant(s, actor, data.role, data.college_id, data.branch_id)
        _svc().check_can_manage_user(s, actor, data.user_id)
        _svc().assign_role(s, data.user_id, data.role, data.college_id,
                           data.branch_id, data.cohort_id)
    _audit("admin.role.assigned", "user", data.user_id, role=data.role,
           college_id=data.college_id, branch_id=data.branch_id, cohort_id=data.cohort_id)
    return ok({"assigned": True})


@bp.post("/roles/unassign")
@require_permission("auth.role.assign", "auth.staff.manage")
def unassign_role():
    data = _parse(AssignRoleIn, request.get_json(silent=True))
    actor = current_identity()
    with _db().session() as s:
        _svc().check_can_grant(s, actor, data.role, data.college_id, data.branch_id)
        _svc().check_can_manage_user(s, actor, data.user_id)
        _svc().remove_role(s, data.user_id, data.role, data.college_id)
    _audit("admin.role.unassigned", "user", data.user_id, role=data.role,
           college_id=data.college_id)
    return ok({"unassigned": True})


@bp.get("/permissions")
@require_permission("auth.role.manage", "auth.role.assign")
def list_permissions():
    with _db().session() as s:
        return ok(_svc().list_permissions(s))


@bp.get("/roles/grantable")
@require_permission("auth.role.manage", "auth.role.assign", "auth.staff.manage")
def grantable_roles():
    """The roles the caller may create under them (the role ladder)."""
    with _db().session() as s:
        names = set(_svc().grantable_roles(s, current_identity()))
        return ok([r for r in _svc().list_roles(s) if r["name"] in names])


# ---- Teaching assignments: who teaches which class, and the class in-charge ----
_TEACH_VIEW = ("super_admin", "company_admin", "principal", "dean", "college_admin",
               "hod", "faculty", "tpo")


@bp.get("/teaching")
@require_roles(*_TEACH_VIEW)
def list_teaching():
    a = request.args
    with _db().session() as s:
        return ok(_svc().list_teaching(s, current_identity(), college_id=a.get("college_id") or None,
                                       cohort_id=a.get("cohort_id") or None,
                                       user_id=a.get("user_id") or None))


@bp.post("/teaching")
@require_roles("super_admin", "company_admin", "principal", "dean", "college_admin", "hod")
def add_teaching():
    data = _parse(TeachingIn, request.get_json(silent=True))
    actor = current_identity()
    with _db().session() as s:
        ta = _svc().add_teaching(s, actor, data)
        u = s.get(User, ta.user_id)
        out = _svc().teaching_out(ta, u)
    _audit("admin.teaching.assigned", "user", data.user_id, cohort_id=data.cohort_id,
           kind=data.kind, subject=out["subject"])
    return created(out)


@bp.delete("/teaching/<ta_id>")
@require_roles("super_admin", "company_admin", "principal", "dean", "college_admin", "hod")
def remove_teaching(ta_id):
    with _db().session() as s:
        ta = _svc().remove_teaching(s, current_identity(), ta_id)
        out = {"id": ta.id, "user_id": ta.user_id, "cohort_id": ta.cohort_id}
    _audit("admin.teaching.removed", "user", out["user_id"], cohort_id=out["cohort_id"])
    return ok({"removed": True})


@bp.get("/roles")
@require_permission("auth.role.manage", "auth.role.assign")
def list_roles():
    with _db().session() as s:
        return ok(_svc().list_roles(s))


@bp.post("/roles")
@require_permission("auth.role.manage")
def create_role():
    data = _parse(RoleCreateIn, request.get_json(silent=True))
    with _db().session() as s:
        _svc().check_can_define_role(s, current_identity(), permission_codes=data.permissions,
                                     scope_level=data.scope_level)
        out = _svc().create_role(s, data.name, data.description,
                                 data.scope_level, data.permissions)
    _audit("admin.role.created", "role", out.get("id"), name=out.get("name"),
           scope_level=out.get("scope_level"), permissions=out.get("permissions"))
    return created(out)


@bp.post("/roles/<role_id>/clone")
@require_permission("auth.role.manage")
def clone_role(role_id):
    data = _parse(RoleCloneIn, request.get_json(silent=True))
    with _db().session() as s:
        _svc().check_can_define_role(s, current_identity(), role_id=role_id)
        out = _svc().clone_role(s, role_id, data.name, data.description)
    _audit("admin.role.cloned", "role", out.get("id"), name=out.get("name"),
           source_role_id=role_id)
    return created(out)


@bp.patch("/roles/<role_id>")
@require_permission("auth.role.manage")
def update_role(role_id):
    data = _parse(RoleUpdateIn, request.get_json(silent=True))
    with _db().session() as s:
        _svc().check_can_define_role(s, current_identity(), permission_codes=data.permissions,
                                     scope_level=data.scope_level, role_id=role_id)
        out = _svc().update_role(
            s, role_id, description=data.description, scope_level=data.scope_level,
            is_active=data.is_active, permission_codes=data.permissions)
    _audit("admin.role.updated", "role", role_id, name=out.get("name"),
           scope_level=out.get("scope_level"), is_active=out.get("is_active"),
           permissions=out.get("permissions"))
    return ok(out)


@bp.delete("/roles/<role_id>")
@require_permission("auth.role.manage")
def delete_role(role_id):
    with _db().session() as s:
        _svc().check_can_define_role(s, current_identity(), role_id=role_id)
        _svc().delete_role(s, role_id)
    _audit("admin.role.deleted", "role", role_id)
    return ok({"deleted": True})


@bp.get("/users")
@require_roles("super_admin", "company_admin", "college_admin", "recruiter")
def list_users():
    # `ids=a,b,c` resolves a specific set (used by Drive to label candidates by
    # name/email instead of raw UUIDs); otherwise lists up to `limit`.
    ids = [i for i in (request.args.get("ids", "").split(",")) if i]
    limit = min(int(request.args.get("limit", 50)), 200)
    with _db().session() as s:
        stmt = select(User)
        stmt = stmt.where(User.id.in_(ids)) if ids else stmt.limit(limit)
        ident = current_identity()
        if (not ident.scope.unrestricted and not ident.has_role("recruiter")
                and not ident.has_role("company_admin")):
            # College staff list only their own college's people.
            stmt = stmt.where(User.id.in_(_svc().user_ids_in_colleges(s, ident.college_ids)))
        rows = s.execute(stmt).scalars().all()
        return ok([_svc().user_out(s, u) for u in rows], meta={"count": len(rows)})


# ---- User administration (Super Admin portal) ----
@bp.post("/admin/users")
@require_permission("auth.user.manage", "auth.staff.manage")
def admin_create_user():
    data = _parse(AdminUserCreateIn, request.get_json(silent=True))
    actor = current_identity()
    with _db().session() as s:
        if data.role:
            _svc().check_can_grant(s, actor, data.role, data.college_id, data.branch_id)
        elif not actor.scope.unrestricted:
            # A college-level account must come with a role in the actor's college,
            # or it would belong to no college and be visible to none.
            raise BadRequest("Choose a role for the new account", code="role_required")
        user = _svc().register(s, data.email, data.password, data.full_name, data.product)
        if data.role:
            _svc().assign_role(s, user.id, data.role, data.college_id,
                               data.branch_id, data.cohort_id)
        s.flush()
        out = _svc().admin_user_out(s, user)
    _audit("admin.user.created", "user", out.get("id"), email=data.email,
           product=data.product, role=data.role)
    return created(out)


@bp.get("/admin/users")
@require_permission("auth.user.manage", "auth.user.view", "auth.staff.manage")
def admin_list_users():
    q = request.args.get("q") or None
    status = request.args.get("status") or None
    product = request.args.get("product") or None
    limit = min(int(request.args.get("limit", 100)), 500)
    with _db().session() as s:
        rows = _svc().list_admin_users(s, q, status, product, limit, current_identity())
        return ok([_svc().admin_user_out(s, u) for u in rows], meta={"count": len(rows)})


@bp.get("/admin/users/<uid>")
@require_permission("auth.user.manage", "auth.user.view", "auth.staff.manage")
def admin_get_user(uid):
    with _db().session() as s:
        u = s.get(User, uid)
        if not u or not _svc().visible_to(s, current_identity(), uid):
            raise NotFound("User not found", code="user_not_found")
        return ok(_svc().admin_user_out(s, u))


@bp.post("/admin/users/<uid>/status")
@require_permission("auth.user.manage", "auth.staff.manage")
def admin_set_status(uid):
    status = (request.get_json(silent=True) or {}).get("status", "")
    ident = current_identity()
    with _db().session() as s:
        _svc().check_can_manage_user(s, ident, uid)
        u = _svc().set_user_status(s, uid, status, actor_id=ident.user_id)
        s.flush()
        out = _svc().admin_user_out(s, u)
    _audit("admin.user.status_changed", "user", uid, status=status, email=out.get("email"))
    return ok(out)


# ---- privacy notice consent (DPDP Act, 2023) ----
def _me_user(s):
    user = s.get(User, current_identity().user_id)
    if not user:
        raise NotFound("User not found", code="user_not_found")
    if user.erased_at:
        raise Unauthorized("This account was erased", code="account_erased")
    return user


@bp.get("/privacy/notice")
def privacy_notice_version():
    """The current notice version of each product (public: the notice pages show it)."""
    from . import consent
    return ok({"versions": consent.VERSION, "optional": consent.OPTIONAL})


@bp.get("/me/consent")
def my_consent():
    from . import consent
    with _db().session() as s:
        return ok(consent.status(s, _me_user(s)))


@bp.post("/me/consent")
def give_consent():
    from . import consent
    body = request.get_json(silent=True) or {}
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
    with _db().session() as s:
        user = _me_user(s)
        uid = user.id
        out = consent.accept(s, user, body, ip, request.headers.get("User-Agent"))
    _audit("privacy.consent.given", "user", uid, version=out["version"], product=out["product"],
           adult=bool(body.get("adult")), choices=(out["consent"] or {}).get("choices"))
    return created(out)


@bp.patch("/me/consent")
def change_consent_choices():
    from . import consent
    choices = (request.get_json(silent=True) or {}).get("choices") or {}
    with _db().session() as s:
        user = _me_user(s)
        uid = user.id
        out = consent.set_choices(s, user, choices)
    _audit("privacy.consent.choices", "user", uid, choices=choices)
    return ok(out)


@bp.post("/me/consent/withdraw")
def withdraw_consent():
    from . import consent
    reason = (request.get_json(silent=True) or {}).get("reason")
    with _db().session() as s:
        user = _me_user(s)
        uid = user.id
        out = consent.withdraw(s, user, reason)
    _audit("privacy.consent.withdrawn", "user", uid, reason=reason)
    return ok(out)


@bp.get("/internal/consent/<uid>")
def internal_consent(uid):
    """Services ask whether a person agreed to an optional purpose (e.g. sharing
    their placement profile with recruiters) before acting on it."""
    from . import consent
    _require_service_token()
    with _db().session() as s:
        user = s.get(User, uid)
        if not user:
            raise NotFound("User not found", code="user_not_found")
        st = consent.status(s, user)
        return ok({"accepted": st["accepted"], "required": st["required"],
                   "choices": {k: consent.choice(s, user, k) for k in consent.OPTIONAL.get(st["product"], {})}})


# ---- erasure (DPDP Act, 2023, section 12) ----
_ERASURE_ADMINS = ("super_admin", "company_admin")


@bp.get("/me/erasure")
def my_erasure():
    from . import erasure
    with _db().session() as s:
        return ok(erasure.mine(s, _me_user(s)))


@bp.post("/me/erasure")
def request_my_erasure():
    from . import erasure
    reason = (request.get_json(silent=True) or {}).get("reason")
    with _db().session() as s:
        user = _me_user(s)
        uid = user.id
        out = erasure.request_erasure(s, user, reason)
    _audit("privacy.erasure.requested", "user", uid, request_id=out["id"])
    return created(out)


@bp.delete("/me/erasure")
def cancel_my_erasure():
    from . import erasure
    with _db().session() as s:
        user = _me_user(s)
        uid = user.id
        out = erasure.cancel(s, user)
    _audit("privacy.erasure.cancelled", "user", uid, request_id=out["id"])
    return ok(out)


@bp.get("/admin/erasure")
@require_roles(*_ERASURE_ADMINS)
def admin_list_erasure():
    from . import erasure
    with _db().session() as s:
        rows = erasure.list_requests(s, request.args.get("status") or None)
        return ok(rows, meta={"count": len(rows)})


@bp.post("/admin/erasure/<rid>/decide")
@require_roles(*_ERASURE_ADMINS)
def admin_decide_erasure(rid):
    """approve (erase now), reject (with the reason the person is told), or
    retry (an erasure some service could not finish)."""
    from . import erasure
    body = request.get_json(silent=True) or {}
    decision = body.get("decision")
    if decision not in ("approve", "reject", "retry"):
        raise BadRequest("decision must be approve, reject or retry", code="bad_decision")
    actor = current_identity().user_id
    with _db().session() as s:
        r = erasure.decide(s, rid, actor, decision != "reject", body.get("note"))
        uid, status = r.user_id, r.status
    if status == "rejected":
        _audit("privacy.erasure.rejected", "user", uid, request_id=rid, note=body.get("note"))
        with _db().session() as s:
            from .models import ErasureRequest
            r = s.get(ErasureRequest, rid)
            u = s.get(User, uid)
            out = erasure.out(r)
            mail = erasure.refusal_email(r, u) if u else None
        if mail:
            _notify(uid, "privacy_erasure_refused", mail)
        return ok(out)
    out = erasure.run(_db(), rid)
    _audit("privacy.erasure.done", "user", uid, request_id=rid, status=out["status"],
           failed=[k for k, v in out["results"].items() if not v.get("ok")])
    return ok(out)
