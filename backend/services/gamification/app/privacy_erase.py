"""Erase a student's display name from leaderboards (DPDP)."""
from __future__ import annotations

from lare_common.privacy import scrub

from .models import LevelState


def erase(s, uid: str) -> dict:
    return {"levels": scrub(s, LevelState, LevelState.learner_id == uid, {"display_name": "Former student"})}
