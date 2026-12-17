"""Team workspace (FR-WS) and final submission (FR-SUB): one place per team for
what lived in separate sheets and tabs in December 2026 (P7)."""
from __future__ import annotations

import ipaddress
import logging
import re
import socket
import threading
import time
from datetime import date, timedelta
from urllib.parse import urlparse

import requests
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import clients, messaging
from .core import (
    Ctx, audit, aware, conflict, get_team, is_leader, iso, need_reason, now, parse_dt,
    require_leader, require_team_access, rules_of, snap, state_idx, student_name, team_members,
    user_label,
)
from .models import (
    Charter, Comment, Project, Student, Submission, SubmissionReopen, Team, TeamDoc, TrackerEntry,
)

log = logging.getLogger("lare-wem")
CHARTER_FIELDS = ["roles", "problem", "users", "features", "tools", "expected_output", "github_url", "status"]
_GH = re.compile(r"^https?://(www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(\.git)?/?$")


def _member(c: Ctx, s: Session, team: Team) -> bool:
    return bool(c.student and any(m.student_id == c.student.id for m in team_members(s, team.id)))


def _workspace_open(c: Ctx) -> None:
    if c.event.state in ("draft", "closed"):
        raise conflict("WORKSPACE_CLOSED", "The workspace is read-only now")


# ---------------------------------------------------------------- charter
def charter_out(ch: Charter | None) -> dict:
    if not ch:
        return {"status": "incomplete", "roles": {}}
    return {**snap(ch, CHARTER_FIELDS), "completed_by": ch.completed_by, "completed_at": iso(ch.completed_at),
            "updated_at": iso(ch.updated_at)}


def update_charter(s: Session, c: Ctx, team_id: str, data) -> dict:
    t = get_team(s, team_id)
    require_leader(c, t)
    _workspace_open(c)
    ch = s.execute(select(Charter).where(Charter.team_id == t.id)).scalar_one_or_none()
    before = snap(ch, CHARTER_FIELDS) if ch else None
    if not ch:
        ch = Charter(team_id=t.id)
        s.add(ch)
    for f in ("problem", "users", "features", "tools", "expected_output"):
        v = getattr(data, f)
        if v is not None:
            setattr(ch, f, v)
    if data.github_url is not None:
        if data.github_url and not _GH.match(data.github_url.strip()):
            raise BadRequest("Give the GitHub repository URL, like https://github.com/user/repo",
                             code="BAD_GITHUB_URL")
        ch.github_url = data.github_url.strip() or None
    if data.roles is not None:
        ids = {m.student_id for m in team_members(s, t.id)}
        ch.roles = {k: v for k, v in data.roles.items() if k in ids}
    if ch.status == "complete":
        ch.status = "incomplete"   # an edit after sign-off goes back to the mentor
        ch.completed_by = ch.completed_at = None
    s.flush()
    audit(s, c.user_id, c.event.id, "charter", ch.id, "update", before, snap(ch, CHARTER_FIELDS))
    return charter_out(ch)


def complete_charter(s: Session, c: Ctx, team_id: str, complete: bool = True) -> dict:
    t = get_team(s, team_id)
    if not (c.is_admin or ("mentor" in c.roles and t.mentor_user_id == c.user_id)):
        raise Forbidden("Only the team's mentor marks the charter complete", code="NOT_TEAM_MENTOR")
    ch = s.execute(select(Charter).where(Charter.team_id == t.id)).scalar_one_or_none()
    if not ch or not (ch.problem and ch.expected_output):
        raise conflict("CHARTER_EMPTY", "The charter is not filled in yet")
    ch.status = "complete" if complete else "incomplete"
    ch.completed_by, ch.completed_at = (c.user_id, now()) if complete else (None, None)
    audit(s, c.user_id, c.event.id, "charter", ch.id, "complete" if complete else "reopen", None,
          {"status": ch.status})
    return charter_out(ch)


# ---------------------------------------------------------------- tracker
def event_days(c: Ctx) -> int:
    return (date.fromisoformat(c.event.end_date) - date.fromisoformat(c.event.start_date)).days + 1


def update_tracker(s: Session, c: Ctx, team_id: str, day: int, data) -> dict:
    """FR-WS-3: every member may update the day's entry."""
    t = get_team(s, team_id)
    if not (_member(c, s, t) or c.is_admin):
        raise Forbidden("Only team members update the tracker", code="NOT_TEAM_MEMBER")
    _workspace_open(c)
    if not 1 <= day <= event_days(c):
        raise BadRequest(f"Day must be between 1 and {event_days(c)}", code="BAD_DAY")
    e = s.execute(select(TrackerEntry).where(TrackerEntry.team_id == t.id,
                                             TrackerEntry.day_no == day)).scalar_one_or_none()
    if not e:
        e = TrackerEntry(team_id=t.id, day_no=day)
        s.add(e)
    e.status, e.work_done, e.next_step, e.blockers = data.status, data.work_done, data.next_step, data.blockers
    e.updated_by = c.user_id
    s.flush()
    if data.status == "blocked" and t.mentor_user_id:
        messaging.notify(s, t.mentor_user_id, c.event.id, f"{t.code} is blocked on day {day}",
                         data.blockers, f"/wem/events/{c.event.id}/manage?tab=teams")
    return tracker_out(s, e)


def tracker_out(s: Session, e: TrackerEntry) -> dict:
    return {"day_no": e.day_no, "status": e.status, "work_done": e.work_done, "next_step": e.next_step,
            "blockers": e.blockers, "updated_by": e.updated_by, "updated_at": iso(e.updated_at)}


# ---------------------------------------------------------------- docs & comments
def add_doc(s: Session, c: Ctx, team_id: str, data) -> dict:
    t = get_team(s, team_id)
    if not (_member(c, s, t) or c.is_admin):
        raise Forbidden("Only team members upload documents", code="NOT_TEAM_MEMBER")
    meta = clients.file_meta(data.file_id, c.user_id)
    if meta is None:
        raise BadRequest("Upload the file first", code="FILE_NOT_FOUND")
    if int(meta.get("size") or 0) > 20 * 1024 * 1024:
        raise BadRequest("Documents must be 20 MB or smaller", code="FILE_TOO_LARGE")
    d = TeamDoc(team_id=t.id, kind=data.kind, title=data.title, file_id=data.file_id,
                owner_user_id=c.user_id, size=meta.get("size"))
    s.add(d)
    s.flush()
    audit(s, c.user_id, c.event.id, "team_doc", d.id, "create", None, {"title": d.title, "kind": d.kind})
    return doc_out(d)


def doc_out(d: TeamDoc) -> dict:
    return {"id": d.id, "kind": d.kind, "title": d.title, "file_id": d.file_id, "size": d.size,
            "uploaded_by": d.owner_user_id, "at": iso(d.created_at)}


def doc_download(s: Session, c: Ctx, team_id: str, doc_id: str) -> dict:
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    d = s.get(TeamDoc, doc_id)
    if not d or d.team_id != t.id:
        raise NotFound("Document not found", code="DOC_NOT_FOUND")
    url = clients.file_download_url(d.file_id, d.owner_user_id)
    if not url:
        raise conflict("FILE_UNAVAILABLE", "The file is not available")
    return {"url": url}


def delete_doc(s: Session, c: Ctx, team_id: str, doc_id: str) -> None:
    t = get_team(s, team_id)
    d = s.get(TeamDoc, doc_id)
    if not d or d.team_id != t.id:
        raise NotFound("Document not found", code="DOC_NOT_FOUND")
    if not (c.is_admin or is_leader(c, t) or d.owner_user_id == c.user_id):
        raise Forbidden("Not permitted", code="NOT_TEAM_LEADER")
    audit(s, c.user_id, c.event.id, "team_doc", d.id, "delete", doc_out(d), None)
    s.delete(d)


def add_comment_raw(s: Session, c: Ctx, t: Team, target: str, body: str) -> Comment:
    cm = Comment(team_id=t.id, user_id=c.user_id, author_name=user_label(s, c.event.id, c.user_id),
                 target=target, body=body)
    s.add(cm)
    s.flush()
    return cm


def add_comment(s: Session, c: Ctx, team_id: str, data) -> dict:
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    if not (c.has("admin", "event_coordinator", "mentor", "trainer") or _member(c, s, t)):
        raise Forbidden("Not permitted", code="FORBIDDEN_ROLE")
    cm = add_comment_raw(s, c, t, data.target, data.body)
    if c.is_staff:
        from .projects import _member_user_ids
        for uid in _member_user_ids(s, t):
            messaging.notify(s, uid, c.event.id, f"New comment from {cm.author_name}", data.body[:200],
                             f"/wem/events/{c.event.id}?tab=workspace")
    return {"id": cm.id, "author": cm.author_name, "target": cm.target, "body": cm.body,
            "at": iso(cm.created_at)}


# ---------------------------------------------------------------- GitHub (FR-WS-5)
_gh_cache: dict[str, tuple[float, dict]] = {}
_gh_lock = threading.Lock()


def github_info(url: str | None) -> dict | None:
    if not url:
        return None
    m = _GH.match(url.strip())
    if not m:
        return {"error": "not a GitHub repository URL"}
    owner, repo = m.group(2), m.group(3)
    key = f"{owner}/{repo}".lower()
    with _gh_lock:
        hit = _gh_cache.get(key)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
    import os
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "lare-wem"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.getenv('GITHUB_TOKEN')}"
    info: dict = {"repo": key}
    try:
        r = requests.get(f"https://api.github.com/repos/{owner}/{repo}", headers=headers, timeout=5)
        if r.status_code == 404:
            info.update(public=False, error="repository not found or private")
        elif r.ok:
            j = r.json()
            info.update(public=not j.get("private", False), default_branch=j.get("default_branch"),
                        pushed_at=j.get("pushed_at"))
            rc = requests.get(f"https://api.github.com/repos/{owner}/{repo}/commits?per_page=1",
                              headers=headers, timeout=5)
            if rc.ok and rc.json():
                cm = rc.json()[0]
                info["last_commit_at"] = cm.get("commit", {}).get("committer", {}).get("date")
                info["last_commit_message"] = (cm.get("commit", {}).get("message") or "")[:120]
        else:
            info["error"] = f"GitHub answered {r.status_code}"
    except requests.RequestException:
        info["error"] = "GitHub could not be reached"
    with _gh_lock:
        _gh_cache[key] = (time.time(), info)
    return info


# ---------------------------------------------------------------- submissions
def _public_host(host: str) -> bool:
    try:
        for fam, _, _, _, sa in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(sa[0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except (socket.gaierror, ValueError):
        return False


def check_url(url: str | None) -> dict | None:
    """FR-SUB-2: does the link open? Only public internet hosts are fetched."""
    if not url:
        return None
    host = urlparse(url).hostname or ""
    if not _public_host(host):
        return {"ok": False, "error": "address is not a public website"}
    try:
        # Redirects are not followed: the target could be a private address.
        r = requests.get(url, timeout=6, allow_redirects=False, stream=True,
                         headers={"User-Agent": "lare-wem-link-check"})
        r.close()
        return {"ok": r.status_code < 400, "status": r.status_code,
                **({"redirect": r.headers.get("Location")} if r.is_redirect else {})}
    except requests.RequestException as e:
        return {"ok": False, "error": type(e).__name__}


def can_submit(s: Session, c: Ctx, team: Team) -> tuple[bool, str | None, bool]:
    """(allowed, reason_if_not, late_by_reopen)."""
    t = now()
    reopen = s.execute(select(SubmissionReopen).where(SubmissionReopen.team_id == team.id)
                       .order_by(SubmissionReopen.until.desc()).limit(1)).scalar_one_or_none()
    if reopen and aware(reopen.until) >= t:
        return True, None, True
    if c.event.state != "submission_open":
        return False, "Submissions are not open", False
    d = parse_dt(rules_of(c.event).get("submission_deadline"))
    if d and t > d:
        return False, "The submission deadline has passed", False
    return True, None, False


def submit(s: Session, c: Ctx, team_id: str, data, run_checks: bool = True) -> dict:
    t = get_team(s, team_id)
    require_leader(c, t)
    ok, why, reopened = can_submit(s, c, t)
    if not ok:
        raise conflict("SUBMISSIONS_CLOSED", why)
    n = (s.execute(select(func.max(Submission.version_no)).where(Submission.team_id == t.id)).scalar_one() or 0) + 1
    checks = {}
    if run_checks:
        gh = github_info(data.github_url)
        checks["github"] = gh
        for k in ("demo_url", "video_url", "readme_url", "slides_url"):
            checks[k] = check_url(getattr(data, k))
    sub = Submission(team_id=t.id, event_id=c.event.id, version_no=n, github_url=data.github_url,
                     demo_url=data.demo_url, video_url=data.video_url, readme_url=data.readme_url,
                     slides_url=data.slides_url, submitted_by=c.user_id, checks=checks, late=reopened)
    s.add(sub)
    s.flush()
    audit(s, c.user_id, c.event.id, "submission", sub.id, "submit", None,
          {"version_no": n, "github_url": data.github_url})
    out = submission_out(sub)
    out["warnings"] = _warnings(checks)
    return out


def _warnings(checks: dict) -> list[str]:
    w = []
    gh = checks.get("github") or {}
    if gh.get("error") or gh.get("public") is False:
        w.append("GitHub repository is not public or could not be opened")
    for k, label in (("demo_url", "Demo"), ("video_url", "Video"), ("readme_url", "README"),
                     ("slides_url", "Slides")):
        r = checks.get(k)
        if r and not r.get("ok"):
            w.append(f"{label} link did not open")
    return w


def submission_out(sub: Submission) -> dict:
    return {"id": sub.id, "version_no": sub.version_no, "github_url": sub.github_url,
            "demo_url": sub.demo_url, "video_url": sub.video_url, "readme_url": sub.readme_url,
            "slides_url": sub.slides_url, "submitted_at": iso(sub.submitted_at), "late": sub.late,
            "checks": sub.checks or {}, "warnings": _warnings(sub.checks or {})}


def judged_submission(s: Session, c: Ctx, team_id: str) -> Submission | None:
    """FR-SUB-4: judges see the last version before the deadline (or the reopened window)."""
    d = parse_dt(rules_of(c.event).get("submission_deadline"))
    rows = list(s.execute(select(Submission).where(Submission.team_id == team_id)
                          .order_by(Submission.version_no.desc())).scalars())
    for sub in rows:
        if sub.late or not d or aware(sub.submitted_at) <= d:
            return sub
    return None


def reopen(s: Session, c: Ctx, team_id: str, data) -> dict:
    """FR-SUB-3: the admin reopens for one team, with a reason."""
    c.require("admin")
    r = need_reason(data.reason)
    t = get_team(s, team_id)
    until = now() + timedelta(hours=data.hours)
    s.add(SubmissionReopen(team_id=t.id, until=until, reason=r, by_user=c.user_id))
    audit(s, c.user_id, c.event.id, "submission", t.id, "reopen", None, {"until": iso(until)}, r)
    from .projects import _member_user_ids
    for uid in _member_user_ids(s, t):
        messaging.notify(s, uid, c.event.id, f"Submission reopened until {until:%d %b %H:%M} UTC", r,
                         f"/wem/events/{c.event.id}?tab=workspace")
    return {"team_id": t.id, "until": iso(until)}


def submissions_board(s: Session, c: Ctx) -> list[dict]:
    if not c.has("admin", "hod", "event_coordinator", "mentor", "judge", "trainer"):
        raise Forbidden("Staff only", code="FORBIDDEN_ROLE")
    from .teams import list_teams
    out = []
    for t in list_teams(s, c):
        latest = s.execute(select(Submission).where(Submission.team_id == t["id"])
                           .order_by(Submission.version_no.desc()).limit(1)).scalar_one_or_none()
        out.append({"team_id": t["id"], "team_code": t["code"], "name": t["name"],
                    "project_title": t.get("project_title"),
                    "latest": submission_out(latest) if latest else None,
                    "versions": s.execute(select(func.count(Submission.id)).where(
                        Submission.team_id == t["id"])).scalar_one()})
    return out


# ---------------------------------------------------------------- whole workspace
def workspace(s: Session, c: Ctx, team_id: str) -> dict:
    """FR-WS-1: members, roles, project, charter, tracker, submissions, comments."""
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    from .projects import get as project_get
    from .teams import team_out
    ch = s.execute(select(Charter).where(Charter.team_id == t.id)).scalar_one_or_none()
    tracker = {e.day_no: tracker_out(s, e) for e in s.execute(select(TrackerEntry).where(
        TrackerEntry.team_id == t.id)).scalars()}
    days = event_days(c)
    subs = [submission_out(x) for x in s.execute(select(Submission).where(Submission.team_id == t.id)
                                                .order_by(Submission.version_no.desc())).scalars()]
    if "judge" in c.roles and not c.has("admin", "event_coordinator", "mentor", "hod") and not _member(c, s, t):
        j = judged_submission(s, c, t.id)
        subs = [submission_out(j)] if j else []
    ok, why, reopened = can_submit(s, c, t)
    gh_url = (subs[0]["github_url"] if subs else None) or (ch.github_url if ch else None)
    return {
        "team": team_out(s, t, c),
        "project": project_get(s, c, t.id),
        "charter": charter_out(ch),
        "tracker": [tracker.get(d) or {"day_no": d, "status": "not_started"} for d in range(1, days + 1)],
        "docs": [doc_out(d) for d in s.execute(select(TeamDoc).where(TeamDoc.team_id == t.id)
                                               .order_by(TeamDoc.created_at.desc())).scalars()],
        "comments": [{"id": cm.id, "author": cm.author_name, "target": cm.target, "body": cm.body,
                      "at": iso(cm.created_at)}
                     for cm in s.execute(select(Comment).where(Comment.team_id == t.id)
                                         .order_by(Comment.created_at.desc()).limit(100)).scalars()],
        "submissions": subs,
        "submission_open": ok, "submission_closed_reason": why, "reopened": reopened,
        "deadline": rules_of(c.event).get("submission_deadline"),
        "github": github_info(gh_url) if gh_url else None,
        "is_leader": is_leader(c, t), "is_member": _member(c, s, t),
        "can_mentor": c.is_admin or ("mentor" in c.roles and t.mentor_user_id == c.user_id),
        "state": c.event.state,
    }
