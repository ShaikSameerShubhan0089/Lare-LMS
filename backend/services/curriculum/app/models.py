"""Curriculum domain models (schema: lms_curriculum)."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lare_common.db import Base
from lare_common.security import new_id


def _uuid() -> str:
    return new_id()


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


class Curriculum(Base):
    __tablename__ = "curricula"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255))
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | published
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    years: Mapped[list["YearTrack"]] = relationship(
        back_populates="curriculum", cascade="all, delete-orphan"
    )


class YearTrack(Base):
    __tablename__ = "year_tracks"
    __table_args__ = (UniqueConstraint("curriculum_id", "year_no", name="uq_year"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    curriculum_id: Mapped[str] = mapped_column(ForeignKey("curricula.id", ondelete="CASCADE"), index=True)
    year_no: Mapped[int] = mapped_column(Integer)  # 1..4
    theme: Mapped[str | None] = mapped_column(String(255))
    goal: Mapped[str | None] = mapped_column(String(512))

    curriculum: Mapped[Curriculum] = relationship(back_populates="years")
    modules: Mapped[list["Module"]] = relationship(cascade="all, delete-orphan")
    outcome_checks: Mapped[list["OutcomeCheck"]] = relationship(cascade="all, delete-orphan")


class Module(Base):
    __tablename__ = "modules"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    year_track_id: Mapped[str] = mapped_column(ForeignKey("year_tracks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    order: Mapped[int] = mapped_column(Integer, default=0)
    # all | cse_allied | core | <branch_code>
    branch_scope: Mapped[str] = mapped_column(String(32), default="all")

    lessons: Mapped[list["Lesson"]] = relationship(cascade="all, delete-orphan")


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    module_id: Mapped[str] = mapped_column(ForeignKey("modules.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    order: Mapped[int] = mapped_column(Integer, default=0)
    content_ref: Mapped[str | None] = mapped_column(String(128))
    # A LARE "living lesson": an ordered list of interactive blocks — rich text,
    # runnable code, callouts, and inline checks that feed the learner's twin.
    # Not a static file/URL like a conventional LMS.
    #   [{"type":"text","html":"..."},
    #    {"type":"code","language":"python","code":"...","note":"..."},
    #    {"type":"callout","tone":"tip|info|warning","text":"..."},
    #    {"type":"check","skill":"...","question":"...",
    #     "options":[{"id":"a","text":"..."}],"answer":"a","explain":"..."}]
    content: Mapped[list] = mapped_column(JSON, default=list)

    objectives: Mapped[list["Objective"]] = relationship(cascade="all, delete-orphan")


class Objective(Base):
    __tablename__ = "objectives"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    lesson_id: Mapped[str] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    statement: Mapped[str] = mapped_column(String(512))
    skill_tag: Mapped[str | None] = mapped_column(String(64))


class OutcomeCheck(Base):
    __tablename__ = "outcome_checks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    year_track_id: Mapped[str] = mapped_column(ForeignKey("year_tracks.id", ondelete="CASCADE"), index=True)
    statement: Mapped[str] = mapped_column(String(512))
    criteria: Mapped[str | None] = mapped_column(String(512))


class CohortCurriculum(Base):
    __tablename__ = "cohort_curriculum"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    cohort_id: Mapped[str] = mapped_column(String(64), index=True)
    curriculum_id: Mapped[str] = mapped_column(ForeignKey("curricula.id", ondelete="CASCADE"))
    effective_from: Mapped[date | None] = mapped_column(Date)


class ItemObjectiveMap(Base):
    __tablename__ = "item_objective_map"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    objective_id: Mapped[str] = mapped_column(ForeignKey("objectives.id", ondelete="CASCADE"), index=True)
    item_type: Mapped[str] = mapped_column(String(16))  # content | assessment
    item_id: Mapped[str] = mapped_column(String(64))


# ---------------------------------------------------------------- university syllabus
class Syllabus(Base):
    """A university subject syllabus (e.g. JNTUH R22, CSE, semester 3, Data
    Structures), split into units that faculty map to LMS lessons and mark as
    covered. Exam prep (important questions, previous papers) hangs off it."""
    __tablename__ = "syllabi"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    university: Mapped[str] = mapped_column(String(128))
    regulation: Mapped[str | None] = mapped_column(String(32))
    program: Mapped[str | None] = mapped_column(String(64))  # e.g. B.Tech CSE
    semester: Mapped[int] = mapped_column(Integer)  # 1..8
    subject_code: Mapped[str | None] = mapped_column(String(32))
    subject_name: Mapped[str] = mapped_column(String(255))
    credits: Mapped[float | None] = mapped_column(Float)
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    branch_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    units: Mapped[list["SyllabusUnit"]] = relationship(
        cascade="all, delete-orphan", order_by="SyllabusUnit.unit_no")


class SyllabusUnit(Base):
    __tablename__ = "syllabus_units"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    syllabus_id: Mapped[str] = mapped_column(ForeignKey("syllabi.id", ondelete="CASCADE"), index=True)
    unit_no: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(255))
    topics: Mapped[list] = mapped_column(JSON, default=list)  # ["Stacks", "Queues"]
    hours: Mapped[int | None] = mapped_column(Integer)
    lesson_ids: Mapped[list] = mapped_column(JSON, default=list)  # mapped LMS lessons
    covered: Mapped[bool] = mapped_column(Boolean, default=False)
    covered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    covered_by: Mapped[str | None] = mapped_column(String(64))


class ExamQuestion(Base):
    """An important question or a previous-paper question for a syllabus unit."""
    __tablename__ = "exam_questions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    syllabus_id: Mapped[str] = mapped_column(ForeignKey("syllabi.id", ondelete="CASCADE"), index=True)
    unit_id: Mapped[str | None] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="important")  # important|previous
    question: Mapped[str] = mapped_column(String(4000))
    marks: Mapped[float | None] = mapped_column(Float)
    exam_session: Mapped[str | None] = mapped_column(String(32))  # e.g. "Nov 2023"
    answer_hint: Mapped[str | None] = mapped_column(String(4000))
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ExamPrepMark(Base):
    """A student's own mark on an exam question: practised or confident."""
    __tablename__ = "exam_prep_marks"
    __table_args__ = (UniqueConstraint("learner_id", "question_id", name="uq_exam_prep_mark"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    syllabus_id: Mapped[str] = mapped_column(String(64), index=True)
    question_id: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))  # practised|confident
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
