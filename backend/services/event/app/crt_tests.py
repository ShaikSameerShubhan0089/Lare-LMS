"""Pre-test and post-test for training events (CRT, workshops, FDP/SDP).

Each event can name two LMS assessments: a pre-test taken before the training
and a post-test taken after. Staff open each one with an event setting
(pre_test_open / post_test_open). A student takes each once. The improvement
report pairs the two scores per student, so the college sees what the
training changed."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden

from . import clients
from .core import Ctx, conflict, iso, now, settings_of, student_name
from .models import Enrollment, Student, TestAttempt

KINDS = ("pre", "post")


def _assessment(c: Ctx, kind: str) -> str | None:
    if kind not in KINDS:
        raise BadRequest("Test must be pre or post", code="BAD_TEST_KIND")
    return c.event.pre_assessment_id if kind == "pre" else c.event.post_assessment_id


def _open(c: Ctx, kind: str) -> bool:
    return c.event.state != "closed" and bool(settings_of(c.event).get(f"{kind}_test_open"))


def _row(s: Session, c: Ctx, student_id: str, kind: str) -> TestAttempt | None:
    return s.execute(select(TestAttempt).where(
        TestAttempt.event_id == c.event.id, TestAttempt.student_id == student_id,
        TestAttempt.kind == kind)).scalar_one_or_none()


def status(s: Session, c: Ctx) -> dict:
    st = c.require_student()
    out = {}
    for k in KINDS:
        row = _row(s, c, st.id, k)
        out[k] = {"configured": bool(_assessment(c, k)), "open": _open(c, k),
                  "submitted": bool(row and row.submitted_at),
                  "percentage": row.percentage if row and row.submitted_at else None}
    pre, post = out["pre"]["percentage"], out["post"]["percentage"]
    out["gain"] = round(post - pre, 1) if pre is not None and post is not None else None
    return out


def start(s: Session, c: Ctx, kind: str) -> dict:
    st = c.require_student()
    aid = _assessment(c, kind)
    if not aid:
        raise conflict("NO_TEST", f"This event has no {kind}-test")
    if not _open(c, kind):
        raise conflict("TEST_CLOSED", f"The {kind}-test is not open")
    if kind == "post" and settings_of(c.event).get("post_needs_pre", True):
        pre = _row(s, c, st.id, "pre")
        if c.event.pre_assessment_id and not (pre and pre.submitted_at):
            raise conflict("PRE_TEST_FIRST", "Take the pre-test before the post-test")
    row = _row(s, c, st.id, kind)
    if row and row.submitted_at:
        raise conflict("TEST_DONE", f"You have already taken the {kind}-test")
    out = clients.quiz_start(aid, c.user_id)
    if not out.get("attempt_id"):
        raise conflict("TEST_UNAVAILABLE", "The test could not be started")
    if row is None:
        s.add(TestAttempt(event_id=c.event.id, student_id=st.id, kind=kind, attempt_id=out["attempt_id"]))
    else:
        row.attempt_id = out["attempt_id"]
    s.flush()
    return out


def submit(s: Session, c: Ctx, kind: str, answers: dict) -> dict:
    st = c.require_student()
    _assessment(c, kind)
    row = _row(s, c, st.id, kind)
    if not row:
        raise conflict("TEST_NOT_STARTED", "Start the test first")
    if row.submitted_at:
        raise conflict("TEST_DONE", f"You have already taken the {kind}-test")
    res = clients.quiz_submit(row.attempt_id, c.user_id, answers or {})
    row.percentage = round(float(res.get("percentage") or 0), 1)
    row.submitted_at = now()
    s.flush()
    return {"kind": kind, "percentage": row.percentage}


def report(s: Session, c: Ctx) -> dict:
    if not (c.is_staff or c.is_super):
        raise Forbidden("Only event staff can see the test report", code="FORBIDDEN_ROLE")
    enrolled = s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id).where(
        Enrollment.event_id == c.event.id, Enrollment.status != "removed")).scalars().all()
    rows = {(r.student_id, r.kind): r for r in s.execute(select(TestAttempt).where(
        TestAttempt.event_id == c.event.id, TestAttempt.submitted_at.is_not(None))).scalars()}
    students = []
    for st in sorted(enrolled, key=lambda x: x.roll_no or ""):
        pre, post = rows.get((st.id, "pre")), rows.get((st.id, "post"))
        p1 = pre.percentage if pre else None
        p2 = post.percentage if post else None
        students.append({"student_id": st.id, "roll_no": st.roll_no, "name": student_name(st),
                         "branch": st.branch, "pre": p1, "post": p2,
                         "gain": round(p2 - p1, 1) if p1 is not None and p2 is not None else None,
                         "pre_at": iso(pre.submitted_at) if pre else None,
                         "post_at": iso(post.submitted_at) if post else None})
    both = [x for x in students if x["gain"] is not None]

    def avg(vals):
        vals = [v for v in vals if v is not None]
        return round(sum(vals) / len(vals), 1) if vals else None

    bands = {"0-39": 0, "40-59": 0, "60-79": 0, "80-100": 0}

    def band(v):
        return "0-39" if v < 40 else "40-59" if v < 60 else "60-79" if v < 80 else "80-100"

    pre_bands, post_bands = dict(bands), dict(bands)
    for x in students:
        if x["pre"] is not None:
            pre_bands[band(x["pre"])] += 1
        if x["post"] is not None:
            post_bands[band(x["post"])] += 1
    return {
        "configured": {"pre": bool(c.event.pre_assessment_id), "post": bool(c.event.post_assessment_id)},
        "open": {k: _open(c, k) for k in KINDS},
        "enrolled": len(students),
        "took_pre": sum(1 for x in students if x["pre"] is not None),
        "took_post": sum(1 for x in students if x["post"] is not None),
        "took_both": len(both),
        "avg_pre": avg([x["pre"] for x in students]),
        "avg_post": avg([x["post"] for x in students]),
        # Gain is measured only on students who took both, so absentees don't skew it.
        "avg_gain": avg([x["gain"] for x in both]),
        "improved": sum(1 for x in both if x["gain"] > 0),
        "bands": {"pre": pre_bands, "post": post_bands},
        "students": students,
    }
