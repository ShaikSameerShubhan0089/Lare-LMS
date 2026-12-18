"""Resume builder: one view of everything the platform knows about a student,
plus the details only the student can add, ready to print as a PDF.

Pulled in live (never copied, so the resume stays current):
  - name, email, roll number, CGPA, year (learner record)
  - college and branch names (institution schema)
  - skills and projects (learner schema)
  - issued certificates (certification schema)
  - graded project-type assignments (assessment schema)
  - aptitude ladder levels cleared (assessment schema)

Cross-schema reads follow the service's existing pattern (one database,
schema-qualified SQL). Each runs in a savepoint, so a missing table or an
older database leaves that section empty instead of failing the request."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, NotFound

from .models import Learner, Project, Resume, Skill
from .schemas import ProjectIn, ResumeIn

log = logging.getLogger("lare-learner")

EDITABLE = ("headline", "summary", "phone", "location", "links", "education", "experience",
            "achievements", "extra_skills", "hidden", "show_cgpa", "show_aptitude", "template")


def _learner(s: Session, user_id: str) -> Learner:
    lr = s.execute(select(Learner).where(Learner.user_id == user_id)).scalars().first()
    if not lr:
        raise NotFound("No learner profile for this account", code="learner_not_found")
    return lr


def _optional(s: Session, label: str, sql: str, params: dict) -> list[dict]:
    try:
        with s.begin_nested():
            return [dict(r) for r in s.execute(text(sql), params).mappings().all()]
    except Exception:  # noqa: BLE001 — optional section; see module docstring
        log.info("resume: %s unavailable", label)
        return []


def _clean_url(u: str) -> str:
    u = u.strip()
    if u.lower().startswith(("javascript:", "data:", "vbscript:")):
        raise BadRequest("Links must be web addresses", code="bad_link")
    return u if u.lower().startswith(("http://", "https://", "mailto:")) else f"https://{u}"


def _strs(items: list[str], limit: int) -> list[str]:
    return [x.strip()[:limit] for x in items if x and x.strip()]


def _editable(r: Resume | None) -> dict:
    if r is None:
        return {"headline": None, "summary": None, "phone": None, "location": None, "links": [],
                "education": [], "experience": [], "achievements": [], "extra_skills": [],
                "hidden": [], "show_cgpa": True, "show_aptitude": True, "template": "classic",
                "updated_at": None}
    d = {k: getattr(r, k) for k in EDITABLE}
    for k in ("links", "education", "experience", "achievements", "extra_skills", "hidden"):
        d[k] = d[k] or []
    d["updated_at"] = r.updated_at.isoformat() if r.updated_at else None
    return d


def get(s: Session, user_id: str) -> dict:
    lr = _learner(s, user_id)
    inst = _optional(s, "college", (
        "SELECT c.name AS college, b.name AS branch, b.code AS branch_code "
        "FROM institution.colleges c LEFT JOIN institution.branches b ON b.id = :bid "
        "WHERE c.id = :cid"), {"cid": lr.college_id, "bid": lr.branch_id})
    certs = _optional(s, "certificates", (
        "SELECT id, cert_name AS name, cert_no, verify_id, issued_at, ppo_tag "
        "FROM certification.certificates WHERE learner_id = :uid AND status = 'issued' "
        "ORDER BY issued_at"), {"uid": user_id})
    academic = _optional(s, "graded projects", (
        "SELECT a.id, a.title, a.subject, x.marks, a.max_marks "
        "FROM assessment.assignment_submissions x "
        "JOIN assessment.assignments a ON a.id = x.assignment_id "
        "WHERE x.learner_id = :uid AND x.status = 'graded' AND a.kind = 'project' "
        "ORDER BY x.graded_at"), {"uid": user_id})
    apt = _optional(s, "aptitude", (
        "SELECT topic_key, unlocked_level FROM assessment.aptitude_progress "
        "WHERE learner_id = :uid"), {"uid": user_id})
    skills = s.execute(select(Skill).where(Skill.learner_id == lr.id)).scalars().all()
    projects = s.execute(select(Project).where(Project.learner_id == lr.id)).scalars().all()
    r = s.get(Resume, lr.id)
    i = inst[0] if inst else {}
    for c in certs:
        if isinstance(c.get("issued_at"), datetime):
            c["issued_at"] = c["issued_at"].isoformat()
    cleared = sum(max(0, min(3, int(a["unlocked_level"] or 1) - 1)) for a in apt)
    return {
        "profile": {"full_name": lr.full_name, "email": lr.email, "roll_no": lr.roll_no,
                    "cgpa": lr.cgpa, "year_no": lr.year_no, "college": i.get("college"),
                    "branch": i.get("branch"), "branch_code": i.get("branch_code"),
                    "verified": bool(lr.verified)},
        "skills": [{"skill": k.skill, "level": k.level} for k in skills],
        "projects": [{"id": p.id, "title": p.title, "description": p.description,
                      "repo_url": p.repo_url} for p in projects],
        "academic_projects": academic,
        "certificates": certs,
        "aptitude": {"levels_cleared": cleared, "levels_total": 120,
                     "topics_cleared": sum(1 for a in apt if (a["unlocked_level"] or 1) > 3),
                     "topics_started": len(apt)},
        "resume": _editable(r),
    }


def save(s: Session, user_id: str, data: ResumeIn) -> dict:
    lr = _learner(s, user_id)
    r = s.get(Resume, lr.id)
    if r is None:
        r = Resume(learner_id=lr.id)
        s.add(r)
    r.headline = (data.headline or "").strip() or None
    r.summary = (data.summary or "").strip() or None
    r.phone = (data.phone or "").strip() or None
    r.location = (data.location or "").strip() or None
    r.links = [{"label": x.label.strip(), "url": _clean_url(x.url)} for x in data.links]
    r.education = [x.model_dump() for x in data.education]
    r.experience = [dict(x.model_dump(), points=_strs(x.points, 300)) for x in data.experience]
    r.achievements = _strs(data.achievements, 300)
    r.extra_skills = list(dict.fromkeys(_strs(data.extra_skills, 40)))
    r.hidden = list(dict.fromkeys(data.hidden))
    r.show_cgpa, r.show_aptitude, r.template = data.show_cgpa, data.show_aptitude, data.template
    r.updated_at = datetime.now(tz=timezone.utc)
    s.flush()
    return _editable(r)


def add_project(s: Session, user_id: str, data: ProjectIn) -> dict:
    lr = _learner(s, user_id)
    url = _clean_url(data.repo_url) if data.repo_url and data.repo_url.strip() else None
    p = Project(learner_id=lr.id, title=data.title.strip(),
                description=(data.description or "").strip()[:1024] or None, repo_url=url)
    s.add(p)
    s.flush()
    return {"id": p.id, "title": p.title, "description": p.description, "repo_url": p.repo_url}


def delete_project(s: Session, user_id: str, pid: str) -> None:
    lr = _learner(s, user_id)
    p = s.get(Project, pid)
    if not p or p.learner_id != lr.id:
        raise NotFound("Project not found", code="project_not_found")
    s.delete(p)
    s.flush()
