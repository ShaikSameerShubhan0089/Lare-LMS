"""Sprint board and GitHub activity for project teams.

Each team plans its work in sprints. A task card has a status (todo, doing,
review, done), an owner from the team, a due date and story points. Cards
without a sprint sit in the backlog. Team members move cards; the leader and
staff (mentor, coordinator, trainer, admin) also plan sprints.

GitHub activity is read from the public GitHub API for the team's repository
(the latest submission's link, else the charter's). Each student can save
their GitHub username so commits and pull requests are credited to them.
Results are cached for 15 minutes; set GITHUB_TOKEN for a higher rate limit."""
from __future__ import annotations

import os
import threading
import time
from collections import Counter

import requests
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import messaging
from .core import (
    Ctx, conflict, get_team, iso, is_leader, now, require_team_access, student_name, team_members,
)
from .models import Charter, Sprint, SprintTask, Student, Submission, Team
from .workspace import _GH

STATUSES = ("todo", "doing", "review", "done")
PLANNERS = ("admin", "event_coordinator", "trainer")
CACHE_SECONDS = 15 * 60


# ---------------------------------------------------------------- permissions
def _is_member(s: Session, c: Ctx, t: Team) -> bool:
    return bool(c.student and any(m.student_id == c.student.id for m in team_members(s, t.id)))


def _is_staff_for(c: Ctx, t: Team) -> bool:
    return c.has(*PLANNERS) or ("mentor" in c.roles and t.mentor_user_id == c.user_id) or \
        ("industry_mentor" in c.roles and t.industry_mentor_id == c.user_id)


def _can_edit(s: Session, c: Ctx, t: Team) -> bool:
    return _is_staff_for(c, t) or _is_member(s, c, t)


def _can_plan(c: Ctx, t: Team) -> bool:
    return _is_staff_for(c, t) or is_leader(c, t)


def _open_for(c: Ctx, t: Team) -> None:
    """Students work on the board while the event runs; staff can tidy it any time."""
    if not _is_staff_for(c, t) and c.event.state in ("draft", "closed"):
        raise conflict("WORKSPACE_CLOSED", "The workspace is read-only now")


def _team(s: Session, c: Ctx, team_id: str) -> Team:
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    return t


def _need_edit(s: Session, c: Ctx, t: Team) -> None:
    if not _can_edit(s, c, t):
        raise Forbidden("Only the team and its mentor update the board", code="NOT_TEAM_MEMBER")
    _open_for(c, t)


def _need_plan(c: Ctx, t: Team) -> None:
    if not _can_plan(c, t):
        raise Forbidden("Only the Team Leader or mentor plans sprints", code="NOT_TEAM_LEADER")
    _open_for(c, t)


# ---------------------------------------------------------------- output
def sprint_out(sp: Sprint, tasks: list[SprintTask]) -> dict:
    mine = [x for x in tasks if x.sprint_id == sp.id]
    pts = sum(x.points or 0 for x in mine)
    done_pts = sum(x.points or 0 for x in mine if x.status == "done")
    return {"id": sp.id, "seq": sp.seq, "name": sp.name, "goal": sp.goal, "starts_on": sp.starts_on,
            "ends_on": sp.ends_on, "status": sp.status, "tasks": len(mine),
            "done": sum(1 for x in mine if x.status == "done"), "points": pts, "done_points": done_pts}


def task_out(x: SprintTask, names: dict[str, str]) -> dict:
    today = now().date().isoformat()
    return {"id": x.id, "sprint_id": x.sprint_id, "title": x.title, "detail": x.detail, "status": x.status,
            "owner_student_id": x.owner_student_id, "owner_name": names.get(x.owner_student_id or ""),
            "due_on": x.due_on, "points": x.points, "position": x.position,
            "overdue": bool(x.due_on and x.status != "done" and x.due_on < today),
            "done_at": iso(x.done_at), "updated_at": iso(x.updated_at)}


def _members(s: Session, t: Team) -> list[dict]:
    out = []
    for m in team_members(s, t.id):
        st = s.get(Student, m.student_id)
        out.append({"student_id": m.student_id, "name": student_name(st) if st else "?",
                    "github_username": st.github_username if st else None,
                    "is_leader": m.student_id == t.leader_student_id})
    return out


def board(s: Session, c: Ctx, team_id: str) -> dict:
    t = _team(s, c, team_id)
    sprints = list(s.execute(select(Sprint).where(Sprint.team_id == t.id).order_by(Sprint.seq)).scalars())
    tasks = list(s.execute(select(SprintTask).where(SprintTask.team_id == t.id)
                           .order_by(SprintTask.position, SprintTask.created_at)).scalars())
    members = _members(s, t)
    names = {m["student_id"]: m["name"] for m in members}
    return {"team_id": t.id, "sprints": [sprint_out(sp, tasks) for sp in sprints],
            "tasks": [task_out(x, names) for x in tasks], "members": members,
            "can_edit": _can_edit(s, c, t), "can_plan": _can_plan(c, t),
            "me_student_id": c.student.id if c.student else None}


# ---------------------------------------------------------------- sprints
def _check_dates(a: str | None, b: str | None) -> None:
    if a and b and b < a:
        raise BadRequest("The sprint must end on or after its start", code="BAD_SPRINT_DATES")


def _one_active(s: Session, t: Team, keep: str | None) -> None:
    other = s.execute(select(Sprint.id).where(Sprint.team_id == t.id, Sprint.status == "active",
                                              Sprint.id != (keep or ""))).first()
    if other:
        raise conflict("SPRINT_ALREADY_ACTIVE", "Finish the active sprint before starting another")


def create_sprint(s: Session, c: Ctx, team_id: str, data) -> dict:
    t = _team(s, c, team_id)
    _need_plan(c, t)
    _check_dates(data.starts_on, data.ends_on)
    n = (s.execute(select(func.max(Sprint.seq)).where(Sprint.team_id == t.id)).scalar_one() or 0) + 1
    sp = Sprint(team_id=t.id, seq=n, name=data.name.strip(), goal=(data.goal or "").strip() or None,
                starts_on=data.starts_on, ends_on=data.ends_on, created_by=c.user_id)
    s.add(sp)
    s.flush()
    return sprint_out(sp, [])


def _sprint(s: Session, t: Team, sid: str) -> Sprint:
    sp = s.get(Sprint, sid)
    if not sp or sp.team_id != t.id:
        raise NotFound("Sprint not found", code="SPRINT_NOT_FOUND")
    return sp


def patch_sprint(s: Session, c: Ctx, team_id: str, sid: str, data) -> dict:
    t = _team(s, c, team_id)
    _need_plan(c, t)
    sp = _sprint(s, t, sid)
    sent = data.model_fields_set
    if "name" in sent and data.name:
        sp.name = data.name.strip()
    if "goal" in sent:
        sp.goal = (data.goal or "").strip() or None
    if "starts_on" in sent:
        sp.starts_on = data.starts_on
    if "ends_on" in sent:
        sp.ends_on = data.ends_on
    _check_dates(sp.starts_on, sp.ends_on)
    if "status" in sent and data.status and data.status != sp.status:
        if data.status == "active":
            _one_active(s, t, sp.id)
        sp.status = data.status
    s.flush()
    tasks = list(s.execute(select(SprintTask).where(SprintTask.sprint_id == sp.id)).scalars())
    return sprint_out(sp, tasks)


def delete_sprint(s: Session, c: Ctx, team_id: str, sid: str) -> dict:
    """Unfinished cards go back to the backlog; nothing is lost."""
    t = _team(s, c, team_id)
    _need_plan(c, t)
    sp = _sprint(s, t, sid)
    moved = 0
    for x in s.execute(select(SprintTask).where(SprintTask.sprint_id == sp.id)).scalars():
        x.sprint_id = None
        moved += 1
    s.delete(sp)
    s.flush()
    return {"deleted": True, "moved_to_backlog": moved}


# ---------------------------------------------------------------- tasks
def _owner_ok(s: Session, t: Team, student_id: str | None) -> None:
    if student_id and student_id not in {m.student_id for m in team_members(s, t.id)}:
        raise BadRequest("The owner must be in the team", code="OWNER_NOT_IN_TEAM")


def _sprint_ok(s: Session, t: Team, sprint_id: str | None) -> None:
    if sprint_id:
        _sprint(s, t, sprint_id)


def _tell_owner(s: Session, c: Ctx, t: Team, x: SprintTask) -> None:
    if not x.owner_student_id or (c.student and c.student.id == x.owner_student_id):
        return
    st = s.get(Student, x.owner_student_id)
    if st and st.user_id:
        due = f" — due {x.due_on}" if x.due_on else ""
        messaging.notify(s, st.user_id, c.event.id, f"New task for you in {t.code}", f"{x.title}{due}",
                         f"/wem/events/{c.event.id}?tab=board")


def create_task(s: Session, c: Ctx, team_id: str, data) -> dict:
    t = _team(s, c, team_id)
    _need_edit(s, c, t)
    _owner_ok(s, t, data.owner_student_id)
    _sprint_ok(s, t, data.sprint_id)
    if s.execute(select(func.count(SprintTask.id)).where(SprintTask.team_id == t.id)).scalar_one() >= 500:
        raise conflict("TOO_MANY_TASKS", "A team board holds at most 500 tasks")
    top = s.execute(select(func.max(SprintTask.position)).where(SprintTask.team_id == t.id)).scalar_one() or 0
    x = SprintTask(team_id=t.id, sprint_id=data.sprint_id, title=data.title.strip(),
                   detail=(data.detail or "").strip() or None, status=data.status,
                   owner_student_id=data.owner_student_id, due_on=data.due_on, points=data.points,
                   position=float(top) + 1, created_by=c.user_id,
                   done_at=now() if data.status == "done" else None)
    s.add(x)
    s.flush()
    _tell_owner(s, c, t, x)
    names = {m["student_id"]: m["name"] for m in _members(s, t)}
    return task_out(x, names)


def _task(s: Session, t: Team, task_id: str) -> SprintTask:
    x = s.get(SprintTask, task_id)
    if not x or x.team_id != t.id:
        raise NotFound("Task not found", code="TASK_NOT_FOUND")
    return x


def patch_task(s: Session, c: Ctx, team_id: str, task_id: str, data) -> dict:
    t = _team(s, c, team_id)
    _need_edit(s, c, t)
    x = _task(s, t, task_id)
    sent = data.model_fields_set
    old_owner = x.owner_student_id
    if "title" in sent and data.title:
        x.title = data.title.strip()
    if "detail" in sent:
        x.detail = (data.detail or "").strip() or None
    if "sprint_id" in sent:
        _sprint_ok(s, t, data.sprint_id)
        x.sprint_id = data.sprint_id
    if "owner_student_id" in sent:
        _owner_ok(s, t, data.owner_student_id)
        x.owner_student_id = data.owner_student_id
    if "due_on" in sent:
        x.due_on = data.due_on
    if "points" in sent:
        x.points = data.points
    if "position" in sent and data.position is not None:
        x.position = data.position
    if "status" in sent and data.status and data.status != x.status:
        x.status = data.status
        x.done_at = now() if data.status == "done" else None
    s.flush()
    if x.owner_student_id != old_owner:
        _tell_owner(s, c, t, x)
    names = {m["student_id"]: m["name"] for m in _members(s, t)}
    return task_out(x, names)


def delete_task(s: Session, c: Ctx, team_id: str, task_id: str) -> dict:
    t = _team(s, c, team_id)
    _need_edit(s, c, t)
    x = _task(s, t, task_id)
    if not (_can_plan(c, t) or x.created_by == c.user_id):
        raise Forbidden("Only the card's creator, the leader or the mentor deletes it", code="NOT_TASK_OWNER")
    s.delete(x)
    return {"deleted": True}


# ---------------------------------------------------------------- GitHub
def set_github_username(s: Session, c: Ctx, username: str) -> dict:
    st = c.require_student()
    st.github_username = username.strip() or None
    s.flush()
    return {"github_username": st.github_username}


_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def gh_get(path: str):
    """One GitHub API call. Tests replace this function."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "lare-wem"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.getenv('GITHUB_TOKEN')}"
    r = requests.get(f"https://api.github.com{path}", headers=headers, timeout=8)
    if r.status_code in (404, 451):
        raise LookupError("repository not found or private")
    if r.status_code == 403 and r.headers.get("X-RateLimit-Remaining") == "0":
        raise RuntimeError("GitHub rate limit reached — try again later")
    if r.status_code == 204:
        return []
    r.raise_for_status()
    return r.json()


def _repo_url(s: Session, t: Team) -> str | None:
    sub = s.execute(select(Submission.github_url).where(Submission.team_id == t.id)
                    .order_by(Submission.version_no.desc()).limit(1)).scalar_one_or_none()
    if sub:
        return sub
    return s.execute(select(Charter.github_url).where(Charter.team_id == t.id)).scalar_one_or_none()


def _fetch(owner: str, repo: str) -> dict:
    base = f"/repos/{owner}/{repo}"
    info = gh_get(base)
    contributors = gh_get(f"{base}/contributors?per_page=100") or []
    commits = gh_get(f"{base}/commits?per_page=100") or []
    pulls = gh_get(f"{base}/pulls?state=all&per_page=100") or []
    return {
        "repo": f"{owner}/{repo}", "url": f"https://github.com/{owner}/{repo}",
        "default_branch": info.get("default_branch"), "pushed_at": info.get("pushed_at"),
        "private": bool(info.get("private")),
        "contributors": [{"login": x.get("login"), "commits": x.get("contributions", 0)}
                         for x in contributors if x.get("login")],
        "commits": [{"sha": (x.get("sha") or "")[:7],
                     "login": (x.get("author") or {}).get("login"),
                     "author_name": ((x.get("commit") or {}).get("author") or {}).get("name"),
                     "at": ((x.get("commit") or {}).get("author") or {}).get("date"),
                     "message": ((x.get("commit") or {}).get("message") or "").split("\n")[0][:140]}
                    for x in commits],
        "pulls": [{"number": x.get("number"), "title": (x.get("title") or "")[:140],
                   "login": (x.get("user") or {}).get("login"), "state": x.get("state"),
                   "merged": bool(x.get("merged_at")), "at": x.get("created_at")} for x in pulls],
    }


def github_activity(s: Session, c: Ctx, team_id: str, refresh: bool = False) -> dict:
    t = _team(s, c, team_id)
    url = _repo_url(s, t)
    members = _members(s, t)
    if not url:
        return {"linked": False, "members": members}
    m = _GH.match(url.strip())
    if not m:
        return {"linked": False, "members": members, "error": "The saved link is not a GitHub repository"}
    owner, repo = m.group(2), m.group(3)
    key = f"{owner}/{repo}".lower()
    with _lock:
        hit = _cache.get(key)
    age = time.time() - hit[0] if hit else None
    # A manual refresh is allowed once a minute, so a busy page can't burn the rate limit.
    if hit and (age < CACHE_SECONDS and not (refresh and age > 60)):
        data = hit[1]
    else:
        try:
            data = _fetch(owner, repo)
        except LookupError as e:
            data = {"repo": key, "error": str(e)}
        except (RuntimeError, requests.RequestException, ValueError) as e:
            if hit:   # keep showing the last good numbers
                data = dict(hit[1], stale=True)
            else:
                return {"linked": True, "repo": key, "members": members,
                        "error": str(e) if isinstance(e, RuntimeError) else "GitHub could not be reached"}
        with _lock:
            _cache[key] = (time.time(), data)
        age = 0
    return _summarise(data, members, age)


def _summarise(data: dict, members: list[dict], age: float | None) -> dict:
    if data.get("error"):
        return {"linked": True, "repo": data.get("repo"), "members": members, "error": data["error"]}
    by_login = {(m["github_username"] or "").lower(): m for m in members if m["github_username"]}
    total = {(x["login"] or "").lower(): x["commits"] for x in data["contributors"]}
    recent = Counter((x["login"] or "").lower() for x in data["commits"] if x["login"])
    last = {}
    for x in data["commits"]:
        k = (x["login"] or "").lower()
        if k and k not in last:
            last[k] = x["at"]
    opened = Counter((p["login"] or "").lower() for p in data["pulls"] if p["login"])
    merged = Counter((p["login"] or "").lower() for p in data["pulls"] if p["login"] and p["merged"])
    people = []
    for mb in members:
        k = (mb["github_username"] or "").lower()
        people.append({**mb, "commits": total.get(k, 0) if k else None,
                       "recent_commits": recent.get(k, 0) if k else None,
                       "last_commit_at": last.get(k) if k else None,
                       "prs_opened": opened.get(k, 0) if k else None,
                       "prs_merged": merged.get(k, 0) if k else None})
    others = [{"login": x["login"], "commits": x["commits"]} for x in data["contributors"]
              if (x["login"] or "").lower() not in by_login]
    return {
        "linked": True, "repo": data["repo"], "url": data["url"], "pushed_at": data.get("pushed_at"),
        "default_branch": data.get("default_branch"), "stale": bool(data.get("stale")),
        "total_commits": sum(x["commits"] for x in data["contributors"]),
        "prs_open": sum(1 for p in data["pulls"] if p["state"] == "open"),
        "prs_merged": sum(1 for p in data["pulls"] if p["merged"]),
        "members": people, "other_contributors": others,
        "recent": data["commits"][:10], "checked_seconds_ago": int(age or 0),
    }
