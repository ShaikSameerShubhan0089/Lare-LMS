"""Workshop & Event Management (WEM) models — schema ``event``.

The unique constraints below are the point of this module: they make the
December 2026 failures (duplicate roll numbers, students in two teams, the same
student marked twice, team codes renumbered) impossible in the database, not just
in the UI.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String,
    Text, UniqueConstraint, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from lare_common.db import Base
from lare_common.security import new_id


def _uuid() -> str:
    return new_id()


def utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


class _Stamped:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow,
                                                 onupdate=utcnow)


# ---------------------------------------------------------------- people
class Student(_Stamped, Base):
    """A college roster entry. Shared by every event of the college (FR-ROS-5)."""
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("college_id", "roll_no", name="uq_student_roll"),
        Index("uq_student_user", "user_id", unique=True,
              postgresql_where=text("user_id IS NOT NULL"),
              sqlite_where=text("user_id IS NOT NULL")),
    )
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    roll_no: Mapped[str] = mapped_column(String(32))
    full_name: Mapped[str] = mapped_column(String(255))
    branch: Mapped[str | None] = mapped_column(String(64))
    year: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String(16))
    email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(32))
    user_id: Mapped[str | None] = mapped_column(String(64))
    confirmed_name: Mapped[str | None] = mapped_column(String(255))
    github_username: Mapped[str | None] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CollegeStaff(_Stamped, Base):
    __tablename__ = "college_staff"
    __table_args__ = (UniqueConstraint("college_id", "college_email", name="uq_staff_email"),)
    user_id: Mapped[str | None] = mapped_column(String(64), index=True)
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    college_email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))
    department: Mapped[str | None] = mapped_column(String(64))
    # The institution department (branch) the department name resolved to; the
    # sign-in role (hod / faculty) is bound to it.
    branch_id: Mapped[str | None] = mapped_column(String(64))
    designation: Mapped[str | None] = mapped_column(String(128))
    is_hod: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(16), default="invited")  # invited|active|deactivated
    # Institution roles: the cells this person chairs (NSS, sports, cultural, ...)
    # and whether they are the IQAC coordinator (activity_types.CELLS).
    cells: Mapped[list | None] = mapped_column(JSON, default=list)
    is_iqac: Mapped[bool | None] = mapped_column(Boolean, default=False)
    # Principal or Dean of a college without an MOU (outreach); they sign in
    # with that role. Partner colleges get their heads from User Management.
    head_role: Mapped[str | None] = mapped_column(String(16))


# ---------------------------------------------------------------- outreach
class OutreachCollege(_Stamped, Base):
    """A college that has not signed the MOU, where LARE runs workshops in the
    LMS. Its id is the college_id used by its events, staff and letterhead, so
    when the MOU is signed the partner college is created with the same id and
    everything carries over."""
    __tablename__ = "outreach_colleges"
    name: Mapped[str] = mapped_column(String(255))
    short_name: Mapped[str | None] = mapped_column(String(32))
    address: Mapped[str | None] = mapped_column(String(512))
    city: Mapped[str | None] = mapped_column(String(128))
    state: Mapped[str | None] = mapped_column(String(64))
    website: Mapped[str | None] = mapped_column(String(255))
    # Departments as the college names them, e.g. ["CSE", "ECE", "MECH"].
    departments: Mapped[list | None] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="outreach")   # outreach | converted
    created_by: Mapped[str] = mapped_column(String(64))
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    converted_by: Mapped[str | None] = mapped_column(String(64))
    mou_ref: Mapped[str | None] = mapped_column(String(128))


class WalkinOtp(_Stamped, Base):
    """A walk-in student's self-registration, held until they prove the email."""
    __tablename__ = "walkin_otps"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    code_hash: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ---------------------------------------------------------------- events
class Event(_Stamped, Base):
    __tablename__ = "events"
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    college_name: Mapped[str | None] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(16), default="workshop")
    branches: Mapped[list] = mapped_column(JSON, default=list)
    start_date: Mapped[str] = mapped_column(String(10))   # YYYY-MM-DD (event local)
    end_date: Mapped[str] = mapped_column(String(10))
    venue: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(24), default="draft")
    rules: Mapped[dict] = mapped_column(JSON, default=dict)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
    invite_code: Mapped[str] = mapped_column(String(16), unique=True)
    code_prefix: Mapped[str] = mapped_column(String(16), default="EVT")
    quiz_assessment_id: Mapped[str | None] = mapped_column(String(64))
    # CRT / training pre- and post-tests (LMS assessments) to measure improvement.
    pre_assessment_id: Mapped[str | None] = mapped_column(String(64))
    post_assessment_id: Mapped[str | None] = mapped_column(String(64))
    roster_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    roster_approved_by: Mapped[str | None] = mapped_column(String(64))
    certs_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    certs_approved_by: Mapped[str | None] = mapped_column(String(64))
    certs_approved_list: Mapped[list | None] = mapped_column(JSON)
    results_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    awards: Mapped[list] = mapped_column(JSON, default=list)   # winners / special mentions
    cloned_from: Mapped[str | None] = mapped_column(String(36))
    created_by: Mapped[str | None] = mapped_column(String(64))
    # Activities created by an HOD or a cell chairperson wait for the Principal
    # (or Dean / college admin): pending -> approved | rejected. None = approved.
    approval_status: Mapped[str | None] = mapped_column(String(12))
    approval_by: Mapped[str | None] = mapped_column(String(64))
    approval_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approval_note: Mapped[str | None] = mapped_column(String(1000))
    created_as: Mapped[str | None] = mapped_column(String(64))   # e.g. "HOD (CSE)", "NSS cell"
    keep_data: Mapped[bool] = mapped_column(Boolean, default=False)
    anonymised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EventRole(_Stamped, Base):
    __tablename__ = "event_roles"
    __table_args__ = (UniqueConstraint("event_id", "user_id", "role", name="uq_event_role"),)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(24))  # admin|hod|event_coordinator|trainer|mentor|judge
    display_name: Mapped[str | None] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255))


class Enrollment(_Stamped, Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("event_id", "student_id", name="uq_enrollment"),)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="invited")  # invited|claimed|active|removed
    batch: Mapped[str | None] = mapped_column(String(64))
    name_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # How the student came in: import (CSV/Excel), staff (added by hand),
    # request ("I am not listed" approved) or form (registered themselves).
    source: Mapped[str | None] = mapped_column(String(12))


class ClaimOtp(_Stamped, Base):
    __tablename__ = "claim_otps"
    student_id: Mapped[str] = mapped_column(String(36), index=True)
    event_id: Mapped[str] = mapped_column(String(36))
    code_hash: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EnrollmentRequest(_Stamped, Base):
    """'I am not listed' (FR-ONB-3)."""
    __tablename__ = "enrollment_requests"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[str] = mapped_column(String(64))
    roll_no: Mapped[str] = mapped_column(String(32))
    full_name: Mapped[str] = mapped_column(String(255))
    branch: Mapped[str | None] = mapped_column(String(64))
    year: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String(16))
    email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(32))
    proof_file_id: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|approved|rejected
    decided_by: Mapped[str | None] = mapped_column(String(64))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(String(512))


class NameCorrection(_Stamped, Base):
    __tablename__ = "name_corrections"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36), index=True)
    current_name: Mapped[str] = mapped_column(String(255))
    requested_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    decided_by: Mapped[str | None] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(String(512))


# ---------------------------------------------------------------- sessions & attendance
class EventSession(_Stamped, Base):
    __tablename__ = "sessions"
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    day_no: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str | None] = mapped_column(String(255))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    trainer_id: Mapped[str | None] = mapped_column(String(64))
    room: Mapped[str | None] = mapped_column(String(128))
    batch: Mapped[str | None] = mapped_column(String(64))   # None = every batch
    status: Mapped[str] = mapped_column(String(16), default="planned")  # planned|open|closed|cancelled
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    secret: Mapped[str] = mapped_column(String(64), default=lambda: new_id().replace("-", ""))
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Attendance(_Stamped, Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("session_id", "student_id", name="uq_attendance"),)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(8))  # present|absent
    method: Mapped[str] = mapped_column(String(8))  # qr|code|manual|import|auto
    marked_by: Mapped[str | None] = mapped_column(String(64))
    marked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reason: Mapped[str | None] = mapped_column(String(512))
    device_id: Mapped[str | None] = mapped_column(String(64))
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    flag_reason: Mapped[str | None] = mapped_column(String(255))


class AttendanceCorrection(_Stamped, Base):
    __tablename__ = "attendance_corrections"
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36))
    reason: Mapped[str] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    decided_by: Mapped[str | None] = mapped_column(String(64))
    decision_reason: Mapped[str | None] = mapped_column(String(512))


# ---------------------------------------------------------------- teams
class Team(_Stamped, Base):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("event_id", "code", name="uq_team_code"),
                      UniqueConstraint("event_id", "seq", name="uq_team_seq"))
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(16))
    name: Mapped[str | None] = mapped_column(String(128))
    leader_student_id: Mapped[str | None] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(16), default="forming")  # forming|locked|dissolved
    mentor_user_id: Mapped[str | None] = mapped_column(String(64), index=True)
    industry_mentor_id: Mapped[str | None] = mapped_column(String(64), index=True)   # LARE industry mentor
    join_code: Mapped[str] = mapped_column(String(12), unique=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TeamMember(_Stamped, Base):
    __tablename__ = "team_members"
    __table_args__ = (
        Index("uq_one_team_per_student", "event_id", "student_id", unique=True,
              postgresql_where=text("left_at IS NULL"),
              sqlite_where=text("left_at IS NULL")),
    )
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36), index=True)
    role: Mapped[str | None] = mapped_column(String(48))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TeamInvite(_Stamped, Base):
    __tablename__ = "team_invites"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    invited_by: Mapped[str | None] = mapped_column(String(64))


# ---------------------------------------------------------------- projects & workspace
class Project(_Stamped, Base):
    __tablename__ = "projects"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), unique=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    title: Mapped[str] = mapped_column(String(255))
    area: Mapped[str | None] = mapped_column(String(128))
    problem: Mapped[str | None] = mapped_column(Text)
    target_users: Mapped[str | None] = mapped_column(Text)
    ai_does: Mapped[str | None] = mapped_column(Text)
    data_used: Mapped[str | None] = mapped_column(Text)
    ai_tool: Mapped[str | None] = mapped_column(String(255))
    features: Mapped[list] = mapped_column(JSON, default=list)   # [{name, mvp}]
    public_data_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft|submitted|approved|returned
    mentor_id: Mapped[str | None] = mapped_column(String(64))
    mentor_comment: Mapped[str | None] = mapped_column(Text)
    version_no: Mapped[int] = mapped_column(Integer, default=0)
    similar_ack: Mapped[list] = mapped_column(JSON, default=list)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProjectVersion(_Stamped, Base):
    __tablename__ = "project_versions"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSON)
    by_user: Mapped[str | None] = mapped_column(String(64))


class Charter(_Stamped, Base):
    __tablename__ = "charters"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), unique=True)
    roles: Mapped[dict] = mapped_column(JSON, default=dict)   # {student_id: role}
    problem: Mapped[str | None] = mapped_column(Text)
    users: Mapped[str | None] = mapped_column(Text)
    features: Mapped[str | None] = mapped_column(Text)
    tools: Mapped[str | None] = mapped_column(Text)
    expected_output: Mapped[str | None] = mapped_column(Text)
    github_url: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(16), default="incomplete")
    completed_by: Mapped[str | None] = mapped_column(String(64))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TrackerEntry(_Stamped, Base):
    __tablename__ = "tracker_entries"
    __table_args__ = (UniqueConstraint("team_id", "day_no", name="uq_tracker_day"),)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    day_no: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="not_started")
    work_done: Mapped[str | None] = mapped_column(Text)
    next_step: Mapped[str | None] = mapped_column(Text)
    blockers: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[str | None] = mapped_column(String(64))


class TeamDoc(_Stamped, Base):
    __tablename__ = "team_docs"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(24))  # srs|design|test_cases|other
    title: Mapped[str] = mapped_column(String(255))
    file_id: Mapped[str] = mapped_column(String(64))
    owner_user_id: Mapped[str] = mapped_column(String(64))
    size: Mapped[int | None] = mapped_column(Integer)


class Comment(_Stamped, Base):
    __tablename__ = "comments"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(64))
    author_name: Mapped[str | None] = mapped_column(String(255))
    target: Mapped[str] = mapped_column(String(16), default="general")  # project|charter|tracker|submission|general
    body: Mapped[str] = mapped_column(Text)


class Submission(_Stamped, Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("team_id", "version_no", name="uq_submission_version"),)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    github_url: Mapped[str] = mapped_column(String(512))
    demo_url: Mapped[str | None] = mapped_column(String(512))
    video_url: Mapped[str | None] = mapped_column(String(512))
    readme_url: Mapped[str | None] = mapped_column(String(512))
    slides_url: Mapped[str | None] = mapped_column(String(512))
    submitted_by: Mapped[str | None] = mapped_column(String(64))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    checks: Mapped[dict] = mapped_column(JSON, default=dict)
    late: Mapped[bool] = mapped_column(Boolean, default=False)


class SubmissionReopen(_Stamped, Base):
    __tablename__ = "submission_reopens"
    team_id: Mapped[str] = mapped_column(String(36), index=True)
    until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(String(512))
    by_user: Mapped[str] = mapped_column(String(64))


# ---------------------------------------------------------------- evaluation
class RubricCriterion(_Stamped, Base):
    __tablename__ = "rubric_criteria"
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    key: Mapped[str | None] = mapped_column(String(24))   # quiz|app|ai|process|demo|custom
    name: Mapped[str] = mapped_column(String(128))
    max_marks: Mapped[float] = mapped_column(Float)
    scope: Mapped[str] = mapped_column(String(12), default="team")  # team|individual
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class JudgeAssignment(_Stamped, Base):
    __tablename__ = "judge_assignments"
    __table_args__ = (UniqueConstraint("event_id", "judge_user_id", "team_id", name="uq_judge_team"),)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    judge_user_id: Mapped[str] = mapped_column(String(64), index=True)
    team_id: Mapped[str] = mapped_column(String(36), index=True)


class Score(_Stamped, Base):
    """One judge's (or the system's) marks for one criterion. ``student_id`` is
    set for individual criteria (quiz). Moderated finals live in Moderation."""
    __tablename__ = "scores"
    __table_args__ = (UniqueConstraint("criterion_id", "team_id", "student_id", "judge_user_id",
                                       name="uq_score"),)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    criterion_id: Mapped[str] = mapped_column(ForeignKey("rubric_criteria.id", ondelete="CASCADE"))
    team_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36), default="")
    judge_user_id: Mapped[str] = mapped_column(String(64))   # "system:quiz" / "system:process"
    marks: Mapped[float] = mapped_column(Float)
    comment: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(12), default="judge")


class Moderation(_Stamped, Base):
    __tablename__ = "moderations"
    __table_args__ = (UniqueConstraint("criterion_id", "team_id", "student_id", name="uq_moderation"),)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    criterion_id: Mapped[str] = mapped_column(String(36))
    team_id: Mapped[str] = mapped_column(String(36))
    student_id: Mapped[str] = mapped_column(String(36), default="")
    marks: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(String(512))
    by_user: Mapped[str] = mapped_column(String(64))


class QuizAttempt(_Stamped, Base):
    __tablename__ = "quiz_attempts"
    __table_args__ = (UniqueConstraint("event_id", "student_id", name="uq_quiz_attempt"),)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36))
    attempt_id: Mapped[str] = mapped_column(String(64))
    percentage: Mapped[float | None] = mapped_column(Float)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TestAttempt(_Stamped, Base):
    """A student's pre-test or post-test for a training event (one of each)."""
    __tablename__ = "test_attempts"
    __table_args__ = (UniqueConstraint("event_id", "student_id", "kind", name="uq_test_attempt"),)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36))
    kind: Mapped[str] = mapped_column(String(8))  # pre|post
    attempt_id: Mapped[str] = mapped_column(String(64))
    percentage: Mapped[float | None] = mapped_column(Float)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ---------------------------------------------------------------- certificates
class Certificate(_Stamped, Base):
    __tablename__ = "certificates"
    __table_args__ = (UniqueConstraint("event_id", "student_id", "type", name="uq_cert_student_type"),)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36), index=True)
    type: Mapped[str] = mapped_column(String(16))  # participation|winner|special
    title: Mapped[str | None] = mapped_column(String(255))   # e.g. "Winner — 1st place"
    certificate_no: Mapped[str] = mapped_column(String(48), unique=True)
    name_on_cert: Mapped[str] = mapped_column(String(255))
    roll_no: Mapped[str] = mapped_column(String(32))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(512))


class CertAsset(_Stamped, Base):
    """Director signatures (FR-CERT-2), uploaded once by the Super Admin."""
    __tablename__ = "cert_assets"
    kind: Mapped[str] = mapped_column(String(16), default="signature")
    name: Mapped[str] = mapped_column(String(255))
    title: Mapped[str | None] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(32))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    uploaded_by: Mapped[str | None] = mapped_column(String(64))


class EventPhoto(_Stamped, Base):
    __tablename__ = "event_photos"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    caption: Mapped[str | None] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(32))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    uploaded_by: Mapped[str | None] = mapped_column(String(64))
    # Where the picture goes in the IQAC workshop file: permission / circular
    # scans, the poster, inauguration, a day (day_no), closing; None = gallery.
    section: Mapped[str | None] = mapped_column(String(16))
    day_no: Mapped[int | None] = mapped_column(Integer)


class EventDossier(_Stamped, Base):
    """The IQAC workshop file for one event: permission letter, circular,
    inauguration and closing agendas, and the day-wise report. Photos live in
    event_photos (by section). Built into one PDF for NAAC / NBA."""
    __tablename__ = "event_dossiers"
    event_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_by: Mapped[str | None] = mapped_column(String(64))
    # The IQAC coordinator's check of the finished file.
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[str | None] = mapped_column(String(64))
    verify_note: Mapped[str | None] = mapped_column(String(1000))


# ---------------------------------------------------------------- messaging
class Channel(_Stamped, Base):
    __tablename__ = "channels"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    team_id: Mapped[str | None] = mapped_column(String(36), index=True)
    type: Mapped[str] = mapped_column(String(16))  # announcements|general|team|direct
    name: Mapped[str] = mapped_column(String(128))
    dm_key: Mapped[str | None] = mapped_column(String(200), unique=True)


class ChannelMember(_Stamped, Base):
    __tablename__ = "channel_members"
    __table_args__ = (UniqueConstraint("channel_id", "user_id", name="uq_channel_member"),)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    display_name: Mapped[str | None] = mapped_column(String(255))
    can_post: Mapped[bool] = mapped_column(Boolean, default=True)
    last_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Message(_Stamped, Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_channel_created", "channel_id", "created_at"),)
    channel_id: Mapped[str] = mapped_column(ForeignKey("channels.id", ondelete="CASCADE"))
    sender_user_id: Mapped[str] = mapped_column(String(64))
    sender_name: Mapped[str | None] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    body_te: Mapped[str | None] = mapped_column(Text)    # Telugu version (NFR-13)
    parent_message_id: Mapped[str | None] = mapped_column(String(36), index=True)
    attachments: Mapped[list] = mapped_column(JSON, default=list)
    mentions: Mapped[list] = mapped_column(JSON, default=list)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_by: Mapped[str | None] = mapped_column(String(64))
    hide_reason: Mapped[str | None] = mapped_column(String(512))
    pinned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pinned_by: Mapped[str | None] = mapped_column(String(64))


class MessageRead(_Stamped, Base):
    __tablename__ = "message_reads"
    __table_args__ = (UniqueConstraint("message_id", "user_id", name="uq_message_read"),)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(64))
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MessageTemplate(_Stamped, Base):
    __tablename__ = "message_templates"
    event_id: Mapped[str | None] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(128))
    body: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String(64))


class UserPref(_Stamped, Base):
    __tablename__ = "user_prefs"
    user_id: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str | None] = mapped_column(String(255))
    signature: Mapped[str | None] = mapped_column(Text)


class Alert(_Stamped, Base):
    """In-app bell notifications (mentions, DMs, decisions)."""
    __tablename__ = "alerts"
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    event_id: Mapped[str | None] = mapped_column(String(36))
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(255))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReminderSent(_Stamped, Base):
    __tablename__ = "reminders_sent"
    key: Mapped[str] = mapped_column(String(200), unique=True)


# ---------------------------------------------------------------- safety
class BulkOp(_Stamped, Base):
    """A bulk change, kept 7 days so it can be undone (FR-ADM-4)."""
    __tablename__ = "bulk_ops"
    event_id: Mapped[str | None] = mapped_column(String(36), index=True)
    kind: Mapped[str] = mapped_column(String(48))
    count: Mapped[int] = mapped_column(Integer)
    undo: Mapped[list] = mapped_column(JSON, default=list)   # [{table, id, before|null}]
    created_by: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(String(512))
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undone_by: Mapped[str | None] = mapped_column(String(64))


class AuditEntry(Base):
    """Insert-only (FR-ADM-3, NFR-15). On PostgreSQL a trigger rejects UPDATE and
    DELETE, so not even a bug in this service can rewrite history."""
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_event_at", "event_id", "at"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    event_id: Mapped[str | None] = mapped_column(String(36))
    actor_user_id: Mapped[str] = mapped_column(String(64))
    entity: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(48))
    before: Mapped[dict | None] = mapped_column(JSON)
    after: Mapped[dict | None] = mapped_column(JSON)
    reason: Mapped[str | None] = mapped_column(String(512))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# PostgreSQL: forbid UPDATE / DELETE on the audit log.
from sqlalchemy import DDL, event as _sa_event  # noqa: E402

_sa_event.listen(AuditEntry.__table__, "after_create", DDL(
    # Unqualified on purpose: the service's schema is selected by search_path.
    "CREATE OR REPLACE FUNCTION audit_log_readonly() RETURNS trigger AS $$ "
    "BEGIN RAISE EXCEPTION 'audit_log is insert-only'; END; $$ LANGUAGE plpgsql; "
    "CREATE TRIGGER audit_log_no_change BEFORE UPDATE OR DELETE ON audit_log "
    "FOR EACH ROW EXECUTE FUNCTION audit_log_readonly();"
).execute_if(dialect="postgresql"))


# ---------------------------------------------------------------- sprint board
class Sprint(_Stamped, Base):
    """A time-boxed block of work for one team (one or two weeks, usually)."""
    __tablename__ = "sprints"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(128))
    goal: Mapped[str | None] = mapped_column(Text)
    starts_on: Mapped[str | None] = mapped_column(String(10))   # YYYY-MM-DD
    ends_on: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(16), default="planned")  # planned|active|done
    created_by: Mapped[str | None] = mapped_column(String(64))


class SprintTask(_Stamped, Base):
    """A card on the team's board. No sprint means it sits in the backlog."""
    __tablename__ = "sprint_tasks"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    sprint_id: Mapped[str | None] = mapped_column(String(36), index=True)
    title: Mapped[str] = mapped_column(String(255))
    detail: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="todo")  # todo|doing|review|done
    owner_student_id: Mapped[str | None] = mapped_column(String(36))
    due_on: Mapped[str | None] = mapped_column(String(10))
    points: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[float] = mapped_column(Float, default=0)
    created_by: Mapped[str | None] = mapped_column(String(64))
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ---------------------------------------------------------------- project report documents
class ProjectReport(_Stamped, Base):
    """One document per team and kind (abstract, SRS, design, test plan, user manual,
    final report), written section by section from a template."""
    __tablename__ = "project_reports"
    __table_args__ = (UniqueConstraint("team_id", "kind", name="uq_project_report_kind"),)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str | None] = mapped_column(String(255))
    sections: Mapped[list] = mapped_column(JSON, default=list)   # [{key, body}]
    status: Mapped[str] = mapped_column(String(24), default="draft")  # draft|submitted|changes_requested|approved
    version_no: Mapped[int] = mapped_column(Integer, default=0)
    guide_note: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[str | None] = mapped_column(String(64))
    submitted_by: Mapped[str | None] = mapped_column(String(64))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[str | None] = mapped_column(String(64))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProjectReportVersion(_Stamped, Base):
    """A frozen copy made each time the team submits the document for review."""
    __tablename__ = "project_report_versions"
    __table_args__ = (UniqueConstraint("report_id", "version_no", name="uq_project_report_version"),)
    report_id: Mapped[str] = mapped_column(ForeignKey("project_reports.id", ondelete="CASCADE"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    title: Mapped[str | None] = mapped_column(String(255))
    sections: Mapped[list] = mapped_column(JSON, default=list)
    submitted_by: Mapped[str | None] = mapped_column(String(64))


class ProjectReportComment(_Stamped, Base):
    """A guide's (or member's) comment on a section, optionally quoting the words it is about."""
    __tablename__ = "project_report_comments"
    report_id: Mapped[str] = mapped_column(ForeignKey("project_reports.id", ondelete="CASCADE"), index=True)
    version_no: Mapped[int] = mapped_column(Integer, default=0)
    section_key: Mapped[str] = mapped_column(String(48))
    quote: Mapped[str | None] = mapped_column(String(500))
    body: Mapped[str] = mapped_column(Text)
    user_id: Mapped[str] = mapped_column(String(64))
    author_name: Mapped[str | None] = mapped_column(String(255))
    staff: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_by: Mapped[str | None] = mapped_column(String(64))


# ---------------------------------------------------------------- offline programs
class SessionMaterial(_Stamped, Base):
    """A link a trainer shares with a session (slides, notes, practice set)."""
    __tablename__ = "session_materials"
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    title: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(1000))
    added_by: Mapped[str | None] = mapped_column(String(64))


class SessionPoll(_Stamped, Base):
    __tablename__ = "session_polls"
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    question: Mapped[str] = mapped_column(String(500))
    options: Mapped[list] = mapped_column(JSON, default=list)
    correct: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(8), default="open")  # open|closed
    created_by: Mapped[str | None] = mapped_column(String(64))


class PollVote(_Stamped, Base):
    __tablename__ = "poll_votes"
    __table_args__ = (UniqueConstraint("poll_id", "student_id", name="uq_poll_vote"),)
    poll_id: Mapped[str] = mapped_column(ForeignKey("session_polls.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[str] = mapped_column(String(36))
    option: Mapped[int] = mapped_column(Integer)


class SessionFeedback(_Stamped, Base):
    """A student's rating of one session and its trainer (1-5), given once."""
    __tablename__ = "session_feedback"
    __table_args__ = (UniqueConstraint("session_id", "student_id", name="uq_session_feedback"),)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    student_id: Mapped[str] = mapped_column(String(36))
    trainer_id: Mapped[str | None] = mapped_column(String(64))
    session_rating: Mapped[int] = mapped_column(Integer)
    trainer_rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text)


# ---------------------------------------------------------------- project track
class ProjectIdea(_Stamped, Base):
    """A problem statement in the idea bank (industry, government, social)."""
    __tablename__ = "project_ideas"
    title: Mapped[str] = mapped_column(String(255))
    problem: Mapped[str] = mapped_column(Text)
    domain: Mapped[str] = mapped_column(String(64), index=True)
    difficulty: Mapped[str] = mapped_column(String(12), default="medium")   # easy|medium|hard
    source: Mapped[str] = mapped_column(String(16), default="industry")    # industry|government|social|lare
    source_name: Mapped[str | None] = mapped_column(String(255))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    college_id: Mapped[str | None] = mapped_column(String(64), index=True)  # None = every college
    created_by: Mapped[str | None] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    adopted: Mapped[int] = mapped_column(Integer, default=0)


class ReviewMilestone(_Stamped, Base):
    """A project review (zeroth, first, second, final) with its rubric."""
    __tablename__ = "review_milestones"
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(128))
    seq: Mapped[int] = mapped_column(Integer, default=0)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    weight: Mapped[float] = mapped_column(Float, default=25.0)
    rubric: Mapped[list] = mapped_column(JSON, default=list)   # [{key, name, max}]
    published: Mapped[bool] = mapped_column(Boolean, default=False)


class ReviewMark(_Stamped, Base):
    __tablename__ = "review_marks"
    __table_args__ = (UniqueConstraint("milestone_id", "team_id", "marker_id", name="uq_review_mark"),)
    milestone_id: Mapped[str] = mapped_column(ForeignKey("review_milestones.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    team_id: Mapped[str] = mapped_column(String(36), index=True)
    marker_id: Mapped[str] = mapped_column(String(64))
    marker_role: Mapped[str] = mapped_column(String(8))   # guide|panel
    scores: Mapped[dict] = mapped_column(JSON, default=dict)
    total: Mapped[float] = mapped_column(Float, default=0.0)
    remarks: Mapped[str | None] = mapped_column(Text)


class DeployCheck(_Stamped, Base):
    __tablename__ = "deploy_checks"
    team_id: Mapped[str] = mapped_column(String(36), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    url: Mapped[str] = mapped_column(String(512))
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    status_code: Mapped[int | None] = mapped_column(Integer)
    response_ms: Mapped[int | None] = mapped_column(Integer)
    https: Mapped[bool] = mapped_column(Boolean, default=False)
    page_title: Mapped[str | None] = mapped_column(String(255))
    error: Mapped[str | None] = mapped_column(String(255))
    checked_by: Mapped[str | None] = mapped_column(String(64))


class CodeReview(_Stamped, Base):
    __tablename__ = "code_reviews"
    team_id: Mapped[str] = mapped_column(String(36), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    source: Mapped[str] = mapped_column(String(255))   # "PR #12" or a file name
    findings: Mapped[list] = mapped_column(JSON, default=list)
    summary: Mapped[str | None] = mapped_column(Text)
    by_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    requested_by: Mapped[str | None] = mapped_column(String(64))


class ShowcaseEntry(_Stamped, Base):
    """A finished project in the public gallery."""
    __tablename__ = "showcase_entries"
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), unique=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    college_name: Mapped[str | None] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(255))
    summary: Mapped[str] = mapped_column(Text)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    demo_url: Mapped[str | None] = mapped_column(String(512))
    repo_url: Mapped[str | None] = mapped_column(String(512))
    video_url: Mapped[str | None] = mapped_column(String(512))
    show_names: Mapped[bool] = mapped_column(Boolean, default=False)
    members: Mapped[list] = mapped_column(JSON, default=list)   # names, only when show_names
    member_user_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(12), default="pending")   # pending|published|hidden
    submitted_by: Mapped[str | None] = mapped_column(String(64))
    published_by: Mapped[str | None] = mapped_column(String(64))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TeamDiagram(_Stamped, Base):
    """A UML or ER diagram drawn in the platform (Mermaid source plus a PNG for
    documents). Insert it into a report with a line: [diagram: Title]."""
    __tablename__ = "team_diagrams"
    __table_args__ = (UniqueConstraint("team_id", "title", name="uq_team_diagram_title"),)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    kind: Mapped[str] = mapped_column(String(16))   # usecase|class|sequence|er|flow
    title: Mapped[str] = mapped_column(String(128))
    source: Mapped[str] = mapped_column(Text)
    png: Mapped[bytes | None] = mapped_column(LargeBinary)
    updated_by: Mapped[str | None] = mapped_column(String(64))


# ---------------------------------------------------------------- design studio
# Every row here belongs to ONE college; the studio never reads another
# college's brand, photos or posters (see studio.access).
class CollegeBrand(_Stamped, Base):
    """The college's letterhead and logo, used on letters, circulars, the
    activity-file cover and posters."""
    __tablename__ = "college_brands"
    college_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    college_name: Mapped[str | None] = mapped_column(String(255))
    tagline: Mapped[str | None] = mapped_column(String(255))       # "Autonomous · Affiliated to JNTUH"
    accreditation: Mapped[str | None] = mapped_column(String(255))  # "NAAC A+ · NBA accredited"
    address: Mapped[str | None] = mapped_column(String(512))
    contact: Mapped[str | None] = mapped_column(String(255))        # phone · email · website
    primary_color: Mapped[str] = mapped_column(String(7), default="#0b1f4d")
    accent_color: Mapped[str] = mapped_column(String(7), default="#f5b301")
    use_letterhead: Mapped[bool] = mapped_column(Boolean, default=True)
    letterhead: Mapped[bytes | None] = mapped_column(LargeBinary)   # full-width header image
    letterhead_mime: Mapped[str | None] = mapped_column(String(32))
    logo: Mapped[bytes | None] = mapped_column(LargeBinary)
    logo_mime: Mapped[str | None] = mapped_column(String(32))
    updated_by: Mapped[str | None] = mapped_column(String(64))


class StudioAsset(_Stamped, Base):
    """A picture in a college's design library (photos, guest pictures, sponsor logos)."""
    __tablename__ = "studio_assets"
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str | None] = mapped_column(String(128))
    mime: Mapped[str] = mapped_column(String(32))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    thumb: Mapped[bytes | None] = mapped_column(LargeBinary)     # small JPEG made by the browser
    uploaded_by: Mapped[str | None] = mapped_column(String(64))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Poster(_Stamped, Base):
    """A poster, banner or social post designed in the studio. `doc` holds the
    canvas (size, background, elements); `thumb` a small PNG/JPEG preview."""
    __tablename__ = "posters"
    college_id: Mapped[str] = mapped_column(String(64), index=True)
    event_id: Mapped[str | None] = mapped_column(String(36), index=True)
    title: Mapped[str] = mapped_column(String(160))
    size: Mapped[str] = mapped_column(String(16), default="a4")
    source: Mapped[str] = mapped_column(String(12), default="blank")   # blank|template|ai|copy
    doc: Mapped[dict] = mapped_column(JSON, default=dict)
    thumb: Mapped[bytes | None] = mapped_column(LargeBinary)
    thumb_mime: Mapped[str | None] = mapped_column(String(32))
    created_by: Mapped[str | None] = mapped_column(String(64))
    updated_by: Mapped[str | None] = mapped_column(String(64))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
