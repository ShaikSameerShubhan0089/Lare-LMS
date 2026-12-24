"""Privacy notice consent (Digital Personal Data Protection Act, 2023).

Students (LARE Learn) and candidates (LARE Hire) accept the privacy notice of
their product before they use it. Each acceptance is a row: the notice version,
when, from where, whether they are 18 or older (else the parent or guardian who
consented), and their answers to the optional purposes. Publishing a new notice
version (PRIVACY_NOTICE_VERSION_LEARN / _HIRE) asks everyone again.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest

from .models import Consent, Role, User, UserRole

VERSION = {
    "learn": os.getenv("PRIVACY_NOTICE_VERSION_LEARN", "2026-12-24"),
    "hire": os.getenv("PRIVACY_NOTICE_VERSION_HIRE", "2026-12-24"),
}
# Optional purposes and their default when not answered. Everything else in
# the notice is needed to run the service the college or employer signed up for.
OPTIONAL: dict[str, dict[str, bool]] = {
    "learn": {},
    "hire": {},
}
# Staff are covered by their employment and the college's agreement, not this notice.
STAFF = {"super_admin", "company_admin", "principal", "dean", "hod", "tpo", "college_admin",
         "trainer", "faculty", "recruiter"}


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _roles(s: Session, user: User) -> set[str]:
    return {r for (r,) in s.execute(select(Role.name).join(UserRole, UserRole.role_id == Role.id)
                                    .where(UserRole.user_id == user.id))}


def required(s: Session, user: User) -> bool:
    roles = _roles(s, user)
    return "student" in roles and not (roles & STAFF)


def latest(s: Session, user: User) -> Consent | None:
    return s.execute(select(Consent).where(Consent.user_id == user.id, Consent.product == user.product)
                     .order_by(Consent.accepted_at.desc())).scalars().first()


def out(c: Consent | None) -> dict | None:
    if not c:
        return None
    return {"version": c.version, "accepted_at": c.accepted_at.isoformat() if c.accepted_at else None,
            "adult": c.adult, "guardian_name": c.guardian_name, "guardian_relation": c.guardian_relation,
            "choices": dict(c.choices or {}),
            "withdrawn_at": c.withdrawn_at.isoformat() if c.withdrawn_at else None}


def status(s: Session, user: User) -> dict:
    product = user.product if user.product in VERSION else "learn"
    c = latest(s, user)
    need = required(s, user)
    current = bool(c and c.withdrawn_at is None and c.version == VERSION[product])
    return {"required": need, "product": product, "version": VERSION[product], "accepted": current,
            "optional": OPTIONAL[product], "consent": out(c)}


def choice(s: Session, user: User, key: str) -> bool:
    """The person's answer to an optional purpose (False when not consented)."""
    c = latest(s, user)
    if not c or c.withdrawn_at is not None:
        return False
    return bool((c.choices or {}).get(key, OPTIONAL.get(user.product, {}).get(key, False)))


def accept(s: Session, user: User, body: dict, ip: str | None, ua: str | None) -> dict:
    product = user.product if user.product in VERSION else "learn"
    if str(body.get("version") or "") != VERSION[product]:
        raise BadRequest("The privacy notice has changed. Please read the current one.",
                         code="notice_changed", details={"version": VERSION[product]})
    if body.get("agree") is not True:
        raise BadRequest("Tick the box to agree to the privacy notice", code="agree_required")
    adult = body.get("adult")
    if adult not in (True, False):
        raise BadRequest("Say whether you are 18 or older", code="age_required")
    g = {k: (str(body.get(k) or "").strip()[:255] or None)
         for k in ("guardian_name", "guardian_relation", "guardian_contact")}
    if not adult:
        if not (g["guardian_name"] and g["guardian_relation"] and g["guardian_contact"]):
            raise BadRequest("Under 18: your parent or guardian must consent. Give their name, "
                             "relation and phone or email.", code="guardian_required")
        if body.get("guardian_agree") is not True:
            raise BadRequest("Your parent or guardian must tick their consent box", code="guardian_agree_required")
    else:
        g = {k: None for k in g}
    allowed = OPTIONAL[product]
    choices = {k: bool((body.get("choices") or {}).get(k, v)) for k, v in allowed.items()}
    c = Consent(user_id=user.id, product=product, version=VERSION[product], adult=bool(adult),
                choices=choices, ip=(ip or "")[:64] or None, user_agent=(ua or "")[:255] or None, **g)
    s.add(c)
    s.flush()
    return status(s, user)


def set_choices(s: Session, user: User, choices: dict) -> dict:
    c = latest(s, user)
    if not c or c.withdrawn_at is not None:
        raise BadRequest("Accept the privacy notice first", code="consent_required")
    allowed = OPTIONAL.get(c.product, {})
    bad = [k for k in (choices or {}) if k not in allowed]
    if bad:
        raise BadRequest(f"Unknown choice: {bad[0]}", code="bad_choice", details={"choices": list(allowed)})
    c.choices = {**(c.choices or {}), **{k: bool(v) for k, v in choices.items()}}
    return status(s, user)


def withdraw(s: Session, user: User, reason: str | None) -> dict:
    c = latest(s, user)
    if not c or c.withdrawn_at is not None:
        raise BadRequest("There is no consent to withdraw", code="no_consent")
    c.withdrawn_at = _now()
    c.withdraw_reason = (reason or "").strip()[:500] or None
    return status(s, user)
