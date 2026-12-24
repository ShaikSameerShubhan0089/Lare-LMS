"""Which drives a recruiter may work on (DPDP: candidates' data only to the
recruiters of the drives they registered for)."""
from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, NotFound

from .models import Drive, DriveAccessCode, DriveRecruiter, Registration


def scope(s: Session, user_id: str) -> dict:
    drives = [d for (d,) in s.execute(select(Drive.id).where(or_(
        Drive.created_by == user_id,
        Drive.id.in_(select(DriveRecruiter.drive_id).where(DriveRecruiter.user_id == user_id)))))]
    cands = [c for (c,) in s.execute(select(Registration.candidate_id).where(
        Registration.drive_id.in_(drives)).distinct())] if drives else []
    return {"drives": drives, "candidates": cands}


def access_code_drive(s: Session, code_id: str):
    ac = s.get(DriveAccessCode, code_id)
    return (ac.drive_id if ac else None), None


def list_for(s: Session, drive_id: str) -> list[dict]:
    if not s.get(Drive, drive_id):
        raise NotFound("Drive not found", code="drive_not_found")
    d = s.get(Drive, drive_id)
    rows = list(s.execute(select(DriveRecruiter).where(DriveRecruiter.drive_id == drive_id)
                          .order_by(DriveRecruiter.created_at)).scalars())
    out = [{"user_id": r.user_id, "added_by": r.added_by, "created_at": r.created_at.isoformat() if r.created_at else None,
            "creator": False} for r in rows]
    if d.created_by and all(x["user_id"] != d.created_by for x in out):
        out.insert(0, {"user_id": d.created_by, "added_by": None, "created_at": None, "creator": True})
    return out


def add(s: Session, drive_id: str, user_id: str, actor: str) -> dict:
    if not user_id:
        raise BadRequest("user_id required", code="user_id_required")
    if not s.get(Drive, drive_id):
        raise NotFound("Drive not found", code="drive_not_found")
    if not s.execute(select(DriveRecruiter).where(DriveRecruiter.drive_id == drive_id,
                                                  DriveRecruiter.user_id == user_id)).first():
        s.add(DriveRecruiter(drive_id=drive_id, user_id=user_id, added_by=actor))
        s.flush()
    return {"drive_id": drive_id, "user_id": user_id}


def remove(s: Session, drive_id: str, user_id: str) -> dict:
    for r in s.execute(select(DriveRecruiter).where(DriveRecruiter.drive_id == drive_id,
                                                    DriveRecruiter.user_id == user_id)).scalars():
        s.delete(r)
    return {"removed": True}
