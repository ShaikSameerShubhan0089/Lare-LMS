"""Auth business logic: registration, login, token issue/rotation, RBAC.

Implements refresh-token rotation with reuse detection (AU-2): each refresh
issues a new token in the same family and revokes the old one; presenting an
already-rotated (revoked) token revokes the whole family.
"""
from __future__ import annotations

import os

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import (
    BadRequest, Conflict, Forbidden, NotFound, TooManyRequests, Unauthorized,
)
from lare_common.security import (
    create_access_token, hash_password, hash_token, new_id, random_token,
    verify_password,
)

import secrets

from .config import AuthConfig
from .models import (
    Permission, RefreshToken, Role, TeachingAssignment, User, UserRole,
    VerificationToken, role_permissions,
)

# ---------------------------------------------------------------------------
# Role ladder: which built-in role may create (grant) which roles under it.
# Enforced on every grant, removal and account creation, on top of the reach
# rules (same college, and same department for an HOD). super_admin may grant
# anything. Custom roles are checked by permissions and reach instead.
# ---------------------------------------------------------------------------
GRANT_LADDER: dict[str, tuple[str, ...]] = {
    "company_admin": ("principal", "dean", "college_admin", "hod", "tpo",
                      "faculty", "trainer", "recruiter", "student", "outreach"),
    "principal": ("dean", "college_admin", "hod", "tpo", "faculty", "student"),
    "dean": ("hod", "faculty", "student"),
    "college_admin": ("tpo", "faculty", "trainer", "student"),
    "hod": ("faculty", "student"),
    "tpo": ("student",),
}

# Who may staff a class (assign teachers and the class in-charge), and who may
# be assigned. An HOD staffs only the classes of their own department, but may
# bring in a teacher from any department of the college.
STAFFERS_COLLEGE = ("company_admin", "principal", "dean", "college_admin")
STAFFERS_DEPT = ("hod",)
TEACHER_ROLES = ("faculty", "hod")


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


# Passwordless Drive sessions may only ever be minted for plain candidates. An
# account holding any other role (recruiter, admin, ...) must sign in normally.
_DRIVE_ALLOWED_ROLES = {"student"}


def _mask_email(email: str) -> str:
    """a***@gmail.com: enough for the person to recognise their address."""
    name, _, domain = (email or "").partition("@")
    return f"{name[:1]}***@{domain}" if domain else "your email"
_GOOGLE_JWKS = None


def _google_jwks():
    global _GOOGLE_JWKS
    if _GOOGLE_JWKS is None:
        from jwt import PyJWKClient
        _GOOGLE_JWKS = PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", cache_keys=True)
    return _GOOGLE_JWKS

# Brute-force cap on 6-digit codes: attempts per user per window.
_OTP_MAX_ATTEMPTS = 5
_OTP_WINDOW_SEC = 15 * 60
_otp_limiter = None


def _limiter():
    global _otp_limiter
    if _otp_limiter is None:
        import os

        from lare_common.redis_helper import RateLimiter
        _otp_limiter = RateLimiter(os.getenv("REDIS_URL", ""))
    return _otp_limiter


def _delegable(codes) -> set[str]:
    """Permission codes that matter when delegating (see check_can_grant)."""
    return {c for c in codes if not c.startswith("self.")}


def _held(actor) -> set[str]:
    """The actor's permissions, counting X.manage as also covering X.view."""
    held = set(actor.permissions)
    held |= {c[: -len(".manage")] + ".view" for c in held if c.endswith(".manage")}
    return held


class AuthService:
    def __init__(self, cfg: AuthConfig):
        self.cfg = cfg

    # ---------- helpers ----------
    _SCOPE_ORDER = ["platform", "college", "branch", "section", "self"]

    def _role_names(self, s: Session, user: User) -> list[str]:
        rows = s.execute(
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
        ).scalars().all()
        return sorted(set(rows))

    def _effective(self, s: Session, user: User) -> tuple[list[str], str]:
        """Union of permission codes across the user's ACTIVE roles, plus the
        widest scope_level any of those roles grants. This is what the token
        carries so every service can enforce RBAC without a DB lookup."""
        roles = s.execute(
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id, Role.is_active.is_(True))
        ).scalars().all()
        if not roles:
            return [], "self"
        role_ids = [r.id for r in roles]
        codes = s.execute(
            select(Permission.code)
            .join(role_permissions, role_permissions.c.permission_id == Permission.id)
            .where(role_permissions.c.role_id.in_(role_ids))
        ).scalars().all()
        widest = min((r.scope_level for r in roles),
                     key=lambda lv: self._SCOPE_ORDER.index(lv)
                     if lv in self._SCOPE_ORDER else len(self._SCOPE_ORDER))
        return sorted(set(codes)), widest

    def _college_ids(self, s: Session, user: User) -> list[str]:
        rows = s.execute(
            select(UserRole.college_id).where(
                UserRole.user_id == user.id, UserRole.college_id.is_not(None)
            )
        ).scalars().all()
        return sorted({r for r in rows if r})

    def _scope_bindings(self, s: Session, user: User) -> tuple[list[str], list[str], list[str]]:
        """The concrete hierarchy slices this user's role grants are pinned to:
        (college_ids, branch_ids, cohort_ids). Empty college_ids for a
        platform-scoped user means "all colleges" — the scope helper treats an
        empty binding set at platform level as unrestricted."""
        rows = s.execute(
            select(UserRole.college_id, UserRole.branch_id, UserRole.cohort_id)
            .where(UserRole.user_id == user.id)
        ).all()
        colleges = sorted({r[0] for r in rows if r[0]})
        branches = sorted({r[1] for r in rows if r[1]})
        cohorts = {r[2] for r in rows if r[2]}
        # Classes the person teaches or is in charge of widen their reach to
        # those classes, but only inside a college they already belong to.
        cohorts |= {c for c, col in s.execute(
            select(TeachingAssignment.cohort_id, TeachingAssignment.college_id)
            .where(TeachingAssignment.user_id == user.id)).all() if col in colleges}
        return colleges, branches, sorted(cohorts)

    def _issue_tokens(self, s: Session, user: User, device: str | None,
                      family_id: str | None = None) -> dict:
        roles = self._role_names(s, user)
        permissions, scope_level = self._effective(s, user)
        colleges, branches, cohorts = self._scope_bindings(s, user)
        access = create_access_token(
            subject=user.id,
            roles=roles,
            tenant_id=user.tenant_id,
            college_ids=colleges,
            permissions=permissions,
            scope_level=scope_level,
            branch_ids=branches,
            cohort_ids=cohorts,
            alg=self.cfg.JWT_ALG,
            signing_key=self.cfg.signing_key,
            issuer=self.cfg.JWT_ISSUER,
            audience=self.cfg.JWT_AUDIENCE,
            ttl_minutes=self.cfg.ACCESS_TOKEN_TTL_MIN,
            # Product scope — the Gateway uses this to keep a Learn session out of
            # Hire and vice versa. The two products are separate accounts.
            extra={"product": getattr(user, "product", "learn")},
        )
        # Last sign-in or token refresh: the retention job erases accounts idle
        # past the privacy notice's limit.
        try:
            user.last_seen_at = _utcnow()
        except Exception:  # noqa: BLE001
            pass
        raw_refresh = random_token()
        rt = RefreshToken(
            id=new_id(),
            user_id=user.id,
            family_id=family_id or new_id(),
            token_hash=hash_token(raw_refresh),
            device=device,
            expires_at=_utcnow() + timedelta(days=self.cfg.REFRESH_TOKEN_TTL_DAYS),
        )
        s.add(rt)
        return {
            "access_token": access,
            "refresh_token": raw_refresh,
            "expires_in": self.cfg.ACCESS_TOKEN_TTL_MIN * 60,
        }

    # ---------- use cases ----------
    def register(self, s: Session, email: str, password: str,
                 full_name: str | None, product: str = "learn") -> User:
        # Accounts are per-product: the same email may register once for Learn and
        # once for Hire, each with its own password. Uniqueness is (email, product).
        exists = s.execute(
            select(User).where(User.email == email.lower(), User.product == product)
        ).scalar_one_or_none()
        if exists:
            raise Conflict("Email already registered", code="email_taken")
        user = User(
            id=new_id(),
            email=email.lower(),
            product=product,
            password_hash=hash_password(password, rounds=self.cfg.BCRYPT_ROUNDS),
            full_name=full_name,
            tenant_id=self.cfg.DEFAULT_TENANT_ID,
        )
        s.add(user)
        s.flush()
        return user

    def _is_candidate_only(self, s: Session, user: User) -> bool:
        return set(self._role_names(s, user)) <= _DRIVE_ALLOWED_ROLES

    def _check_otp_attempts(self, user_id: str) -> None:
        allowed, _ = _limiter().hit(f"otp-try:{user_id}", _OTP_MAX_ATTEMPTS, _OTP_WINDOW_SEC)
        if not allowed:
            raise TooManyRequests("Too many code attempts. Wait 15 minutes and try again.",
                                  code="otp_attempts_exceeded")

    # ---------- Drive walk-in (no emailed code) ----------
    # The candidate service proves identity instead: a new email registers
    # directly; a returning walk-in must match the phone number on file (or
    # present Student ID + phone to sign back in). Only that service may call
    # these (internal token), and neither ever opens a staff account.
    def drive_register(self, s: Session, email: str, full_name: str | None) -> dict:
        """Create a brand-new Hire walk-in account and sign it in. Refuses an
        email that already has any Hire account, so a stranger cannot take over
        an existing one by typing its address."""
        email = email.lower().strip()
        if s.execute(select(User.id).where(User.email == email, User.product == "hire")
                     ).scalar_one_or_none() is not None:
            raise Conflict("This email already has a LARE Hire account.", code="account_exists")
        user = User(
            id=new_id(), email=email, product="hire",
            # Unusable password — walk-ins sign in with Student ID + phone.
            password_hash=hash_password(secrets.token_urlsafe(24), rounds=self.cfg.BCRYPT_ROUNDS),
            full_name=full_name, tenant_id=self.cfg.DEFAULT_TENANT_ID,
            email_verified=False, status="active",
        )
        s.add(user)
        s.flush()
        self.assign_role(s, user.id, "student", None)
        s.flush()
        tokens = self._issue_tokens(s, user, device="drive")
        return {"user_id": user.id, "email": user.email, "full_name": user.full_name, **tokens}

    def drive_session(self, s: Session, user_id: str, code: str | None = None) -> dict:
        """Sign in an existing walk-in whose Student ID and phone the candidate
        service has checked. Both can be known to a classmate, so the person must
        also enter a one-time code sent to the account's email: without ``code``
        this sends it and returns ``code_required``. DRIVE_SIGNIN_CODE=0 turns
        the code off (a venue with no email delivery: Student ID + phone only).
        Candidate-only, active Hire accounts only."""
        user = s.get(User, user_id)
        if (user is None or user.product != "hire" or user.status != "active"
                or not self._is_candidate_only(s, user)):
            raise Unauthorized("Not a drive candidate account", code="invalid_candidate")
        if os.getenv("DRIVE_SIGNIN_CODE", "1") == "1":
            if not code:
                raw = self._issue_verification(s, user, "otp", ttl_min=10, numeric=True)
                return {"code_required": True, "email": user.email, "email_hint": _mask_email(user.email),
                        "_code": raw}
            self._check_otp_attempts(user.id)
            self._consume_verification(s, "otp", code.strip(), user_id=user.id)
        self.assign_role(s, user.id, "student", None)
        s.flush()
        tokens = self._issue_tokens(s, user, device="drive")
        return {"user_id": user.id, "email": user.email, "full_name": user.full_name, **tokens}

    # ---------- Workshop & Event Management sign-in ----------
    def _learn_student(self, s: Session, email: str, full_name: str | None) -> User:
        """Get-or-create the Learn account for a proven mailbox. A new account is a
        student with an unusable password; an existing one must be active."""
        email = email.lower().strip()
        user = s.execute(
            select(User).where(User.email == email, User.product == "learn")
        ).scalar_one_or_none()
        if user is None:
            user = User(
                id=new_id(), email=email, product="learn",
                password_hash=hash_password(secrets.token_urlsafe(24), rounds=self.cfg.BCRYPT_ROUNDS),
                full_name=full_name, tenant_id=self.cfg.DEFAULT_TENANT_ID,
                email_verified=True, status="active",
            )
            s.add(user)
            s.flush()
            self.assign_role(s, user.id, "student", None)
            s.flush()
        if user.status != "active":
            raise Forbidden("Account is not active", code="account_inactive")
        if user.locked_until and _lock_active(user.locked_until):
            raise TooManyRequests("Account temporarily locked", code="account_locked")
        user.email_verified = True
        if full_name and not user.full_name:
            user.full_name = full_name
        return user

    def event_student_session(self, s: Session, email: str, full_name: str | None) -> dict:
        """Called by the event service after a student proved their roll number with
        an emailed code. Signs in only student-only accounts: staff use the login."""
        user = self._learn_student(s, email, full_name)
        if not self._is_candidate_only(s, user):
            raise Forbidden("Staff accounts sign in with their password",
                            code="staff_account")
        tokens = self._issue_tokens(s, user, device="event")
        return {"user_id": user.id, "email": user.email, "full_name": user.full_name, **tokens}

    def google_login(self, s: Session, credential: str, device: str | None) -> dict:
        """Sign in to Learn with a Google ID token (verified against Google's keys)."""
        if not self.cfg.GOOGLE_CLIENT_ID:
            raise NotFound("Google sign-in is not enabled", code="google_disabled")
        import jwt as pyjwt
        try:
            key = _google_jwks().get_signing_key_from_jwt(credential)
            claims = pyjwt.decode(credential, key.key, algorithms=["RS256"],
                                  audience=self.cfg.GOOGLE_CLIENT_ID,
                                  issuer=["https://accounts.google.com", "accounts.google.com"])
        except Exception as e:  # noqa: BLE001
            raise Unauthorized("Google sign-in failed", code="invalid_google_token") from e
        if not claims.get("email") or not claims.get("email_verified"):
            raise Unauthorized("Google did not confirm this email", code="invalid_google_token")
        user = self._learn_student(s, claims["email"], claims.get("name"))
        if user.mfa_enabled:
            raise Forbidden("This account uses two-step sign-in; use your password",
                            code="mfa_required")
        user.failed_attempts = 0
        tokens = self._issue_tokens(s, user, device=device or "google")
        return {"user_id": user.id, "email": user.email, "full_name": user.full_name, **tokens}

    def login(self, s: Session, email: str, password: str, device: str | None,
              product: str = "learn") -> dict:
        user = s.execute(
            select(User).where(User.email == email.lower(), User.product == product)
        ).scalar_one_or_none()
        # Uniform failure to avoid user enumeration.
        if not user:
            raise Unauthorized("Invalid credentials", code="invalid_credentials")

        if user.locked_until and _lock_active(user.locked_until):
            raise TooManyRequests("Account temporarily locked", code="account_locked")

        if user.status != "active":
            raise Forbidden("Account is not active", code="account_inactive")

        if not verify_password(password, user.password_hash):
            user.failed_attempts += 1
            if user.failed_attempts >= self.cfg.MAX_LOGIN_ATTEMPTS:
                user.locked_until = _utcnow() + timedelta(minutes=self.cfg.LOCKOUT_MINUTES)
                user.failed_attempts = 0
            raise Unauthorized("Invalid credentials", code="invalid_credentials")

        user.failed_attempts = 0
        user.locked_until = None
        return self._issue_tokens(s, user, device)

    def refresh(self, s: Session, raw_refresh: str) -> dict:
        token_hash = hash_token(raw_refresh)
        rt = s.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()
        if not rt:
            raise Unauthorized("Invalid refresh token", code="invalid_refresh")

        # Reuse detection: a revoked token presented again → revoke the family.
        # Persist the revocation before raising, otherwise the session context
        # manager rolls it back on the exception and the sibling token survives.
        if rt.revoked_at is not None:
            self._revoke_family(s, rt.family_id)
            s.commit()
            raise Unauthorized("Refresh token reuse detected", code="refresh_reuse")

        if not rt.is_active:
            raise Unauthorized("Refresh token expired", code="refresh_expired")

        user = s.get(User, rt.user_id)
        if not user or user.status != "active":
            raise Unauthorized("User not active", code="account_inactive")

        rt.revoked_at = _utcnow()  # rotate: revoke old, mint new in same family
        return self._issue_tokens(s, user, rt.device, family_id=rt.family_id)

    def logout(self, s: Session, raw_refresh: str) -> None:
        rt = s.execute(
            select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh))
        ).scalar_one_or_none()
        if rt and rt.revoked_at is None:
            rt.revoked_at = _utcnow()

    def assign_role(self, s: Session, user_id: str, role_name: str,
                    college_id: str | None, branch_id: str | None = None,
                    cohort_id: str | None = None) -> None:
        role = s.execute(select(Role).where(Role.name == role_name)).scalar_one_or_none()
        if not role:
            raise Conflict("Unknown role", code="unknown_role")
        user = s.get(User, user_id)
        if not user:
            raise Conflict("Unknown user", code="unknown_user")
        exists = s.execute(
            select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role_id == role.id,
                UserRole.college_id.is_(college_id) if college_id is None
                else UserRole.college_id == college_id,
            )
        ).scalar_one_or_none()
        if exists:
            # Keep the finer bindings current even if the (user,role,college) row
            # already exists — an admin may be narrowing the scope.
            exists.branch_id, exists.cohort_id = branch_id, cohort_id
            return
        s.add(UserRole(id=new_id(), user_id=user_id, role_id=role.id,
                       college_id=college_id, branch_id=branch_id, cohort_id=cohort_id))

    # ---------- OTP / password reset / email verification ----------
    def _issue_verification(self, s: Session, user: User, purpose: str,
                            ttl_min: int, numeric: bool) -> str:
        # Invalidate prior unconsumed tokens of the same purpose.
        for t in s.execute(
            select(VerificationToken).where(
                VerificationToken.user_id == user.id,
                VerificationToken.purpose == purpose,
                VerificationToken.consumed_at.is_(None))
        ).scalars().all():
            t.consumed_at = _utcnow()
        raw = f"{secrets.randbelow(900000) + 100000}" if numeric else random_token()
        s.add(VerificationToken(
            id=new_id(), user_id=user.id, purpose=purpose,
            token_hash=hash_token(raw),
            expires_at=_utcnow() + timedelta(minutes=ttl_min)))
        s.flush()
        return raw

    def _consume_verification(self, s: Session, purpose: str, raw: str,
                              user_id: str | None = None) -> User:
        q = select(VerificationToken).where(
            VerificationToken.purpose == purpose,
            VerificationToken.token_hash == hash_token(raw),
            VerificationToken.consumed_at.is_(None))
        if user_id:
            q = q.where(VerificationToken.user_id == user_id)
        vt = s.execute(q).scalar_one_or_none()
        if not vt:
            raise Unauthorized("Invalid or used token", code="invalid_token")
        exp = vt.expires_at.replace(tzinfo=timezone.utc) if vt.expires_at.tzinfo is None else vt.expires_at
        if exp < _utcnow():
            raise Unauthorized("Token expired", code="token_expired")
        vt.consumed_at = _utcnow()
        user = s.get(User, vt.user_id)
        if not user:
            raise Unauthorized("User not found", code="user_not_found")
        return user

    def request_otp(self, s: Session, email: str, product: str = "learn") -> str | None:
        """Issue a 6-digit login OTP. Returns the code (delivered via
        Notification in prod; returned in dev for testing). No user enumeration."""
        user = s.execute(
            select(User).where(User.email == email.lower(), User.product == product)
        ).scalar_one_or_none()
        if not user:
            return None
        return self._issue_verification(s, user, "otp", ttl_min=10, numeric=True)

    def verify_otp(self, s: Session, email: str, code: str, device: str | None,
                   product: str = "learn") -> dict:
        user = s.execute(
            select(User).where(User.email == email.lower(), User.product == product)
        ).scalar_one_or_none()
        if not user:
            raise Unauthorized("Invalid credentials", code="invalid_credentials")
        self._check_otp_attempts(user.id)
        self._consume_verification(s, "otp", code, user_id=user.id)
        return self._issue_tokens(s, user, device)

    def request_password_reset(self, s: Session, email: str, product: str = "learn") -> str | None:
        user = s.execute(
            select(User).where(User.email == email.lower(), User.product == product)
        ).scalar_one_or_none()
        if not user:
            return None  # silent: no enumeration
        return self._issue_verification(s, user, "password_reset", ttl_min=30, numeric=False)

    def reset_password(self, s: Session, token: str, new_password: str) -> None:
        user = self._consume_verification(s, "password_reset", token)
        user.password_hash = hash_password(new_password, rounds=self.cfg.BCRYPT_ROUNDS)
        user.failed_attempts = 0
        user.locked_until = None
        # Revoke all refresh families on password change (security best practice).
        for rt in s.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        ).scalars().all():
            rt.revoked_at = _utcnow()

    def request_email_verification(self, s: Session, user_id: str) -> str:
        user = s.get(User, user_id)
        if not user:
            raise Unauthorized("User not found", code="user_not_found")
        return self._issue_verification(s, user, "email_verify", ttl_min=60 * 24, numeric=False)

    def verify_email(self, s: Session, token: str) -> dict:
        user = self._consume_verification(s, "email_verify", token)
        user.email_verified = True
        return self.user_out(s, user)

    def _revoke_family(self, s: Session, family_id: str) -> None:
        tokens = s.execute(
            select(RefreshToken).where(
                RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)
            )
        ).scalars().all()
        for t in tokens:
            t.revoked_at = _utcnow()

    def user_out(self, s: Session, user: User, *, with_permissions: bool = False) -> dict:
        out = {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "status": user.status,
            "email_verified": user.email_verified,
            "mfa_enabled": user.mfa_enabled,
            "tenant_id": user.tenant_id,
            "product": getattr(user, "product", "learn"),
            "roles": self._role_names(s, user),
        }
        if with_permissions:
            perms, scope = self._effective(s, user)
            out["permissions"] = perms
            out["scope_level"] = scope
            out["college_ids"] = self._college_ids(s, user)
            from . import consent
            out["consent"] = consent.status(s, user)
        return out

    # ---------- user administration ----------
    def role_assignments(self, s: Session, user: User) -> list[dict]:
        """Each of a user's role grants with the hierarchy slice it's bound to —
        what the admin UI shows and edits."""
        rows = s.execute(
            select(UserRole, Role).join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user.id)
        ).all()
        return [{
            "role": role.name, "role_id": role.id, "scope_level": role.scope_level,
            "college_id": ur.college_id, "branch_id": ur.branch_id,
            "cohort_id": ur.cohort_id,
        } for ur, role in rows]

    def admin_user_out(self, s: Session, user: User) -> dict:
        out = self.user_out(s, user)
        out["assignments"] = self.role_assignments(s, user)
        out["created_at"] = user.created_at.isoformat() if user.created_at else None
        return out

    def list_admin_users(self, s: Session, q: str | None, status: str | None,
                         product: str | None, limit: int, actor=None) -> list[User]:
        stmt = select(User)
        if actor is not None and not actor.scope.unrestricted:
            # Strict college isolation: only people bound to the actor's college(s).
            stmt = stmt.where(User.id.in_(
                select(UserRole.user_id).where(UserRole.college_id.in_(list(actor.college_ids or [])))))
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(func.lower(User.email).like(like)
                              | func.lower(User.full_name).like(like))
        if status:
            stmt = stmt.where(User.status == status)
        if product:
            stmt = stmt.where(User.product == product)
        stmt = stmt.order_by(User.created_at.desc()).limit(limit)
        return list(s.execute(stmt).scalars().all())

    def set_user_status(self, s: Session, user_id: str, status: str,
                        actor_id: str | None = None) -> User:
        if status not in ("active", "disabled"):
            raise BadRequest("Status must be active or disabled", code="bad_status")
        user = s.get(User, user_id)
        if not user:
            raise NotFound("User not found", code="user_not_found")
        if actor_id and user_id == actor_id and status == "disabled":
            raise BadRequest("You cannot suspend your own account", code="self_suspend")
        user.status = status
        if status == "disabled":
            # Kill active sessions so a suspension takes effect immediately.
            for t in s.execute(
                select(RefreshToken).where(RefreshToken.user_id == user_id,
                                           RefreshToken.revoked_at.is_(None))
            ).scalars().all():
                t.revoked_at = _utcnow()
        return user

    # ---------- delegation guards (who may grant / manage whom) ----------
    # self.* permissions act only on the holder's own account, so handing them
    # out never extends anyone's reach; every other code must be held to be granted.
    def _scope_rank(self, level: str) -> int:
        return (self._SCOPE_ORDER.index(level) if level in self._SCOPE_ORDER
                else len(self._SCOPE_ORDER))

    def grantable_roles(self, s: Session, actor) -> list[str]:
        """Built-in roles the actor may create under them (the role ladder)."""
        if "super_admin" in actor.roles:
            return [r for r in s.execute(select(Role.name).where(Role.is_active.is_(True))).scalars()]
        out: set[str] = set()
        for r in actor.roles:
            out |= set(GRANT_LADDER.get(r, ()))
        return sorted(out)

    def check_can_grant(self, s: Session, actor, role_name: str,
                        college_id: str | None, branch_id: str | None = None) -> None:
        """Refuse a role grant (or removal) the actor may not make. ``actor`` is
        the caller's Identity.

        * only a super_admin may grant or remove super_admin;
        * a built-in role must be on the actor's rung of the role ladder
          (GRANT_LADDER); a custom role may carry only permissions the actor
          holds;
        * the role's reach (scope_level) may not be wider than the actor's;
        * an actor below platform scope may grant only inside their own
          college(s), and inside their own department when branch-scoped.
          Colleges never see or touch each other's people.
        """
        if "super_admin" in actor.roles:
            return
        role = s.execute(select(Role).where(Role.name == role_name)).scalar_one_or_none()
        if not role:
            raise Conflict("Unknown role", code="unknown_role")
        if role.name == "super_admin":
            raise Forbidden("Only a super admin can grant that role", code="grant_forbidden")
        if role.is_system:
            if role.name not in self.grantable_roles(s, actor):
                raise Forbidden("Your role cannot create that role", code="grant_forbidden",
                                details={"allowed": self.grantable_roles(s, actor)})
        else:
            missing = _delegable({p.code for p in role.permissions}) - _held(actor)
            if missing:
                raise Forbidden("You cannot grant a role with permissions you do not hold",
                                code="grant_forbidden", details={"missing": sorted(missing)})
        level = actor.scope.level
        if self._scope_rank(role.scope_level) < self._scope_rank(level):
            raise Forbidden("You cannot grant a role with wider reach than your own",
                            code="grant_forbidden")
        if level != "platform":
            if not college_id or college_id not in actor.college_ids:
                raise Forbidden("You can only grant roles within your own college",
                                code="grant_forbidden")
            if actor.branch_ids and (not branch_id or branch_id not in actor.branch_ids):
                raise Forbidden("You can only grant roles within your own branch",
                                code="grant_forbidden")

    # ---------- college isolation for people lists ----------
    def user_ids_in_colleges(self, s: Session, college_ids) -> set[str]:
        return set(s.execute(select(UserRole.user_id).where(
            UserRole.college_id.in_(list(college_ids or [])))).scalars())

    def visible_to(self, s: Session, actor, user_id: str) -> bool:
        """A platform actor sees everyone; anyone else only people of their own
        college(s), and themselves."""
        if actor.scope.unrestricted or user_id == actor.user_id:
            return True
        return bool(s.execute(select(UserRole.id).where(
            UserRole.user_id == user_id,
            UserRole.college_id.in_(list(actor.college_ids or []))).limit(1)).first())

    # ---------- teaching assignments (who teaches which class) ----------
    def _cohort_place(self, s: Session, cohort_id: str, college_id: str | None,
                      branch_id: str | None) -> tuple[str, str | None]:
        """The class's real college and department, from the institution
        records (one DB). Falls back to what the caller sent where that schema
        isn't readable (dev / sqlite, one file per service)."""
        from sqlalchemy import text
        try:
            row = s.execute(text("SELECT college_id, branch_id FROM institution.cohorts WHERE id = :c"),
                            {"c": cohort_id}).first()
        except Exception:  # noqa: BLE001
            s.rollback()
            row = None
            if not college_id:
                raise BadRequest("college_id is required", code="college_required")
            return college_id, branch_id
        if row is None:
            raise NotFound("Class not found", code="cohort_not_found")
        return row[0], row[1]

    def _check_can_staff(self, actor, college_id: str, branch_id: str | None) -> None:
        if "super_admin" in actor.roles:
            return
        if actor.scope.unrestricted and actor.has_role("company_admin"):
            return
        if college_id not in (actor.college_ids or []):
            raise Forbidden("You can only staff classes of your own college", code="staff_forbidden")
        if actor.has_role(*STAFFERS_COLLEGE):
            return
        if actor.has_role(*STAFFERS_DEPT) and branch_id and branch_id in (actor.branch_ids or []):
            return
        raise Forbidden("Only the principal, dean, college admin, or the HOD of the class’s "
                        "department can assign its teachers", code="staff_forbidden")

    def _teacher_in_college(self, s: Session, user_id: str, college_id: str) -> None:
        ok_ = s.execute(select(UserRole.id).join(Role, Role.id == UserRole.role_id).where(
            UserRole.user_id == user_id, UserRole.college_id == college_id,
            Role.name.in_(TEACHER_ROLES))).first()
        if not ok_:
            raise BadRequest("Only faculty or an HOD of this college can be assigned to its classes",
                             code="not_a_teacher")

    def add_teaching(self, s: Session, actor, data) -> TeachingAssignment:
        college_id, branch_id = self._cohort_place(s, data.cohort_id, data.college_id, data.branch_id)
        self._check_can_staff(actor, college_id, branch_id)
        self._teacher_in_college(s, data.user_id, college_id)
        subject = (data.subject or "").strip()
        if data.kind == "teaches" and not subject:
            raise BadRequest("Give the subject they teach", code="subject_required")
        if data.kind == "incharge":
            subject = ""
            # One faculty in-charge per class: replace the previous one.
            for old in s.execute(select(TeachingAssignment).where(
                    TeachingAssignment.cohort_id == data.cohort_id,
                    TeachingAssignment.kind == "incharge")).scalars():
                s.delete(old)
            s.flush()
        dup = s.execute(select(TeachingAssignment).where(
            TeachingAssignment.user_id == data.user_id, TeachingAssignment.cohort_id == data.cohort_id,
            TeachingAssignment.kind == data.kind, TeachingAssignment.subject == subject)).scalar_one_or_none()
        if dup:
            return dup
        ta = TeachingAssignment(id=new_id(), user_id=data.user_id, college_id=college_id,
                                branch_id=branch_id, cohort_id=data.cohort_id, kind=data.kind,
                                subject=subject, created_by=actor.user_id)
        s.add(ta)
        s.flush()
        return ta

    def remove_teaching(self, s: Session, actor, ta_id: str) -> TeachingAssignment:
        ta = s.get(TeachingAssignment, ta_id)
        if not ta:
            raise NotFound("Assignment not found", code="teaching_not_found")
        self._check_can_staff(actor, ta.college_id, ta.branch_id)
        s.delete(ta)
        return ta

    def list_teaching(self, s: Session, actor, *, college_id=None, cohort_id=None,
                      user_id=None) -> list[dict]:
        stmt = select(TeachingAssignment, User).join(User, User.id == TeachingAssignment.user_id)
        if not actor.scope.unrestricted:
            stmt = stmt.where(TeachingAssignment.college_id.in_(list(actor.college_ids or [])))
            # Teachers who don't staff classes see only their own timetable.
            if not actor.has_role(*STAFFERS_COLLEGE, *STAFFERS_DEPT, "tpo"):
                stmt = stmt.where(TeachingAssignment.user_id == actor.user_id)
        if college_id:
            stmt = stmt.where(TeachingAssignment.college_id == college_id)
        if cohort_id:
            stmt = stmt.where(TeachingAssignment.cohort_id == cohort_id)
        if user_id:
            stmt = stmt.where(TeachingAssignment.user_id == user_id)
        rows = s.execute(stmt.order_by(TeachingAssignment.kind, TeachingAssignment.subject)).all()
        return [self.teaching_out(ta, u) for ta, u in rows]

    @staticmethod
    def teaching_out(ta: TeachingAssignment, u: User | None = None) -> dict:
        return {"id": ta.id, "user_id": ta.user_id, "name": (u.full_name or u.email) if u else None,
                "email": u.email if u else None, "college_id": ta.college_id,
                "branch_id": ta.branch_id, "cohort_id": ta.cohort_id, "kind": ta.kind,
                "subject": ta.subject}

    def check_can_define_role(self, s: Session, actor, *, permission_codes=None,
                              scope_level: str | None = None,
                              role_id: str | None = None) -> None:
        """Refuse creating/editing/cloning a role into one with permissions or
        reach beyond the actor's own, and any change to super_admin."""
        if "super_admin" in actor.roles:
            return
        if role_id:
            role = s.get(Role, role_id)
            if role and role.name == "super_admin":
                raise Forbidden("Only a super admin can change that role", code="role_forbidden")
            if permission_codes is None and role is not None:  # clone: copies the source
                permission_codes = [p.code for p in role.permissions]
                scope_level = scope_level or role.scope_level
        missing = _delegable(permission_codes or []) - _held(actor)
        if missing:
            raise Forbidden("A role cannot carry permissions you do not hold",
                            code="role_forbidden", details={"missing": sorted(missing)})
        if scope_level and self._scope_rank(scope_level) < self._scope_rank(actor.scope.level):
            raise Forbidden("A role cannot reach wider than your own scope",
                            code="role_forbidden")

    def check_can_manage_user(self, s: Session, actor, user_id: str) -> None:
        """Refuse acting on (suspending, re-roling) a user who holds any role the
        actor could not grant — e.g. a company admin suspending the super admin."""
        if "super_admin" in actor.roles:
            return
        rows = s.execute(
            select(Role.name, UserRole.college_id, UserRole.branch_id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
        ).all()
        for name, college_id, branch_id in rows:
            try:
                self.check_can_grant(s, actor, name, college_id, branch_id)
            except Forbidden:
                raise Forbidden("You cannot manage a user with more access than you",
                                code="manage_forbidden") from None

    # ---------- RBAC administration ----------
    def _role_out(self, s: Session, role: Role) -> dict:
        n_users = s.execute(
            select(func.count(UserRole.id)).where(UserRole.role_id == role.id)
        ).scalar() or 0
        return {
            "id": role.id,
            "name": role.name,
            "description": role.description,
            "scope_level": role.scope_level,
            "is_system": role.is_system,
            "is_active": role.is_active,
            "permissions": sorted(p.code for p in role.permissions),
            "user_count": int(n_users),
        }

    def list_roles(self, s: Session) -> list[dict]:
        roles = s.execute(select(Role).order_by(Role.is_system.desc(), Role.name)).scalars().all()
        return [self._role_out(s, r) for r in roles]

    def list_permissions(self, s: Session) -> list[dict]:
        rows = s.execute(select(Permission).order_by(Permission.domain, Permission.code)).scalars().all()
        return [{"code": p.code, "description": p.description, "domain": p.domain} for p in rows]

    def _resolve_perms(self, s: Session, codes: list[str]) -> list[Permission]:
        codes = [c for c in dict.fromkeys(codes or []) if c]
        if not codes:
            return []
        found = s.execute(select(Permission).where(Permission.code.in_(codes))).scalars().all()
        missing = set(codes) - {p.code for p in found}
        if missing:
            raise BadRequest(f"Unknown permission(s): {', '.join(sorted(missing))}",
                             code="unknown_permission")
        return list(found)

    _VALID_SCOPES = ("platform", "college", "branch", "section", "self")

    def create_role(self, s: Session, name: str, description: str | None,
                    scope_level: str, permission_codes: list[str]) -> dict:
        name = (name or "").strip().lower().replace(" ", "_")
        if not name:
            raise BadRequest("Role name is required", code="name_required")
        if scope_level not in self._VALID_SCOPES:
            raise BadRequest("Invalid scope level", code="invalid_scope")
        if s.execute(select(Role).where(Role.name == name)).scalar_one_or_none():
            raise Conflict("A role with that name already exists", code="role_exists")
        role = Role(id=new_id(), name=name, description=description,
                    scope_level=scope_level, is_system=False, is_active=True)
        role.permissions = self._resolve_perms(s, permission_codes)
        s.add(role)
        s.flush()
        return self._role_out(s, role)

    def clone_role(self, s: Session, source_id: str, new_name: str,
                   description: str | None) -> dict:
        src = s.get(Role, source_id)
        if not src:
            raise NotFound("Source role not found", code="role_not_found")
        return self.create_role(
            s, new_name, description or f"Copy of {src.name}",
            src.scope_level, [p.code for p in src.permissions])

    def update_role(self, s: Session, role_id: str, *, description=None,
                    scope_level=None, is_active=None, permission_codes=None) -> dict:
        role = s.get(Role, role_id)
        if not role:
            raise NotFound("Role not found", code="role_not_found")
        if description is not None:
            role.description = description
        if scope_level is not None:
            if scope_level not in self._VALID_SCOPES:
                raise BadRequest("Invalid scope level", code="invalid_scope")
            # A built-in role's scope ceiling is part of the platform contract.
            if role.is_system and scope_level != role.scope_level:
                raise BadRequest("Cannot change a system role's scope", code="system_role")
            role.scope_level = scope_level
        if is_active is not None:
            if role.is_system and not is_active:
                raise BadRequest("System roles cannot be deactivated", code="system_role")
            role.is_active = bool(is_active)
        if permission_codes is not None:
            # Permissions are always re-assignable — even for system roles.
            role.permissions = self._resolve_perms(s, permission_codes)
        s.flush()
        return self._role_out(s, role)

    def delete_role(self, s: Session, role_id: str) -> None:
        role = s.get(Role, role_id)
        if not role:
            raise NotFound("Role not found", code="role_not_found")
        if role.is_system:
            raise BadRequest("Built-in roles cannot be deleted", code="system_role")
        n_users = s.execute(
            select(func.count(UserRole.id)).where(UserRole.role_id == role.id)
        ).scalar() or 0
        if n_users:
            raise Conflict(f"{n_users} user(s) still hold this role; reassign them first",
                           code="role_in_use")
        s.delete(role)

    def remove_role(self, s: Session, user_id: str, role_name: str,
                    college_id: str | None) -> None:
        role = s.execute(select(Role).where(Role.name == role_name)).scalar_one_or_none()
        if not role:
            return
        stmt = select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id)
        stmt = stmt.where(UserRole.college_id.is_(None) if college_id is None
                          else UserRole.college_id == college_id)
        for ur in s.execute(stmt).scalars().all():
            s.delete(ur)


def _lock_active(locked_until: datetime) -> bool:
    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    return locked_until > _utcnow()
