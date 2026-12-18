from __future__ import annotations

from pydantic import BaseModel, Field


class CurriculumIn(BaseModel):
    name: str = Field(min_length=2, max_length=255)


class YearTrackIn(BaseModel):
    year_no: int = Field(ge=1, le=4)
    theme: str | None = None
    goal: str | None = None


class ModuleIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    order: int = 0
    branch_scope: str = Field(default="all", max_length=32)


class LessonIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    order: int = 0
    content_ref: str | None = None
    content: list[dict] = []


class LessonContentIn(BaseModel):
    content: list[dict] = []


class ObjectiveIn(BaseModel):
    statement: str = Field(min_length=1, max_length=512)
    skill_tag: str | None = None


class OutcomeCheckIn(BaseModel):
    statement: str = Field(min_length=1, max_length=512)
    criteria: str | None = None


class MapCohortIn(BaseModel):
    cohort_id: str
    effective_from: str | None = None


class MapItemIn(BaseModel):
    item_type: str = Field(pattern="^(content|assessment)$")
    item_id: str


# ---------------------------------------------------------------- university syllabus
class UnitIn(BaseModel):
    unit_no: int = Field(ge=1, le=20)
    title: str = Field(min_length=1, max_length=255)
    topics: list[str] = Field(default_factory=list, max_length=60)
    hours: int | None = Field(default=None, ge=0, le=200)


class SyllabusIn(BaseModel):
    university: str = Field(min_length=2, max_length=128)
    regulation: str | None = Field(default=None, max_length=32)
    program: str | None = Field(default=None, max_length=64)
    semester: int = Field(ge=1, le=12)
    subject_code: str | None = Field(default=None, max_length=32)
    subject_name: str = Field(min_length=2, max_length=255)
    credits: float | None = Field(default=None, ge=0, le=30)
    college_id: str | None = None
    branch_id: str | None = None
    units: list[UnitIn] = Field(default_factory=list, max_length=20)


class UnitPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    topics: list[str] | None = Field(default=None, max_length=60)
    hours: int | None = Field(default=None, ge=0, le=200)
    lesson_ids: list[str] | None = Field(default=None, max_length=50)
    covered: bool | None = None


class ExamQuestionIn(BaseModel):
    unit_id: str | None = None
    kind: str = Field(default="important", pattern="^(important|previous)$")
    question: str = Field(min_length=3, max_length=4000)
    marks: float | None = Field(default=None, ge=0, le=100)
    exam_session: str | None = Field(default=None, max_length=32)
    answer_hint: str | None = Field(default=None, max_length=4000)


class ExamQuestionsIn(BaseModel):
    questions: list[ExamQuestionIn] = Field(min_length=1, max_length=200)


class PrepMarkIn(BaseModel):
    status: str = Field(pattern="^(practised|confident|none)$")
