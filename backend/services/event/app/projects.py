"""Projects (FR-PRJ). The similarity check exists because 8 of 40 teams picked
'scam detection' in December 2026 (P6)."""
from __future__ import annotations

import math
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import clients, messaging
from .core import (
    Ctx, audit, conflict, get_team, iso, now, projects_open, require_leader, require_team_access,
    rules_of, snap,
)
from .models import Project, ProjectVersion, Team

_STOP = set("""a an the and or of for to in on with using use based app application system
platform tool smart ai powered by via from into your our their this that is are be detection
detector detect""".split()) - {"detection", "detector", "detect"}
FIELDS = ["title", "area", "problem", "target_users", "ai_does", "data_used", "ai_tool", "features",
          "public_data_confirmed", "status", "version_no"]


def _stem(w: str) -> str:
    for suf in ("ations", "ation", "ings", "ing", "ers", "er", "ion", "ions", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [_stem(w) for w in words if w not in _STOP and len(w) > 1]


def _jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def _cosine(a: list[str], b: list[str]) -> float:
    ca, cb = Counter(a), Counter(b)
    dot = sum(ca[k] * cb[k] for k in ca)
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    return dot / (na * nb) if na and nb else 0.0


def similarity(t1: str, d1: str, t2: str, d2: str) -> float:
    if t1.strip().lower() == t2.strip().lower():
        return 1.0
    tj = _jaccard(tokens(t1), tokens(t2))
    dc = _cosine(tokens(t1 + " " + d1), tokens(t2 + " " + d2))
    return round(max(tj, 0.5 * tj + 0.5 * dc), 3)


def _desc(p) -> str:
    return " ".join(filter(None, [getattr(p, "problem", None), getattr(p, "ai_does", None),
                                  getattr(p, "target_users", None)]))


def find_similar(s: Session, ev_id: str, team_id: str | None, title: str, desc: str,
                 threshold: float) -> list[dict]:
    out = []
    for p in s.execute(select(Project).where(Project.event_id == ev_id,
                                             Project.status.in_(("submitted", "approved", "returned")))).scalars():
        if p.team_id == team_id:
            continue
        sc = similarity(title, desc, p.title, _desc(p))
        if sc >= threshold:
            t = s.get(Team, p.team_id)
            if not t or t.status == "dissolved":
                continue
            out.append({"team_id": t.id, "team_code": t.code, "title": p.title, "area": p.area,
                        "problem": (p.problem or "")[:400], "status": p.status, "score": sc})
    out.sort(key=lambda x: -x["score"])
    return out


def project_out(s: Session, p: Project | None, team: Team, c: Ctx | None = None) -> dict | None:
    if not p:
        return None
    return {"id": p.id, "team_id": p.team_id, "team_code": team.code, "title": p.title, "area": p.area,
            "problem": p.problem, "target_users": p.target_users, "ai_does": p.ai_does,
            "data_used": p.data_used, "ai_tool": p.ai_tool, "features": p.features or [],
            "public_data_confirmed": p.public_data_confirmed, "status": p.status,
            "mentor_id": p.mentor_id, "mentor_comment": p.mentor_comment, "version_no": p.version_no,
            "similar_ack": p.similar_ack or [], "submitted_at": iso(p.submitted_at),
            "reviewed_at": iso(p.reviewed_at)}


def get(s: Session, c: Ctx, team_id: str) -> dict:
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    p = s.execute(select(Project).where(Project.team_id == t.id)).scalar_one_or_none()
    out = project_out(s, p, t, c) or {"status": None, "team_id": t.id, "team_code": t.code}
    if p:
        out["versions"] = [{"version_no": v.version_no, "at": iso(v.created_at)}
                           for v in s.execute(select(ProjectVersion).where(ProjectVersion.project_id == p.id)
                                              .order_by(ProjectVersion.version_no)).scalars()]
    return out


def check(s: Session, c: Ctx, team_id: str, title: str, desc: str) -> list[dict]:
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    return find_similar(s, c.event.id, t.id, title or "", desc or "",
                        float(rules_of(c.event)["similarity_threshold"]))


def submit(s: Session, c: Ctx, team_id: str, data) -> dict:
    """FR-PRJ-1..4. Similar projects are shown BEFORE saving; the team confirms or changes."""
    t = get_team(s, team_id)
    require_leader(c, t)
    if not projects_open(c.event):
        raise conflict("PROJECTS_LOCKED", "Projects are locked for this event")
    if t.status == "dissolved":
        raise conflict("TEAM_DISSOLVED", "This team was dissolved")
    if not data.public_data_confirmed:
        raise BadRequest("Confirm that only public or sample data is used (BR-14)",
                         code="PUBLIC_DATA_REQUIRED")
    if not any(f.mvp for f in data.features):
        raise BadRequest("Mark at least one feature as part of the MVP", code="MVP_REQUIRED")
    r = rules_of(c.event)
    desc = " ".join(filter(None, [data.problem, data.ai_does, data.target_users]))
    similar = find_similar(s, c.event.id, t.id, data.title, desc, float(r["similarity_threshold"]))
    limit = r.get("max_teams_per_idea")
    if limit:
        taken = [x for x in similar if x["status"] in ("submitted", "approved")]
        if len(taken) >= int(limit):
            raise conflict("IDEA_LIMIT_REACHED",
                           f"{len(taken)} team(s) already chose this idea (limit {limit}). Choose another focus.",
                           {"similar": similar})
    if similar and not data.confirm_similar:
        raise conflict("SIMILAR_PROJECTS", "Other teams have similar projects. Confirm or change yours.",
                       {"similar": similar})
    p = s.execute(select(Project).where(Project.team_id == t.id)).scalar_one_or_none()
    before = snap(p, FIELDS) if p else None
    if not p:   # an edit after approval goes back to the mentor (status below)
        p = Project(team_id=t.id, event_id=c.event.id, title=data.title)
        s.add(p)
    p.title, p.area, p.problem = data.title.strip(), (data.area or "").strip() or None, data.problem
    p.target_users, p.ai_does, p.data_used, p.ai_tool = data.target_users, data.ai_does, data.data_used, data.ai_tool
    p.features = [f.model_dump() for f in data.features]
    p.public_data_confirmed = True
    p.status, p.submitted_at, p.mentor_id = "submitted", now(), t.mentor_user_id
    p.similar_ack = [{"team_code": x["team_code"], "score": x["score"]} for x in similar]
    p.version_no = (p.version_no or 0) + 1
    s.flush()
    s.add(ProjectVersion(project_id=p.id, version_no=p.version_no, snapshot=snap(p, FIELDS), by_user=c.user_id))
    if t.mentor_user_id:
        messaging.notify(s, t.mentor_user_id, c.event.id, f"{t.code} submitted a project for review",
                         p.title, f"/wem/events/{c.event.id}/manage?tab=projects")
    audit(s, c.user_id, c.event.id, "project", p.id, "submit", before, snap(p, FIELDS))
    return project_out(s, p, t, c)


def review(s: Session, c: Ctx, project_id: str, data) -> dict:
    p = s.get(Project, project_id)
    if not p or p.event_id != c.event.id:
        raise NotFound("Project not found", code="PROJECT_NOT_FOUND")
    t = get_team(s, p.team_id)
    if not (c.is_admin or ("mentor" in c.roles and t.mentor_user_id == c.user_id)):
        raise Forbidden("Only the team's mentor reviews this project", code="NOT_TEAM_MENTOR")
    if p.status not in ("submitted", "approved", "returned"):
        raise conflict("NOT_SUBMITTED", "The project has not been submitted")
    if data.decision == "return" and not (data.comment or "").strip():
        raise BadRequest("Say what to change when returning a project", code="COMMENT_REQUIRED")
    before = {"status": p.status}
    p.status = "approved" if data.decision == "approve" else "returned"
    p.mentor_comment, p.reviewed_at, p.mentor_id = data.comment, now(), c.user_id
    if data.comment:
        from .workspace import add_comment_raw
        add_comment_raw(s, c, t, "project", f"[{p.status.upper()}] {data.comment}")
    for m_user in _member_user_ids(s, t):
        messaging.notify(s, m_user, c.event.id, f"Your project was {p.status}", data.comment,
                         f"/wem/events/{c.event.id}?tab=workspace")
    audit(s, c.user_id, c.event.id, "project", p.id, "review", before, {"status": p.status}, data.comment)
    return project_out(s, p, t, c)


def _member_user_ids(s: Session, t: Team) -> list[str]:
    from .core import team_members
    from .models import Student
    out = []
    for m in team_members(s, t.id):
        st = s.get(Student, m.student_id)
        if st and st.user_id:
            out.append(st.user_id)
    return out


def board(s: Session, c: Ctx) -> dict:
    """FR-PRJ-5: grouped by area and by similarity, plus teams with nothing yet."""
    if not c.has("admin", "hod", "event_coordinator", "mentor", "trainer"):
        raise Forbidden("Staff only", code="FORBIDDEN_ROLE")
    thr = float(rules_of(c.event)["similarity_threshold"])
    teams = {t.id: t for t in s.execute(select(Team).where(Team.event_id == c.event.id,
                                                           Team.deleted_at.is_(None),
                                                           Team.status != "dissolved")).scalars()}
    if not c.has("admin", "hod", "event_coordinator", "trainer"):
        teams = {k: t for k, t in teams.items() if t.mentor_user_id == c.user_id}
    projs = [p for p in s.execute(select(Project).where(Project.event_id == c.event.id)).scalars()
             if p.team_id in teams and p.status != "draft"]
    # union-find clusters of similar projects
    parent = list(range(len(projs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(projs)):
        for j in range(i + 1, len(projs)):
            if similarity(projs[i].title, _desc(projs[i]), projs[j].title, _desc(projs[j])) >= thr:
                parent[find(i)] = find(j)
    clusters: dict[int, list] = {}
    for i, p in enumerate(projs):
        clusters.setdefault(find(i), []).append(project_out(s, p, teams[p.team_id], c))
    by_area: dict[str, list] = {}
    for p in projs:
        by_area.setdefault(p.area or "Other", []).append(project_out(s, p, teams[p.team_id], c))
    have = {p.team_id for p in projs}
    return {"by_area": [{"area": a, "projects": v} for a, v in sorted(by_area.items())],
            "similar_groups": [v for v in clusters.values() if len(v) > 1],
            "not_submitted": [{"team_id": t.id, "team_code": t.code, "name": t.name}
                              for t in sorted(teams.values(), key=lambda x: x.seq) if t.id not in have],
            "counts": {"teams": len(teams), "submitted": sum(1 for p in projs if p.status == "submitted"),
                       "approved": sum(1 for p in projs if p.status == "approved"),
                       "returned": sum(1 for p in projs if p.status == "returned")}}


_FALLBACK = [
    "Narrow the audience: {x} for first-year students only",
    "Pick one channel: {x} over SMS messages",
    "Pick one channel: {x} for job and internship offers",
    "Pick one channel: {x} for UPI and payment requests",
    "Focus on explanation: {x} that tells the user why, in Telugu and English",
    "Focus on the organiser side: a dashboard that tracks {x} reports for a college",
]


def suggest_focuses(s: Session, c: Ctx, team_id: str, title: str, problem: str) -> dict:
    """FR-PRJ-6: suggest different focuses when a project is too similar."""
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    similar = find_similar(s, c.event.id, t.id, title or "", problem or "", 0.3)
    ai = clients.ai_project_focuses(title or "", problem or "", [x["title"] for x in similar])
    if ai:
        return {"source": "ai", "focuses": ai, "similar": similar}
    x = (title or "your idea").strip()
    return {"source": "rules", "focuses": [f.format(x=x) for f in _FALLBACK], "similar": similar}
