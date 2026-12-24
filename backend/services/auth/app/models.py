"""Auth domain models (schema: auth).

Cross-schema FKs are intentionally avoided platform-wide, but within the auth
service its own tables use normal relational integrity.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON, Boolean, DateTime, ForeignKey, String, Table, Column, UniqueConstraint, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lare_common.db import Base
from lare_common.security import new_id


def _uuid() -> str:
    return new_id()


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", String, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", String, ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    # LARE Learn and LARE Hire are separate products with separate accounts: the
    # same email may exist once per product, each with its own password. Identity
    # is therefore unique on (email, product), not email alone.
    __table_args__ = (UniqueConstraint("email", "product", name="uq_users_email_product"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    product: Mapped[str] = mapped_column(String(16), default="learn", nullable=False, index=True)  # learn|hire
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), default="active")  # active|locked|disabled
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    tenant_id: Mapped[str] = mapped_column(String(64), default="lare", index=True)
    failed_attempts: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    # Last sign-in or token refresh (retention); erased_at = identity removed.
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    # Data-visibility ceiling this role's holders get by default:
    # platform > college > branch > section > self. Enforced at the service/query
    # layer (Phase 2); carried here so custom roles declare their reach.
    scope_level: Mapped[str] = mapped_column(String(16), default="self", nullable=False)
    # System roles are the built-in ladder (super_admin … student): they may be
    # re-permissioned but never deleted. Custom roles created by an admin are not.
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    permissions: Mapped[list["Permission"]] = relationship(
        secondary=role_permissions, back_populates="roles"
    )


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    domain: Mapped[str | None] = mapped_column(String(64))

    roles: Mapped[list[Role]] = relationship(
        secondary=role_permissions, back_populates="permissions"
    )


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", "college_id",
                                       name="uq_user_role_college"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"))
    # A role grant is bound to a slice of the institution hierarchy, narrowing
    # from the role's scope_level ceiling. college_id null = platform-wide; a
    # branch/section-scoped role additionally pins branch_id / cohort_id. These
    # bindings become the data-visibility filter every read path enforces.
    college_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    branch_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cohort_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    user: Mapped[User] = relationship(back_populates="roles")
    role: Mapped[Role] = relationship()


class TeachingAssignment(Base):
    """A faculty member or HOD teaching a subject to one class (cohort), or the
    class's faculty in-charge. A teacher may hold many of these across
    departments of their own college; each one adds that class to the person's
    data reach (token cohort_ids). Never crosses colleges."""
    __tablename__ = "teaching_assignments"
    __table_args__ = (UniqueConstraint("user_id", "cohort_id", "kind", "subject",
                                       name="uq_teaching_user_class"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    branch_id: Mapped[str | None] = mapped_column(String(64))
    cohort_id: Mapped[str] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="teaches")  # teaches | incharge
    subject: Mapped[str] = mapped_column(String(120), default="")
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    family_id: Mapped[str] = mapped_column(String, index=True)  # rotation family
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    device: Mapped[str | None] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    @property
    def is_active(self) -> bool:
        now = _utcnow()
        exp = self.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return self.revoked_at is None and exp > now


class VerificationToken(Base):
    """One table for OTP / password-reset / email-verify tokens.

    Only the SHA-256 hash of the secret is stored; the raw value is delivered
    out-of-band (email/SMS). Single-use (consumed_at) with a short expiry."""
    __tablename__ = "verification_tokens"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(24), index=True)  # otp|password_reset|email_verify
    token_hash: Mapped[str] = mapped_column(String(128), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Consent(Base):
    """A student's or candidate's acceptance of the privacy notice of one product
    (Digital Personal Data Protection Act, 2023). One row per acceptance of a
    notice version; withdrawing stamps ``withdrawn_at``. Never deleted, so the
    record of what was agreed, when and by whom stays."""
    __tablename__ = "consents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    product: Mapped[str] = mapped_column(String(16))  # learn|hire (the account's product)
    version: Mapped[str] = mapped_column(String(32))  # the notice version accepted
    adult: Mapped[bool] = mapped_column(Boolean, default=True)  # 18 or older
    # Under 18: a parent or lawful guardian consents (DPDP Act s.9).
    guardian_name: Mapped[str | None] = mapped_column(String(255))
    guardian_relation: Mapped[str | None] = mapped_column(String(64))
    guardian_contact: Mapped[str | None] = mapped_column(String(255))
    # Optional purposes the person may say yes or no to, e.g. {"recruiters": true}.
    choices: Mapped[dict | None] = mapped_column(JSON, default=dict)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdraw_reason: Mapped[str | None] = mapped_column(String(500))


class ErasureRequest(Base):
    """A request to erase a person's personal data (DPDP Act s.12): made by
    the person from Settings and approved by a LARE admin, or raised by the
    retention job. ``results`` records what each service erased."""
    __tablename__ = "erasure_requests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    product: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16), default="request")  # request|retention|admin
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)  # pending|rejected|done|partial
    reason: Mapped[str | None] = mapped_column(String(1000))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    decided_by: Mapped[str | None] = mapped_column(String(64))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(String(1000))
    results: Mapped[dict | None] = mapped_column(JSON, default=dict)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
