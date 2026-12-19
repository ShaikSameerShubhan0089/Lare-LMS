"""Coding contests, ratings and the plagiarism check (LARE Learn).

A contest is a timed set of practice problems. Setters (faculty, trainers,
admins) create it for their college, or platform admins for every college.
Students join, read the problems while it runs and submit code; the code
runner judges each submission against the hidden tests.

Standings: total best score per problem, ties broken by penalty (minutes from
the start to each problem's best submission, plus 10 minutes per earlier try
on that problem).

Ratings: Elo-style. Everyone starts at 1200. After a rated contest a setter
applies ratings once; each student's change depends on how they ranked
against the ratings of everyone else who submitted.

Plagiarism: a setter runs the check; each pair of students' best submissions
to the same problem is compared after normalising the code (comments,
names, strings and numbers stripped). Pairs above the threshold are flagged
for a human decision. A confirmed flag zeroes both students' scores on that
problem. Problem statements and judging come from the code runner; LMS and
Hire stay separate because only practice problems can be used."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lare_common.auth_context import Identity
from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound
from lare_common.service_client import ServiceClient

from . import assignments as _asg
from .models import (
    Contest, ContestEntry, ContestSubmission, League, PlagiarismFlag, RatingChange, UserRating,
)

log = logging.getLogger("lare-assessment")

_RUNNER = ServiceClient("lms-assessment", default_roles=["trainer"], timeout=120)
PLATFORM = _asg.PLATFORM
SETTERS = _asg.SETTERS
START_RATING = 1200
MAX_SUBMISSIONS = 60
PLAGIARISM_THRESHOLD = 0.8


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


_aware = _asg._aware


def _when(v: str, field: str) -> datetime:
    try:
        return _aware(datetime.fromisoformat(v.replace("Z", "+00:00")))
    except (ValueError, AttributeError) as e:
        raise BadRequest(f"{field} must be an ISO date-time", code="bad_datetime") from e


# ---------------------------------------------------------------- runner calls (replaceable in tests)
def runner_statements(problem_ids: list[str]) -> list[dict]:
    resp = _RUNNER.post("platform-coding", "/lms/v1/practice/statements", {"problem_ids": problem_ids})
    return (resp or {}).get("data") or []


def runner_judge(problem_id: str, language: str, code: str) -> dict:
    resp = _RUNNER.post("platform-coding", "/lms/v1/practice/judge",
                        {"problem_id": problem_id, "language": language, "code": code})
    return (resp or {}).get("data") or {}


def runner_contest_only(problem_id: str, flag: bool) -> None:
    try:
        _RUNNER.put("platform-coding", f"/lms/v1/practice/problems/{problem_id}/contest-only",
                    {"contest_only": flag})
    except Exception:  # noqa: BLE001
        log.warning("could not change contest-only on a problem")


# ---------------------------------------------------------------- helpers
def phase(c: Contest) -> str:
    now = _now()
    if now < _aware(c.starts_at):
        return "upcoming"
    if now < _aware(c.ends_at):
        return "running"
    return "ended"


def _get(s: Session, cid: str) -> Contest:
    c = s.get(Contest, cid)
    if not c:
        raise NotFound("Contest not found", code="contest_not_found")
    return c


def _can_manage(c: Contest, ident: Identity) -> bool:
    if ident.has_role(*PLATFORM):
        return True
    if not ident.has_role(*SETTERS) or c.college_id is None:
        return False
    return c.created_by == ident.user_id or c.college_id in (ident.college_ids or [])


def _must_manage(c: Contest, ident: Identity) -> None:
    if not _can_manage(c, ident):
        raise Forbidden("You cannot change this contest", code="contest_forbidden")


def _student_sees(c: Contest, sl: dict | None, s: Session | None = None) -> bool:
    college = (sl or {}).get("college_id")
    if c.status != "published" or not (c.college_id is None or college == c.college_id):
        return False
    if c.league_id and s is not None:   # a league can be limited to some colleges
        lg = s.get(League, c.league_id)
        if lg and lg.colleges and (college or "") not in lg.colleges:
            return False
    return True


def out(c: Contest, extra: dict | None = None) -> dict:
    d = {"id": c.id, "title": c.title, "description": c.description, "college_id": c.college_id,
         "starts_at": _aware(c.starts_at).isoformat(), "ends_at": _aware(c.ends_at).isoformat(),
         "problem_ids": c.problem_ids or [], "problems": len(c.problem_ids or []),
         "status": c.status, "rated": c.rated, "league_id": c.league_id,
         "rated_at": _aware(c.rated_at).isoformat() if c.rated_at else None, "phase": phase(c)}
    if extra:
        d.update(extra)
    return d


# ---------------------------------------------------------------- setters
def create(s: Session, ident: Identity, data) -> Contest:
    college = data.college_id
    if not ident.has_role(*PLATFORM):
        mine = ident.college_ids or []
        if college and college not in mine:
            raise Forbidden("You can set contests only for your own college", code="college_out_of_scope")
        college = college or (mine[0] if mine else None)
        if not college:
            raise Forbidden("Your account is not linked to a college", code="no_college")
    starts, ends = _when(data.starts_at, "starts_at"), _when(data.ends_at, "ends_at")
    if ends <= starts:
        raise BadRequest("The contest must end after it starts", code="bad_window")
    if (ends - starts).total_seconds() > 14 * 86400:
        raise BadRequest("A contest can run for at most 14 days", code="bad_window")
    ids = list(dict.fromkeys(data.problem_ids))
    found = {p["id"] for p in runner_statements(ids)}
    missing = [i for i in ids if i not in found]
    if missing:
        raise BadRequest("Some problems are not in the practice bank", code="problem_not_found",
                         details={"missing": missing})
    c = Contest(title=data.title.strip(), description=(data.description or "").strip() or None,
                college_id=college, starts_at=starts, ends_at=ends, problem_ids=ids,
                status="draft", rated=data.rated, created_by=ident.user_id)
    s.add(c)
    s.flush()
    if data.hide_problems:
        for pid in ids:
            runner_contest_only(pid, True)
    return c


def patch(s: Session, ident: Identity, cid: str, data) -> Contest:
    c = _get(s, cid)
    _must_manage(c, ident)
    ph = phase(c)
    if data.status is not None:
        c.status = data.status
    if data.title is not None:
        c.title = data.title.strip()
    if data.description is not None:
        c.description = data.description.strip() or None
    if data.starts_at is not None or data.ends_at is not None:
        if ph != "upcoming":
            raise Conflict("Times can change only before the contest starts", code="contest_started")
        starts = _when(data.starts_at, "starts_at") if data.starts_at else _aware(c.starts_at)
        ends = _when(data.ends_at, "ends_at") if data.ends_at else _aware(c.ends_at)
        if ends <= starts:
            raise BadRequest("The contest must end after it starts", code="bad_window")
        c.starts_at, c.ends_at = starts, ends
    s.flush()
    return c


def release_problems(s: Session, ident: Identity, cid: str) -> dict:
    c = _get(s, cid)
    _must_manage(c, ident)
    if phase(c) != "ended":
        raise Conflict("Release problems after the contest ends", code="contest_not_ended")
    for pid in c.problem_ids or []:
        runner_contest_only(pid, False)
    return {"released": len(c.problem_ids or [])}


def list_for_staff(s: Session, ident: Identity) -> list[dict]:
    q = select(Contest).order_by(Contest.starts_at.desc())
    if not ident.has_role(*PLATFORM):
        q = q.where(or_(Contest.college_id.is_(None), Contest.college_id.in_(ident.college_ids or [""])))
    rows = s.execute(q.limit(200)).scalars().all()
    counts = dict(s.execute(select(ContestEntry.contest_id, func.count()).group_by(
        ContestEntry.contest_id)).all())
    pending = dict(s.execute(select(PlagiarismFlag.contest_id, func.count()).where(
        PlagiarismFlag.status == "pending").group_by(PlagiarismFlag.contest_id)).all())
    return [out(c, {"entries": counts.get(c.id, 0), "pending_flags": pending.get(c.id, 0),
                    "can_edit": _can_manage(c, ident)}) for c in rows]


# ---------------------------------------------------------------- students
def list_for_student(s: Session, ident: Identity) -> list[dict]:
    sl = _asg.learner_slice(ident.user_id)
    q = select(Contest).where(Contest.status == "published",
                              or_(Contest.college_id.is_(None),
                                  Contest.college_id == (sl or {}).get("college_id", "")))
    rows = [c for c in s.execute(q.order_by(Contest.starts_at.desc()).limit(100)).scalars()
            if _student_sees(c, sl, s)]
    mine = set(s.execute(select(ContestEntry.contest_id).where(
        ContestEntry.user_id == ident.user_id)).scalars())
    return [out(c, {"joined": c.id in mine}) for c in rows]


def _visible(s: Session, ident: Identity, c: Contest) -> None:
    if ident.has_role(*SETTERS, "tpo"):
        if not (_can_manage(c, ident) or c.college_id is None
                or c.college_id in (ident.college_ids or [])):
            raise NotFound("Contest not found", code="contest_not_found")
        return
    if not _student_sees(c, _asg.learner_slice(ident.user_id), s):
        raise NotFound("Contest not found", code="contest_not_found")


def detail(s: Session, ident: Identity, cid: str) -> dict:
    c = _get(s, cid)
    _visible(s, ident, c)
    entry = s.execute(select(ContestEntry).where(ContestEntry.contest_id == cid,
                                                 ContestEntry.user_id == ident.user_id)).scalars().first()
    staff = ident.has_role(*SETTERS, "tpo")
    ph = phase(c)
    problems = []
    if staff or ph == "ended" or (ph == "running" and entry):
        problems = runner_statements(c.problem_ids or [])
        order = {pid: i for i, pid in enumerate(c.problem_ids or [])}
        problems.sort(key=lambda p: order.get(p["id"], 99))
    mine = []
    if entry:
        mine = [sub_out(x) for x in s.execute(select(ContestSubmission).where(
            ContestSubmission.contest_id == cid, ContestSubmission.user_id == ident.user_id)
            .order_by(ContestSubmission.submitted_at.desc())).scalars()]
    return out(c, {"joined": bool(entry), "problems_detail": problems, "my_submissions": mine,
                   "can_edit": _can_manage(c, ident)})


def join(s: Session, ident: Identity, cid: str) -> dict:
    c = _get(s, cid)
    sl = _asg.learner_slice(ident.user_id)
    if not _student_sees(c, sl, s):
        raise NotFound("Contest not found", code="contest_not_found")
    if phase(c) == "ended":
        raise Conflict("This contest has ended", code="contest_ended")
    e = s.execute(select(ContestEntry).where(ContestEntry.contest_id == cid,
                                             ContestEntry.user_id == ident.user_id)).scalars().first()
    if not e:
        e = ContestEntry(contest_id=cid, user_id=ident.user_id, name=(sl or {}).get("full_name"),
                         college_id=(sl or {}).get("college_id"))
        s.add(e)
        s.flush()
    return {"contest_id": cid, "joined": True}


def sub_out(x: ContestSubmission, with_code: bool = False) -> dict:
    d = {"id": x.id, "problem_id": x.problem_id, "language": x.language, "score": x.score,
         "cases_passed": x.cases_passed, "total_cases": x.total_cases, "max_time_ms": x.max_time_ms,
         "verdict": x.verdict, "submitted_at": _aware(x.submitted_at).isoformat()}
    if with_code:
        d["code"] = x.code
    return d


def submit(s: Session, ident: Identity, cid: str, data) -> dict:
    c = _get(s, cid)
    if phase(c) != "running":
        raise Conflict("The contest is not running", code="contest_not_running")
    e = s.execute(select(ContestEntry).where(ContestEntry.contest_id == cid,
                                             ContestEntry.user_id == ident.user_id)).scalars().first()
    if not e:
        raise Forbidden("Join the contest first", code="contest_not_joined")
    if data.problem_id not in (c.problem_ids or []):
        raise BadRequest("That problem is not in this contest", code="problem_not_in_contest")
    n = s.execute(select(func.count()).select_from(ContestSubmission).where(
        ContestSubmission.contest_id == cid, ContestSubmission.user_id == ident.user_id)).scalar() or 0
    if n >= MAX_SUBMISSIONS:
        raise Conflict(f"You have used all {MAX_SUBMISSIONS} submissions", code="submission_limit")
    if not data.code.strip():
        raise BadRequest("Write some code first", code="empty_code")
    r = runner_judge(data.problem_id, data.language, data.code)
    if "score" not in r:
        raise Conflict("The judge is busy; try again in a moment", code="judge_unavailable")
    x = ContestSubmission(contest_id=cid, user_id=ident.user_id, problem_id=data.problem_id,
                          language=data.language, code=data.code, score=float(r["score"]),
                          cases_passed=int(r.get("cases_passed") or 0),
                          total_cases=int(r.get("total_cases") or 0),
                          max_time_ms=int(r.get("max_time_ms") or 0), verdict=r.get("verdict") or "wrong")
    s.add(x)
    s.flush()
    d = sub_out(x)
    d.update(time_limit_ms=r.get("time_limit_ms"), max_score=r.get("max_score"))
    return d


# ---------------------------------------------------------------- standings
def _disqualified(s: Session, cid: str) -> set[tuple[str, str]]:
    out_ = set()
    for f in s.execute(select(PlagiarismFlag).where(PlagiarismFlag.contest_id == cid,
                                                    PlagiarismFlag.status == "confirmed")).scalars():
        out_.add((f.user_a, f.problem_id))
        out_.add((f.user_b, f.problem_id))
    return out_


def standings(s: Session, c: Contest) -> list[dict]:
    start = _aware(c.starts_at)
    dq = _disqualified(s, c.id)
    entries = {e.user_id: e for e in s.execute(select(ContestEntry).where(
        ContestEntry.contest_id == c.id)).scalars()}
    subs = s.execute(select(ContestSubmission).where(ContestSubmission.contest_id == c.id)
                     .order_by(ContestSubmission.submitted_at)).scalars().all()
    per: dict[str, dict[str, dict]] = {}
    for x in subs:
        p = per.setdefault(x.user_id, {}).setdefault(x.problem_id, {"best": 0.0, "at": None, "tries": 0,
                                                                    "before": 0})
        p["tries"] += 1
        score = 0.0 if (x.user_id, x.problem_id) in dq else x.score
        if score > p["best"]:
            p["best"], p["at"], p["before"] = score, _aware(x.submitted_at), p["tries"] - 1
    rows = []
    for uid, e in entries.items():
        probs = per.get(uid, {})
        total = sum(v["best"] for v in probs.values())
        penalty = sum(int((v["at"] - start).total_seconds() // 60) + 10 * v["before"]
                      for v in probs.values() if v["at"] is not None)
        rows.append({"user_id": uid, "name": e.name or "Student", "college_id": e.college_id,
                     "total": round(total, 2), "penalty": penalty, "submitted": bool(probs),
                     "problems": {pid: {"best": v["best"], "tries": v["tries"],
                                        "disqualified": (uid, pid) in dq} for pid, v in probs.items()}})
    rows.sort(key=lambda r: (-r["total"], r["penalty"], r["name"]))
    rank = 0
    prev = None
    for i, r in enumerate(rows):
        key = (r["total"], r["penalty"])
        if key != prev:
            rank, prev = i + 1, key
        r["rank"] = rank
    return rows


def leaderboard(s: Session, ident: Identity, cid: str) -> dict:
    c = _get(s, cid)
    _visible(s, ident, c)
    rows = standings(s, c)
    ratings = {r.user_id: r.rating for r in s.execute(select(UserRating).where(
        UserRating.user_id.in_([x["user_id"] for x in rows] or [""]))).scalars()}
    changes = {r.user_id: r.new_rating - r.old_rating for r in s.execute(select(RatingChange).where(
        RatingChange.contest_id == cid)).scalars()}
    for r in rows:
        r["rating"] = ratings.get(r["user_id"], START_RATING)
        r["rating_change"] = changes.get(r["user_id"])
        r["me"] = r["user_id"] == ident.user_id
    return {"contest": out(c), "rows": rows}


# ---------------------------------------------------------------- ratings
def elo_changes(players: list[tuple[str, int, int, int]]) -> dict[str, int]:
    """players: (user_id, rank, rating, contests_played). Returns rating deltas."""
    n = len(players)
    if n < 2:
        return {}
    out_ = {}
    for uid, rank, rating, played in players:
        expected = sum(1.0 / (1.0 + 10 ** ((r2 - rating) / 400.0))
                       for u2, _, r2, _ in players if u2 != uid)
        actual = sum(1.0 if rank < rk2 else 0.5 if rank == rk2 else 0.0
                     for u2, rk2, _, _ in players if u2 != uid)
        k = 64 if played < 5 else 32
        out_[uid] = int(round(k * (actual - expected) / (n - 1)))
    return out_


def apply_ratings(s: Session, ident: Identity, cid: str, force: bool) -> dict:
    c = _get(s, cid)
    _must_manage(c, ident)
    if not c.rated:
        raise Conflict("This contest is unrated", code="contest_unrated")
    if phase(c) != "ended":
        raise Conflict("Apply ratings after the contest ends", code="contest_not_ended")
    if c.rated_at:
        raise Conflict("Ratings were already applied", code="ratings_applied")
    pending = s.execute(select(func.count()).select_from(PlagiarismFlag).where(
        PlagiarismFlag.contest_id == cid, PlagiarismFlag.status == "pending")).scalar() or 0
    if pending and not force:
        raise Conflict(f"Decide the {pending} plagiarism flag(s) first", code="flags_pending")
    rows = [r for r in standings(s, c) if r["submitted"]]
    current = {r.user_id: r for r in s.execute(select(UserRating).where(
        UserRating.user_id.in_([x["user_id"] for x in rows] or [""]))).scalars()}
    players = [(r["user_id"], r["rank"], current[r["user_id"]].rating if r["user_id"] in current else START_RATING,
                current[r["user_id"]].contests if r["user_id"] in current else 0) for r in rows]
    deltas = elo_changes(players)
    for r in rows:
        ur = current.get(r["user_id"])
        if ur is None:
            ur = UserRating(user_id=r["user_id"], rating=START_RATING, max_rating=START_RATING, contests=0)
            s.add(ur)
        old = ur.rating
        ur.rating = max(0, old + deltas.get(r["user_id"], 0))
        ur.max_rating = max(ur.max_rating or 0, ur.rating)
        ur.contests = (ur.contests or 0) + 1
        ur.name = r["name"]
        ur.college_id = r["college_id"]
        ur.updated_at = _now()
        s.add(RatingChange(contest_id=cid, user_id=r["user_id"], rank=r["rank"],
                           old_rating=old, new_rating=ur.rating))
    c.rated_at = _now()
    s.flush()
    return {"rated": len(rows), "changes": {u: d for u, d in deltas.items()}}


def ratings_board(s: Session, ident: Identity, scope: str) -> dict:
    q = select(UserRating).where(UserRating.contests > 0)
    college = None
    if scope != "all":
        if ident.has_role(*SETTERS, "tpo") and not ident.has_role(*PLATFORM):
            college = (ident.college_ids or [None])[0]
        elif ident.has_role("student"):
            college = (_asg.learner_slice(ident.user_id) or {}).get("college_id")
        if college:
            q = q.where(UserRating.college_id == college)
    rows = s.execute(q.order_by(UserRating.rating.desc()).limit(200)).scalars().all()
    mine = s.get(UserRating, ident.user_id)
    history = [{"contest_id": h.contest_id, "rank": h.rank, "old": h.old_rating, "new": h.new_rating,
                "at": _aware(h.created_at).isoformat()} for h in s.execute(select(RatingChange).where(
                    RatingChange.user_id == ident.user_id).order_by(RatingChange.created_at)).scalars()]
    titles = dict(s.execute(select(Contest.id, Contest.title).where(
        Contest.id.in_([h["contest_id"] for h in history] or [""]))).all())
    for h in history:
        h["title"] = titles.get(h["contest_id"])
    return {"scope": "college" if college else "all",
            "rows": [{"rank": i + 1, "user_id": r.user_id, "name": r.name or "Student", "rating": r.rating,
                      "max_rating": r.max_rating, "contests": r.contests,
                      "me": r.user_id == ident.user_id} for i, r in enumerate(rows)],
            "me": {"rating": mine.rating, "max_rating": mine.max_rating, "contests": mine.contests,
                   "history": history} if mine else {"rating": START_RATING, "max_rating": START_RATING,
                                                    "contests": 0, "history": []}}


# ---------------------------------------------------------------- plagiarism
_KEYWORDS = set("""
and as assert break class continue def del elif else except finally for from global if import in is lambda
nonlocal not or pass raise return try while with yield none true false print input range len int str float
list dict set tuple map sorted sum min max abs enumerate zip open self
auto bool case catch char const default delete do double enum extern friend goto inline long namespace new
operator private protected public register short signed sizeof static struct switch template this throw
typedef typename union unsigned using virtual void volatile include define cin cout endl std vector string
map pair push_back size begin end main
boolean byte extends final implements instanceof interface native package super synchronized throws
transient system out println scanner nextint arraylist hashmap
function let var const undefined null typeof console log require process stdin
""".split())

_TOKEN = re.compile(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|\S")


def normalise(code: str) -> list[str]:
    code = re.sub(r"/\*.*?\*/", " ", code or "", flags=re.S)
    code = re.sub(r"//[^\n]*|#(?!include)[^\n]*", " ", code)
    out_ = []
    for t in _TOKEN.findall(code):
        if t[0] in "\"'":
            out_.append("S")
        elif t[0].isdigit():
            out_.append("N")
        elif t[0].isalpha() or t[0] == "_":
            out_.append(t.lower() if t.lower() in _KEYWORDS else "V")
        else:
            out_.append(t)
    return out_


def similarity(a: str, b: str, k: int = 5) -> float:
    ta, tb = normalise(a), normalise(b)
    if len(ta) < 15 or len(tb) < 15:
        return 0.0
    ga = {tuple(ta[i:i + k]) for i in range(len(ta) - k + 1)}
    gb = {tuple(tb[i:i + k]) for i in range(len(tb) - k + 1)}
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga | gb)


def run_plagiarism(s: Session, ident: Identity, cid: str, threshold: float | None) -> dict:
    c = _get(s, cid)
    _must_manage(c, ident)
    th = threshold if threshold is not None else PLAGIARISM_THRESHOLD
    best: dict[tuple[str, str], ContestSubmission] = {}
    for x in s.execute(select(ContestSubmission).where(ContestSubmission.contest_id == cid)
                       .order_by(ContestSubmission.submitted_at)).scalars():
        k = (x.problem_id, x.user_id)
        if x.score > 0 and (k not in best or x.score >= best[k].score):
            best[k] = x
    by_problem: dict[str, list[ContestSubmission]] = {}
    for (pid, _), x in best.items():
        by_problem.setdefault(pid, []).append(x)
    existing = {(f.problem_id, f.user_a, f.user_b): f for f in s.execute(select(PlagiarismFlag).where(
        PlagiarismFlag.contest_id == cid)).scalars()}
    new, compared = 0, 0
    for pid, subs in by_problem.items():
        subs.sort(key=lambda x: x.user_id)
        for i in range(len(subs)):
            for j in range(i + 1, len(subs)):
                a, b = subs[i], subs[j]
                compared += 1
                sim = similarity(a.code, b.code)
                if sim < th:
                    continue
                key = (pid, a.user_id, b.user_id)
                f = existing.get(key)
                if f is None:
                    f = PlagiarismFlag(contest_id=cid, problem_id=pid, user_a=a.user_id, user_b=b.user_id,
                                       submission_a=a.id, submission_b=b.id, similarity=round(sim, 3))
                    s.add(f)
                    new += 1
                elif f.status == "pending":
                    f.similarity, f.submission_a, f.submission_b = round(sim, 3), a.id, b.id
    s.flush()
    return {"compared": compared, "new_flags": new, "threshold": th}


def flags(s: Session, ident: Identity, cid: str) -> list[dict]:
    c = _get(s, cid)
    _must_manage(c, ident)
    names = {e.user_id: e.name for e in s.execute(select(ContestEntry).where(
        ContestEntry.contest_id == cid)).scalars()}
    rows = s.execute(select(PlagiarismFlag).where(PlagiarismFlag.contest_id == cid)
                     .order_by(PlagiarismFlag.similarity.desc())).scalars().all()
    subs = {x.id: x for x in s.execute(select(ContestSubmission).where(ContestSubmission.id.in_(
        [r.submission_a for r in rows] + [r.submission_b for r in rows] or [""]))).scalars()}
    return [{"id": f.id, "problem_id": f.problem_id, "similarity": f.similarity, "status": f.status,
             "a": {"user_id": f.user_a, "name": names.get(f.user_a),
                   "submission": sub_out(subs[f.submission_a], True) if f.submission_a in subs else None},
             "b": {"user_id": f.user_b, "name": names.get(f.user_b),
                   "submission": sub_out(subs[f.submission_b], True) if f.submission_b in subs else None}}
            for f in rows]


def decide_flag(s: Session, ident: Identity, fid: str, decision: str) -> dict:
    f = s.get(PlagiarismFlag, fid)
    if not f:
        raise NotFound("Flag not found", code="flag_not_found")
    c = _get(s, f.contest_id)
    _must_manage(c, ident)
    if c.rated_at:
        raise Conflict("Ratings are applied; flags can no longer change", code="ratings_applied")
    f.status = decision
    f.decided_by = ident.user_id
    s.flush()
    return {"id": f.id, "status": f.status}

