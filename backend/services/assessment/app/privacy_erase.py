"""Erase a student's identifying data from assessments (DPDP). Scores stay for
the class's records, keyed only by the anonymous account id."""
from __future__ import annotations

from lare_common.privacy import ERASED_NAME, scrub

from . import models as M

FORMER = "Former student"


def erase(s, uid: str) -> dict:
    return {
        "wallet": scrub(s, M.WalletCredential, M.WalletCredential.learner_id == uid,
                        {"subject_name": "Removed", "revoked": True}),
        "assignments": scrub(s, M.AssignmentSubmission, M.AssignmentSubmission.learner_id == uid,
                             {"learner_name": FORMER}),
        "contests": scrub(s, M.ContestEntry, M.ContestEntry.user_id == uid, {"name": FORMER}),
        "ratings": scrub(s, M.UserRating, M.UserRating.user_id == uid, {"name": ERASED_NAME}),
        "writing": scrub(s, M.WritingAttempt, M.WritingAttempt.learner_id == uid, {"text": ""}),
    }
