from __future__ import annotations

from pydantic import BaseModel, Field


class ItemIn(BaseModel):
    item_type: str = Field(pattern="^(mcq|multi|subjective)$")
    prompt: str = Field(min_length=1, max_length=1024)
    options: list[dict] = []          # [{"id":"a","text":"..."}]
    correct: dict = {}                # {"option":"b"} | {"options":["a","c"]}
    weight: float = Field(default=1.0, gt=0)
    rubric_hint: str | None = None
    order: int = 0
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")


class DrillStartIn(BaseModel):
    topic: str | None = None
    target: int = Field(default=8, ge=3, le=20)


class DrillAnswerIn(BaseModel):
    item_id: str
    option: str = ""
    elapsed_ms: int = Field(default=0, ge=0)


class TeachRequestIn(BaseModel):
    topic: str = Field(min_length=1, max_length=128)
    mentor_id: str = Field(min_length=1, max_length=64)
    note: str | None = Field(default=None, max_length=512)


class TeachRespondIn(BaseModel):
    accept: bool = True


class LessonIn(BaseModel):
    topic: str = Field(min_length=1, max_length=128)
    force: bool = False


class WorldOptionIn(BaseModel):
    id: str | None = None
    text: str = Field(min_length=1, max_length=512)
    correct: bool = False
    feedback: str | None = Field(default=None, max_length=512)


class WorldStepIn(BaseModel):
    id: str | None = None
    situation: str = Field(min_length=1, max_length=4096)
    artifact: dict | None = None      # {"type":"logs|code|table","content":"..."}
    prompt: str = Field(min_length=1, max_length=512)
    options: list[WorldOptionIn] = []


class WorldIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    role: str = Field(default="", max_length=80)
    skill: str = Field(default="", max_length=80)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    summary: str | None = Field(default=None, max_length=512)
    steps: list[WorldStepIn] = []
    pass_pct: int = Field(default=60, ge=0, le=100)


class WorldAnswerIn(BaseModel):
    step_id: str
    choice: str


class AssessmentIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    year_no: int = Field(default=1, ge=1, le=4)
    type: str = Field(default="quiz", max_length=32)
    time_limit_min: int = 0
    attempts_allowed: int = Field(default=1, ge=1)
    passing_pct: int = Field(default=60, ge=0, le=100)
    negative_marking: float = Field(default=0.0, ge=0)
    dimension: str = Field(default="aptitude", pattern="^(communication|coding|aptitude|project)$")
    objectives: list[str] = []
    proctored: bool = False
    shuffle: bool = False
    items: list[ItemIn] = []


class StartIn(BaseModel):
    learner_id: str


class SubmitIn(BaseModel):
    # answers: {item_id: response} where response = {"option":"b"} or {"options":[...]} or {"text":"..."}
    answers: dict


class GradeIn(BaseModel):
    score: float = Field(ge=0)


class SkillReq(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    weight: float = Field(default=1.0, gt=0, le=10)


class CareerIn(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    required_skills: list[SkillReq] = []


# ---------------------------------------------------------------- assignments
class RubricRowIn(BaseModel):
    criterion: str = Field(min_length=1, max_length=120)
    max: float = Field(gt=0, le=1000)


class AssignmentIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    instructions: str = Field(default="", max_length=8000)
    kind: str = Field(default="assignment", pattern="^(assignment|lab|project)$")
    subject: str | None = Field(default=None, max_length=128)
    college_id: str | None = None
    cohort_id: str | None = None
    branch_id: str | None = None
    year_no: int | None = Field(default=None, ge=1, le=6)
    due_at: str | None = None  # ISO 8601
    max_marks: float = Field(default=10, gt=0, le=1000)
    rubric: list[RubricRowIn] = Field(default_factory=list, max_length=12)
    allow_late: bool = True


class AssignmentPatchIn(BaseModel):
    status: str | None = Field(default=None, pattern="^(open|closed)$")
    due_at: str | None = None
    instructions: str | None = Field(default=None, max_length=8000)


class SubmissionIn(BaseModel):
    answer_text: str = Field(default="", max_length=20000)
    link_url: str | None = Field(default=None, max_length=1024)
    file_id: str | None = Field(default=None, max_length=64)


class RubricScoreIn(BaseModel):
    criterion: str
    score: float = Field(ge=0)


class GradeSubmissionIn(BaseModel):
    marks: float | None = Field(default=None, ge=0)
    rubric_scores: list[RubricScoreIn] = Field(default_factory=list)
    feedback: str | None = Field(default=None, max_length=4000)
    return_for_rework: bool = False


class AptitudeStartIn(BaseModel):
    level: int = Field(default=1, ge=1, le=3)


class ContestIn(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    college_id: str | None = None
    starts_at: str
    ends_at: str
    problem_ids: list[str] = Field(min_length=1, max_length=10)
    rated: bool = True
    hide_problems: bool = True


class ContestPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    starts_at: str | None = None
    ends_at: str | None = None
    status: str | None = Field(default=None, pattern="^(draft|published)$")


class ContestSubmitIn(BaseModel):
    problem_id: str
    language: str = Field(default="python", max_length=16)
    code: str = Field(default="", max_length=100_000)


class FlagDecisionIn(BaseModel):
    decision: str = Field(pattern="^(confirmed|dismissed|pending)$")


class LeagueIn(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    season: str | None = Field(default=None, max_length=32)
    description: str | None = Field(default=None, max_length=4000)
    colleges: list[str] = Field(default_factory=list, max_length=500)
    top_n: int = Field(default=5, ge=1, le=50)


class LeaguePatchIn(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=255)
    season: str | None = Field(default=None, max_length=32)
    description: str | None = Field(default=None, max_length=4000)
    colleges: list[str] | None = Field(default=None, max_length=500)
    top_n: int | None = Field(default=None, ge=1, le=50)
    status: str | None = Field(default=None, pattern="^(draft|published|closed)$")


class LeagueContestIn(BaseModel):
    contest_id: str = Field(min_length=1, max_length=64)


class SpeedStartIn(BaseModel):
    topic: str = Field(min_length=1, max_length=64)
    count: int = Field(default=10, ge=5, le=20)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")


class AptSubmitIn(BaseModel):
    answers: dict = Field(default_factory=dict)


class TopicVideoIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    url: str = Field(min_length=10, max_length=1000)


class WritingIn(BaseModel):
    task: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=10000)
