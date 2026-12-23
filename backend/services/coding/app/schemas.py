from __future__ import annotations

from pydantic import BaseModel, Field


class CaseIn(BaseModel):
    input: str = ""
    expected: str = ""


class ProblemIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    statement: str = Field(min_length=1, max_length=4096)
    languages: list[str] = ["python"]
    time_limit_sec: int = Field(default=5, ge=1, le=15)
    sample_cases: list[CaseIn] = []
    hidden_cases: list[CaseIn] = []
    max_score: float = Field(default=100.0, gt=0)
    skill: str = Field(default="General", max_length=64)
    difficulty: str = Field(default="easy", pattern="^(easy|medium|hard)$")
    practice: bool = False


class OpenSessionIn(BaseModel):
    problem_id: str
    exam_session_id: str | None = None
    language: str = "python"


class OpenPracticeIn(BaseModel):
    problem_id: str
    language: str = "python"


class SaveIn(BaseModel):
    code: str = ""


class RunIn(BaseModel):
    code: str = ""


class JudgeIn(BaseModel):
    problem_id: str
    language: str = "python"
    code: str = Field(default="", max_length=100_000)


class StatementsIn(BaseModel):
    problem_ids: list[str] = Field(default_factory=list, max_length=20)


class ContestOnlyIn(BaseModel):
    contest_only: bool


class EditorialIn(BaseModel):
    approach: str = Field(min_length=10, max_length=8000)
    complexity: str | None = Field(default=None, max_length=255)
    solution_code: str | None = Field(default=None, max_length=20000)
    language: str | None = Field(default=None, max_length=16)
    video_url: str | None = Field(default=None, max_length=500)


class HintIn(BaseModel):
    level: int = Field(ge=1, le=3)
    code: str = Field(default="", max_length=100_000)



class SheetIn(BaseModel):
    kind: str = Field(default="topic", pattern="^(topic|company)$")
    title: str = Field(min_length=2, max_length=255)
    company: str | None = Field(default=None, max_length=128)
    description: str | None = Field(default=None, max_length=2000)
    problem_ids: list[str] = Field(default_factory=list, max_length=200)
    all_colleges: bool = False


class SheetPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    company: str | None = Field(default=None, max_length=128)
    description: str | None = Field(default=None, max_length=2000)
    problem_ids: list[str] | None = Field(default=None, max_length=200)


class HandlesIn(BaseModel):
    codeforces: str | None = Field(default=None, max_length=40)
    codechef: str | None = Field(default=None, max_length=40)
    leetcode: str | None = Field(default=None, max_length=40)
