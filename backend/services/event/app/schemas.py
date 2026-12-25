"""Request bodies. Pydantic rejects bad input with a 400 before any logic runs."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

EventType = Literal["workshop", "hackathon", "bootcamp", "internship", "crt", "fdp", "sdp", "seminar",
                    # other college activities, each with its own IQAC file (activity_types.py)
                    "guest_lecture", "career_guidance", "entrepreneurship", "alumni", "conference",
                    "industrial_visit", "technical", "non_technical", "cultural", "sports",
                    "nss", "ncc", "extension", "awareness", "celebration"]
_DATE = r"^\d{4}-\d{2}-\d{2}$"
_URL = r"^https?://\S+$"


class EventIn(BaseModel):
    college_id: str = Field(min_length=1, max_length=64)
    college_name: str | None = Field(default=None, max_length=255)
    name: str = Field(min_length=3, max_length=255)
    type: EventType = "workshop"
    branches: list[str] = []
    start_date: str = Field(pattern=_DATE)
    end_date: str = Field(pattern=_DATE)
    venue: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    code_prefix: str | None = Field(default=None, max_length=12, pattern=r"^[A-Za-z0-9]+$")
    rules: dict = {}
    settings: dict = {}

    @field_validator("end_date")
    @classmethod
    def _order(cls, v, info):
        sd = info.data.get("start_date")
        if sd and v < sd:
            raise ValueError("end_date is before start_date")
        return v


class EventPatch(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=255)
    type: EventType | None = None
    branches: list[str] | None = None
    start_date: str | None = Field(default=None, pattern=_DATE)
    end_date: str | None = Field(default=None, pattern=_DATE)
    venue: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    college_name: str | None = Field(default=None, max_length=255)
    rules: dict | None = None
    settings: dict | None = None
    quiz_assessment_id: str | None = None
    pre_assessment_id: str | None = None
    post_assessment_id: str | None = None
    keep_data: bool | None = None
    state: str | None = None
    reason: str | None = Field(default=None, max_length=512)


class CloneIn(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    start_date: str = Field(pattern=_DATE)
    college_id: str | None = None
    college_name: str | None = None


class SessionIn(BaseModel):
    day_no: int = Field(ge=1, le=366)
    code: str = Field(min_length=1, max_length=32)
    name: str | None = Field(default=None, max_length=255)
    starts_at: str
    ends_at: str
    trainer_id: str | None = None
    is_demo: bool = False


class SlotIn(BaseModel):
    code: str = Field(min_length=1, max_length=24)
    start: str = Field(pattern=r"^\d{2}:\d{2}$")
    end: str = Field(pattern=r"^\d{2}:\d{2}$")
    name: str | None = None


class SessionTemplateIn(BaseModel):
    days: int = Field(ge=1, le=60)
    slots: list[SlotIn] = Field(min_length=1, max_length=12)
    tz_offset_min: int = 330          # India by default
    trainer_id: str | None = None
    demo_last_day: bool = True        # the last day's sessions are the demo
    confirm: int | None = None


class SessionsIn(BaseModel):
    sessions: list[SessionIn] | None = None
    template: SessionTemplateIn | None = None


class SessionPatch(BaseModel):
    code: str | None = None
    name: str | None = None
    starts_at: str | None = None
    ends_at: str | None = None
    trainer_id: str | None = None
    is_demo: bool | None = None
    status: Literal["cancelled", "planned"] | None = None
    reason: str | None = None


class CriterionIn(BaseModel):
    key: str | None = Field(default=None, max_length=24)
    name: str = Field(min_length=1, max_length=128)
    max_marks: float = Field(gt=0, le=1000)
    scope: Literal["team", "individual"] = "team"


class RubricIn(BaseModel):
    criteria: list[CriterionIn] = Field(min_length=1, max_length=20)


class RoleIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    role: Literal["admin", "hod", "event_coordinator", "trainer", "mentor", "judge", "industry_mentor"]
    display_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)


class CoordinatorsIn(BaseModel):
    staff_ids: list[str] = Field(min_length=1)


class StaffIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    college_email: str = Field(min_length=5, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    department: str | None = Field(default=None, max_length=64)
    designation: str | None = Field(default=None, max_length=128)
    is_hod: bool = False
    cells: list[str] = []
    is_iqac: bool = False
    # Only for a college without an MOU (outreach): its Principal or Dean.
    head_role: Literal["principal", "dean"] | None = None


class StaffPatch(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    department: str | None = None
    designation: str | None = None
    is_hod: bool | None = None
    cells: list[str] | None = None
    is_iqac: bool | None = None
    status: Literal["active", "deactivated"] | None = None
    reason: str | None = None


class RosterRowIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=32)
    full_name: str = Field(min_length=1, max_length=255)
    branch: str | None = None
    year: int | None = Field(default=None, ge=1, le=6)
    section: str | None = None
    email: str = Field(min_length=3, max_length=255)
    phone: str = Field(min_length=6, max_length=32)


class RosterEditIn(BaseModel):
    full_name: str | None = None
    branch: str | None = None
    year: int | None = Field(default=None, ge=1, le=6)
    section: str | None = None
    email: str | None = None
    phone: str | None = None
    active: bool | None = None
    reason: str | None = None


class ClaimStartIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=32)


class ClaimVerifyIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=32)
    code: str = Field(min_length=6, max_length=6)


class WalkinStartIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=32)
    full_name: str = Field(min_length=2, max_length=255)
    branch: str | None = Field(default=None, max_length=64)
    year: int | None = Field(default=None, ge=1, le=6)
    section: str | None = Field(default=None, max_length=16)
    email: str = Field(min_length=5, max_length=255)
    phone: str = Field(min_length=6, max_length=32)


class WalkinVerifyIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    code: str = Field(min_length=6, max_length=6)


class NotListedIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=32)
    full_name: str = Field(min_length=2, max_length=255)
    branch: str | None = None
    year: int | None = None
    section: str | None = None
    email: str = Field(min_length=3, max_length=255)
    phone: str = Field(min_length=6, max_length=32)
    proof_file_id: str | None = None
    note: str | None = Field(default=None, max_length=2000)


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    reason: str | None = Field(default=None, max_length=512)


class NameConfirmIn(BaseModel):
    confirm: bool = True
    requested_name: str | None = Field(default=None, max_length=255)


class TeamIn(BaseModel):
    name: str | None = Field(default=None, max_length=128)


class InviteIn(BaseModel):
    student_id: str | None = None


class JoinIn(BaseModel):
    join_code: str = Field(min_length=4, max_length=12)


class MemberRoleIn(BaseModel):
    role: str = Field(min_length=1, max_length=48)


class TransferIn(BaseModel):
    student_id: str


class TeamMoveIn(BaseModel):
    action: Literal["move", "merge", "split"]
    student_id: str | None = None          # move
    to_team_id: str | None = None          # move / merge target
    student_ids: list[str] | None = None   # split: members going to the new team
    reason: str | None = None


class FeatureIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    mvp: bool = False


class ProjectIn(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    area: str | None = Field(default=None, max_length=128)
    problem: str = Field(min_length=10, max_length=5000)
    target_users: str | None = Field(default=None, max_length=2000)
    ai_does: str | None = Field(default=None, max_length=3000)
    data_used: str | None = Field(default=None, max_length=3000)
    ai_tool: str | None = Field(default=None, max_length=255)
    features: list[FeatureIn] = []
    public_data_confirmed: bool = False
    confirm_similar: bool = False


class ReviewIn(BaseModel):
    decision: Literal["approve", "return"]
    comment: str | None = Field(default=None, max_length=4000)


class CheckinIn(BaseModel):
    token: str | None = None
    code: str | None = None
    device_id: str | None = Field(default=None, max_length=64)
    lat: float | None = None
    lng: float | None = None


class MarkIn(BaseModel):
    status: Literal["present", "absent"]
    reason: str | None = None


class OfflineMarkIn(BaseModel):
    student_id: str
    status: Literal["present", "absent"]
    marked_at: str | None = None


class BulkMarkIn(BaseModel):
    marks: list[OfflineMarkIn] = Field(min_length=1, max_length=2000)
    reason: str | None = None
    method: Literal["manual", "import"] = "manual"
    confirm: int | None = None


class CorrectionIn(BaseModel):
    reason: str = Field(min_length=3, max_length=512)


class CharterIn(BaseModel):
    roles: dict | None = None
    problem: str | None = Field(default=None, max_length=5000)
    users: str | None = Field(default=None, max_length=3000)
    features: str | None = Field(default=None, max_length=5000)
    tools: str | None = Field(default=None, max_length=3000)
    expected_output: str | None = Field(default=None, max_length=3000)
    github_url: str | None = Field(default=None, max_length=512)


class TrackerIn(BaseModel):
    status: Literal["not_started", "in_progress", "done", "blocked"]
    work_done: str | None = Field(default=None, max_length=5000)
    next_step: str | None = Field(default=None, max_length=3000)
    blockers: str | None = Field(default=None, max_length=3000)


class DocIn(BaseModel):
    kind: Literal["srs", "design", "test_cases", "other"] = "other"
    title: str = Field(min_length=1, max_length=255)
    file_id: str = Field(min_length=1, max_length=64)


class CommentIn(BaseModel):
    target: Literal["project", "charter", "tracker", "submission", "general"] = "general"
    body: str = Field(min_length=1, max_length=4000)


class SubmissionIn(BaseModel):
    github_url: str = Field(pattern=_URL, max_length=512)
    demo_url: str | None = Field(default=None, pattern=_URL, max_length=512)
    video_url: str | None = Field(default=None, pattern=_URL, max_length=512)
    readme_url: str | None = Field(default=None, pattern=_URL, max_length=512)
    slides_url: str | None = Field(default=None, pattern=_URL, max_length=512)


class ReopenIn(BaseModel):
    hours: float = Field(gt=0, le=168)
    reason: str | None = None


class JudgeAssignIn(BaseModel):
    judge_user_id: str
    team_ids: list[str]


class ScoreItemIn(BaseModel):
    criterion_id: str
    marks: float = Field(ge=0)
    comment: str | None = Field(default=None, max_length=2000)
    student_id: str | None = None


class ScoresIn(BaseModel):
    scores: list[ScoreItemIn] = Field(min_length=1)


class ModerateIn(BaseModel):
    criterion_id: str
    team_id: str
    student_id: str | None = None
    marks: float = Field(ge=0)
    reason: str | None = None


class AwardIn(BaseModel):
    type: Literal["winner", "special"]
    title: str = Field(min_length=2, max_length=255)
    team_id: str | None = None
    student_ids: list[str] | None = None


class AwardsIn(BaseModel):
    awards: list[AwardIn]


class GenerateCertsIn(BaseModel):
    confirm: int | None = None
    email: bool = True


class RevokeIn(BaseModel):
    reason: str | None = None


class AssetIn(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    title: str | None = Field(default=None, max_length=255)
    data_url: str = Field(min_length=20, max_length=3_000_000)
    sort_order: int = 0


class PhotoIn(BaseModel):
    caption: str | None = Field(default=None, max_length=255)
    data_url: str = Field(min_length=20, max_length=4_000_000)
    # Place in the IQAC workshop file; None = general gallery.
    section: str | None = Field(default=None, pattern=r"^[a-z_]{2,16}$")
    day_no: int | None = Field(default=None, ge=1, le=60)


class PhotoCaptionIn(BaseModel):
    caption: str | None = Field(default=None, max_length=255)


class AttachmentIn(BaseModel):
    file_id: str
    name: str = Field(max_length=255)
    size: int = Field(ge=1, le=10 * 1024 * 1024)
    mime: str = Field(max_length=128)


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=8000)
    body_te: str | None = Field(default=None, max_length=8000)
    parent_message_id: str | None = None
    attachments: list[AttachmentIn] = Field(default_factory=list, max_length=10)
    mentions: list[str] = Field(default_factory=list, max_length=50)   # user ids, "@team", "@all"
    template_id: str | None = None


class DmIn(BaseModel):
    event_id: str
    user_id: str


class HideIn(BaseModel):
    reason: str | None = None


class AnnouncementIn(BaseModel):
    body: str = Field(min_length=1, max_length=8000)
    body_te: str | None = Field(default=None, max_length=8000)
    group: str | None = None    # saved group key; None = #announcements
    attachments: list[AttachmentIn] = Field(default_factory=list, max_length=10)
    mentions: list[str] = Field(default_factory=list)


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    body: str = Field(min_length=1, max_length=8000)


class PrefIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=255)
    signature: str | None = Field(default=None, max_length=1000)


class ConfirmIn(BaseModel):
    confirm: int | None = None
    reason: str | None = None


# ---------------------------------------------------------------- sprint board
TaskStatus = Literal["todo", "doing", "review", "done"]


class SprintIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    goal: str | None = Field(default=None, max_length=2000)
    starts_on: str | None = Field(default=None, pattern=_DATE)
    ends_on: str | None = Field(default=None, pattern=_DATE)


class SprintPatchIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    goal: str | None = Field(default=None, max_length=2000)
    starts_on: str | None = Field(default=None, pattern=_DATE)
    ends_on: str | None = Field(default=None, pattern=_DATE)
    status: Literal["planned", "active", "done"] | None = None


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    detail: str | None = Field(default=None, max_length=5000)
    sprint_id: str | None = Field(default=None, max_length=36)
    status: TaskStatus = "todo"
    owner_student_id: str | None = Field(default=None, max_length=36)
    due_on: str | None = Field(default=None, pattern=_DATE)
    points: int | None = Field(default=None, ge=0, le=100)


class TaskPatchIn(BaseModel):
    """Only the fields sent are changed; send null to clear sprint, owner, due or points."""
    title: str | None = Field(default=None, min_length=1, max_length=255)
    detail: str | None = Field(default=None, max_length=5000)
    sprint_id: str | None = Field(default=None, max_length=36)
    status: TaskStatus | None = None
    owner_student_id: str | None = Field(default=None, max_length=36)
    due_on: str | None = Field(default=None, pattern=_DATE)
    points: int | None = Field(default=None, ge=0, le=100)
    position: float | None = None


class GithubUserIn(BaseModel):
    username: str = Field(default="", max_length=39, pattern=r"^([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))?$")


# ---------------------------------------------------------------- project report documents
class ReportSectionIn(BaseModel):
    key: str = Field(min_length=1, max_length=48)
    body: str = Field(default="", max_length=60000)


class ReportSaveIn(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    sections: list[ReportSectionIn] = Field(default_factory=list, max_length=30)


class ReportReviewIn(BaseModel):
    decision: Literal["approved", "changes_requested"]
    note: str | None = Field(default=None, max_length=4000)


class ReportCommentIn(BaseModel):
    section_key: str = Field(min_length=1, max_length=48)
    quote: str | None = Field(default=None, max_length=500)
    body: str = Field(min_length=1, max_length=4000)


class ReportGuideIn(BaseModel):
    section_key: str = Field(min_length=1, max_length=48)


# ---------------------------------------------------------------- offline programs
class SessionPlanIn(BaseModel):
    room: str | None = Field(default=None, max_length=128)
    batch: str | None = Field(default=None, max_length=64)
    trainer_id: str | None = Field(default=None, max_length=64)


class BatchesIn(BaseModel):
    names: list[str] = Field(default_factory=list, max_length=20)
    split: bool = False
    assign: dict[str, str | None] | None = None


class PublishIn(BaseModel):
    published: bool


class MaterialIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    url: str = Field(min_length=8, max_length=1000)


class PollIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    options: list[str] = Field(min_length=2, max_length=6)
    correct: int | None = None


class PollStatusIn(BaseModel):
    status: Literal["open", "closed"]


class VoteIn(BaseModel):
    option: int = Field(ge=0, le=5)


class FeedbackIn(BaseModel):
    session_rating: int = Field(ge=1, le=5)
    trainer_rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


# ---------------------------------------------------------------- project track
class IdeaIn(BaseModel):
    title: str | None = Field(default=None, min_length=4, max_length=255)
    problem: str | None = Field(default=None, min_length=20, max_length=5000)
    domain: str | None = Field(default=None, min_length=2, max_length=64)
    difficulty: Literal["easy", "medium", "hard"] | None = None
    source: Literal["industry", "government", "social", "lare"] | None = None
    source_name: str | None = Field(default=None, max_length=255)
    tags: list[str] | None = Field(default=None, max_length=8)
    all_colleges: bool = False


class RefineIn(BaseModel):
    idea_id: str | None = None
    text: str | None = Field(default=None, max_length=3000)
    interests: str | None = Field(default=None, max_length=300)


class AllocationIn(BaseModel):
    guide_id: str | None = Field(default=None, max_length=64)
    industry_mentor_id: str | None = Field(default=None, max_length=64)


class RubricItemIn(BaseModel):
    key: str | None = Field(default=None, max_length=24)
    name: str = Field(min_length=1, max_length=80)
    max: float = Field(gt=0, le=1000)


class MilestoneIn(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=128)
    weight: float | None = Field(default=None, ge=0, le=100)
    scheduled_at: str | None = None
    rubric: list[RubricItemIn] | None = Field(default=None, max_length=12)
    published: bool | None = None


class ReviewMarkIn(BaseModel):
    scores: dict[str, float]
    remarks: str | None = Field(default=None, max_length=2000)


class DeployCheckIn(BaseModel):
    url: str | None = Field(default=None, max_length=512)


class CodeReviewIn(BaseModel):
    pr_number: int | None = Field(default=None, ge=1, le=1_000_000)
    code: str | None = Field(default=None, max_length=60_000)
    filename: str | None = Field(default=None, max_length=120)


class ShowcaseIn(BaseModel):
    summary: str = Field(min_length=40, max_length=3000)
    tags: list[str] = Field(default_factory=list, max_length=8)
    demo_url: str | None = Field(default=None, max_length=512)
    video_url: str | None = Field(default=None, max_length=512)
    show_names: bool = False


class ShowcaseDecisionIn(BaseModel):
    status: Literal["published", "hidden", "pending"]


class DiagramIn(BaseModel):
    kind: str = Field(min_length=2, max_length=16)
    title: str = Field(min_length=1, max_length=128)
    source: str = Field(min_length=3, max_length=20_000)
    png: str | None = Field(default=None, max_length=2_100_000)


class ApprovalIn(BaseModel):
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=1000)


class VerifyIn(BaseModel):
    verified: bool = True
    note: str | None = Field(default=None, max_length=1000)


# ---------------------------------------------------------------- outreach
class OutreachPrincipalIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: str = Field(min_length=5, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    designation: str | None = Field(default=None, max_length=128)


class OutreachCollegeIn(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    short_name: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    state: str | None = Field(default=None, max_length=64)
    website: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=4000)
    departments: list[str] = Field(default_factory=list, max_length=40)
    principal: OutreachPrincipalIn


class OutreachCollegePatch(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    short_name: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=512)
    city: str | None = Field(default=None, max_length=128)
    state: str | None = Field(default=None, max_length=64)
    website: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=4000)
    departments: list[str] | None = Field(default=None, max_length=40)


class OutreachConvertIn(BaseModel):
    mou_ref: str | None = Field(default=None, max_length=128)
