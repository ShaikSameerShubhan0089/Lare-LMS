"""Project track: idea bank, guide allocation, review milestones, deployment
check, AI code review, showcase, diagrams and the report text check.

* Idea bank: problem statements tagged by domain, difficulty and source, with
  AI help to refine an idea into scope, features and an MVP plan.
* Allocation: each team gets a faculty guide (event role mentor) and a LARE
  industry mentor (event role industry_mentor); both see the team's work.
* Reviews: zeroth, first, second and final reviews with rubrics; the guide and
  the panel mark each team; marks combine into a weighted project score.
  Students see a review's marks once staff publish it.
* Deployment check: the demo link is fetched from the server (public addresses
  only) to confirm it is live before the final review.
* Code review: a pull request's changed lines (or pasted code) are checked by
  rules for secrets, injection, unsafe calls and debugging leftovers, with an
  AI review when AI is on.
* Showcase: teams submit finished projects; staff publish them to a public
  gallery. Member names appear only if the team chooses.
* Diagrams: Mermaid source and a PNG per diagram; a report line
  "[diagram: Title]" places it in the exported document.
"""
from __future__ import annotations

import base64
import ipaddress
import re
import socket
import time
from datetime import timedelta
from urllib.parse import urljoin, urlparse

import requests
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common import textcheck
from lare_common.errors import BadRequest, Forbidden, NotFound

from . import messaging, sprints
from .core import (
    Ctx, active_team_of, audit, can_see_team, conflict, get_team, iso, now, parse_dt, student_name,
    team_members, user_label,
)
from .models import (
    CodeReview, DeployCheck, EventRole, Project, ProjectIdea, ProjectReport, ReviewMark, ReviewMilestone,
    ShowcaseEntry, Student, Submission, Team, TeamDiagram,
)

PLATFORM = ("super_admin", "company_admin")
IDEA_STAFF = ("super_admin", "company_admin", "college_admin", "hod", "faculty", "trainer", "tpo")
PLANNERS = ("admin", "event_coordinator")
PANEL = ("admin", "hod", "event_coordinator", "trainer", "judge")
DOMAINS = ["AI and ML", "Web and mobile", "Data and analytics", "Cloud and DevOps", "Cybersecurity", "IoT and embedded",
           "Healthcare", "Agriculture", "Education", "Fintech", "Smart cities", "Sustainability"]


# ---------------------------------------------------------------- helpers
def _is_member(s: Session, c: Ctx, t: Team) -> bool:
    if not c.student:
        return False
    mine = active_team_of(s, c.event.id, c.student.id)
    return bool(mine and mine.id == t.id)


def _is_guide(c: Ctx, t: Team) -> bool:
    return (t.mentor_user_id == c.user_id and "mentor" in c.roles) or \
        (t.industry_mentor_id == c.user_id and "industry_mentor" in c.roles)


def _team(s: Session, c: Ctx, tid: str) -> Team:
    t = get_team(s, tid)
    if t.event_id != c.event.id or not can_see_team(s, c, t):
        raise NotFound("Team not found", code="TEAM_NOT_FOUND")
    return t


def _need_member_or_guide(s: Session, c: Ctx, t: Team) -> None:
    if not (_is_member(s, c, t) or _is_guide(c, t) or c.has(*PLANNERS, "hod", "trainer") or c.is_super):
        raise Forbidden("Only the team, its guides and event staff can do this", code="FORBIDDEN_ROLE")


def _teams(s: Session, c: Ctx) -> list[Team]:
    rows = s.execute(select(Team).where(Team.event_id == c.event.id, Team.deleted_at.is_(None),
                                        Team.status != "dissolved").order_by(Team.seq)).scalars()
    return [t for t in rows if can_see_team(s, c, t)]


# ---------------------------------------------------------------- idea bank
DEFAULT_IDEAS = [
    ("Crop disease detection from leaf photos", "Farmers lose yield because leaf diseases are spotted late. Build a phone app that identifies common diseases from a photo and suggests treatment in the local language.", "Agriculture", "medium", "social"),
    ("Hospital bed and oxygen availability board", "Patients' families call many hospitals to find a free bed. Build a live board that hospitals update and the public can search by area and bed type.", "Healthcare", "medium", "government"),
    ("Attendance from a classroom photo", "Roll call wastes ten minutes of every class. Build a system that marks attendance from one classroom photo with a manual correction step.", "AI and ML", "hard", "lare"),
    ("Invoice data extraction for small shops", "Small businesses type supplier invoices into accounting software by hand. Extract vendor, date, items and GST from photographed invoices.", "Fintech", "medium", "industry"),
    ("Water leak detection for apartment blocks", "Leaks go unnoticed until bills spike. Use flow sensors and alerts to flag abnormal night-time usage per flat.", "IoT and embedded", "medium", "industry"),
    ("Grievance tracker for municipal complaints", "Citizens cannot see what happened to a complaint. Build a tracker with photos, location, status updates and escalation after deadlines.", "Smart cities", "easy", "government"),
    ("Phishing email detector browser extension", "Students and staff fall for phishing mails. Build an extension that scores emails for phishing signals and explains why.", "Cybersecurity", "medium", "industry"),
    ("Doubt-clearing chatbot for a course", "Students wait days for answers to simple doubts. Build a chatbot grounded only in the course notes that cites the page it used.", "Education", "medium", "lare"),
    ("Food waste tracker for hostels", "Hostel kitchens cook for absent students. Predict daily headcount from past data and attendance to cut waste.", "Sustainability", "easy", "social"),
    ("Log anomaly alerts for small servers", "Small teams miss server problems until users complain. Parse logs, learn normal patterns and alert on unusual errors.", "Cloud and DevOps", "hard", "industry"),
    ("Sales dashboard for a retail chain", "Store managers wait for weekly Excel reports. Build a dashboard with daily sales, stock-outs and top products per store.", "Data and analytics", "easy", "industry"),
    ("Blood donor matching app", "Finding a donor of a rare blood group in time is hard. Match requests to nearby willing donors with privacy controls.", "Healthcare", "easy", "social"),
    ("Bus arrival prediction for city routes", "Commuters wait without knowing when the bus comes. Predict arrival from GPS pings and show it on a simple web page.", "Smart cities", "hard", "government"),
    ("Placement mock interview scheduler", "Placement cells juggle panels and students on spreadsheets. Build a scheduler with slots, reminders and feedback forms.", "Web and mobile", "easy", "lare"),
    ("Energy usage insights for college buildings", "Colleges pay high power bills without knowing where it goes. Show usage per block from meter data and flag waste.", "Sustainability", "medium", "industry"),
    ("Fake news checker for regional languages", "Forwarded messages spread misinformation. Match claims against fact-check sources and show evidence links.", "AI and ML", "hard", "social"),
]


def _seed(s: Session) -> None:
    if s.execute(select(func.count(ProjectIdea.id))).scalar_one():
        return
    for title, problem, domain, diff, src in DEFAULT_IDEAS:
        s.add(ProjectIdea(title=title, problem=problem, domain=domain, difficulty=diff, source=src,
                          source_name="LARE idea bank", tags=[], college_id=None, created_by="system"))
    s.flush()


def idea_out(x: ProjectIdea, ident=None) -> dict:
    can = bool(ident and (ident.has_role(*PLATFORM) or (ident.has_role(*IDEA_STAFF) and x.college_id
                                                        and x.college_id in (ident.college_ids or []))))
    return {"id": x.id, "title": x.title, "problem": x.problem, "domain": x.domain, "difficulty": x.difficulty,
            "source": x.source, "source_name": x.source_name, "tags": x.tags or [], "college_id": x.college_id,
            "adopted": x.adopted, "can_edit": can}


def list_ideas(s: Session, ident, q: str | None, domain: str | None, difficulty: str | None, source: str | None) -> dict:
    _seed(s)
    rows = s.execute(select(ProjectIdea).where(ProjectIdea.active.is_(True)).order_by(ProjectIdea.created_at.desc())).scalars()
    colleges = set(ident.college_ids or [])
    out = []
    for x in rows:
        if x.college_id and x.college_id not in colleges and not ident.has_role(*PLATFORM):
            continue
        if domain and x.domain != domain or difficulty and x.difficulty != difficulty or source and x.source != source:
            continue
        if q and q.lower() not in f"{x.title} {x.problem} {' '.join(x.tags or [])}".lower():
            continue
        out.append(idea_out(x, ident))
    return {"ideas": out, "domains": DOMAINS, "can_create": ident.has_role(*IDEA_STAFF)}


def _idea_fields(x: ProjectIdea, data, sent: set[str]) -> None:
    for k in ("title", "problem", "domain", "difficulty", "source", "source_name"):
        if k in sent and getattr(data, k) is not None:
            setattr(x, k, getattr(data, k).strip())
    if "tags" in sent and data.tags is not None:
        x.tags = [t.strip()[:32] for t in data.tags if t.strip()][:8]


def create_idea(s: Session, ident, data) -> dict:
    if not ident.has_role(*IDEA_STAFF):
        raise Forbidden("Only staff can add ideas", code="FORBIDDEN_ROLE")
    platform = ident.has_role(*PLATFORM)
    college = None if platform and data.all_colleges else (ident.college_ids[0] if ident.college_ids else None)
    if not college and not platform:
        raise Forbidden("Your account is not linked to a college", code="NO_COLLEGE")
    x = ProjectIdea(college_id=college, created_by=ident.user_id, tags=[], title="", problem="", domain="")
    _idea_fields(x, data, data.model_fields_set | {"title", "problem", "domain"})
    s.add(x)
    s.flush()
    return idea_out(x, ident)


def _idea(s: Session, ident, iid: str, edit: bool = False) -> ProjectIdea:
    x = s.get(ProjectIdea, iid)
    if not x or not x.active or (x.college_id and x.college_id not in (ident.college_ids or []) and not ident.has_role(*PLATFORM)):
        raise NotFound("Idea not found", code="IDEA_NOT_FOUND")
    if edit and not idea_out(x, ident)["can_edit"]:
        raise Forbidden("You cannot edit this idea", code="FORBIDDEN_ROLE")
    return x


def patch_idea(s: Session, ident, iid: str, data) -> dict:
    x = _idea(s, ident, iid, edit=True)
    _idea_fields(x, data, data.model_fields_set)
    return idea_out(x, ident)


def delete_idea(s: Session, ident, iid: str) -> None:
    _idea(s, ident, iid, edit=True).active = False


def refine(s: Session, ident, iid: str | None, text: str | None, interests: str | None) -> dict:
    from . import clients
    if iid:
        x = _idea(s, ident, iid)
        title, problem, domain = x.title, x.problem, x.domain
    else:
        if not text or len(text.strip()) < 20:
            raise BadRequest("Describe your idea in a sentence or two", code="IDEA_TOO_SHORT")
        title, problem, domain = text.strip()[:80], text.strip(), "General"
    ai = clients.ai_json(
        "You help Indian engineering students turn a problem statement into a final-year project plan that a "
        "team of 3 to 5 can build in one semester. Be concrete; avoid buzzwords.",
        f"Problem: {title}\n{problem}\nDomain: {domain}\nTeam interests: {(interests or '')[:300]}\n\n"
        'Return JSON only: {"scope": "...", "users": "...", "features": ["..."], "stack": ["..."], '
        '"mvp": ["week-by-week steps"], "risks": ["..."], "data": "where the data comes from"}', 900)
    if isinstance(ai, dict) and ai.get("features"):
        return {"by_ai": True, "title": title, **{k: ai.get(k) for k in ("scope", "users", "features", "stack", "mvp", "risks", "data")}}
    stack = {"AI and ML": ["Python", "scikit-learn or PyTorch", "FastAPI", "React"],
             "IoT and embedded": ["ESP32 or Arduino", "MQTT", "Node.js", "React dashboard"],
             "Cybersecurity": ["Python", "browser extension (JavaScript)", "SQLite"],
             "Data and analytics": ["Python (pandas)", "PostgreSQL", "a dashboard (Metabase or React + charts)"]}
    return {
        "by_ai": False, "title": title,
        "scope": f"A working first version that solves the core of: {problem[:200]}",
        "users": "Name one primary user group and interview three of them before you design.",
        "features": ["Sign-in for the primary user", "The one core action that solves the problem",
                     "A list or dashboard of results", "An admin view to manage data", "Basic reports or export"],
        "stack": stack.get(domain, ["React", "Node.js or Python (Flask/FastAPI)", "PostgreSQL", "deployed on a free cloud tier"]),
        "mvp": ["Weeks 1-2: talk to users, write the problem statement and SRS",
                "Weeks 3-4: design screens and the database; set up the repository",
                "Weeks 5-8: build the core feature end to end",
                "Weeks 9-10: add the dashboard and admin view; test with users",
                "Weeks 11-12: deploy, fix issues, write the report and prepare the demo"],
        "risks": ["Getting real data early", "Keeping scope small enough to finish", "Testing with real users"],
        "data": "Public datasets, data you collect with consent, or synthetic data clearly labelled.",
    }


def adopt(s: Session, ident, iid: str) -> dict:
    x = _idea(s, ident, iid)
    x.adopted = (x.adopted or 0) + 1
    return {"title": x.title, "area": x.domain, "problem": x.problem}


# ---------------------------------------------------------------- allocation
def allocation(s: Session, c: Ctx) -> dict:
    if not (c.has(*PLANNERS, "hod") or c.is_super):
        raise Forbidden("Only the event admin, coordinator or HOD can see allocation", code="FORBIDDEN_ROLE")
    people = {"mentor": [], "industry_mentor": []}
    for r in s.execute(select(EventRole).where(EventRole.event_id == c.event.id,
                                               EventRole.role.in_(("mentor", "industry_mentor")))).scalars():
        people[r.role].append({"user_id": r.user_id, "name": r.display_name or user_label(s, c.event.id, r.user_id)})
    teams = _teams(s, c)
    titles = dict(s.execute(select(Project.team_id, Project.title).where(Project.event_id == c.event.id)).all())
    load = {"mentor": {}, "industry_mentor": {}}
    for t in teams:
        if t.mentor_user_id:
            load["mentor"][t.mentor_user_id] = load["mentor"].get(t.mentor_user_id, 0) + 1
        if t.industry_mentor_id:
            load["industry_mentor"][t.industry_mentor_id] = load["industry_mentor"].get(t.industry_mentor_id, 0) + 1
    for k in people:
        for p in people[k]:
            p["teams"] = load[k].get(p["user_id"], 0)
    return {"teams": [{"id": t.id, "code": t.code, "name": t.name, "members": len(team_members(s, t.id)),
                       "project": titles.get(t.id), "guide_id": t.mentor_user_id, "industry_mentor_id": t.industry_mentor_id}
                      for t in teams],
            "guides": people["mentor"], "industry_mentors": people["industry_mentor"],
            "can_edit": c.has(*PLANNERS) or c.is_super}


def _role_of(s: Session, c: Ctx, uid: str, role: str) -> bool:
    return bool(s.execute(select(EventRole.id).where(EventRole.event_id == c.event.id, EventRole.user_id == uid,
                                                     EventRole.role == role)).first())


def set_allocation(s: Session, c: Ctx, tid: str, data) -> dict:
    if not (c.has(*PLANNERS) or c.is_super):
        raise Forbidden("Only the event admin or coordinator can allocate guides", code="FORBIDDEN_ROLE")
    t = _team(s, c, tid)
    sent = data.model_fields_set
    if "guide_id" in sent:
        if data.guide_id and not _role_of(s, c, data.guide_id, "mentor"):
            raise BadRequest("That person is not a faculty guide in this event", code="NOT_GUIDE")
        if data.guide_id != t.mentor_user_id:
            t.mentor_user_id = data.guide_id or None
            messaging.sync_team_channel(s, c.event, t)
            if t.mentor_user_id:
                messaging.notify(s, t.mentor_user_id, c.event.id, f"You guide team {t.code}", None,
                                 f"/wem/events/{c.event.id}/manage?tab=projects")
    if "industry_mentor_id" in sent:
        if data.industry_mentor_id and not _role_of(s, c, data.industry_mentor_id, "industry_mentor"):
            raise BadRequest("That person is not an industry mentor in this event", code="NOT_INDUSTRY_MENTOR")
        if data.industry_mentor_id != t.industry_mentor_id:
            t.industry_mentor_id = data.industry_mentor_id or None
            if t.industry_mentor_id:
                messaging.notify(s, t.industry_mentor_id, c.event.id, f"You mentor team {t.code}", None,
                                 f"/wem/events/{c.event.id}/manage?tab=projects")
    audit(s, c.user_id, c.event.id, "team", t.id, "allocate", None,
          {"guide": t.mentor_user_id, "industry_mentor": t.industry_mentor_id})
    s.flush()
    return {"id": t.id, "guide_id": t.mentor_user_id, "industry_mentor_id": t.industry_mentor_id}


def auto_allocate(s: Session, c: Ctx) -> dict:
    if not (c.has(*PLANNERS) or c.is_super):
        raise Forbidden("Only the event admin or coordinator can allocate guides", code="FORBIDDEN_ROLE")
    a = allocation(s, c)
    teams = {t.id: t for t in _teams(s, c)}
    done = 0
    for field, people in (("mentor_user_id", a["guides"]), ("industry_mentor_id", a["industry_mentors"])):
        if not people:
            continue
        load = {p["user_id"]: p["teams"] for p in people}
        for t in teams.values():
            if getattr(t, field):
                continue
            uid = min(load, key=lambda u: (load[u], u))
            setattr(t, field, uid)
            load[uid] += 1
            done += 1
            if field == "mentor_user_id":
                messaging.sync_team_channel(s, c.event, t)
    audit(s, c.user_id, c.event.id, "event", c.event.id, "auto_allocate", None, {"assigned": done})
    s.flush()
    return {**allocation(s, c), "assigned": done}


# ---------------------------------------------------------------- reviews
DEFAULT_REVIEWS = [
    ("Zeroth review", 10, [("problem", "Problem clarity", 10), ("literature", "Literature survey", 10), ("feasibility", "Feasibility and plan", 10)]),
    ("First review", 20, [("design", "Requirements and design", 15), ("progress", "Progress", 15), ("presentation", "Presentation", 10)]),
    ("Second review", 30, [("implementation", "Implementation", 20), ("testing", "Testing", 10), ("presentation", "Presentation", 10)]),
    ("Final review", 40, [("demo", "Working demo", 20), ("documentation", "Report and documentation", 10),
                          ("deployment", "Deployment", 10), ("viva", "Viva", 10)]),
]


def ms_out(m: ReviewMilestone) -> dict:
    return {"id": m.id, "title": m.title, "seq": m.seq, "scheduled_at": iso(m.scheduled_at), "weight": m.weight,
            "rubric": m.rubric or [], "max": sum(r["max"] for r in m.rubric or []), "published": m.published}


def milestones(s: Session, c: Ctx) -> list[dict]:
    rows = s.execute(select(ReviewMilestone).where(ReviewMilestone.event_id == c.event.id)
                     .order_by(ReviewMilestone.seq)).scalars()
    return [ms_out(m) for m in rows if c.is_staff or c.is_super or m.published or "industry_mentor" in c.roles]


def _need_planner(c: Ctx) -> None:
    if not (c.has(*PLANNERS) or c.is_super):
        raise Forbidden("Only the event admin or coordinator can change reviews", code="FORBIDDEN_ROLE")


def _rubric(items) -> list[dict]:
    out, keys = [], set()
    for r in items or []:
        name = (r.name or "").strip()
        key = re.sub(r"[^a-z0-9]+", "_", (r.key or name).lower()).strip("_")[:24]
        if not name or not key or key in keys:
            raise BadRequest("Each criterion needs a unique name", code="BAD_RUBRIC")
        keys.add(key)
        out.append({"key": key, "name": name[:80], "max": float(r.max)})
    if not out:
        raise BadRequest("Add at least one criterion", code="BAD_RUBRIC")
    return out


def default_milestones(s: Session, c: Ctx) -> list[dict]:
    _need_planner(c)
    if s.execute(select(ReviewMilestone.id).where(ReviewMilestone.event_id == c.event.id)).first():
        raise conflict("REVIEWS_EXIST", "This event already has reviews")
    for i, (title, w, rub) in enumerate(DEFAULT_REVIEWS):
        s.add(ReviewMilestone(event_id=c.event.id, title=title, seq=i, weight=w,
                              rubric=[{"key": k, "name": n, "max": float(m)} for k, n, m in rub]))
    s.flush()
    return milestones(s, c)


def save_milestone(s: Session, c: Ctx, mid: str | None, data) -> dict:
    _need_planner(c)
    if mid:
        m = s.get(ReviewMilestone, mid)
        if not m or m.event_id != c.event.id:
            raise NotFound("Review not found", code="NOT_FOUND")
    else:
        n = s.execute(select(func.count(ReviewMilestone.id)).where(ReviewMilestone.event_id == c.event.id)).scalar_one()
        m = ReviewMilestone(event_id=c.event.id, seq=n, title="", rubric=[])
        s.add(m)
    sent = data.model_fields_set
    if "title" in sent and data.title:
        m.title = data.title.strip()
    if "weight" in sent and data.weight is not None:
        m.weight = data.weight
    if "scheduled_at" in sent:
        m.scheduled_at = parse_dt(data.scheduled_at) if data.scheduled_at else None
    if "rubric" in sent and data.rubric is not None:
        if mid and s.execute(select(ReviewMark.id).where(ReviewMark.milestone_id == m.id)).first():
            raise conflict("MARKS_EXIST", "Marks have been entered; the rubric can no longer change")
        m.rubric = _rubric(data.rubric)
    if "published" in sent and data.published is not None:
        m.published = data.published
    if not m.title or not m.rubric:
        raise BadRequest("A review needs a title and a rubric", code="BAD_REVIEW")
    s.flush()
    if "published" in sent and m.published:
        for t in _teams(s, c):
            for tm in team_members(s, t.id):
                st = s.get(Student, tm.student_id)
                if st and st.user_id:
                    messaging.notify(s, st.user_id, c.event.id, f"{m.title} marks are out", None,
                                     f"/wem/events/{c.event.id}?tab=reviews")
    return ms_out(m)


def delete_milestone(s: Session, c: Ctx, mid: str) -> None:
    _need_planner(c)
    m = s.get(ReviewMilestone, mid)
    if not m or m.event_id != c.event.id:
        raise NotFound("Review not found", code="NOT_FOUND")
    if s.execute(select(ReviewMark.id).where(ReviewMark.milestone_id == m.id)).first():
        raise conflict("MARKS_EXIST", "Marks have been entered for this review")
    s.delete(m)


def mark(s: Session, c: Ctx, mid: str, tid: str, data) -> dict:
    m = s.get(ReviewMilestone, mid)
    if not m or m.event_id != c.event.id:
        raise NotFound("Review not found", code="NOT_FOUND")
    t = _team(s, c, tid)
    if _is_guide(c, t):
        role = "guide"
    elif c.has(*PANEL) or c.is_super:
        role = "panel"
    else:
        raise Forbidden("Only the team's guides and the review panel can mark", code="FORBIDDEN_ROLE")
    scores, total = {}, 0.0
    for r in m.rubric or []:
        v = (data.scores or {}).get(r["key"])
        if v is None:
            raise BadRequest(f"Give a mark for {r['name']}", code="MARK_MISSING")
        v = float(v)
        if not 0 <= v <= r["max"]:
            raise BadRequest(f"{r['name']} is out of {r['max']:g}", code="MARK_RANGE")
        scores[r["key"]] = v
        total += v
    row = s.execute(select(ReviewMark).where(ReviewMark.milestone_id == m.id, ReviewMark.team_id == t.id,
                                             ReviewMark.marker_id == c.user_id)).scalar_one_or_none()
    if not row:
        row = ReviewMark(milestone_id=m.id, event_id=c.event.id, team_id=t.id, marker_id=c.user_id, marker_role=role)
        s.add(row)
    row.marker_role, row.scores, row.total = role, scores, round(total, 2)
    row.remarks = (data.remarks or "").strip()[:2000] or None
    s.flush()
    audit(s, c.user_id, c.event.id, "review_mark", row.id, "save", None, {"team": t.code, "total": row.total})
    return {"milestone_id": m.id, "team_id": t.id, "role": role, "total": row.total}


def _combine(marks: list[ReviewMark], mx: float) -> dict:
    g = [x.total for x in marks if x.marker_role == "guide"]
    p = [x.total for x in marks if x.marker_role == "panel"]
    ga = sum(g) / len(g) if g else None
    pa = sum(p) / len(p) if p else None
    both = [v for v in (ga, pa) if v is not None]
    comb = sum(both) / len(both) if both else None
    return {"guide": round(ga, 2) if ga is not None else None, "panel": round(pa, 2) if pa is not None else None,
            "combined": round(comb, 2) if comb is not None else None,
            "pct": round(100 * comb / mx, 1) if comb is not None and mx else None}


def reviews(s: Session, c: Ctx) -> dict:
    ms = list(s.execute(select(ReviewMilestone).where(ReviewMilestone.event_id == c.event.id)
                        .order_by(ReviewMilestone.seq)).scalars())
    staff = c.is_staff or c.is_super or "industry_mentor" in c.roles
    if not staff:
        if not c.student:
            raise Forbidden("Only the team and staff can see reviews", code="FORBIDDEN_ROLE")
        mine = active_team_of(s, c.event.id, c.student.id)
        teams = [mine] if mine else []
        ms = [m for m in ms if m.published]
    else:
        teams = _teams(s, c)
    tids = [t.id for t in teams]
    marks = list(s.execute(select(ReviewMark).where(ReviewMark.event_id == c.event.id,
                                                    ReviewMark.team_id.in_(tids))).scalars()) if tids else []
    titles = dict(s.execute(select(Project.title, Project.team_id).where(Project.event_id == c.event.id)).all())
    titles = {v: k for k, v in titles.items()}
    out = []
    for t in teams:
        row = {"team_id": t.id, "code": t.code, "name": t.name, "project": titles.get(t.id), "reviews": {},
               "is_guide": _is_guide(c, t)}
        wsum = got = 0.0
        for m in ms:
            mk = [x for x in marks if x.team_id == t.id and x.milestone_id == m.id]
            mx = sum(r["max"] for r in m.rubric or [])
            comb = _combine(mk, mx)
            mine = next((x for x in mk if x.marker_id == c.user_id), None)
            comb["mine"] = {"scores": mine.scores, "remarks": mine.remarks, "role": mine.marker_role} if mine and staff else None
            if not staff:
                comb["remarks"] = [x.remarks for x in mk if x.remarks]
            row["reviews"][m.id] = comb
            if comb["pct"] is not None:
                wsum += m.weight
                got += m.weight * comb["pct"]
        row["overall_pct"] = round(got / wsum, 1) if wsum else None
        out.append(row)
    return {"milestones": [ms_out(m) for m in ms], "teams": out, "staff": staff,
            "can_plan": c.has(*PLANNERS) or c.is_super}


# ---------------------------------------------------------------- deployment check
class _Blocked(Exception):
    pass


def _public_host(host: str) -> None:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise _Blocked("The address could not be found") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise _Blocked("Only public internet addresses can be checked")


def http_probe(url: str) -> dict:
    """Fetches a public URL, following up to three redirects, each checked for a
    public address. Replaceable in tests."""
    t0 = time.monotonic()
    for _ in range(4):
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname or (u.port and u.port not in (80, 443)):
            raise _Blocked("Use an http(s) link on the standard port")
        _public_host(u.hostname)
        r = requests.get(url, timeout=8, allow_redirects=False, stream=True,
                         headers={"User-Agent": "LARE-deploy-check/1.0"})
        if r.is_redirect and r.headers.get("Location"):
            url = urljoin(url, r.headers["Location"])
            r.close()
            continue
        body = r.raw.read(200_000, decode_content=True) or b""
        r.close()
        m = re.search(rb"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        return {"status": r.status_code, "ms": int((time.monotonic() - t0) * 1000), "final_url": url,
                "title": m.group(1).decode("utf-8", "replace").strip()[:255] if m else None}
    raise _Blocked("Too many redirects")


def _demo_url(s: Session, t: Team) -> str | None:
    return s.execute(select(Submission.demo_url).where(Submission.team_id == t.id)
                     .order_by(Submission.version_no.desc()).limit(1)).scalar_one_or_none()


def check_deploy(s: Session, c: Ctx, tid: str, url: str | None) -> dict:
    t = _team(s, c, tid)
    _need_member_or_guide(s, c, t)
    url = (url or _demo_url(s, t) or "").strip()
    if not re.match(r"^https?://\S+$", url):
        raise BadRequest("Give the live demo link (http:// or https://)", code="BAD_URL")
    last = s.execute(select(DeployCheck).where(DeployCheck.team_id == t.id)
                     .order_by(DeployCheck.created_at.desc())).scalars().first()
    if last and last.created_at and now() - (last.created_at if last.created_at.tzinfo else last.created_at.replace(tzinfo=now().tzinfo)) < timedelta(seconds=60):
        raise conflict("CHECK_TOO_SOON", "Wait a minute between checks")
    row = DeployCheck(team_id=t.id, event_id=c.event.id, url=url[:512], checked_by=c.user_id)
    try:
        r = http_probe(url)
        row.status_code, row.response_ms, row.page_title = r["status"], r["ms"], r["title"]
        row.https = r["final_url"].startswith("https://")
        row.ok = 200 <= r["status"] < 400
        if not row.ok:
            row.error = f"The page answered with status {r['status']}"
        elif r["ms"] > 5000:
            row.error = "The page is slow (over 5 seconds); check the server before the demo"
    except _Blocked as e:
        row.error = str(e)
    except requests.RequestException:
        row.error = "The site could not be reached"
    s.add(row)
    s.flush()
    return deploy_out(row)


def deploy_out(r: DeployCheck) -> dict:
    return {"id": r.id, "url": r.url, "ok": r.ok, "status_code": r.status_code, "response_ms": r.response_ms,
            "https": r.https, "page_title": r.page_title, "error": r.error, "checked_at": iso(r.created_at)}


def deploy_history(s: Session, c: Ctx, tid: str) -> dict:
    t = _team(s, c, tid)
    rows = list(s.execute(select(DeployCheck).where(DeployCheck.team_id == t.id)
                          .order_by(DeployCheck.created_at.desc()).limit(20)).scalars())
    return {"demo_url": _demo_url(s, t), "checks": [deploy_out(r) for r in rows],
            "live": bool(rows and rows[0].ok)}


# ---------------------------------------------------------------- code review
RULES = [
    ("secret", "high", re.compile(r"(AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*['\"][^'\"]{6,})", re.I),
     "Looks like a secret in the code. Move it to an environment variable and rotate it."),
    ("sql-injection", "high", re.compile(r"(execute|query|raw)\s*\(\s*(f['\"]|['\"].*(SELECT|INSERT|UPDATE|DELETE).*['\"]\s*(\+|%|\.format))", re.I),
     "SQL built from strings. Use parameterised queries."),
    ("eval", "high", re.compile(r"\b(eval|exec)\s*\(|new Function\(|child_process\.exec\(|os\.system\(|subprocess\.\w+\(.*shell\s*=\s*True"),
     "Runs dynamic code or shell commands. Avoid it or strictly validate input."),
    ("xss", "medium", re.compile(r"\.innerHTML\s*=|dangerouslySetInnerHTML|document\.write\("),
     "Writes raw HTML. Escape user content or use text APIs."),
    ("bare-except", "medium", re.compile(r"except\s*:\s*(pass)?\s*$|catch\s*\(\w*\)\s*\{\s*\}"),
     "Swallows every error silently. Catch specific errors and log them."),
    ("http", "low", re.compile(r"['\"]http://(?!localhost|127\.0\.0\.1)"),
     "Plain http link. Use https."),
    ("debug", "low", re.compile(r"\bconsole\.log\(|\bprint\(\s*['\"]?debug|\bdebugger;|System\.out\.println\(\"debug", re.I),
     "Debugging output left in. Remove it or use a logger."),
    ("todo", "low", re.compile(r"\b(TODO|FIXME|HACK)\b"), "Unfinished work marked in the code."),
]


def review_lines(files: list[tuple[str, list[tuple[int, str]]]]) -> list[dict]:
    out = []
    for name, lines in files:
        for no, line in lines:
            if len(line) > 160:
                out.append({"file": name, "line": no, "rule": "long-line", "severity": "low",
                            "message": "Very long line; split it for readability.", "code": line[:160]})
            for key, sev, rx, msg in RULES:
                if rx.search(line):
                    out.append({"file": name, "line": no, "rule": key, "severity": sev, "message": msg,
                                "code": line.strip()[:200]})
        if len(lines) > 400:
            out.append({"file": name, "line": None, "rule": "large-change", "severity": "low",
                        "message": "Large change in one file; smaller pull requests are easier to review.", "code": ""})
    order = {"high": 0, "medium": 1, "low": 2}
    out.sort(key=lambda f: (order[f["severity"]], f["file"], f["line"] or 0))
    return out[:100]


def _added_lines(patch: str) -> list[tuple[int, str]]:
    out, no = [], 0
    for raw in (patch or "").splitlines():
        m = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)", raw)
        if m:
            no = int(m.group(1))
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            out.append((no, raw[1:]))
            no += 1
        elif not raw.startswith("-"):
            no += 1
    return out


def code_review(s: Session, c: Ctx, tid: str, data) -> dict:
    from . import clients
    t = _team(s, c, tid)
    _need_member_or_guide(s, c, t)
    if data.pr_number:
        url = sprints._repo_url(s, t)
        m = sprints._GH.match((url or "").strip())
        if not m:
            raise conflict("NO_REPO", "Save the team's GitHub repository link first")
        owner, repo = m.group(2), m.group(3)
        try:
            files = sprints.gh_get(f"/repos/{owner}/{repo}/pulls/{int(data.pr_number)}/files?per_page=50")
        except LookupError as e:
            raise NotFound("Pull request not found (the repository must be public)", code="PR_NOT_FOUND") from e
        except Exception as e:  # noqa: BLE001
            raise conflict("GITHUB_UNREACHABLE", "GitHub could not be reached; try again later") from e
        parsed = [(f.get("filename", "?"), _added_lines(f.get("patch") or "")) for f in (files or [])[:50]]
        source = f"PR #{int(data.pr_number)}"
    else:
        code = (data.code or "").strip()
        if len(code) < 10:
            raise BadRequest("Paste a pull request number or some code", code="NOTHING_TO_REVIEW")
        parsed = [((data.filename or "pasted code")[:120], list(enumerate(code.splitlines()[:2000], 1)))]
        source = (data.filename or "pasted code")[:120]
    findings = review_lines(parsed)
    summary, by_ai = None, False
    sample = "\n".join(f"# {n}\n" + "\n".join(line for _, line in ls[:120]) for n, ls in parsed[:6])[:12000]
    ai = clients.ai_json(
        "You are a senior engineer reviewing a student team's code. Point out real bugs, security issues and "
        "maintainability problems with a short explanation each. Be kind and specific.",
        f"Changed code:\n{sample}\n\nReturn JSON only: "
        '{"summary": "2-3 sentences", "findings": [{"file": "...", "severity": "high|medium|low", "message": "..."}]}',
        1200) if sample.strip() else None
    if isinstance(ai, dict):
        summary = str(ai.get("summary") or "")[:2000] or None
        for f in (ai.get("findings") or [])[:15]:
            if isinstance(f, dict) and f.get("message"):
                findings.append({"file": str(f.get("file") or "")[:120], "line": None, "rule": "ai",
                                 "severity": f.get("severity") if f.get("severity") in ("high", "medium", "low") else "low",
                                 "message": str(f["message"])[:500], "code": ""})
        by_ai = True
    if not summary:
        hi = sum(1 for f in findings if f["severity"] == "high")
        summary = (f"{len(findings)} findings, {hi} high." if findings else
                   "No rule-based issues found. Ask your guide to review the design and tests too.")
    row = CodeReview(team_id=t.id, event_id=c.event.id, source=source, findings=findings, summary=summary,
                     by_ai=by_ai, requested_by=c.user_id)
    s.add(row)
    s.flush()
    return review_out(row)


def review_out(r: CodeReview) -> dict:
    return {"id": r.id, "source": r.source, "summary": r.summary, "findings": r.findings, "by_ai": r.by_ai,
            "created_at": iso(r.created_at)}


def code_reviews(s: Session, c: Ctx, tid: str) -> list[dict]:
    t = _team(s, c, tid)
    return [review_out(r) for r in s.execute(select(CodeReview).where(CodeReview.team_id == t.id)
                                             .order_by(CodeReview.created_at.desc()).limit(20)).scalars()]


# ---------------------------------------------------------------- showcase
def show_out(e: ShowcaseEntry, public: bool = False) -> dict:
    out = {"id": e.id, "title": e.title, "summary": e.summary, "tags": e.tags or [], "demo_url": e.demo_url,
           "repo_url": e.repo_url, "video_url": e.video_url, "college_name": e.college_name,
           "members": e.members if e.show_names else [], "published_at": iso(e.published_at)}
    if not public:
        out.update({"team_id": e.team_id, "status": e.status, "show_names": e.show_names})
    return out


def submit_showcase(s: Session, c: Ctx, tid: str, data) -> dict:
    t = _team(s, c, tid)
    if not _is_member(s, c, t):
        raise Forbidden("Only team members can submit to the showcase", code="FORBIDDEN_ROLE")
    proj = s.execute(select(Project).where(Project.team_id == t.id)).scalar_one_or_none()
    if not proj or proj.status != "approved":
        raise conflict("PROJECT_NOT_APPROVED", "The project must be approved first")
    for k in ("demo_url", "video_url"):
        v = getattr(data, k)
        if v and not re.match(r"^https://\S+$", v):
            raise BadRequest("Links must start with https://", code="BAD_URL")
    e = s.execute(select(ShowcaseEntry).where(ShowcaseEntry.team_id == t.id)).scalar_one_or_none()
    if not e:
        e = ShowcaseEntry(team_id=t.id, event_id=c.event.id, college_id=c.event.college_id)
        s.add(e)
    names, uids = [], []
    for m in team_members(s, t.id):
        st = s.get(Student, m.student_id)
        if st:
            names.append(student_name(st))
            if st.user_id:
                uids.append(st.user_id)
    e.college_name = c.event.college_name
    e.title = proj.title
    e.summary = data.summary.strip()
    e.tags = [x.strip()[:32] for x in (data.tags or []) if x.strip()][:8]
    e.demo_url = data.demo_url or _demo_url(s, t)
    e.repo_url = sprints._repo_url(s, t)
    e.video_url = data.video_url
    e.show_names = bool(data.show_names)
    e.members = names
    e.member_user_ids = uids
    e.status = "pending"
    e.submitted_by = c.user_id
    e.published_at = None
    s.flush()
    return show_out(e)


def team_showcase(s: Session, c: Ctx, tid: str) -> dict | None:
    t = _team(s, c, tid)
    e = s.execute(select(ShowcaseEntry).where(ShowcaseEntry.team_id == t.id)).scalar_one_or_none()
    return show_out(e) if e else None


def showcase_queue(s: Session, c: Ctx) -> list[dict]:
    if not (c.has(*PLANNERS, "hod") or c.is_super):
        raise Forbidden("Only the event admin, coordinator or HOD can review showcase entries", code="FORBIDDEN_ROLE")
    return [show_out(e) for e in s.execute(select(ShowcaseEntry).where(ShowcaseEntry.event_id == c.event.id)
                                           .order_by(ShowcaseEntry.updated_at.desc())).scalars()]


def decide_showcase(s: Session, c: Ctx, sid: str, status: str) -> dict:
    if not (c.has(*PLANNERS, "hod") or c.is_super):
        raise Forbidden("Only the event admin, coordinator or HOD can publish", code="FORBIDDEN_ROLE")
    e = s.get(ShowcaseEntry, sid)
    if not e or e.event_id != c.event.id:
        raise NotFound("Entry not found", code="NOT_FOUND")
    e.status = status
    e.published_by = c.user_id if status == "published" else None
    e.published_at = now() if status == "published" else None
    audit(s, c.user_id, c.event.id, "showcase", e.id, status)
    return show_out(e)


def public_showcase(s: Session, q: str | None, tag: str | None, college: str | None, user_id: str | None) -> list[dict]:
    rows = s.execute(select(ShowcaseEntry).where(ShowcaseEntry.status == "published")
                     .order_by(ShowcaseEntry.published_at.desc()).limit(500)).scalars()
    out = []
    for e in rows:
        if tag and tag.lower() not in [x.lower() for x in e.tags or []]:
            continue
        if college and college.lower() not in (e.college_name or "").lower():
            continue
        if q and q.lower() not in f"{e.title} {e.summary}".lower():
            continue
        if user_id and user_id not in (e.member_user_ids or []):
            continue
        out.append(show_out(e, public=True))
    return out[:200]


# ---------------------------------------------------------------- diagrams
DIAGRAM_KINDS = ("usecase", "class", "sequence", "er", "flow")
_PNG = b"\x89PNG\r\n\x1a\n"


def diagram_out(d: TeamDiagram, png: bool = False) -> dict:
    out = {"id": d.id, "kind": d.kind, "title": d.title, "source": d.source, "has_png": bool(d.png),
           "updated_at": iso(d.updated_at)}
    if png and d.png:
        out["png"] = "data:image/png;base64," + base64.b64encode(d.png).decode()
    return out


def diagrams(s: Session, c: Ctx, tid: str) -> list[dict]:
    t = _team(s, c, tid)
    return [diagram_out(d, png=True) for d in s.execute(select(TeamDiagram).where(TeamDiagram.team_id == t.id)
                                                        .order_by(TeamDiagram.title)).scalars()]


def save_diagram(s: Session, c: Ctx, tid: str, did: str | None, data) -> dict:
    t = _team(s, c, tid)
    if not (_is_member(s, c, t) or _is_guide(c, t)):
        raise Forbidden("Only the team and its guides can edit diagrams", code="FORBIDDEN_ROLE")
    if data.kind not in DIAGRAM_KINDS:
        raise BadRequest("Unknown diagram type", code="BAD_KIND")
    title = data.title.strip()
    if "]" in title or "[" in title:
        raise BadRequest("Titles cannot contain square brackets", code="BAD_TITLE")
    png = None
    if data.png:
        raw = data.png.split(",", 1)[-1]
        try:
            png = base64.b64decode(raw, validate=True)
        except ValueError as e:
            raise BadRequest("The picture is not valid", code="BAD_PNG") from e
        if not png.startswith(_PNG) or len(png) > 1_500_000:
            raise BadRequest("The picture must be a PNG under 1.5 MB", code="BAD_PNG")
    if did:
        d = s.get(TeamDiagram, did)
        if not d or d.team_id != t.id:
            raise NotFound("Diagram not found", code="NOT_FOUND")
    else:
        if s.execute(select(func.count(TeamDiagram.id)).where(TeamDiagram.team_id == t.id)).scalar_one() >= 20:
            raise conflict("TOO_MANY", "A team can have at most 20 diagrams")
        d = TeamDiagram(team_id=t.id, event_id=c.event.id)
        s.add(d)
    clash = s.execute(select(TeamDiagram.id).where(TeamDiagram.team_id == t.id, TeamDiagram.title == title,
                                                   TeamDiagram.id != (d.id or ""))).first()
    if clash:
        raise conflict("TITLE_TAKEN", "Another diagram already has this title")
    d.kind, d.title, d.source, d.updated_by = data.kind, title, data.source, c.user_id
    if png is not None:
        d.png = png
    s.flush()
    return diagram_out(d, png=True)


def delete_diagram(s: Session, c: Ctx, tid: str, did: str) -> None:
    t = _team(s, c, tid)
    if not (_is_member(s, c, t) or _is_guide(c, t)):
        raise Forbidden("Only the team and its guides can delete diagrams", code="FORBIDDEN_ROLE")
    d = s.get(TeamDiagram, did)
    if not d or d.team_id != t.id:
        raise NotFound("Diagram not found", code="NOT_FOUND")
    s.delete(d)


def diagram_images(s: Session, team_id: str) -> dict[str, tuple[str, bytes]]:
    return {d.title.strip().lower(): (d.title, d.png) for d in s.execute(
        select(TeamDiagram).where(TeamDiagram.team_id == team_id, TeamDiagram.png.is_not(None))).scalars()}


# ---------------------------------------------------------------- report text check
def report_check(s: Session, c: Ctx, tid: str, kind: str) -> dict:
    t = _team(s, c, tid)
    _need_member_or_guide(s, c, t)
    r = s.execute(select(ProjectReport).where(ProjectReport.team_id == t.id, ProjectReport.kind == kind)).scalar_one_or_none()
    text = "\n\n".join(x.get("body") or "" for x in ((r.sections if r else None) or []))
    if len(text.split()) < 30:
        raise conflict("REPORT_EMPTY", "Write more of the document before checking it")
    others = []
    q = select(ProjectReport, Team).join(Team, Team.id == ProjectReport.team_id).where(
        ProjectReport.kind == kind, ProjectReport.team_id != t.id)
    for rep, tm in s.execute(q.limit(300)).all():
        body = "\n\n".join(x.get("body") or "" for x in (rep.sections or []))
        if body.strip():
            label = f"Team {tm.code}" + (" (this event)" if tm.event_id == c.event.id else " (another event)")
            others.append((label, body))
    return textcheck.check(text, others)
