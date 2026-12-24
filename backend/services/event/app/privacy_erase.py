"""Erase a student's identity from workshops and events (DPDP). Attendance,
scores and certificates stay for the college's activity files, without the name."""
from __future__ import annotations

from sqlalchemy import select

from lare_common.privacy import ERASED_NAME, erased_email, scrub

from . import models as M

FORMER = "Former student"


def erase(s, uid: str) -> dict:
    sids = [i for (i,) in s.execute(select(M.Student.id).where(M.Student.user_id == uid))]
    out = {"students": scrub(s, M.Student, M.Student.user_id == uid, {
        "full_name": "Removed", "confirmed_name": "Removed", "email": lambda r: f"anon-{r.id[:8]}@removed.invalid",
        "phone": "0000000000", "github_username": None, "roll_no": lambda r: f"ERASED-{r.id[:8]}"})}
    if sids:
        out["certificates"] = scrub(s, M.Certificate, M.Certificate.student_id.in_(sids),
                                    {"name_on_cert": "Removed", "roll_no": None})
        out["name_corrections"] = scrub(s, M.NameCorrection, M.NameCorrection.student_id.in_(sids),
                                        {"current_name": "Removed", "requested_name": "Removed"})
    out["requests"] = scrub(s, M.EnrollmentRequest, M.EnrollmentRequest.user_id == uid, {
        "full_name": "Removed", "email": erased_email(uid), "phone": "", "proof_file_id": None, "note": None,
        "roll_no": lambda r: f"ERASED-{r.id[:8]}"})
    out["members"] = scrub(s, M.ChannelMember, M.ChannelMember.user_id == uid, {"display_name": FORMER})
    out["messages"] = scrub(s, M.Message, M.Message.sender_user_id == uid, {"sender_name": FORMER})
    out["comments"] = scrub(s, M.Comment, M.Comment.user_id == uid, {"author_name": FORMER})
    out["report_comments"] = scrub(s, M.ProjectReportComment, M.ProjectReportComment.user_id == uid, {"author_name": FORMER})
    out["prefs"] = scrub(s, M.UserPref, M.UserPref.user_id == uid, {"display_name": ERASED_NAME})
    return out
