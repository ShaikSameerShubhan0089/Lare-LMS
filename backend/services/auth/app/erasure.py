"""Erasure and retention (Digital Personal Data Protection Act, 2023).

* A student or candidate asks for erasure from Settings. A LARE admin approves
  (or refuses, with a reason) within the notice's 30 days; approval erases.
* Every day, accounts idle past the notice's retention limit are erased:
  LARE Learn students 3 years after their last sign-in, LARE Hire candidates
  2 years after theirs (PRIVACY_RETENTION_YEARS_LEARN / _HIRE).

Erasing asks each service of the person's product to remove what identifies
them (names, contacts, resumes, transcripts, files, messages), then turns the
account into an anonymous, disabled one. Scores, attendance, the drive evidence
ledger and audit logs stay, keyed only by the now-anonymous account id, so a
college's records and a drive's decisions remain explainable.
"""
from __future__ import annotations

import logging
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, NotFound
from lare_common.privacy import ERASED_NAME, erased_email
from lare_common.security import hash_password

from . import consent as C
from .models import (
    Consent, ErasureRequest, RefreshToken, TeachingAssignment, User, UserRole, VerificationToken,
)

log = logging.getLogger("lare-auth")

# The services that hold a person's identifying data, per product. LARE Learn
# and LARE Hire are separate products: a Learn account is erased from Learn
# services only, a Hire account from Hire services only.
SERVICES = {
    "learn": ["lms-learner", "lms-tutor", "lms-event", "lms-certification", "lms-assessment",
              "lms-gamification", "lare-files", "lare-notify"],
    "hire": ["drive-candidate", "lare-files", "lare-notify"],
}
PATH = "/internal/privacy/erase"
RETENTION_YEARS = {
    "learn": int(os.getenv("PRIVACY_RETENTION_YEARS_LEARN", "3")),
    "hire": int(os.getenv("PRIVACY_RETENTION_YEARS_HIRE", "2")),
}


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _iso(d):
    return d.isoformat() if d else None


def out(r: ErasureRequest, user: User | None = None) -> dict:
    o = {"id": r.id, "user_id": r.user_id, "product": r.product, "source": r.source, "status": r.status,
         "reason": r.reason, "requested_at": _iso(r.requested_at), "decided_at": _iso(r.decided_at),
         "decision_note": r.decision_note, "completed_at": _iso(r.completed_at), "results": r.results or {}}
    if user is not None:
        o["email"] = user.email
        o["full_name"] = user.full_name
    return o


PRODUCT_NAME = {"learn": "LARE Learn", "hire": "LARE Hire"}
GRIEVANCE_CONTACT = os.getenv("PRIVACY_GRIEVANCE_EMAIL", "info.market@lareitcloudsolutions.com")


def refusal_email(r: ErasureRequest, user: User) -> dict:
    """Merge variables of the privacy_erasure_refused email."""
    when = r.requested_at
    return {"email": user.email, "name": user.full_name or "Student",
            "product": PRODUCT_NAME.get(r.product, "LARE"),
            "requested_on": when.strftime("%d %B %Y").lstrip("0") if when else "an earlier date",
            "reason": r.decision_note or "", "contact": GRIEVANCE_CONTACT}


def request_erasure(s: Session, user: User, reason: str | None) -> dict:
    if not C.required(s, user):
        raise BadRequest("Staff accounts are closed through your college or LARE, not here.", code="staff_account")
    open_ = s.execute(select(ErasureRequest).where(ErasureRequest.user_id == user.id,
                                                   ErasureRequest.status == "pending")).scalars().first()
    if open_:
        raise Conflict("You already have an erasure request waiting", code="erasure_pending")
    r = ErasureRequest(user_id=user.id, product=user.product, source="request",
                       reason=(reason or "").strip()[:1000] or None)
    s.add(r)
    s.flush()
    return out(r)


def mine(s: Session, user: User) -> dict | None:
    r = s.execute(select(ErasureRequest).where(ErasureRequest.user_id == user.id)
                  .order_by(ErasureRequest.requested_at.desc())).scalars().first()
    return out(r) if r else None


def cancel(s: Session, user: User) -> dict:
    r = s.execute(select(ErasureRequest).where(ErasureRequest.user_id == user.id,
                                               ErasureRequest.status == "pending")).scalars().first()
    if not r:
        raise NotFound("No erasure request is waiting", code="no_erasure_request")
    r.status = "cancelled"
    r.decided_at = _now()
    r.decided_by = user.id
    return out(r)


def list_requests(s: Session, status: str | None) -> list[dict]:
    q = select(ErasureRequest).order_by(ErasureRequest.requested_at.desc()).limit(500)
    if status:
        q = q.where(ErasureRequest.status == status)
    rows = list(s.execute(q).scalars())
    users = {u.id: u for u in s.execute(select(User).where(User.id.in_([r.user_id for r in rows]))).scalars()} if rows else {}
    return [out(r, users.get(r.user_id)) for r in rows]


def decide(s: Session, rid: str, actor: str, approve: bool, note: str | None) -> ErasureRequest:
    r = s.get(ErasureRequest, rid)
    if not r:
        raise NotFound("Request not found", code="erasure_not_found")
    if r.status not in ("pending", "partial"):
        raise Conflict(f"This request is already {r.status}", code="erasure_closed")
    if not approve and not (note or "").strip():
        raise BadRequest("Give the reason for refusing (the person is told)", code="reason_required")
    r.decided_by = actor
    r.decided_at = _now()
    r.decision_note = (note or "").strip()[:1000] or None
    if not approve:
        r.status = "rejected"
    return r


def run(db, rid: str) -> dict:
    """Erase across services, then the account. Safe to run again (partial)."""
    from lare_common.service_client import ServiceClient
    with db.session() as s:
        r = s.get(ErasureRequest, rid)
        uid, product = r.user_id, (r.product if r.product in SERVICES else "learn")
        results = dict(r.results or {})
    client = ServiceClient("auth", default_roles=["super_admin"], timeout=60)
    failed = []
    for svc in SERVICES[product]:
        if (results.get(svc) or {}).get("ok"):
            continue
        try:
            resp = client.post(svc, PATH, {"user_id": uid}) or {}
            results[svc] = {"ok": True, "erased": resp.get("data") or {}}
        except Exception as e:  # noqa: BLE001 — record it, keep going, allow a retry
            log.warning("erasure %s: %s failed", rid, svc, exc_info=True)
            results[svc] = {"ok": False, "error": str(e)[:200]}
            failed.append(svc)
    with db.session() as s:
        r = s.get(ErasureRequest, rid)
        results["auth"] = {"ok": True, "erased": _erase_account(s, uid)}
        r.results = results
        r.status = "partial" if failed else "done"
        r.completed_at = None if failed else _now()
        return out(r)


def _erase_account(s: Session, uid: str) -> dict:
    u = s.get(User, uid)
    if not u:
        return {"user": 0}
    u.email = erased_email(uid)
    u.full_name = ERASED_NAME
    u.password_hash = hash_password(secrets.token_urlsafe(32), rounds=4)
    u.status = "disabled"
    u.email_verified = False
    u.mfa_enabled = False
    u.erased_at = u.erased_at or _now()
    n_tokens = s.execute(select(func.count(RefreshToken.id)).where(RefreshToken.user_id == uid)).scalar_one()
    for model in (RefreshToken, VerificationToken, UserRole, TeachingAssignment):
        for row in s.execute(select(model).where(model.user_id == uid)).scalars():
            s.delete(row)
    # The consent record stays as proof of what was agreed; who else it named goes.
    for c in s.execute(select(Consent).where(Consent.user_id == uid)).scalars():
        c.guardian_name = c.guardian_relation = c.guardian_contact = None
        c.ip = c.user_agent = None
    return {"user": 1, "sessions_ended": n_tokens}


# ---------------------------------------------------------------- retention
def due_for_retention(s: Session, now: datetime | None = None) -> list[tuple[str, str]]:
    """(user id, product) of students and candidates idle past the limit."""
    now = now or _now()
    out_ = []
    for product, years in RETENTION_YEARS.items():
        cutoff = now - timedelta(days=365 * years)
        seen = func.coalesce(User.last_seen_at, User.created_at)
        rows = s.execute(select(User).where(User.product == product, User.erased_at.is_(None),
                                            seen < cutoff)).scalars()
        for u in rows:
            if not C.required(s, u):  # staff: not this rule
                continue
            pending = s.execute(select(ErasureRequest.id).where(
                ErasureRequest.user_id == u.id, ErasureRequest.status.in_(("pending", "partial")),
                ErasureRequest.source == "retention")).first()
            if not pending:
                out_.append((u.id, product))
    return out_


def retention_pass(db) -> int:
    with db.session() as s:
        due = due_for_retention(s)
        ids = []
        for uid, product in due:
            years = RETENTION_YEARS[product]
            r = ErasureRequest(user_id=uid, product=product, source="retention", status="pending",
                               reason=f"No sign-in for {years} years (retention period in the privacy notice)",
                               decided_by="system", decided_at=_now())
            s.add(r)
            s.flush()
            ids.append(r.id)
        # Partial erasures from earlier passes are retried.
        ids += [i for (i,) in s.execute(select(ErasureRequest.id).where(ErasureRequest.status == "partial"))]
    for rid in dict.fromkeys(ids):
        try:
            run(db, rid)
        except Exception:  # noqa: BLE001
            log.warning("retention erasure %s failed", rid, exc_info=True)
    return len(due)


def start_jobs(app, db) -> None:
    """Once a day, one worker at a time (Redis lock when Redis is configured)."""
    if os.getenv("PRIVACY_JOBS", "1") != "1":
        return
    from lare_common.redis_helper import get_redis
    cfg = app.config["LARE"]

    def loop():
        time.sleep(60)
        while True:
            try:
                r = get_redis(getattr(cfg, "REDIS_URL", None) or os.getenv("REDIS_URL"))
                mine_ = True
                if r is not None:
                    mine_ = bool(r.set("privacy:retention:lock", str(os.getpid()), nx=True, ex=23 * 3600))
                if mine_:
                    with app.app_context():
                        n = retention_pass(db)
                        if n:
                            log.info("retention: erased %s idle accounts", n)
            except Exception:  # noqa: BLE001 — never let upkeep kill the worker
                log.warning("retention pass failed", exc_info=True)
            time.sleep(24 * 3600)

    threading.Thread(target=loop, name="privacy-retention", daemon=True).start()
