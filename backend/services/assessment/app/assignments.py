"""Assignments and lab records: faculty set coursework for a slice of students
(college, optionally one batch, branch or year); students submit a written
answer, a link or a file; faculty grade it overall or against a rubric, or
return it for rework.

A student's slice (college, batch, branch, year) comes from the Learner
service, so targeting always follows the student's current record."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lare_common.auth_context import Identity
from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound
from lare_common.security import new_id
from lare_common.service_client import ServiceClient

from .models import Assignment, AssignmentSubmission
from .schemas import AssignmentIn, AssignmentPatchIn, GradeSubmissionIn, SubmissionIn

log = logging.getLogger("lare-assessment")

_LEARNER = ServiceClient("lms-assessment", default_roles=["student"], timeout=5)

PLATFORM = ("super_admin", "company_admin")
SETTERS = ("super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod")


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _aware(d: datetime | None) -> datetime | None:
    # SQLite hands back naive datetimes; treat them as UTC.
    if d is not None and d.tzinfo is None:
        return d.replace(tzinfo=timezone.utc)
    return d


def _parse_due(v: str | None) -> datetime | None:
    if not v:
        return None
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError as e:
        raise BadRequest("due_at must be an ISO date-time", code="bad_due_at") from e
    return _aware(d)


def learner_slice(user_id: str) -> dict | None:
    """The student's college, batch, branch and year (Learner service).
    Module-level so tests can replace it."""
    try:
        resp = _LEARNER.get("lms-learner", "/lms/v1/learners/me", user_id=user_id)
        return (resp or {}).get("data")
    except Exception:  # noqa: BLE001
        log.warning("learner lookup failed for an assignment request")
        return None


def _visible_to(a: Assignment, sl: dict | None) -> bool:
    if not sl:
        return False
    if a.college_id and a.college_id != sl.get("college_id"):
        return False
    if a.cohort_id and a.cohort_id != sl.get("cohort_id"):
        return False
    if a.branch_id and a.branch_id != sl.get("branch_id"):
        return False
    if a.year_no and a.year_no != sl.get("year_no"):
        return False
    return True


def _can_manage(a: Assignment, ident: Identity) -> bool:
    if ident.has_role(*PLATFORM) or a.created_by == ident.user_id:
        return True
    return bool(a.college_id and a.college_id in (ident.college_ids or []))


def out(a: Assignment, extra: dict | None = None) -> dict:
    d = {
        "id": a.id, "title": a.title, "instructions": a.instructions, "kind": a.kind,
        "subject": a.subject, "college_id": a.college_id, "cohort_id": a.cohort_id,
        "branch_id": a.branch_id, "year_no": a.year_no,
        "due_at": _aware(a.due_at).isoformat() if a.due_at else None,
        "max_marks": a.max_marks, "rubric": a.rubric or [], "allow_late": a.allow_late,
        "status": a.status, "created_by": a.created_by,
        "created_at": _aware(a.created_at).isoformat() if a.created_at else None,
    }
    if extra:
        d.update(extra)
    return d


def sub_out(x: AssignmentSubmission) -> dict:
    return {
        "id": x.id, "assignment_id": x.assignment_id, "learner_id": x.learner_id,
        "learner_name": x.learner_name, "answer_text": x.answer_text, "link_url": x.link_url,
        "file_id": x.file_id, "late": x.late, "status": x.status, "marks": x.marks,
        "rubric_scores": x.rubric_scores or [], "feedback": x.feedback,
        "submitted_at": _aware(x.submitted_at).isoformat() if x.submitted_at else None,
        "graded_at": _aware(x.graded_at).isoformat() if x.graded_at else None,
    }


# ---------------------------------------------------------------- staff
def create(s: Session, ident: Identity, data: AssignmentIn) -> Assignment:
    college = data.college_id
    if not ident.has_role(*PLATFORM):
        mine = ident.college_ids or []
        if college and mine and college not in mine:
            raise Forbidden("You can set assignments only for your own college",
                            code="college_out_of_scope")
        college = college or (mine[0] if mine else None)
    if data.rubric:
        total = sum(r.max for r in data.rubric)
        if abs(total - data.max_marks) > 1e-6:
            raise BadRequest("Rubric marks must add up to the assignment's max marks",
                             code="rubric_total_mismatch")
    a = Assignment(
        id=new_id(), title=data.title.strip(), instructions=data.instructions, kind=data.kind,
        subject=(data.subject or "").strip() or None, college_id=college,
        cohort_id=data.cohort_id or None, branch_id=data.branch_id or None,
        year_no=data.year_no, due_at=_parse_due(data.due_at), max_marks=data.max_marks,
        rubric=[r.model_dump() for r in data.rubric], allow_late=data.allow_late,
        status="open", created_by=ident.user_id)
    s.add(a)
    s.flush()
    return a


def list_for_staff(s: Session, ident: Identity) -> list[dict]:
    q = select(Assignment).order_by(Assignment.created_at.desc())
    if not ident.has_role(*PLATFORM):
        conds = [Assignment.created_by == ident.user_id]
        if ident.college_ids:
            conds.append(Assignment.college_id.in_(ident.college_ids))
        q = q.where(or_(*conds))
    rows = s.execute(q.limit(300)).scalars().all()
    counts = dict(s.execute(
        select(AssignmentSubmission.assignment_id, func.count())
        .where(AssignmentSubmission.assignment_id.in_([a.id for a in rows] or [""]))
        .group_by(AssignmentSubmission.assignment_id)).all())
    graded = dict(s.execute(
        select(AssignmentSubmission.assignment_id, func.count())
        .where(AssignmentSubmission.assignment_id.in_([a.id for a in rows] or [""]),
               AssignmentSubmission.status == "graded")
        .group_by(AssignmentSubmission.assignment_id)).all())
    return [out(a, {"submissions": counts.get(a.id, 0), "graded": graded.get(a.id, 0)}) for a in rows]


def _get(s: Session, aid: str) -> Assignment:
    a = s.get(Assignment, aid)
    if not a:
        raise NotFound("Assignment not found", code="assignment_not_found")
    return a


def patch(s: Session, ident: Identity, aid: str, data: AssignmentPatchIn) -> Assignment:
    a = _get(s, aid)
    if not _can_manage(a, ident):
        raise Forbidden("Not permitted to change this assignment")
    if data.status:
        a.status = data.status
    if data.due_at is not None:
        a.due_at = _parse_due(data.due_at)
    if data.instructions is not None:
        a.instructions = data.instructions
    s.flush()
    return a


def submissions(s: Session, ident: Identity, aid: str) -> dict:
    a = _get(s, aid)
    if not _can_manage(a, ident):
        raise Forbidden("Not permitted to view these submissions")
    rows = s.execute(select(AssignmentSubmission)
                     .where(AssignmentSubmission.assignment_id == aid)
                     .order_by(AssignmentSubmission.submitted_at)).scalars().all()
    return {"assignment": out(a), "submissions": [sub_out(x) for x in rows]}


def grade(s: Session, ident: Identity, sub_id: str, data: GradeSubmissionIn) -> AssignmentSubmission:
    x = s.get(AssignmentSubmission, sub_id)
    if not x:
        raise NotFound("Submission not found", code="submission_not_found")
    a = _get(s, x.assignment_id)
    if not _can_manage(a, ident):
        raise Forbidden("Not permitted to grade this assignment")
    if data.return_for_rework:
        x.status = "returned"
        x.feedback = data.feedback
        x.graded_by, x.graded_at = ident.user_id, _now()
        s.flush()
        return x
    if a.rubric:
        maxes = {r["criterion"]: float(r["max"]) for r in a.rubric}
        given = {r.criterion: r.score for r in data.rubric_scores}
        if set(given) != set(maxes):
            raise BadRequest("Score every rubric criterion", code="rubric_incomplete")
        for k, v in given.items():
            if v > maxes[k]:
                raise BadRequest(f"'{k}' is out of {maxes[k]:g}", code="score_above_max")
        x.rubric_scores = [{"criterion": k, "score": given[k]} for k in maxes]
        x.marks = round(sum(given.values()), 2)
    else:
        if data.marks is None:
            raise BadRequest("Enter the marks", code="marks_required")
        if data.marks > a.max_marks:
            raise BadRequest(f"Marks are out of {a.max_marks:g}", code="score_above_max")
        x.marks = round(data.marks, 2)
    x.status = "graded"
    x.feedback = data.feedback
    x.graded_by, x.graded_at = ident.user_id, _now()
    s.flush()
    return x


# ---------------------------------------------------------------- students
def list_for_student(s: Session, user_id: str) -> list[dict]:
    sl = learner_slice(user_id)
    if not sl:
        return []
    q = select(Assignment).order_by(Assignment.due_at.is_(None), Assignment.due_at, Assignment.created_at.desc())
    if sl.get("college_id"):
        q = q.where(or_(Assignment.college_id.is_(None), Assignment.college_id == sl["college_id"]))
    rows = [a for a in s.execute(q.limit(500)).scalars().all() if _visible_to(a, sl)]
    mine = {x.assignment_id: x for x in s.execute(
        select(AssignmentSubmission).where(AssignmentSubmission.learner_id == user_id,
                                           AssignmentSubmission.assignment_id.in_([a.id for a in rows] or [""]))
    ).scalars().all()}
    return [out(a, {"my_submission": sub_out(mine[a.id]) if a.id in mine else None}) for a in rows]


def detail_for_student(s: Session, user_id: str, aid: str) -> dict:
    a = _get(s, aid)
    if not _visible_to(a, learner_slice(user_id)):
        raise NotFound("Assignment not found", code="assignment_not_found")
    x = s.execute(select(AssignmentSubmission).where(
        AssignmentSubmission.assignment_id == aid,
        AssignmentSubmission.learner_id == user_id)).scalar_one_or_none()
    return out(a, {"my_submission": sub_out(x) if x else None})


def submit(s: Session, user_id: str, name: str | None, aid: str, data: SubmissionIn) -> AssignmentSubmission:
    a = _get(s, aid)
    sl = learner_slice(user_id)
    if not _visible_to(a, sl):
        raise NotFound("Assignment not found", code="assignment_not_found")
    if a.status != "open":
        raise Conflict("This assignment is closed", code="assignment_closed")
    if not (data.answer_text.strip() or data.link_url or data.file_id):
        raise BadRequest("Write an answer, add a link or attach a file", code="empty_submission")
    now = _now()
    due = _aware(a.due_at)
    late = bool(due and now > due)
    if late and not a.allow_late:
        raise Conflict("The deadline has passed", code="deadline_passed")
    x = s.execute(select(AssignmentSubmission).where(
        AssignmentSubmission.assignment_id == aid,
        AssignmentSubmission.learner_id == user_id)).scalar_one_or_none()
    if x and x.status == "graded":
        raise Conflict("This submission is already graded", code="already_graded")
    if not x:
        x = AssignmentSubmission(id=new_id(), assignment_id=aid, learner_id=user_id)
        s.add(x)
    x.learner_name = name or (sl or {}).get("full_name")
    x.answer_text = data.answer_text
    x.link_url = (data.link_url or "").strip() or None
    x.file_id = data.file_id or None
    x.submitted_at, x.late, x.status = now, late, "submitted"
    x.marks, x.rubric_scores = None, []
    s.flush()
    return x
