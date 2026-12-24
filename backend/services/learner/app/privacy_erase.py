"""Erase a student's identifying data from LARE Learn learner records (DPDP)."""
from __future__ import annotations

from sqlalchemy import select

from lare_common.privacy import ERASED_NAME, drop, erased_email, scrub

from . import models as M

FORMER = "Former student"


def erase(s, uid: str) -> dict:
    out = {}
    lids = [i for (i,) in s.execute(select(M.Learner.id).where(M.Learner.user_id == uid))]
    if lids:
        out["resumes"] = drop(s, M.Resume, M.Resume.learner_id.in_(lids))
        out["skills"] = drop(s, M.Skill, M.Skill.learner_id.in_(lids))
        out["projects"] = drop(s, M.Project, M.Project.learner_id.in_(lids))
    out["learner"] = scrub(s, M.Learner, M.Learner.user_id == uid, {
        "full_name": ERASED_NAME, "email": erased_email(uid), "roll_no": lambda r: f"ERASED-{r.id[:8]}",
        "cgpa": None, "photo_file_id": None})
    out["mock_interviews"] = scrub(s, M.MockInterview, M.MockInterview.user_id == uid, {"answers": []})
    out["comm_attempts"] = scrub(s, M.CommAttempt, M.CommAttempt.user_id == uid, {"transcript": ""})
    out["gd"] = scrub(s, M.GdParticipant, M.GdParticipant.user_id == uid,
                      {"name": FORMER, "roll_no": None, "transcript": ""})
    out["experiences"] = scrub(s, M.InterviewExperience, M.InterviewExperience.user_id == uid, {"author_name": FORMER})
    out["doubts"] = scrub(s, M.Doubt, M.Doubt.user_id == uid, {"author_name": FORMER})
    out["doubt_answers"] = scrub(s, M.DoubtAnswer, M.DoubtAnswer.user_id == uid, {"author_name": FORMER})
    out["library"] = drop(s, M.LibraryItem, M.LibraryItem.user_id == uid)
    out["decks"] = drop(s, M.StudyDeck, M.StudyDeck.user_id == uid)
    out["paper_comments"] = scrub(s, M.PaperComment, M.PaperComment.author_id == uid, {"author_name": FORMER})
    # Papers and innovation cases are college records (NAAC/NBA): their content
    # stays, the person's name and roll number in the author lists go.
    out["paper_authors"] = _people(s, M.ResearchPaper, "authors", uid)
    out["innovation_members"] = _people(s, M.InnovationCase, "members", uid)
    out["offers"] = scrub(s, M.Offer, M.Offer.user_id == uid, {"location": None, "staff_note": None, "letter_url": None})
    return out


def _people(s, model, field: str, uid: str) -> int:
    n = 0
    for row in s.execute(select(model)).scalars():
        people = getattr(row, field) or []
        if not any(isinstance(p, dict) and p.get("user_id") == uid for p in people):
            continue
        setattr(row, field, [{**p, "name": FORMER, "roll_no": None} if isinstance(p, dict) and p.get("user_id") == uid else p
                             for p in people])
        n += 1
    return n
