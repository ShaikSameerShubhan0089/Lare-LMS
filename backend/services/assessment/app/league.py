"""Inter-college coding league (LARE Learn).

A league is a season of open contests (contests with no college, set by
platform admins) that students of the taking-part colleges join as usual.

College table: in each contest a college's score is the sum of its best
`top_n` students' totals, so a big college cannot win on numbers alone. The
colleges are ranked per contest and given points (25, 18, 15, 12, 10, 8, 6,
4, 2, 1 for places 1 to 10), so every contest weighs the same. The season
table is the sum of points; ties go to the higher total score, then to more
contest wins.

Student table: each student's totals and penalties summed across the
league's contests."""
from __future__ import annotations

import logging

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from lare_common.auth_context import Identity
from lare_common.errors import BadRequest, Conflict, NotFound

from . import assignments as _asg
from . import contests as _con
from .models import Contest, League

log = logging.getLogger("lare-assessment")

POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]
PLATFORM = _con.PLATFORM


def college_names(s: Session, ids: list[str]) -> dict[str, str]:
    """College names from the institution schema; ids when that read fails."""
    ids = [i for i in dict.fromkeys(ids) if i]
    if not ids:
        return {}
    out: dict[str, str] = {}
    try:
        with s.begin_nested():
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                marks = ", ".join(f":c{j}" for j in range(len(chunk)))
                rows = s.execute(text(f"SELECT id, name FROM institution.colleges WHERE id IN ({marks})"),
                                 {f"c{j}": v for j, v in enumerate(chunk)}).all()
                out.update({r[0]: r[1] for r in rows})
    except Exception:  # noqa: BLE001
        log.info("college names unavailable for the league table")
    return out


def _get(s: Session, lid: str) -> League:
    lg = s.get(League, lid)
    if not lg:
        raise NotFound("League not found", code="league_not_found")
    return lg


def allows(lg: League | None, college_id: str | None) -> bool:
    return lg is None or not lg.colleges or (college_id or "") in lg.colleges


def contest_league(s: Session, c: Contest) -> League | None:
    return s.get(League, c.league_id) if c.league_id else None


def out(lg: League, extra: dict | None = None) -> dict:
    d = {"id": lg.id, "name": lg.name, "season": lg.season, "description": lg.description,
         "colleges": lg.colleges or [], "open_to_all": not lg.colleges, "top_n": lg.top_n,
         "status": lg.status}
    if extra:
        d.update(extra)
    return d


def _contests(s: Session, lid: str, published_only: bool) -> list[Contest]:
    q = select(Contest).where(Contest.league_id == lid)
    if published_only:
        q = q.where(Contest.status == "published")
    return list(s.execute(q.order_by(Contest.starts_at)).scalars())


# ---------------------------------------------------------------- admin
def create(s: Session, ident: Identity, data) -> dict:
    lg = League(name=data.name.strip(), season=(data.season or "").strip() or None,
                description=(data.description or "").strip() or None,
                colleges=sorted(set(c.strip() for c in data.colleges if c.strip())), top_n=data.top_n,
                created_by=ident.user_id)
    s.add(lg)
    s.flush()
    return out(lg, {"contests": []})


def patch(s: Session, lid: str, data) -> dict:
    lg = _get(s, lid)
    sent = data.model_fields_set
    if "name" in sent and data.name:
        lg.name = data.name.strip()
    if "season" in sent:
        lg.season = (data.season or "").strip() or None
    if "description" in sent:
        lg.description = (data.description or "").strip() or None
    if "colleges" in sent and data.colleges is not None:
        lg.colleges = sorted(set(c.strip() for c in data.colleges if c.strip()))
    if "top_n" in sent and data.top_n:
        lg.top_n = data.top_n
    if "status" in sent and data.status:
        lg.status = data.status
    s.flush()
    return out(lg)


def attach(s: Session, lid: str, contest_id: str) -> dict:
    lg = _get(s, lid)
    c = s.get(Contest, contest_id)
    if not c:
        raise NotFound("Contest not found", code="contest_not_found")
    if c.college_id is not None:
        raise BadRequest("Only open contests (for every college) can be part of a league",
                         code="contest_not_open")
    if c.league_id and c.league_id != lg.id:
        raise Conflict("This contest is already in another league", code="contest_in_league")
    c.league_id = lg.id
    s.flush()
    return {"league_id": lg.id, "contest_id": c.id}


def detach(s: Session, lid: str, contest_id: str) -> dict:
    c = s.get(Contest, contest_id)
    if not c or c.league_id != lid:
        raise NotFound("Contest not in this league", code="contest_not_found")
    c.league_id = None
    s.flush()
    return {"league_id": lid, "contest_id": contest_id, "removed": True}


# ---------------------------------------------------------------- tables
def tables(s: Session, lg: League, contests: list[Contest]) -> dict:
    colleges: dict[str, dict] = {}
    students: dict[str, dict] = {}
    per_contest = []
    for c in contests:
        if _con.phase(c) == "upcoming":
            continue
        rows = [r for r in _con.standings(s, c) if r["submitted"] and r["college_id"] and allows(lg, r["college_id"])]
        by_college: dict[str, list[dict]] = {}
        for r in rows:   # rows come sorted best-first
            by_college.setdefault(r["college_id"], []).append(r)
            st = students.setdefault(r["user_id"], {"user_id": r["user_id"], "name": r["name"],
                                                     "college_id": r["college_id"], "total": 0.0,
                                                     "penalty": 0, "contests": 0, "best_rank": None})
            st["total"] = round(st["total"] + r["total"], 2)
            st["penalty"] += r["penalty"]
            st["contests"] += 1
            st["best_rank"] = r["rank"] if st["best_rank"] is None else min(st["best_rank"], r["rank"])
        scored = []
        for cid, rs in by_college.items():
            top = rs[:lg.top_n]
            scored.append({"college_id": cid, "score": round(sum(x["total"] for x in top), 2),
                           "penalty": sum(x["penalty"] for x in top), "students": len(rs)})
        scored.sort(key=lambda x: (-x["score"], x["penalty"]))
        for i, x in enumerate(scored):
            x["rank"] = i + 1
            x["points"] = POINTS[i] if i < len(POINTS) and x["score"] > 0 else 0
            col = colleges.setdefault(x["college_id"], {"college_id": x["college_id"], "points": 0, "score": 0.0,
                                                         "wins": 0, "contests": 0, "students": set()})
            col["points"] += x["points"]
            col["score"] = round(col["score"] + x["score"], 2)
            col["wins"] += 1 if i == 0 and x["score"] > 0 else 0
            col["contests"] += 1
            col["students"].update(r["user_id"] for r in by_college[x["college_id"]])
        per_contest.append({"contest_id": c.id, "title": c.title, "phase": _con.phase(c),
                            "colleges": scored[:10]})

    names = college_names(s, list(colleges) + [x["college_id"] for x in students.values()])
    ctable = sorted(colleges.values(), key=lambda x: (-x["points"], -x["score"], -x["wins"]))
    for i, x in enumerate(ctable):
        x["rank"] = i + 1
        x["students"] = len(x["students"])
        x["name"] = names.get(x["college_id"], x["college_id"])
    stable = sorted(students.values(), key=lambda x: (-x["total"], x["penalty"], x["name"]))
    for i, x in enumerate(stable):
        x["rank"] = i + 1
        x["college"] = names.get(x["college_id"], x["college_id"])
    for pc in per_contest:
        for x in pc["colleges"]:
            x["name"] = names.get(x["college_id"], x["college_id"])
    return {"colleges": ctable, "students": stable, "per_contest": per_contest}


# ---------------------------------------------------------------- reads
def _my_college(ident: Identity) -> str | None:
    if ident.has_role("student"):
        return (_asg.learner_slice(ident.user_id) or {}).get("college_id")
    return (ident.college_ids or [None])[0]


def list_leagues(s: Session, ident: Identity) -> list[dict]:
    q = select(League).order_by(League.created_at.desc())
    platform = ident.has_role(*PLATFORM)
    if not platform:
        q = q.where(League.status != "draft")
    mine = None if platform else _my_college(ident)
    rows = [lg for lg in s.execute(q.limit(100)).scalars()
            if platform or allows(lg, mine) or (not ident.has_role("student")
                                                and set(lg.colleges or []) & set(ident.college_ids or []))]
    out_rows = []
    for lg in rows:
        cs = _contests(s, lg.id, not platform)
        out_rows.append(out(lg, {"contests": len(cs),
                                 "live": sum(1 for c in cs if _con.phase(c) == "running"),
                                 "can_edit": platform}))
    return out_rows


def detail(s: Session, ident: Identity, lid: str) -> dict:
    lg = _get(s, lid)
    platform = ident.has_role(*PLATFORM)
    mine = _my_college(ident)
    if not platform:
        staff_ok = not ident.has_role("student") and (not lg.colleges or set(lg.colleges) & set(ident.college_ids or []))
        if lg.status == "draft" or not (allows(lg, mine) or staff_ok):
            raise NotFound("League not found", code="league_not_found")
    cs = _contests(s, lg.id, not platform)
    t = tables(s, lg, cs)
    me = next((x for x in t["students"] if x["user_id"] == ident.user_id), None)
    my_college = next((x for x in t["colleges"] if x["college_id"] == mine), None) if mine else None
    names = college_names(s, lg.colleges or [])
    return out(lg, {
        "contests": [_con.out(c) for c in cs],
        "college_table": t["colleges"], "student_table": t["students"][:200],
        "per_contest": t["per_contest"], "me": me, "my_college": my_college,
        "college_names": [{"id": c, "name": names.get(c, c)} for c in lg.colleges or []],
        "can_edit": platform, "points": POINTS})
