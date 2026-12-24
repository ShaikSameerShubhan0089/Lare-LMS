"""Erase a student's AI tutor conversations (DPDP)."""
from __future__ import annotations

from sqlalchemy import select

from lare_common.privacy import drop

from .models import TutorMessage, TutorSession


def erase(s, uid: str) -> dict:
    sids = [i for (i,) in s.execute(select(TutorSession.id).where(TutorSession.learner_id == uid))]
    msgs = drop(s, TutorMessage, TutorMessage.session_id.in_(sids)) if sids else 0
    s.flush()
    return {"messages": msgs, "sessions": drop(s, TutorSession, TutorSession.id.in_(sids)) if sids else 0}
