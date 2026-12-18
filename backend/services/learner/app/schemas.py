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
