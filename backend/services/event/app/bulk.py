"""Bulk-change safety (FR-ADM-4, NFR-6): a change of 10 or more records needs a
confirmation that states the count, and is recorded so it can be undone for 7
days. Nothing here can clear a whole table."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import DateTime, select
from sqlalchemy.orm import Session

from lare_common.errors import NotFound

from . import models
from .core import Ctx, audit, conflict, iso, now, parse_dt

CONFIRM_AT = 10
UNDO_DAYS = 7

_MODELS = {m.__tablename__: m for m in (
    models.Student, models.Enrollment, models.Attendance, models.TeamMember, models.Team,
    models.Certificate, models.Moderation, models.Score)}


def require_confirm(n: int, confirm: int | None, what: str) -> None:
    if n >= CONFIRM_AT and confirm != n:
        raise conflict("CONFIRM_REQUIRED", f"This will change {n} {what}. Confirm to continue.",
                       {"count": n, "what": what})


def row_state(obj) -> dict:
    out = {}
    for col in obj.__table__.columns:
        v = getattr(obj, col.key)
        out[col.key] = iso(v) if isinstance(v, datetime) else v
    return out


class Recorder:
    """Collects the before-image of every row a bulk action touches."""

    def __init__(self):
        self.items: list[dict] = []

    def changed(self, obj) -> None:
        self.items.append({"t": obj.__tablename__, "id": obj.id, "before": row_state(obj)})

    def created(self, obj) -> None:
        self.items.append({"t": obj.__tablename__, "id": obj.id, "before": None})

    def save(self, s: Session, c: Ctx, kind: str, count: int, reason: str | None) -> models.BulkOp:
        op = models.BulkOp(event_id=c.event.id, kind=kind, count=count, undo=self.items,
                           created_by=c.user_id, reason=reason)
        s.add(op)
        s.flush()
        return op


def _restore(obj, before: dict) -> None:
    for col in obj.__table__.columns:
        if col.key in ("id",) or col.key not in before:
            continue
        v = before[col.key]
        if isinstance(col.type, DateTime):
            v = parse_dt(v) if v else None
        setattr(obj, col.key, v)


def undo(s: Session, c: Ctx, op_id: str) -> dict:
    c.require("admin")
    op = s.get(models.BulkOp, op_id)
    if not op or op.event_id != c.event.id:
        raise NotFound("Bulk change not found", code="BULK_NOT_FOUND")
    if op.undone_at:
        raise conflict("ALREADY_UNDONE", "This change was already undone")
    created = op.created_at if op.created_at.tzinfo else op.created_at.replace(tzinfo=now().tzinfo)
    if now() - created > timedelta(days=UNDO_DAYS):
        raise conflict("UNDO_EXPIRED", "Bulk changes can be undone for 7 days only")
    n = 0
    for item in reversed(op.undo or []):
        model = _MODELS.get(item["t"])
        if not model:
            continue
        obj = s.get(model, item["id"])
        if item["before"] is None:
            if obj is not None:
                s.delete(obj)
                n += 1
        elif obj is not None:
            _restore(obj, item["before"])
            n += 1
        else:
            obj = model()
            _restore(obj, item["before"])
            obj.id = item["id"]
            s.add(obj)
            n += 1
        s.flush()
    op.undone_at, op.undone_by = now(), c.user_id
    audit(s, c.user_id, c.event.id, "bulk", op.id, "undo", {"kind": op.kind, "count": op.count},
          {"restored": n}, None)
    return {"id": op.id, "restored": n}


def list_ops(s: Session, c: Ctx) -> list[dict]:
    c.require("admin")
    cutoff = now() - timedelta(days=UNDO_DAYS)
    rows = s.execute(select(models.BulkOp).where(models.BulkOp.event_id == c.event.id)
                     .order_by(models.BulkOp.created_at.desc()).limit(100)).scalars()
    out = []
    for op in rows:
        created = op.created_at if op.created_at.tzinfo else op.created_at.replace(tzinfo=now().tzinfo)
        out.append({"id": op.id, "kind": op.kind, "count": op.count, "reason": op.reason,
                    "created_by": op.created_by, "created_at": iso(op.created_at),
                    "undone_at": iso(op.undone_at), "can_undo": not op.undone_at and created >= cutoff})
    return out
