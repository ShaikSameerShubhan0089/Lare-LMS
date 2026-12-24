"""Erase a student's certificates (DPDP): the verification page stops naming them."""
from __future__ import annotations

from lare_common.privacy import scrub

from .models import Certificate


def erase(s, uid: str) -> dict:
    return {"certificates": scrub(s, Certificate, Certificate.learner_id == uid,
                                  {"holder_name": "Removed", "status": "revoked"})}
