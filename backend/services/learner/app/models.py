"""Learner domain models (schema: lms_learner)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lare_common.db import Base
from lare_common.security import new_id


def _uuid() -> str:
    return new_id()


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


class Learner(Base):
    __tablename__ = "learners"
    __table_args__ = (UniqueConstraint("college_id", "roll_no", name="uq_learner_roll"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(64), index=True)
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    cohort_id: Mapped[str | None] = mapped_column(String(64))
    branch_id: Mapped[str | None] = mapped_column(String(64))
    roll_no: Mapped[str] = mapped_column(String(64))
    full_name: Mapped[str | None] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255), index=True)
    cgpa: Mapped[float | None] = mapped_column(Float)
    photo_file_id: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="active")  # active|paused|alumni
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    year_no: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    skills: Mapped[list["Skill"]] = relationship(cascade="all, delete-orphan")
    projects: Mapped[list["Project"]] = relationship(cascade="all, delete-orphan")


class Enrollment(Base):
    __tablename__ = "enrollments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(ForeignKey("learners.id", ondelete="CASCADE"), index=True)
    academic_year_id: Mapped[str | None] = mapped_column(String(64))
    year_no: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="active")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class StreamSelection(Base):
    __tablename__ = "stream_selection"

    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), primary_key=True
    )
    stream: Mapped[str] = mapped_column(String(32))  # ai_ml|data_science|web|cybersecurity|cloud
    rationale: Mapped[str | None] = mapped_column(String(512))
    mentor_user_id: Mapped[str | None] = mapped_column(String(64))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(ForeignKey("learners.id", ondelete="CASCADE"), index=True)
    skill: Mapped[str] = mapped_column(String(64))
    level: Mapped[str | None] = mapped_column(String(32))
    source: Mapped[str | None] = mapped_column(String(64))


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(ForeignKey("learners.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(String(1024))
    repo_url: Mapped[str | None] = mapped_column(String(512))


class ImportJob(Base):
    __tablename__ = "imports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16), default="previewed")  # previewed|committed
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Resume(Base):
    """The student's own resume details. Facts the platform already holds (name,
    college, CGPA, skills, projects, certificates, aptitude) are pulled in live
    when the resume is shown; this row keeps only what the student writes."""
    __tablename__ = "resumes"

    learner_id: Mapped[str] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), primary_key=True)
    headline: Mapped[str | None] = mapped_column(String(160))
    summary: Mapped[str | None] = mapped_column(String(1200))
    phone: Mapped[str | None] = mapped_column(String(32))
    location: Mapped[str | None] = mapped_column(String(120))
    links: Mapped[list] = mapped_column(JSON, default=list)  # [{label, url}]
    education: Mapped[list] = mapped_column(JSON, default=list)  # [{degree, institution, year, score}]
    experience: Mapped[list] = mapped_column(JSON, default=list)  # [{role, org, period, points[]}]
    achievements: Mapped[list] = mapped_column(JSON, default=list)  # ["..."]
    extra_skills: Mapped[list] = mapped_column(JSON, default=list)  # ["..."]
    hidden: Mapped[list] = mapped_column(JSON, default=list)  # ids of projects/certs left off
    show_cgpa: Mapped[bool] = mapped_column(Boolean, default=True)
    show_aptitude: Mapped[bool] = mapped_column(Boolean, default=True)
    template: Mapped[str] = mapped_column(String(16), default="classic")  # classic|modern
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ---------------------------------------------------------------- placement prep (phase 3)
class CompanyPack(Base):
    """What a student needs to know before one company's drive: selection process,
    aptitude pattern, coding level, past questions, eligibility and readiness bar.
    college_id None means the pack is shared with every college."""
    __tablename__ = "company_packs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(128))
    about: Mapped[str | None] = mapped_column(Text)
    roles: Mapped[list] = mapped_column(JSON, default=list)            # ["Software Engineer", ...]
    package: Mapped[str | None] = mapped_column(String(64))            # "4.5 - 7 LPA"
    min_cgpa: Mapped[float | None] = mapped_column(Float)
    branches: Mapped[list] = mapped_column(JSON, default=list)          # branch codes; empty = all
    process: Mapped[list] = mapped_column(JSON, default=list)           # [{name, detail}]
    aptitude_pattern: Mapped[list] = mapped_column(JSON, default=list)  # [{section, questions, minutes}]
    coding_level: Mapped[str | None] = mapped_column(String(16))       # easy|medium|hard
    coding_notes: Mapped[str | None] = mapped_column(Text)
    past_questions: Mapped[list] = mapped_column(JSON, default=list)    # [{round, question, hint}]
    thresholds: Mapped[dict] = mapped_column(JSON, default=dict)        # {overall, aptitude, coding, ...}
    status: Mapped[str] = mapped_column(String(16), default="draft")    # draft|published
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class InterviewExperience(Base):
    """A senior's account of a company's process. Shown after staff approve it."""
    __tablename__ = "interview_experiences"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    pack_id: Mapped[str] = mapped_column(ForeignKey("company_packs.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    author_name: Mapped[str | None] = mapped_column(String(255))
    anonymous: Mapped[bool] = mapped_column(Boolean, default=False)
    year: Mapped[int | None] = mapped_column(Integer)
    role: Mapped[str | None] = mapped_column(String(128))
    result: Mapped[str] = mapped_column(String(16), default="selected")  # selected|rejected|waiting
    rounds: Mapped[list] = mapped_column(JSON, default=list)              # [{name, detail}]
    tips: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="pending")   # pending|approved|rejected
    decided_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MockInterview(Base):
    """An AI mock interview: questions asked one at a time, each answer scored."""
    __tablename__ = "mock_interviews"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(16))                      # technical|hr|managerial
    role: Mapped[str | None] = mapped_column(String(128))
    pack_id: Mapped[str | None] = mapped_column(String(64))
    mode: Mapped[str] = mapped_column(String(8), default="voice")      # voice|text
    questions: Mapped[list] = mapped_column(JSON, default=list)        # [{q, points[]}]
    answers: Mapped[list] = mapped_column(JSON, default=list)          # [{index, transcript, metrics, scores, feedback}]
    status: Mapped[str] = mapped_column(String(16), default="in_progress")  # in_progress|done
    overall: Mapped[float | None] = mapped_column(Float)
    report: Mapped[dict] = mapped_column(JSON, default=dict)
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CommAttempt(Base):
    """One communication-lab exercise: self-introduction, read-aloud or just-a-minute."""
    __tablename__ = "comm_attempts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    exercise: Mapped[str] = mapped_column(String(16))                  # intro|read|jam
    prompt_id: Mapped[str | None] = mapped_column(String(32))
    prompt: Mapped[str | None] = mapped_column(Text)
    transcript: Mapped[str] = mapped_column(Text, default="")
    duration_sec: Mapped[float] = mapped_column(Float, default=0)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    scores: Mapped[dict] = mapped_column(JSON, default=dict)
    overall: Mapped[float] = mapped_column(Float, default=0)
    feedback: Mapped[list] = mapped_column(JSON, default=list)
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class GdSession(Base):
    """A scheduled group discussion on a topic, run online (meeting link) or in a room."""
    __tablename__ = "gd_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    topic: Mapped[str] = mapped_column(String(255))
    brief: Mapped[str | None] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    minutes: Mapped[int] = mapped_column(Integer, default=20)
    capacity: Mapped[int] = mapped_column(Integer, default=8)
    meet_link: Mapped[str | None] = mapped_column(String(512))
    venue: Mapped[str | None] = mapped_column(String(255))
    moderator_id: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="scheduled")  # scheduled|done|cancelled
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class GdParticipant(Base):
    __tablename__ = "gd_participants"
    __table_args__ = (UniqueConstraint("session_id", "user_id", name="uq_gd_participant"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("gd_sessions.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str | None] = mapped_column(String(255))
    roll_no: Mapped[str | None] = mapped_column(String(64))
    transcript: Mapped[str] = mapped_column(Text, default="")
    speaking_sec: Mapped[float] = mapped_column(Float, default=0)
    ai_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    ai_feedback: Mapped[str | None] = mapped_column(Text)
    mod_scores: Mapped[dict] = mapped_column(JSON, default=dict)        # rubric -> 0..10
    mod_feedback: Mapped[str | None] = mapped_column(Text)
    total: Mapped[float | None] = mapped_column(Float)
    attended: Mapped[bool | None] = mapped_column(Boolean)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ---------------------------------------------------------------- research (Phase 4)
class LibraryItem(Base):
    """A paper a student saved from the literature search (or added by hand), with notes."""
    __tablename__ = "research_library"
    __table_args__ = (UniqueConstraint("user_id", "external_id", name="uq_library_item"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    external_id: Mapped[str] = mapped_column(String(255))     # OpenAlex id, DOI or "manual:<uuid>"
    title: Mapped[str] = mapped_column(String(1000))
    authors: Mapped[list] = mapped_column(JSON, default=list)
    year: Mapped[int | None] = mapped_column(Integer)
    venue: Mapped[str | None] = mapped_column(String(512))
    doi: Mapped[str | None] = mapped_column(String(255))
    url: Mapped[str | None] = mapped_column(String(1000))
    abstract: Mapped[str | None] = mapped_column(Text)
    citations: Mapped[int | None] = mapped_column(Integer)
    kind: Mapped[str | None] = mapped_column(String(32))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[list | None] = mapped_column(JSON)
    read_status: Mapped[str] = mapped_column(String(16), default="to_read")  # to_read|reading|done
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ResearchPaper(Base):
    """A student research paper written in the paper workspace and reviewed by a guide."""
    __tablename__ = "research_papers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    owner_id: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(500))
    template: Mapped[str] = mapped_column(String(16), default="ieee")
    area: Mapped[str | None] = mapped_column(String(255))
    abstract: Mapped[str | None] = mapped_column(Text)
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    sections: Mapped[list] = mapped_column(JSON, default=list)       # [{key, title, body}]
    references: Mapped[list] = mapped_column(JSON, default=list)     # [{id, title, authors, year, venue, doi, url}]
    authors: Mapped[list] = mapped_column(JSON, default=list)        # [{user_id, name, roll_no}]
    affiliation: Mapped[str | None] = mapped_column(String(500))
    guide_id: Mapped[str | None] = mapped_column(String(64), index=True)
    guide_name: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(24), default="draft")  # draft|submitted|changes_requested|approved
    version: Mapped[int] = mapped_column(Integer, default=0)
    review_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PaperVersion(Base):
    __tablename__ = "research_paper_versions"
    __table_args__ = (UniqueConstraint("paper_id", "version", name="uq_paper_version"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    paper_id: Mapped[str] = mapped_column(ForeignKey("research_papers.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    note: Mapped[str | None] = mapped_column(String(1000))
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PaperComment(Base):
    __tablename__ = "research_paper_comments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    paper_id: Mapped[str] = mapped_column(ForeignKey("research_papers.id", ondelete="CASCADE"), index=True)
    section_key: Mapped[str | None] = mapped_column(String(64))
    quote: Mapped[str | None] = mapped_column(String(1000))
    text: Mapped[str] = mapped_column(Text)
    author_id: Mapped[str] = mapped_column(String(64))
    author_name: Mapped[str | None] = mapped_column(String(255))
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Venue(Base):
    """A conference or journal the placement/research cell recommends. No college = for every college."""
    __tablename__ = "research_venues"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(500))
    kind: Mapped[str] = mapped_column(String(16), default="conference")  # conference|journal|book_chapter
    publisher: Mapped[str | None] = mapped_column(String(255))
    indexing: Mapped[list] = mapped_column(JSON, default=list)   # Scopus, UGC-CARE, WoS, IEEE Xplore ...
    issn: Mapped[str | None] = mapped_column(String(64))
    url: Mapped[str | None] = mapped_column(String(1000))
    deadline: Mapped[str | None] = mapped_column(String(10))     # YYYY-MM-DD
    fee: Mapped[str | None] = mapped_column(String(128))
    areas: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Publication(Base):
    """One attempt to publish a paper at a venue, with its status history."""
    __tablename__ = "research_publications"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    paper_id: Mapped[str] = mapped_column(ForeignKey("research_papers.id", ondelete="CASCADE"), index=True)
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    venue_id: Mapped[str | None] = mapped_column(String(64))
    venue_name: Mapped[str] = mapped_column(String(500))
    kind: Mapped[str] = mapped_column(String(16), default="conference")
    indexing: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="planned")
    submitted_on: Mapped[str | None] = mapped_column(String(10))
    decision_on: Mapped[str | None] = mapped_column(String(10))
    published_on: Mapped[str | None] = mapped_column(String(10))
    doi: Mapped[str | None] = mapped_column(String(255))
    url: Mapped[str | None] = mapped_column(String(1000))
    issn: Mapped[str | None] = mapped_column(String(64))
    history: Mapped[list] = mapped_column(JSON, default=list)    # [{status, at, note, by}]
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
