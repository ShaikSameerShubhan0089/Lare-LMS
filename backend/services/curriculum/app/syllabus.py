"""University syllabus mapping and exam prep.

Faculty enter a subject's syllabus (university, regulation, semester, units and
topics), map each unit to LMS lessons and tick units off as they are taught.
They add important questions and previous-paper questions per unit. Students
see the syllabi for their college, branch and current year, open the mapped
lessons, and mark each question as practised or confident, which gives a
per-unit and per-subject exam readiness figure.

A syllabus with no college is shared by every college (platform admins only).
A student's college, branch and year come from the Learner service."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lare_common.auth_context import Identity
from lare_common.errors import BadRequest, Forbidden, NotFound
from lare_common.service_client import ServiceClient

from .models import ExamPrepMark, ExamQuestion, Lesson, Module, Syllabus, SyllabusUnit
from .schemas import ExamQuestionsIn, PrepMarkIn, SyllabusIn, UnitIn, UnitPatchIn

log = logging.getLogger("lare-curriculum")
_LEARNER = ServiceClient("lms-curriculum", default_roles=["student"], timeout=5)

PLATFORM = ("super_admin", "company_admin")
EDITORS = ("super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod")
VIEWERS = EDITORS + ("tpo", "principal", "dean")


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def learner_slice(user_id: str) -> dict | None:
    """The student's college, branch and year. Module-level so tests can replace it."""
    try:
        resp = _LEARNER.get("lms-learner", "/lms/v1/learners/me", user_id=user_id)
        return (resp or {}).get("data")
    except Exception:  # noqa: BLE001
        log.warning("learner lookup failed for a syllabus request")
        return None


# ---------------------------------------------------------------- access
def _get(s: Session, sid: str) -> Syllabus:
    sy = s.get(Syllabus, sid)
    if not sy:
        raise NotFound("Syllabus not found", code="syllabus_not_found")
    return sy


def _can_edit(sy: Syllabus, ident: Identity) -> bool:
    if ident.has_role(*PLATFORM):
        return True
    if not ident.has_role(*EDITORS) or sy.college_id is None:
        return False
    return sy.created_by == ident.user_id or sy.college_id in (ident.college_ids or [])


def _must_edit(sy: Syllabus, ident: Identity) -> None:
    if not _can_edit(sy, ident):
        raise Forbidden("You cannot change this syllabus", code="syllabus_forbidden")


def _student_sees(sy: Syllabus, sl: dict | None, all_semesters: bool) -> bool:
    if not sl:
        return False
    if sy.college_id and sy.college_id != sl.get("college_id"):
        return False
    if sy.branch_id and sy.branch_id != sl.get("branch_id"):
        return False
    year = sl.get("year_no")
    if not all_semesters and year and sy.semester not in (2 * year - 1, 2 * year):
        return False
    return True


def _staff_sees(sy: Syllabus, ident: Identity) -> bool:
    if ident.has_role(*PLATFORM):
        return True
    return sy.college_id is None or sy.college_id in (ident.college_ids or [])


def _can_view(s: Session, sy: Syllabus, ident: Identity) -> bool:
    if ident.has_role("student") and not ident.has_role(*VIEWERS):
        return _student_sees(sy, learner_slice(ident.user_id), all_semesters=True)
    return _staff_sees(sy, ident)


# ---------------------------------------------------------------- serialise
def _unit_out(u: SyllabusUnit) -> dict:
    return {"id": u.id, "unit_no": u.unit_no, "title": u.title, "topics": u.topics or [],
            "hours": u.hours, "lesson_ids": u.lesson_ids or [], "covered": bool(u.covered),
            "covered_at": u.covered_at.isoformat() if u.covered_at else None}


def _q_out(q: ExamQuestion) -> dict:
    return {"id": q.id, "unit_id": q.unit_id, "kind": q.kind, "question": q.question,
            "marks": q.marks, "exam_session": q.exam_session, "answer_hint": q.answer_hint}


def out(sy: Syllabus, extra: dict | None = None) -> dict:
    units = sorted(sy.units, key=lambda u: u.unit_no)
    covered = sum(1 for u in units if u.covered)
    d = {"id": sy.id, "university": sy.university, "regulation": sy.regulation,
         "program": sy.program, "semester": sy.semester, "subject_code": sy.subject_code,
         "subject_name": sy.subject_name, "credits": sy.credits, "college_id": sy.college_id,
         "branch_id": sy.branch_id, "units_total": len(units), "units_covered": covered,
         "coverage_pct": round(covered * 100.0 / len(units), 1) if units else 0.0}
    if extra:
        d.update(extra)
    return d


# ---------------------------------------------------------------- staff
def create(s: Session, ident: Identity, data: SyllabusIn) -> Syllabus:
    college = data.college_id
    if not ident.has_role(*PLATFORM):
        mine = ident.college_ids or []
        if college and college not in mine:
            raise Forbidden("You can add syllabi only for your own college",
                            code="college_out_of_scope")
        college = college or (mine[0] if mine else None)
        if not college:
            raise Forbidden("Your account is not linked to a college", code="no_college")
    if len({u.unit_no for u in data.units}) != len(data.units):
        raise BadRequest("Unit numbers must be unique", code="duplicate_unit")
    sy = Syllabus(university=data.university.strip(), regulation=data.regulation,
                  program=data.program, semester=data.semester, subject_code=data.subject_code,
                  subject_name=data.subject_name.strip(), credits=data.credits,
                  college_id=college, branch_id=data.branch_id, created_by=ident.user_id)
    s.add(sy)
    s.flush()
    for u in data.units:
        _add_unit(s, sy, u)
    s.flush()
    return sy


def _clean_topics(topics: list[str]) -> list[str]:
    return [t.strip()[:200] for t in topics if t and t.strip()]


def _add_unit(s: Session, sy: Syllabus, u: UnitIn) -> SyllabusUnit:
    unit = SyllabusUnit(syllabus_id=sy.id, unit_no=u.unit_no, title=u.title.strip(),
                        topics=_clean_topics(u.topics), hours=u.hours, lesson_ids=[])
    sy.units.append(unit)  # keeps the loaded collection current for the response
    return unit


def list_for_staff(s: Session, ident: Identity) -> list[dict]:
    q = select(Syllabus).order_by(Syllabus.semester, Syllabus.subject_name)
    if not ident.has_role(*PLATFORM):
        q = q.where(or_(Syllabus.college_id.is_(None),
                        Syllabus.college_id.in_(ident.college_ids or [""])))
    rows = s.execute(q).scalars().all()
    counts = {}
    for sid, in s.execute(select(ExamQuestion.syllabus_id)).all():
        counts[sid] = counts.get(sid, 0) + 1
    return [out(sy, {"questions": counts.get(sy.id, 0), "can_edit": _can_edit(sy, ident)})
            for sy in rows]


def add_unit(s: Session, ident: Identity, sid: str, data: UnitIn) -> SyllabusUnit:
    sy = _get(s, sid)
    _must_edit(sy, ident)
    if any(u.unit_no == data.unit_no for u in sy.units):
        raise BadRequest(f"Unit {data.unit_no} already exists", code="duplicate_unit")
    unit = _add_unit(s, sy, data)
    s.flush()
    return unit


def _unit(s: Session, ident: Identity, uid: str) -> SyllabusUnit:
    u = s.get(SyllabusUnit, uid)
    if not u:
        raise NotFound("Unit not found", code="unit_not_found")
    _must_edit(_get(s, u.syllabus_id), ident)
    return u


def patch_unit(s: Session, ident: Identity, uid: str, data: UnitPatchIn) -> SyllabusUnit:
    u = _unit(s, ident, uid)
    if data.title is not None:
        u.title = data.title.strip()
    if data.topics is not None:
        u.topics = _clean_topics(data.topics)
    if data.hours is not None:
        u.hours = data.hours
    if data.lesson_ids is not None:
        ids = list(dict.fromkeys(data.lesson_ids))
        found = set(s.execute(select(Lesson.id).where(Lesson.id.in_(ids))).scalars().all()) if ids else set()
        missing = [i for i in ids if i not in found]
        if missing:
            raise BadRequest("Some lessons do not exist", code="lesson_not_found",
                             details={"missing": missing})
        u.lesson_ids = ids
    if data.covered is not None and data.covered != bool(u.covered):
        u.covered = data.covered
        u.covered_at = _now() if data.covered else None
        u.covered_by = ident.user_id if data.covered else None
    s.flush()
    return u


def delete_unit(s: Session, ident: Identity, uid: str) -> None:
    u = _unit(s, ident, uid)
    for q in s.execute(select(ExamQuestion).where(ExamQuestion.unit_id == u.id)).scalars():
        q.unit_id = None
    s.delete(u)
    s.flush()


def delete_syllabus(s: Session, ident: Identity, sid: str) -> None:
    sy = _get(s, sid)
    _must_edit(sy, ident)
    for m in s.execute(select(ExamPrepMark).where(ExamPrepMark.syllabus_id == sid)).scalars():
        s.delete(m)
    for q in s.execute(select(ExamQuestion).where(ExamQuestion.syllabus_id == sid)).scalars():
        s.delete(q)
    s.delete(sy)
    s.flush()


def add_questions(s: Session, ident: Identity, sid: str, data: ExamQuestionsIn) -> list[ExamQuestion]:
    sy = _get(s, sid)
    _must_edit(sy, ident)
    unit_ids = {u.id for u in sy.units}
    made = []
    for q in data.questions:
        if q.unit_id and q.unit_id not in unit_ids:
            raise BadRequest("Unit does not belong to this syllabus", code="unit_not_in_syllabus")
        x = ExamQuestion(syllabus_id=sy.id, unit_id=q.unit_id, kind=q.kind,
                         question=q.question.strip(), marks=q.marks,
                         exam_session=(q.exam_session or "").strip() or None,
                         answer_hint=q.answer_hint, created_by=ident.user_id)
        s.add(x)
        made.append(x)
    s.flush()
    return made


def delete_question(s: Session, ident: Identity, qid: str) -> None:
    q = s.get(ExamQuestion, qid)
    if not q:
        raise NotFound("Question not found", code="question_not_found")
    _must_edit(_get(s, q.syllabus_id), ident)
    for m in s.execute(select(ExamPrepMark).where(ExamPrepMark.question_id == qid)).scalars():
        s.delete(m)
    s.delete(q)
    s.flush()


def search_lessons(s: Session, text: str) -> list[dict]:
    q = select(Lesson, Module).join(Module, Module.id == Lesson.module_id)
    if text.strip():
        q = q.where(Lesson.title.ilike(f"%{text.strip()}%"))
    rows = s.execute(q.order_by(Lesson.title).limit(30)).all()
    return [{"id": lesson.id, "title": lesson.title, "module": mod.title} for lesson, mod in rows]


def _lesson_titles(s: Session, ids: set[str]) -> dict:
    if not ids:
        return {}
    return dict(s.execute(select(Lesson.id, Lesson.title).where(Lesson.id.in_(ids))).all())


# ---------------------------------------------------------------- shared detail
def detail(s: Session, ident: Identity, sid: str) -> dict:
    sy = _get(s, sid)
    if not _can_view(s, sy, ident):
        raise NotFound("Syllabus not found", code="syllabus_not_found")
    qs = s.execute(select(ExamQuestion).where(ExamQuestion.syllabus_id == sid)
                   .order_by(ExamQuestion.created_at)).scalars().all()
    marks = {}
    if ident.has_role("student"):
        marks = {m.question_id: m.status for m in s.execute(select(ExamPrepMark).where(
            ExamPrepMark.learner_id == ident.user_id,
            ExamPrepMark.syllabus_id == sid)).scalars()}
    titles = _lesson_titles(s, {i for u in sy.units for i in (u.lesson_ids or [])})
    units = []
    for u in sorted(sy.units, key=lambda x: x.unit_no):
        d = _unit_out(u)
        d["lessons"] = [{"id": i, "title": titles[i]} for i in d["lesson_ids"] if i in titles]
        uq = [q for q in qs if q.unit_id == u.id]
        d["questions"] = len(uq)
        d["ready"] = sum(1 for q in uq if marks.get(q.id) == "confident")
        units.append(d)
    questions = [dict(_q_out(q), my_status=marks.get(q.id)) for q in qs]
    confident = sum(1 for q in qs if marks.get(q.id) == "confident")
    return out(sy, {"units": units, "questions": questions, "can_edit": _can_edit(sy, ident),
                    "prep": {"total": len(qs), "confident": confident,
                             "practised": sum(1 for q in qs if marks.get(q.id) == "practised"),
                             "ready_pct": round(confident * 100.0 / len(qs), 1) if qs else 0.0}})


# ---------------------------------------------------------------- student
def list_for_student(s: Session, ident: Identity, all_semesters: bool) -> dict:
    sl = learner_slice(ident.user_id)
    if not sl:
        return {"year_no": None, "syllabi": []}
    q = select(Syllabus).where(or_(Syllabus.college_id.is_(None),
                                   Syllabus.college_id == sl.get("college_id")))
    rows = [sy for sy in s.execute(q.order_by(Syllabus.semester, Syllabus.subject_name)).scalars()
            if _student_sees(sy, sl, all_semesters)]
    ids = [sy.id for sy in rows]
    totals, confident = {}, {}
    if ids:
        for sid, in s.execute(select(ExamQuestion.syllabus_id).where(
                ExamQuestion.syllabus_id.in_(ids))).all():
            totals[sid] = totals.get(sid, 0) + 1
        for m in s.execute(select(ExamPrepMark).where(
                ExamPrepMark.learner_id == ident.user_id, ExamPrepMark.syllabus_id.in_(ids),
                ExamPrepMark.status == "confident")).scalars():
            confident[m.syllabus_id] = confident.get(m.syllabus_id, 0) + 1
    out_rows = []
    for sy in rows:
        t, c = totals.get(sy.id, 0), confident.get(sy.id, 0)
        out_rows.append(out(sy, {"questions": t, "confident": c,
                                 "ready_pct": round(c * 100.0 / t, 1) if t else 0.0}))
    return {"year_no": sl.get("year_no"), "syllabi": out_rows}


def mark(s: Session, ident: Identity, qid: str, data: PrepMarkIn) -> dict:
    q = s.get(ExamQuestion, qid)
    if not q:
        raise NotFound("Question not found", code="question_not_found")
    sy = _get(s, q.syllabus_id)
    if not _student_sees(sy, learner_slice(ident.user_id), all_semesters=True):
        raise NotFound("Question not found", code="question_not_found")
    row = s.execute(select(ExamPrepMark).where(
        ExamPrepMark.learner_id == ident.user_id,
        ExamPrepMark.question_id == qid)).scalars().first()
    if data.status == "none":
        if row:
            s.delete(row)
        s.flush()
        return {"question_id": qid, "status": None}
    if row is None:
        row = ExamPrepMark(learner_id=ident.user_id, syllabus_id=sy.id, question_id=qid,
                           status=data.status)
        s.add(row)
    row.status = data.status
    row.updated_at = _now()
    s.flush()
    return {"question_id": qid, "status": row.status}
