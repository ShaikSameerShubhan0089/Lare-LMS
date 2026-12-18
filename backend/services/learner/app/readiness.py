"""Placement readiness: one score per student from real activity, and a
company-wise view of who is eligible and who is ready.

Components (0-100 each) and weights:
  aptitude       20  aptitude ladder levels cleared (40 topics x 3 levels)
  coding         20  practice problems solved, weighted by difficulty (easy 1, medium 2,
                     hard 3; 40 points = 100), with contest rating counting a fifth once
                     the student has a rated contest
  academics      15  CGPA x 10
  projects       15  approved project and reports in team projects (WEM), graded project
                     assignments, and resume projects with a repository link
  communication  15  communication lab (last five attempts) and group discussions (last three)
  interview      15  mock interviews (last three)

A component without any activity counts as zero and is marked "no data yet":
readiness means evidence, so the student is told what to do to earn it.

Data lives in other schemas of the same database (assessment, coding, event,
institution) and is read with schema-qualified SQL in savepoints, as the
resume does: a missing table leaves that part empty instead of failing."""
from __future__ import annotations

import logging

from sqlalchemy import bindparam, select, text
from sqlalchemy.orm import Session

from .models import CommAttempt, CompanyPack, GdParticipant, GdSession, Learner, MockInterview, Project

log = logging.getLogger("lare-learner")

WEIGHTS = {"aptitude": 20, "coding": 20, "academics": 15, "projects": 15, "communication": 15, "interview": 15}
LABELS = {"aptitude": "Aptitude", "coding": "Coding", "academics": "Academics", "projects": "Projects",
          "communication": "Communication", "interview": "Mock interviews"}
NEXT = {
    "aptitude": ("Clear more levels on the Aptitude Ladder", "/lms/aptitude"),
    "coding": ("Solve practice problems, then try a contest", "/lms/practice"),
    "academics": ("Keep your CGPA up: use Exam Prep before semester exams", "/lms/exam-prep"),
    "projects": ("Finish a team project and get its reports approved, or add a project to your resume", "/lms/resume"),
    "communication": ("Practise in the Communication Lab or join a group discussion", "/lms/interview-prep?tab=comm"),
    "interview": ("Take an AI mock interview", "/lms/interview-prep"),
}
READY = 60
CHUNK = 500


def _rows(s: Session, label: str, sql: str, ids: list[str]) -> list:
    out = []
    for i in range(0, len(ids), CHUNK):
        part = ids[i:i + CHUNK]
        try:
            with s.begin_nested():
                stmt = text(sql).bindparams(bindparam("ids", expanding=True))
                out += s.execute(stmt, {"ids": part}).all()
        except Exception:  # noqa: BLE001 — optional source; see module docstring
            log.info("readiness: %s unavailable", label)
            return out
    return out


def _clamp(v: float) -> float:
    return round(max(0.0, min(100.0, v)), 1)


def compute_many(s: Session, people: list[Learner]) -> dict[str, dict]:
    """{user_id: {overall, components, next}} for learners that have an account."""
    people = [p for p in people if p.user_id]
    uids = [p.user_id for p in people]
    if not uids:
        return {}
    lids = {p.id: p.user_id for p in people}

    apt: dict[str, list] = {}
    for uid, lvl in _rows(s, "aptitude", "SELECT learner_id, unlocked_level FROM assessment.aptitude_progress "
                                         "WHERE learner_id IN :ids", uids):
        apt.setdefault(uid, []).append(int(lvl or 1))

    solved: dict[str, dict] = {}
    for uid, diff, best in _rows(s, "coding", (
            "SELECT cs.candidate_id, p.difficulty, MAX(CAST(x.cases_passed AS FLOAT) / x.total_cases) "
            "FROM coding.coding_sessions cs JOIN coding.coding_submissions x ON x.coding_session_id = cs.id "
            "JOIN coding.problems p ON p.id = cs.problem_id "
            "WHERE cs.kind = 'practice' AND x.total_cases > 0 AND cs.candidate_id IN :ids "
            "GROUP BY cs.candidate_id, p.id, p.difficulty"), uids):
        d = solved.setdefault(uid, {"pts": 0.0, "solved": 0, "tried": 0})
        w = {"medium": 2, "hard": 3}.get(diff or "easy", 1)
        d["tried"] += 1
        if (best or 0) >= 1:
            d["pts"] += w
            d["solved"] += 1
        elif (best or 0) >= 0.5:
            d["pts"] += w / 2
    rating = {uid: (r, n) for uid, r, n in _rows(s, "ratings", (
        "SELECT user_id, rating, contests FROM assessment.user_ratings WHERE user_id IN :ids"), uids)}

    proj: dict[str, dict] = {uid: {"pts": 0.0, "items": []} for uid in uids}

    def add(uid, pts, what):
        if uid in proj:
            proj[uid]["pts"] += pts
            proj[uid]["items"].append(what)
    for uid, title, marks, mx in _rows(s, "graded projects", (
            "SELECT x.learner_id, a.title, x.marks, a.max_marks FROM assessment.assignment_submissions x "
            "JOIN assessment.assignments a ON a.id = x.assignment_id "
            "WHERE x.status = 'graded' AND a.kind = 'project' AND x.learner_id IN :ids"), uids):
        add(uid, 20 * (float(marks or 0) / float(mx or 1)), f"Graded project: {title}")
    for uid, title in _rows(s, "team projects", (
            "SELECT st.user_id, p.title FROM event.students st "
            "JOIN event.team_members tm ON tm.student_id = st.id AND tm.left_at IS NULL "
            "JOIN event.projects p ON p.team_id = tm.team_id "
            "WHERE p.status = 'approved' AND st.user_id IN :ids"), uids):
        add(uid, 20, f"Approved team project: {title}")
    for uid, kind in _rows(s, "project reports", (
            "SELECT st.user_id, r.kind FROM event.students st "
            "JOIN event.team_members tm ON tm.student_id = st.id AND tm.left_at IS NULL "
            "JOIN event.project_reports r ON r.team_id = tm.team_id "
            "WHERE r.status = 'approved' AND st.user_id IN :ids"), uids):
        add(uid, 25 if kind == "final_report" else 10, f"Approved {kind.replace('_', ' ')}")
    for lid, title in s.execute(select(Project.learner_id, Project.title).where(
            Project.learner_id.in_(list(lids)), Project.repo_url.is_not(None), Project.repo_url != "")).all():
        add(lids[lid], 10, f"Resume project: {title}")

    comm: dict[str, list] = {}
    for uid, score in s.execute(select(CommAttempt.user_id, CommAttempt.overall).where(
            CommAttempt.user_id.in_(uids)).order_by(CommAttempt.created_at.desc())).all():
        if len(comm.setdefault(uid, [])) < 5:
            comm[uid].append(score)
    gd: dict[str, list] = {}
    for uid, total in s.execute(select(GdParticipant.user_id, GdParticipant.total).join(
            GdSession, GdSession.id == GdParticipant.session_id).where(
            GdParticipant.user_id.in_(uids), GdSession.status == "done", GdParticipant.total.is_not(None))
            .order_by(GdSession.starts_at.desc())).all():
        if len(gd.setdefault(uid, [])) < 3:
            gd[uid].append(total)
    mock: dict[str, list] = {}
    for uid, score in s.execute(select(MockInterview.user_id, MockInterview.overall).where(
            MockInterview.user_id.in_(uids), MockInterview.status == "done")
            .order_by(MockInterview.finished_at.desc())).all():
        if len(mock.setdefault(uid, [])) < 3:
            mock[uid].append(score or 0)

    out = {}
    for p in people:
        uid = p.user_id
        c: dict[str, dict] = {}
        levels = apt.get(uid, [])
        cleared = sum(max(0, min(3, lv - 1)) for lv in levels)
        c["aptitude"] = {"score": _clamp(100 * cleared / 120), "has_data": bool(levels),
                         "detail": f"{cleared} of 120 levels cleared"}
        cd = solved.get(uid)
        r, n = rating.get(uid, (None, 0))
        practice = _clamp(100 * (cd["pts"] if cd else 0) / 40)
        if n:
            contest = _clamp(100 * ((r or 1200) - 1100) / 600)
            score = _clamp(practice * 0.8 + contest * 0.2)
        else:
            score = practice
        c["coding"] = {"score": score, "has_data": bool(cd) or bool(n),
                       "detail": (f"{cd['solved'] if cd else 0} problems solved"
                                  + (f", contest rating {r}" if n else ""))}
        c["academics"] = {"score": _clamp((p.cgpa or 0) * 10), "has_data": p.cgpa is not None,
                          "detail": f"CGPA {p.cgpa}" if p.cgpa is not None else "CGPA not recorded"}
        pj = proj.get(uid, {"pts": 0, "items": []})
        c["projects"] = {"score": _clamp(pj["pts"]), "has_data": bool(pj["items"]),
                         "detail": "; ".join(pj["items"][:4]) or "No projects yet"}
        cm, g = comm.get(uid, []), gd.get(uid, [])
        parts = [(sum(cm) / len(cm), 0.6)] if cm else []
        if g:
            parts.append((sum(g) / len(g), 0.4))
        c["communication"] = {"score": _clamp(sum(v * w for v, w in parts) / sum(w for _, w in parts)) if parts else 0.0,
                              "has_data": bool(parts),
                              "detail": f"{len(cm)} lab exercises, {len(g)} group discussions"}
        mk = mock.get(uid, [])
        c["interview"] = {"score": _clamp(sum(mk) / len(mk)) if mk else 0.0, "has_data": bool(mk),
                          "detail": f"Last {len(mk)} mock interviews" if mk else "No mock interviews yet"}
        for k in c:
            c[k]["label"], c[k]["weight"] = LABELS[k], WEIGHTS[k]
        overall = round(sum(c[k]["score"] * WEIGHTS[k] for k in WEIGHTS) / 100, 1)
        weakest = sorted(WEIGHTS, key=lambda k: (c[k]["has_data"], c[k]["score"]))[:3]
        out[uid] = {"overall": overall, "ready": overall >= READY, "components": c,
                    "next": [{"key": k, "text": NEXT[k][0], "link": NEXT[k][1]} for k in weakest
                             if c[k]["score"] < 75]}
    return out


def branch_codes(s: Session, people: list[Learner]) -> dict[str, str]:
    ids = sorted({p.branch_id for p in people if p.branch_id})
    return {bid: code for bid, code in _rows(s, "branches", "SELECT id, code FROM institution.branches "
                                                         "WHERE id IN :ids", ids)} if ids else {}


def against(pack: CompanyPack, lr: Learner, branch_code: str | None, r: dict) -> dict:
    """Is this student eligible for the company, and do they meet its readiness bar?"""
    why = []
    if pack.min_cgpa is not None and (lr.cgpa is None or lr.cgpa < pack.min_cgpa):
        why.append(f"CGPA {lr.cgpa if lr.cgpa is not None else 'not recorded'} is below {pack.min_cgpa}")
    if pack.branches and (branch_code or "").upper() not in {b.upper() for b in pack.branches}:
        why.append(f"Branch {branch_code or 'unknown'} is not in {', '.join(pack.branches)}")
    gaps = []
    th = pack.thresholds or {}
    if th.get("overall") and r["overall"] < th["overall"]:
        gaps.append({"key": "overall", "label": "Overall", "need": th["overall"], "have": r["overall"]})
    for k in WEIGHTS:
        need = th.get(k)
        if need and r["components"][k]["score"] < need:
            gaps.append({"key": k, "label": LABELS[k], "need": need, "have": r["components"][k]["score"]})
    return {"eligible": not why, "not_eligible_because": why, "ready": not why and not gaps, "gaps": gaps}


def mine(s: Session, user_id: str) -> dict:
    lr = s.execute(select(Learner).where(Learner.user_id == user_id)).scalars().first()
    if not lr:
        from lare_common.errors import NotFound
        raise NotFound("No learner profile for this account", code="learner_not_found")
    r = compute_many(s, [lr])[user_id]
    code = branch_codes(s, [lr]).get(lr.branch_id or "")
    packs = s.execute(select(CompanyPack).where(CompanyPack.status == "published").order_by(CompanyPack.name)).scalars()
    companies = [{"pack_id": p.id, "name": p.name, "package": p.package, **against(p, lr, code, r)}
                 for p in packs if not p.college_id or p.college_id == lr.college_id]
    return {**r, "companies": companies, "weights": WEIGHTS, "ready_at": READY}


def board(s: Session, scope, college_id: str | None, year_no: int | None, pack_id: str | None,
          q: str | None) -> dict:
    """Staff view: every student in scope with their readiness, optionally against one company."""
    stmt = select(Learner).where(Learner.status == "active")
    if college_id:
        stmt = stmt.where(Learner.college_id == college_id)
    if year_no:
        stmt = stmt.where(Learner.year_no == year_no)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where((Learner.full_name.ilike(like)) | (Learner.roll_no.ilike(like)))
    if scope is not None:
        stmt = scope.apply(stmt, college_col=Learner.college_id, branch_col=Learner.branch_id,
                           cohort_col=Learner.cohort_id, user_col=Learner.user_id)
    people = s.execute(stmt.order_by(Learner.roll_no).limit(2000)).scalars().all()
    res = compute_many(s, list(people))
    pack = s.get(CompanyPack, pack_id) if pack_id else None
    codes = branch_codes(s, list(people)) if pack else {}
    rows = []
    for p in people:
        r = res.get(p.user_id)
        if not r:
            continue
        row = {"learner_id": p.id, "user_id": p.user_id, "name": p.full_name, "roll_no": p.roll_no,
               "year_no": p.year_no, "cgpa": p.cgpa, "overall": r["overall"], "ready": r["ready"],
               "components": {k: v["score"] for k, v in r["components"].items()},
               "no_data": [k for k, v in r["components"].items() if not v["has_data"]]}
        if pack:
            row["company"] = against(pack, p, codes.get(p.branch_id or ""), r)
        rows.append(row)
    rows.sort(key=lambda x: -x["overall"])
    n = len(rows) or 1
    summary = {"students": len(rows), "ready": sum(1 for x in rows if x["ready"]),
               "average": round(sum(x["overall"] for x in rows) / n, 1),
               "components": {k: round(sum(x["components"][k] for x in rows) / n, 1) for k in WEIGHTS}}
    if pack:
        summary["eligible"] = sum(1 for x in rows if x["company"]["eligible"])
        summary["company_ready"] = sum(1 for x in rows if x["company"]["ready"])
        summary["pack"] = {"id": pack.id, "name": pack.name}
    return {"summary": summary, "rows": rows, "labels": LABELS, "weights": WEIGHTS}
