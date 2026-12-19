from __future__ import annotations

from pydantic import BaseModel, Field

STREAMS = "^(ai_ml|data_science|web|cybersecurity|cloud)$"


class LearnerIn(BaseModel):
    user_id: str | None = None
    college_id: str
    cohort_id: str | None = None
    branch_id: str | None = None
    roll_no: str = Field(min_length=1, max_length=64)
    full_name: str | None = None
    email: str | None = None
    cgpa: float | None = Field(default=None, ge=0, le=10)
    year_no: int = Field(default=1, ge=1, le=4)


class ImportRow(BaseModel):
    roll_no: str
    full_name: str | None = None
    email: str | None = None
    branch_id: str | None = None
    cgpa: float | None = None


class ImportIn(BaseModel):
    college_id: str
    rows: list[ImportRow]
    commit: bool = False


class StreamIn(BaseModel):
    stream: str = Field(pattern=STREAMS)
    rationale: str | None = None
    mentor_user_id: str | None = None


class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    repo_url: str | None = None


class PromoteIn(BaseModel):
    year_no: int = Field(ge=1, le=4)
    academic_year_id: str | None = None


class ResumeLinkIn(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    url: str = Field(min_length=3, max_length=300)


class ResumeEducationIn(BaseModel):
    degree: str = Field(min_length=1, max_length=120)
    institution: str = Field(default="", max_length=160)
    year: str = Field(default="", max_length=20)
    score: str = Field(default="", max_length=30)


class ResumeExperienceIn(BaseModel):
    role: str = Field(min_length=1, max_length=120)
    org: str = Field(default="", max_length=120)
    period: str = Field(default="", max_length=40)
    points: list[str] = Field(default_factory=list, max_length=6)


class ResumeIn(BaseModel):
    headline: str | None = Field(default=None, max_length=160)
    summary: str | None = Field(default=None, max_length=1200)
    phone: str | None = Field(default=None, max_length=32)
    location: str | None = Field(default=None, max_length=120)
    links: list[ResumeLinkIn] = Field(default_factory=list, max_length=6)
    education: list[ResumeEducationIn] = Field(default_factory=list, max_length=6)
    experience: list[ResumeExperienceIn] = Field(default_factory=list, max_length=8)
    achievements: list[str] = Field(default_factory=list, max_length=12)
    extra_skills: list[str] = Field(default_factory=list, max_length=40)
    hidden: list[str] = Field(default_factory=list, max_length=100)
    show_cgpa: bool = True
    show_aptitude: bool = True
    template: str = Field(default="classic", pattern="^(classic|modern)$")


# ---------------------------------------------------------------- placement prep (phase 3)
class InterviewStartIn(BaseModel):
    kind: str = Field(pattern="^(technical|hr|managerial)$")
    role: str | None = Field(default=None, max_length=128)
    pack_id: str | None = Field(default=None, max_length=64)
    mode: str = Field(default="voice", pattern="^(voice|text)$")


class InterviewAnswerIn(BaseModel):
    index: int = Field(ge=0, le=20)
    transcript: str = Field(default="", max_length=8000)
    duration_sec: float = Field(default=0, ge=0, le=1800)


class CommAttemptIn(BaseModel):
    exercise: str = Field(pattern="^(intro|read|jam)$")
    prompt_id: str | None = Field(default=None, max_length=32)
    transcript: str = Field(default="", max_length=8000)
    duration_sec: float = Field(default=0, ge=0, le=600)


class PackIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=128)
    college_id: str | None = Field(default=None, max_length=64)
    about: str | None = Field(default=None, max_length=8000)
    roles: list[str] | None = Field(default=None, max_length=20)
    package: str | None = Field(default=None, max_length=64)
    min_cgpa: float | None = Field(default=None, ge=0, le=10)
    branches: list[str] | None = Field(default=None, max_length=40)
    process: list[dict] | None = Field(default=None, max_length=20)
    aptitude_pattern: list[dict] | None = Field(default=None, max_length=12)
    coding_level: str | None = Field(default=None, pattern="^(easy|medium|hard)$")
    coding_notes: str | None = Field(default=None, max_length=4000)
    past_questions: list[dict] | None = Field(default=None, max_length=200)
    thresholds: dict | None = None
    status: str | None = Field(default=None, pattern="^(draft|published)$")


class ExperienceIn(BaseModel):
    year: int | None = Field(default=None, ge=2000, le=2100)
    role: str | None = Field(default=None, max_length=128)
    result: str = Field(default="selected", pattern="^(selected|rejected|waiting)$")
    rounds: list[dict] = Field(default_factory=list, max_length=12)
    tips: str | None = Field(default=None, max_length=4000)
    anonymous: bool = False


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")


class GdIn(BaseModel):
    topic: str = Field(min_length=5, max_length=255)
    brief: str | None = Field(default=None, max_length=2000)
    college_id: str | None = Field(default=None, max_length=64)
    starts_at: str = Field(min_length=10, max_length=40)
    minutes: int = Field(default=20, ge=5, le=60)
    capacity: int = Field(default=8, ge=3, le=15)
    meet_link: str | None = Field(default=None, max_length=512)
    venue: str | None = Field(default=None, max_length=255)
    moderator_id: str | None = Field(default=None, max_length=64)


class GdPatchIn(BaseModel):
    topic: str | None = Field(default=None, max_length=255)
    brief: str | None = Field(default=None, max_length=2000)
    starts_at: str | None = Field(default=None, max_length=40)
    minutes: int | None = Field(default=None, ge=5, le=60)
    capacity: int | None = Field(default=None, ge=3, le=15)
    meet_link: str | None = Field(default=None, max_length=512)
    venue: str | None = Field(default=None, max_length=255)
    status: str | None = Field(default=None, pattern="^(cancelled)$")


class GdTranscriptIn(BaseModel):
    transcript: str = Field(default="", max_length=20000)
    speaking_sec: float = Field(default=0, ge=0, le=7200)


class GdScoreIn(BaseModel):
    scores: dict = Field(default_factory=dict)
    feedback: str | None = Field(default=None, max_length=2000)
    attended: bool | None = True


# ---------------------------------------------------------------- research (Phase 4)
class LibraryIn(BaseModel):
    external_id: str | None = Field(default=None, max_length=255)
    title: str = Field(min_length=3, max_length=1000)
    authors: list[str] = Field(default_factory=list, max_length=60)
    year: int | None = Field(default=None, ge=1800, le=2100)
    venue: str | None = Field(default=None, max_length=512)
    doi: str | None = Field(default=None, max_length=255)
    url: str | None = Field(default=None, max_length=1000)
    abstract: str | None = Field(default=None, max_length=20000)
    citations: int | None = Field(default=None, ge=0)
    kind: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=20000)


class LibraryPatchIn(BaseModel):
    notes: str | None = Field(default=None, max_length=20000)
    tags: list[str] | None = Field(default=None, max_length=20)
    read_status: str | None = Field(default=None, pattern="^(to_read|reading|done)$")


class PaperIn(BaseModel):
    title: str = Field(min_length=5, max_length=500)
    template: str = Field(default="ieee", pattern="^(ieee|springer|review)$")
    area: str | None = Field(default=None, max_length=255)
    affiliation: str | None = Field(default=None, max_length=500)


class PaperSaveIn(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=500)
    area: str | None = Field(default=None, max_length=255)
    affiliation: str | None = Field(default=None, max_length=500)
    abstract: str | None = Field(default=None, max_length=5000)
    keywords: list[str] | None = Field(default=None, max_length=10)
    sections: list[dict] | None = Field(default=None, max_length=20)
    references: list[dict] | None = Field(default=None, max_length=150)


class PaperRefsIn(BaseModel):
    item_ids: list[str] = Field(min_length=1, max_length=50)


class PaperAuthorIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=64)


class PaperSubmitIn(BaseModel):
    note: str | None = Field(default=None, max_length=1000)


class PaperGuideIn(BaseModel):
    name: str | None = Field(default=None, max_length=255)


class PaperReviewIn(BaseModel):
    decision: str = Field(pattern="^(approved|changes_requested)$")
    note: str | None = Field(default=None, max_length=5000)
    name: str | None = Field(default=None, max_length=255)


class PaperCommentIn(BaseModel):
    section_key: str | None = Field(default=None, max_length=64)
    quote: str | None = Field(default=None, max_length=1000)
    text: str = Field(min_length=1, max_length=4000)
    name: str | None = Field(default=None, max_length=255)


class AiReviewIn(BaseModel):
    section_key: str = Field(min_length=1, max_length=64)


class VenueIn(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=500)
    college_id: str | None = Field(default=None, max_length=64)
    kind: str | None = Field(default=None, pattern="^(conference|journal|book_chapter)$")
    publisher: str | None = Field(default=None, max_length=255)
    indexing: list[str] | None = Field(default=None, max_length=10)
    issn: str | None = Field(default=None, max_length=64)
    url: str | None = Field(default=None, max_length=1000)
    deadline: str | None = Field(default=None, max_length=10)
    fee: str | None = Field(default=None, max_length=128)
    areas: list[str] | None = Field(default=None, max_length=12)
    notes: str | None = Field(default=None, max_length=4000)


class PublicationIn(BaseModel):
    venue_id: str | None = Field(default=None, max_length=64)
    venue_name: str | None = Field(default=None, max_length=500)
    kind: str | None = Field(default="conference", pattern="^(conference|journal|book_chapter)$")
    indexing: list[str] | None = Field(default=None, max_length=10)
    issn: str | None = Field(default=None, max_length=64)
    status: str = Field(default="planned", pattern="^(planned|submitted)$")
    submitted_on: str | None = Field(default=None, max_length=10)
    note: str | None = Field(default=None, max_length=1000)


class PublicationPatchIn(BaseModel):
    status: str | None = Field(default=None, pattern="^(planned|submitted|under_review|revision|accepted|published|rejected|withdrawn)$")
    on: str | None = Field(default=None, max_length=10)
    note: str | None = Field(default=None, max_length=1000)
    doi: str | None = Field(default=None, max_length=255)
    url: str | None = Field(default=None, max_length=1000)
    issn: str | None = Field(default=None, max_length=64)
