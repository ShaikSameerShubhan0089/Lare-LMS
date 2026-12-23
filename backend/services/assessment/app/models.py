"""Assessment domain models (schema: lms_assessment)."""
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


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(255))
    year_no: Mapped[int] = mapped_column(Integer, default=1)
    type: Mapped[str] = mapped_column(String(32), default="quiz")  # quiz|aptitude|coding|rubric
    time_limit_min: Mapped[int] = mapped_column(Integer, default=0)
    attempts_allowed: Mapped[int] = mapped_column(Integer, default=1)
    passing_pct: Mapped[int] = mapped_column(Integer, default=60)
    negative_marking: Mapped[float] = mapped_column(Float, default=0.0)
    dimension: Mapped[str] = mapped_column(String(16), default="aptitude")  # scorecard dim
    objectives: Mapped[list] = mapped_column(JSON, default=list)
    # Anti-cheat: proctored quizzes enforce tab-switch/copy-paste/fullscreen rules
    # (5-flag auto-submit); shuffle randomises question + option order per student.
    proctored: Mapped[bool] = mapped_column(Boolean, default=False)
    shuffle: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    items: Mapped[list["Item"]] = relationship(cascade="all, delete-orphan")


class Item(Base):
    __tablename__ = "assessment_items"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    item_type: Mapped[str] = mapped_column(String(16))  # mcq | multi | subjective
    prompt: Mapped[str] = mapped_column(String(1024))
    options: Mapped[list] = mapped_column(JSON, default=list)  # [{id,text}]
    correct: Mapped[dict] = mapped_column(JSON, default=dict)  # {"option": "b"} | {"options":[...]}
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    rubric_hint: Mapped[str | None] = mapped_column(String(1024))
    order: Mapped[int] = mapped_column(Integer, default=0)
    # Difficulty drives the adaptive Flow drill (keeps the learner in flow).
    difficulty: Mapped[str] = mapped_column(String(8), default="medium")  # easy|medium|hard


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    assessment_id: Mapped[str] = mapped_column(String(64), index=True)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16), default="in_progress")  # in_progress|submitted|graded
    score: Mapped[float] = mapped_column(Float, default=0.0)
    max_score: Mapped[float] = mapped_column(Float, default=0.0)
    percentage: Mapped[float] = mapped_column(Float, default=0.0)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Answer(Base):
    __tablename__ = "answers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempts.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[str] = mapped_column(String(64))
    response: Mapped[dict] = mapped_column(JSON, default=dict)
    auto_score: Mapped[float | None] = mapped_column(Float)
    final_score: Mapped[float | None] = mapped_column(Float)
    needs_grade: Mapped[bool] = mapped_column(Boolean, default=False)
    grader_user_id: Mapped[str | None] = mapped_column(String(64))
    max_score: Mapped[float] = mapped_column(Float, default=1.0)


class ReviewItem(Base):
    """Lifelong Reinforcement (Sustain): one spaced-review schedule per learner
    per skill. Knowledge is a maintained state — each item carries a forgetting
    curve (interval + ease, SM-2 style) so shaky concepts resurface before they
    decay. Auto-registered when a learner practises a skill; rescheduled on each
    self-check review."""
    __tablename__ = "review_items"
    __table_args__ = (UniqueConstraint("learner_id", "skill", name="uq_review_learner_skill"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    skill: Mapped[str] = mapped_column(String(128))
    source: Mapped[str] = mapped_column(String(16), default="written")  # written|coding
    interval_days: Mapped[float] = mapped_column(Float, default=1.0)
    ease: Mapped[float] = mapped_column(Float, default=2.0)
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    last_mastery: Mapped[float] = mapped_column(Float, default=0.0)
    last_reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class DrillSession(Base):
    """Flow-layer adaptive drill: serves one MCQ at a time and tunes difficulty
    from live accuracy + response speed to hold the learner near their 'flow'
    zone (~75-80% success). Server-authoritative so grading can't be gamed."""
    __tablename__ = "drill_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    topic: Mapped[str | None] = mapped_column(String(128))
    level: Mapped[int] = mapped_column(Integer, default=1)  # 0 easy | 1 medium | 2 hard
    served: Mapped[list] = mapped_column(JSON, default=list)  # question prompts shown
    pending_item_id: Mapped[str | None] = mapped_column(String(64))  # legacy (pool item)
    # The current AI-generated (or pooled) question awaiting an answer, incl. its
    # key — server-authoritative so grading can't be gamed.
    pending_q: Mapped[dict] = mapped_column(JSON, default=dict)
    pending_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    correct_count: Mapped[int] = mapped_column(Integer, default=0)
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    fast_count: Mapped[int] = mapped_column(Integer, default=0)
    target: Mapped[int] = mapped_column(Integer, default=8)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active|done
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PracticeWorld(Base):
    """Embodied Practice World: a browser workplace simulation. The learner works
    a realistic scenario (an on-call incident, a data investigation, a PR review)
    step by step; competence is scored from the decisions they make and fed back
    into the twin — practice that resembles the real job, not a quiz."""
    __tablename__ = "practice_worlds"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(80), default="")   # e.g. Backend On-Call
    skill: Mapped[str] = mapped_column(String(80), default="")  # twin skill it maps to
    difficulty: Mapped[str] = mapped_column(String(8), default="medium")
    summary: Mapped[str | None] = mapped_column(String(512))
    # steps: [{id, situation, artifact:{type,content}?, prompt,
    #          options:[{id,text,correct,feedback}]}]
    steps: Mapped[list] = mapped_column(JSON, default=list)
    pass_pct: Mapped[int] = mapped_column(Integer, default=60)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class WorldRun(Base):
    """One learner's run through a Practice World."""
    __tablename__ = "world_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    world_id: Mapped[str] = mapped_column(String(64), index=True)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    step_index: Mapped[int] = mapped_column(Integer, default=0)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)  # {step_id: {choice, correct}}
    correct_count: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(12), default="in_progress")  # in_progress|completed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class GeneratedLesson(Base):
    """Generative Learning Fabric: an AI-generated micro-lesson for one concept,
    tuned to the learner. Courses dissolve into moments — the exact explanation
    you need, generated now. Stored so it can be revisited (one per learner+topic)."""
    __tablename__ = "generated_lessons"
    __table_args__ = (UniqueConstraint("learner_id", "topic", name="uq_lesson_learner_topic"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    topic: Mapped[str] = mapped_column(String(128))
    lesson: Mapped[dict] = mapped_column(JSON, default=dict)
    generated: Mapped[bool] = mapped_column(Boolean, default=False)  # AI vs fallback
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class TeachSession(Base):
    """Human Knowledge Mesh: a peer teach-back pairing on one topic — a learner
    who is strong on it teaches one who is a step behind (the strongest known
    learning effect). The seeker requests; the mentor accepts."""
    __tablename__ = "teach_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    topic: Mapped[str] = mapped_column(String(128))
    teacher_id: Mapped[str] = mapped_column(String(64), index=True)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)  # the seeker
    requested_by: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), default="requested")  # requested|accepted|declined|completed
    note: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class WalletCredential(Base):
    """Sovereign Learning Wallet: a signed, verifiable snapshot of a learner's
    proven competence that the learner owns and can share. Anyone can confirm it
    at the public /verify/wallet/<verify_id> endpoint — trust without a walled
    garden. One active credential per learner (re-issue refreshes it in place, so
    a shared verify link keeps working)."""
    __tablename__ = "wallet_credentials"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    verify_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    subject_name: Mapped[str] = mapped_column(String(255), default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)  # the competence snapshot
    signature: Mapped[str] = mapped_column(String, default="")  # signed JWT (tamper-evident)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CareerRole(Base):
    """A career-role target for the LMS Skills-to-Opportunity map. Learners see
    how ready they are for each role based on their skill twin. Authored by
    trainers/admins (seedable). Learn-domain only — independent from LARE Hire's
    live drives, per the product-separation rule."""
    __tablename__ = "career_roles"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(String(512))
    # [{"name": "SQL", "weight": 2.0}] — skills that define readiness for the role.
    required_skills: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class StudyPlan(Base):
    """The AI coach's persistent, stateful plan for a learner. One active plan
    per learner; regenerated only when their skill profile materially changes,
    so the plan is stable between logins and progress can be tracked against it.
    The scheduled nudger reads this table to remind learners automatically."""
    __tablename__ = "study_plans"

    learner_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plan: Mapped[dict] = mapped_column(JSON, default=dict)  # full coach plan payload
    weakest: Mapped[str] = mapped_column(String(128), default="")
    # Signature of the focus areas the plan was built for — regenerate on change.
    profile_sig: Mapped[str] = mapped_column(String(512), default="")
    completed_days: Mapped[list] = mapped_column(JSON, default=list)  # ["Day 1", ...]
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    last_nudged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    nudge_count: Mapped[int] = mapped_column(Integer, default=0)


# ---------------------------------------------------------------- assignments
class Assignment(Base):
    """Coursework set by faculty or trainers: a written answer, a lab record or a
    project upload. Targeted at a college and, optionally, narrowed to one
    batch (cohort), branch or year; students inside that slice see it."""
    __tablename__ = "assignments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(255))
    instructions: Mapped[str] = mapped_column(String(8000), default="")
    kind: Mapped[str] = mapped_column(String(16), default="assignment")  # assignment|lab|project
    subject: Mapped[str | None] = mapped_column(String(128))
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    cohort_id: Mapped[str | None] = mapped_column(String(64), index=True)
    branch_id: Mapped[str | None] = mapped_column(String(64))
    year_no: Mapped[int | None] = mapped_column(Integer)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_marks: Mapped[float] = mapped_column(Float, default=10)
    # [{"criterion": "Correctness", "max": 5}, ...]; empty = one overall mark.
    rubric: Mapped[list] = mapped_column(JSON, default=list)
    allow_late: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open|closed
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AssignmentSubmission(Base):
    """One student's latest submission to an assignment, and its grade."""
    __tablename__ = "assignment_submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "learner_id", name="uq_assignment_learner"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    assignment_id: Mapped[str] = mapped_column(String(64), ForeignKey("assignments.id"), index=True)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)  # the student's user id
    learner_name: Mapped[str | None] = mapped_column(String(255))
    answer_text: Mapped[str] = mapped_column(String(20000), default="")
    link_url: Mapped[str | None] = mapped_column(String(1024))
    file_id: Mapped[str | None] = mapped_column(String(64))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    late: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="submitted")  # submitted|graded|returned
    marks: Mapped[float | None] = mapped_column(Float)
    rubric_scores: Mapped[list] = mapped_column(JSON, default=list)  # [{"criterion", "score"}]
    feedback: Mapped[str | None] = mapped_column(String(4000))
    graded_by: Mapped[str | None] = mapped_column(String(64))
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AptitudeProgress(Base):
    """Aptitude ladder: one row per student per topic. Each topic has three
    levels; passing a level's drill (80%+) unlocks the next one."""
    __tablename__ = "aptitude_progress"
    __table_args__ = (UniqueConstraint("learner_id", "topic_key", name="uq_aptitude_learner_topic"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    topic_key: Mapped[str] = mapped_column(String(64), index=True)
    unlocked_level: Mapped[int] = mapped_column(Integer, default=1)  # 1..3; 4 = all cleared
    best: Mapped[dict] = mapped_column(JSON, default=dict)  # {"1": 85.0, "2": 60.0}
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AptitudeRun(Base):
    """Links a drill session to the ladder topic and level it was started for."""
    __tablename__ = "aptitude_runs"

    drill_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    topic_key: Mapped[str] = mapped_column(String(64))
    level: Mapped[int] = mapped_column(Integer)
    recorded: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ---------------------------------------------------------------- LMS contests
class Contest(Base):
    """A timed coding contest over LMS practice problems (judged by the code runner). With a college it is
    for that college's students; with none it is open to every LARE college."""
    __tablename__ = "contests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(String(4000))
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    problem_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft|published
    rated: Mapped[bool] = mapped_column(Boolean, default=True)
    rated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    league_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class League(Base):
    """An inter-college season: a set of open contests whose results add up into
    a college table (each college's best students) and a student table."""
    __tablename__ = "leagues"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255))
    season: Mapped[str | None] = mapped_column(String(32))
    description: Mapped[str | None] = mapped_column(String(4000))
    colleges: Mapped[list] = mapped_column(JSON, default=list)   # empty = every LARE college
    top_n: Mapped[int] = mapped_column(Integer, default=5)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft|published|closed
    created_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ContestEntry(Base):
    __tablename__ = "contest_entries"
    __table_args__ = (UniqueConstraint("contest_id", "user_id", name="uq_contest_entry"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    contest_id: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str | None] = mapped_column(String(255))
    college_id: Mapped[str | None] = mapped_column(String(64))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ContestSubmission(Base):
    __tablename__ = "contest_submissions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    contest_id: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    problem_id: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(16))
    code: Mapped[str] = mapped_column(String, default="")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    cases_passed: Mapped[int] = mapped_column(Integer, default=0)
    total_cases: Mapped[int] = mapped_column(Integer, default=0)
    max_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    verdict: Mapped[str] = mapped_column(String(16))  # accepted|partial|wrong
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class UserRating(Base):
    __tablename__ = "user_ratings"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(255))
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    rating: Mapped[int] = mapped_column(Integer, default=1200)
    max_rating: Mapped[int] = mapped_column(Integer, default=1200)
    contests: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RatingChange(Base):
    __tablename__ = "rating_changes"
    __table_args__ = (UniqueConstraint("contest_id", "user_id", name="uq_rating_change"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    contest_id: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    rank: Mapped[int] = mapped_column(Integer)
    old_rating: Mapped[int] = mapped_column(Integer)
    new_rating: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PlagiarismFlag(Base):
    """Two contest submissions to one problem that look copied."""
    __tablename__ = "plagiarism_flags"
    __table_args__ = (UniqueConstraint("contest_id", "problem_id", "user_a", "user_b",
                                       name="uq_plagiarism_pair"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    contest_id: Mapped[str] = mapped_column(String(64), index=True)
    problem_id: Mapped[str] = mapped_column(String(64))
    user_a: Mapped[str] = mapped_column(String(64))
    user_b: Mapped[str] = mapped_column(String(64))
    submission_a: Mapped[str] = mapped_column(String(64))
    submission_b: Mapped[str] = mapped_column(String(64))
    similarity: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|confirmed|dismissed
    decided_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ---------------------------------------------------------------- aptitude practice
class AptitudeTest(Base):
    """A timed aptitude set: speed trainer, company-pattern mock, weekly test or
    error-log retry. Questions with their keys stay on the server."""
    __tablename__ = "aptitude_tests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)
    name: Mapped[str | None] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(12), index=True)  # speed|mock|weekly|errors
    ref: Mapped[str] = mapped_column(String(64), index=True)   # topic key, pattern key or week
    questions: Mapped[list] = mapped_column(JSON, default=list)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    correct: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    score_pct: Mapped[float | None] = mapped_column(Float)
    seconds: Mapped[int | None] = mapped_column(Integer)
    sections: Mapped[dict] = mapped_column(JSON, default=dict)


class AptitudeError(Base):
    """A question the student got wrong. It comes back in retries until solved."""
    __tablename__ = "aptitude_errors"
    __table_args__ = (UniqueConstraint("learner_id", "qkey", name="uq_aptitude_error"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    qkey: Mapped[str] = mapped_column(String(64))
    topic_key: Mapped[str | None] = mapped_column(String(64))
    question: Mapped[dict] = mapped_column(JSON, default=dict)
    wrong_count: Mapped[int] = mapped_column(Integer, default=1)
    last_wrong_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    solved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TopicVideo(Base):
    """A concept video link a trainer adds to an aptitude topic."""
    __tablename__ = "aptitude_topic_videos"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    topic_key: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(1000))
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)  # None = every college
    added_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class WritingAttempt(Base):
    """Verbal writing practice (email, paragraph) graded by AI or by rules."""
    __tablename__ = "writing_attempts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    learner_id: Mapped[str] = mapped_column(String(64), index=True)
    task_key: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Float)
    feedback: Mapped[dict] = mapped_column(JSON, default=dict)
    graded_by: Mapped[str] = mapped_column(String(8), default="rules")  # ai|rules
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
