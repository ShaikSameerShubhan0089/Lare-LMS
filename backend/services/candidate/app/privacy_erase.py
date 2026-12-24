"""Erase a drive candidate's profile (DPDP). Scores, interview ratings and the
evidence ledger stay for the drive's integrity, keyed only by the anonymous id."""
from __future__ import annotations

from sqlalchemy import select

from lare_common.privacy import ERASED_NAME, drop, erased_email, scrub

from . import models as M


def erase(s, uid: str) -> dict:
    cids = [i for (i,) in s.execute(select(M.Candidate.id).where(M.Candidate.user_id == uid))]
    out = {}
    if cids:
        out["education"] = drop(s, M.Education, M.Education.candidate_id.in_(cids))
        out["skills"] = drop(s, M.Skill, M.Skill.candidate_id.in_(cids))
        out["projects"] = drop(s, M.Project, M.Project.candidate_id.in_(cids))
    out["candidate"] = scrub(s, M.Candidate, M.Candidate.user_id == uid, {
        "full_name": ERASED_NAME, "first_name": None, "last_name": None, "email": erased_email(uid),
        "phone": None, "roll_number": None, "cgpa": None, "photo_file_id": None, "resume_file_id": None,
        "branch": None})
    return out
