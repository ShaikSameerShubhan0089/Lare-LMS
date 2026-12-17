"""Exam engine logic: sessions, server-authoritative timer, section locking,
auto-save, resume, auto-submit."""
from __future__ import annotations

import os
import random
import threading
import time
from datetime import datetime, timezone
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import Conflict, Forbidden, NotFound
from lare_common.security import new_id

from .models import Exam, ExamAnswer, ExamSession


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# Exam papers are written once and never edited (only created or deleted), and
# every autosave / state call needs the paper. Keep a read-only snapshot per
# process instead of re-reading the JSON paper from the database on each
# request: at drive scale that is thousands of identical reads a second.
_PAPER_TTL = float(os.getenv("EXAM_PAPER_CACHE_SEC", "60"))
_papers: dict[str, tuple[float, SimpleNamespace]] = {}
_papers_lock = threading.Lock()


def _snapshot(e: Exam) -> SimpleNamespace:
    return SimpleNamespace(
        id=e.id, drive_id=e.drive_id, round_id=e.round_id, title=e.title,
        total_time_min=e.total_time_min, nav_rule=e.nav_rule,
        window_start=e.window_start, window_end=e.window_end,
        sections=e.sections, shuffle=e.shuffle is not False)


def _shuffled_sections(sections: list, seed: str) -> list:
    """This candidate's view of the paper: questions shuffled within each
    section and options shuffled within each question. Seeded by the exam
    session id, so the order is random per candidate yet stable across resume
    and refresh. Question and option ids never change, so saved answers and
    grading (which compare ids) are unaffected. Returns copies — the cached
    paper is shared between candidates and must not be mutated."""
    rng = random.Random(seed)
    out = []
    for sec in sections:
        qs = []
        for q in sec.get("questions", []):
            q = dict(q)
            opts = list(q.get("options") or [])
            if len(opts) > 1:
                rng.shuffle(opts)
                q["options"] = opts
            qs.append(q)
        rng.shuffle(qs)
        out.append({**sec, "questions": qs})
    return out


class ExamEngine:
    # ---------- authoring ----------
    def create_exam(self, s: Session, data) -> Exam:
        sections = []
        for i, sec in enumerate(data.sections):
            sections.append({
                "id": new_id(), "title": sec.title, "order": sec.order or (i + 1),
                "time_limit_min": sec.time_limit_min, "questions": sec.questions,
            })
        exam = Exam(id=new_id(), drive_id=data.drive_id, round_id=data.round_id,
                    title=data.title, total_time_min=data.total_time_min,
                    negative_marking=data.negative_marking, nav_rule=data.nav_rule,
                    shuffle=data.shuffle, sections=sections)
        s.add(exam)
        s.flush()
        return exam

    def get_exam(self, s: Session, eid: str) -> Exam:
        e = s.get(Exam, eid)
        if not e:
            raise NotFound("Exam not found", code="exam_not_found")
        return e

    def paper(self, s: Session, eid: str) -> SimpleNamespace:
        """Read-only exam snapshot for the candidate hot paths (cached)."""
        now = time.monotonic()
        hit = _papers.get(eid)
        if hit and now - hit[0] < _PAPER_TTL:
            return hit[1]
        snap = _snapshot(self.get_exam(s, eid))
        with _papers_lock:
            _papers[eid] = (now, snap)
        return snap

    def delete_exam(self, s: Session, eid: str) -> None:
        s.delete(self.get_exam(s, eid))
        s.flush()
        with _papers_lock:
            _papers.pop(eid, None)

    def list_exams(self, s: Session, drive_id: str | None = None) -> list[dict]:
        q = select(Exam)
        if drive_id:
            q = q.where(Exam.drive_id == drive_id)
        rows = s.execute(q).scalars().all()
        return [{"id": e.id, "title": e.title, "drive_id": e.drive_id,
                 "round_id": e.round_id, "total_time_min": e.total_time_min,
                 "sections": len(e.sections)} for e in rows]

    # ---------- timer ----------
    def _remaining(self, exam: Exam, sess: ExamSession) -> int:
        elapsed = (_utcnow() - _aware(sess.started_at)).total_seconds()
        return max(0, int(exam.total_time_min * 60 - elapsed))

    def _auto_submit_if_expired(self, s: Session, exam: Exam, sess: ExamSession) -> bool:
        if sess.status == "in_progress" and self._remaining(exam, sess) <= 0:
            sess.status = "expired"
            sess.auto_submitted = True
            sess.submitted_at = _utcnow()
            s.flush()
            return True
        return False

    # ---------- session lifecycle ----------
    def start(self, s: Session, eid: str, candidate_id: str) -> dict:
        exam = self.paper(s, eid)
        now = _utcnow()
        if exam.window_start and now < _aware(exam.window_start):
            raise Conflict("Exam window not open yet", code="window_not_open")
        if exam.window_end and now > _aware(exam.window_end):
            raise Conflict("Exam window has closed", code="window_closed")

        sess = s.execute(
            select(ExamSession).where(
                ExamSession.exam_id == eid, ExamSession.candidate_id == candidate_id)
        ).scalar_one_or_none()
        if sess is None:
            sess = ExamSession(id=new_id(), exam_id=eid, candidate_id=candidate_id,
                               section_state={sec["id"]: {"locked": False} for sec in exam.sections})
            s.add(sess)
            s.flush()
        else:
            # resume: enforce single active session (idempotent start)
            self._auto_submit_if_expired(s, exam, sess)
            # One attempt only: once submitted/expired/auto-submitted, the exam can
            # never be reopened by the same candidate.
            if sess.status != "in_progress":
                raise Conflict(
                    "You have already taken this exam. It cannot be reopened.",
                    code="already_submitted")
        return self.state(s, eid, sess)

    def _session(self, s: Session, session_id: str, candidate_id: str) -> ExamSession:
        sess = s.get(ExamSession, session_id)
        if not sess:
            raise NotFound("Session not found", code="session_not_found")
        if sess.candidate_id != candidate_id:
            raise Forbidden("Not your session")
        return sess

    def save(self, s: Session, session_id: str, candidate_id: str, answers: dict) -> dict:
        sess = self._session(s, session_id, candidate_id)
        exam = self.paper(s, sess.exam_id)
        if self._auto_submit_if_expired(s, exam, sess) or sess.status != "in_progress":
            raise Conflict("Exam is not active (submitted or expired)", code="not_active")

        # Reject saves to locked sections.
        locked_qids = self._locked_question_ids(exam, sess)
        saved = 0
        for qid, resp in answers.items():
            if qid in locked_qids:
                continue
            self._upsert_answer(s, session_id, qid, resp)
            saved += 1
        s.flush()
        # In production: mirror each write to the Submission Service (durable).
        return {"saved": saved, "remaining_sec": self._remaining(exam, sess)}

    def lock_section(self, s: Session, session_id: str, candidate_id: str, section_id: str) -> dict:
        sess = self._session(s, session_id, candidate_id)
        exam = self.paper(s, sess.exam_id)
        if self._auto_submit_if_expired(s, exam, sess):
            raise Conflict("Exam expired", code="not_active")
        if section_id not in sess.section_state:
            raise NotFound("Section not found", code="section_not_found")
        state = dict(sess.section_state)
        state[section_id] = {"locked": True}
        sess.section_state = state
        s.flush()
        return {"section_id": section_id, "locked": True}

    def force_submit(self, s: Session, session_id: str, reason: str = "anticheat") -> dict:
        """Server-side forced submission (triggered by Anti-Cheating on threshold
        breach). Idempotent; marks the session auto-submitted."""
        sess = s.get(ExamSession, session_id)
        if not sess:
            raise NotFound("Session not found", code="session_not_found")
        if sess.status == "in_progress":
            sess.status = "submitted"
            sess.auto_submitted = True
            sess.submitted_at = _utcnow()
            s.flush()
        return {"session_id": session_id, "status": sess.status,
                "auto_submitted": sess.auto_submitted, "reason": reason}

    def submit(self, s: Session, session_id: str, candidate_id: str) -> dict:
        sess = self._session(s, session_id, candidate_id)
        if sess.status != "in_progress":
            # idempotent finalize
            return self.state(s, sess.exam_id, sess)
        sess.status = "submitted"
        sess.submitted_at = _utcnow()
        s.flush()
        return self.state(s, sess.exam_id, sess)

    @staticmethod
    def _upsert_answer(s: Session, session_id: str, qid: str, resp) -> None:
        """Insert-or-update in ONE statement: two quick saves of the same
        question (a candidate changing their mind) can no longer race into the
        (session_id, question_id) unique constraint and fail with a 500."""
        name = s.get_bind().dialect.name
        if name in ("postgresql", "sqlite"):
            if name == "postgresql":
                from sqlalchemy.dialects.postgresql import insert
            else:
                from sqlalchemy.dialects.sqlite import insert
            stmt = insert(ExamAnswer).values(
                id=new_id(), session_id=session_id, question_id=qid, response=resp)
            s.execute(stmt.on_conflict_do_update(
                index_elements=["session_id", "question_id"],
                set_={"response": stmt.excluded.response}))
            return
        row = s.execute(select(ExamAnswer).where(
            ExamAnswer.session_id == session_id, ExamAnswer.question_id == qid)
        ).scalar_one_or_none()
        if row is None:
            s.add(ExamAnswer(id=new_id(), session_id=session_id, question_id=qid, response=resp))
        else:
            row.response = resp

    # ---------- read ----------
    def _locked_question_ids(self, exam: Exam, sess: ExamSession) -> set[str]:
        locked = set()
        for sec in exam.sections:
            if sess.section_state.get(sec["id"], {}).get("locked"):
                locked.update(q["id"] for q in sec.get("questions", []))
        return locked

    def state(self, s: Session, eid: str, sess: ExamSession) -> dict:
        exam = self.paper(s, eid)
        self._auto_submit_if_expired(s, exam, sess)
        answers = {
            a.question_id: a.response for a in s.execute(
                select(ExamAnswer).where(ExamAnswer.session_id == sess.id)
            ).scalars().all()
        }
        sections = (_shuffled_sections(exam.sections, sess.id)
                    if getattr(exam, "shuffle", True) else exam.sections)
        return {
            "session_id": sess.id, "exam_id": eid, "title": exam.title,
            "status": sess.status, "remaining_sec": self._remaining(exam, sess),
            "auto_submitted": sess.auto_submitted, "nav_rule": exam.nav_rule,
            "sections": [
                {"id": sec["id"], "title": sec["title"], "order": sec["order"],
                 "locked": sess.section_state.get(sec["id"], {}).get("locked", False),
                 "questions": sec.get("questions", [])}
                for sec in sorted(sections, key=lambda x: x["order"])
            ],
            "answers": answers,
        }

    @staticmethod
    def exam_out(e: Exam) -> dict:
        return {"id": e.id, "title": e.title, "total_time_min": e.total_time_min,
                "nav_rule": e.nav_rule, "sections": len(e.sections)}
