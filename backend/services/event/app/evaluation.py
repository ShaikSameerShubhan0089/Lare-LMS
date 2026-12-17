"""Evaluation (FR-EVAL, BR-12). Final marks = sum of rubric criteria; judges'
marks are averaged; a moderated mark replaces the average; quiz marks are
individual, the rest are team marks."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import clients, messaging
from .core import (
    Ctx, active_team_of, audit, conflict, get_team, iso, need_reason, now, settings_of, state_idx,
    student_name, team_members,
)
from .models import (
    Charter, EventRole, JudgeAssignment, Moderation, QuizAttempt, RubricCriterion, Score, Student,
    Team, TrackerEntry,
)
from .setup import rubric


def _criteria(s: Session, event_id: str) -> list[RubricCriterion]:
    return list(s.execute(select(RubricCriterion).where(RubricCriterion.event_id == event_id)
                          .order_by(RubricCriterion.sort_order)).scalars())


# ---------------------------------------------------------------- judges
def assign_judge(s: Session, c: Ctx, data) -> dict:
    c.require("admin")
    if not s.execute(select(EventRole.id).where(EventRole.event_id == c.event.id,
                                                EventRole.user_id == data.judge_user_id,
                                                EventRole.role == "judge")).first():
        raise BadRequest("Give that person the Judge role first", code="NOT_A_JUDGE")
    current = {a.team_id: a for a in s.execute(select(JudgeAssignment).where(
        JudgeAssignment.event_id == c.event.id, JudgeAssignment.judge_user_id == data.judge_user_id)).scalars()}
    want = set(data.team_ids)
    for tid in want - set(current):
        t = get_team(s, tid)
        if t.event_id != c.event.id:
            raise BadRequest("Team is not in this event", code="BAD_TEAM")
        s.add(JudgeAssignment(event_id=c.event.id, judge_user_id=data.judge_user_id, team_id=tid))
    for tid in set(current) - want:
        s.delete(current[tid])
    audit(s, c.user_id, c.event.id, "judge_assignment", data.judge_user_id, "set",
          {"teams": sorted(current)}, {"teams": sorted(want)})
    messaging.notify(s, data.judge_user_id, c.event.id, f"You have {len(want)} team(s) to judge", None,
                     f"/wem/events/{c.event.id}/manage?tab=judging")
    return {"judge_user_id": data.judge_user_id, "team_ids": sorted(want)}


def assignments(s: Session, c: Ctx) -> list[dict]:
    c.require("admin", "event_coordinator", "hod")
    out: dict[str, dict] = {}
    for a in s.execute(select(JudgeAssignment).where(JudgeAssignment.event_id == c.event.id)).scalars():
        t = s.get(Team, a.team_id)
        d = out.setdefault(a.judge_user_id, {"judge_user_id": a.judge_user_id, "teams": []})
        d["teams"].append({"team_id": a.team_id, "team_code": t.code if t else None})
    from .core import user_label
    for v in out.values():
        v["judge_name"] = user_label(s, c.event.id, v["judge_user_id"])
    return list(out.values())


def my_judging(s: Session, c: Ctx) -> dict:
    c.require("judge", "admin")
    window = c.event.state == "judging"
    teams = []
    if window or c.is_admin:
        ids = [a.team_id for a in s.execute(select(JudgeAssignment).where(
            JudgeAssignment.event_id == c.event.id, JudgeAssignment.judge_user_id == c.user_id)).scalars()]
        from .workspace import judged_submission, submission_out
        from .projects import project_out
        from .models import Project
        for tid in ids:
            t = s.get(Team, tid)
            if not t or t.status == "dissolved":
                continue
            mine = {(x.criterion_id, x.student_id): x for x in s.execute(select(Score).where(
                Score.team_id == tid, Score.judge_user_id == c.user_id)).scalars()}
            sub = judged_submission(s, c, tid)
            p = s.execute(select(Project).where(Project.team_id == tid)).scalar_one_or_none()
            teams.append({"team_id": tid, "team_code": t.code, "name": t.name,
                          "members": [{"student_id": m.student_id, "name": student_name(s.get(Student, m.student_id))}
                                      for m in team_members(s, tid)],
                          "project": project_out(s, p, t) if p else None,
                          "submission": submission_out(sub) if sub else None,
                          "my_scores": [{"criterion_id": k[0], "student_id": k[1] or None, "marks": v.marks,
                                         "comment": v.comment} for k, v in mine.items()]})
    return {"window_open": window, "rubric": [r for r in rubric(s, c.event.id) if r["key"] != "quiz"],
            "teams": teams}


def score(s: Session, c: Ctx, team_id: str, data) -> dict:
    """FR-EVAL-2: each judge scores each criterion with a comment; only assigned teams."""
    t = get_team(s, team_id)
    is_assigned = s.execute(select(JudgeAssignment.id).where(
        JudgeAssignment.team_id == t.id, JudgeAssignment.judge_user_id == c.user_id)).first()
    if not ("judge" in c.roles and is_assigned):
        raise Forbidden("You are not assigned to judge this team", code="NOT_ASSIGNED_JUDGE")
    if c.event.state != "judging":
        raise conflict("JUDGING_CLOSED", "Scoring is open only during judging")
    crit = {cr.id: cr for cr in _criteria(s, c.event.id)}
    members = {m.student_id for m in team_members(s, t.id)}
    saved = []
    for it in data.scores:
        cr = crit.get(it.criterion_id)
        if not cr:
            raise BadRequest("Unknown criterion", code="BAD_CRITERION")
        if cr.key == "quiz":
            raise BadRequest("Quiz marks come from the quiz", code="QUIZ_IS_AUTOMATIC")
        if it.marks > cr.max_marks:
            raise BadRequest(f"{cr.name}: at most {cr.max_marks:g} marks", code="MARKS_TOO_HIGH")
        sid = ""
        if cr.scope == "individual":
            if not it.student_id or it.student_id not in members:
                raise BadRequest(f"{cr.name} is marked per student", code="STUDENT_REQUIRED")
            sid = it.student_id
        row = s.execute(select(Score).where(Score.criterion_id == cr.id, Score.team_id == t.id,
                                            Score.student_id == sid, Score.judge_user_id == c.user_id)
                        ).scalar_one_or_none()
        before = {"marks": row.marks} if row else None
        if not row:
            row = Score(event_id=c.event.id, criterion_id=cr.id, team_id=t.id, student_id=sid,
                        judge_user_id=c.user_id, marks=it.marks, source="judge")
            s.add(row)
        row.marks, row.comment = it.marks, it.comment
        s.flush()
        audit(s, c.user_id, c.event.id, "score", row.id, "set", before,
              {"marks": it.marks, "criterion": cr.name, "team": t.code, "student_id": sid or None})
        saved.append({"criterion_id": cr.id, "marks": row.marks})
    return {"team_id": t.id, "saved": saved}


def moderate(s: Session, c: Ctx, data) -> dict:
    """FR-EVAL-3: the admin may set the final mark for a criterion, with a reason."""
    c.require("admin")
    reason = need_reason(data.reason)
    cr = s.get(RubricCriterion, data.criterion_id)
    if not cr or cr.event_id != c.event.id:
        raise NotFound("Criterion not found", code="BAD_CRITERION")
    if data.marks > cr.max_marks:
        raise BadRequest(f"At most {cr.max_marks:g} marks", code="MARKS_TOO_HIGH")
    sid = data.student_id or ""
    row = s.execute(select(Moderation).where(Moderation.criterion_id == cr.id, Moderation.team_id == data.team_id,
                                             Moderation.student_id == sid)).scalar_one_or_none()
    before_avg = results(s, c.event, include_unpublished=True)["team_lookup"].get(data.team_id, {})
    before = {"marks": row.marks if row else None, "computed": before_avg.get("criteria", {}).get(cr.id)}
    if not row:
        row = Moderation(event_id=c.event.id, criterion_id=cr.id, team_id=data.team_id, student_id=sid,
                         marks=data.marks, reason=reason, by_user=c.user_id)
        s.add(row)
    row.marks, row.reason, row.by_user = data.marks, reason, c.user_id
    s.flush()
    audit(s, c.user_id, c.event.id, "score", data.team_id, "moderate", before,
          {"marks": data.marks, "criterion": cr.name, "student_id": sid or None}, reason)
    return {"criterion_id": cr.id, "team_id": data.team_id, "marks": data.marks}


def fill_process(s: Session, c: Ctx) -> dict:
    """FR-EVAL-4: process marks = half for a complete charter, half for the share
    of days with a tracker update."""
    c.require("admin")
    cr = next((x for x in _criteria(s, c.event.id) if x.key == "process"), None)
    if not cr:
        raise conflict("NO_PROCESS_CRITERION", "The rubric has no 'process' criterion")
    days = (min(date.today(), date.fromisoformat(c.event.end_date)) - date.fromisoformat(c.event.start_date)).days + 1
    days = max(1, days)
    n = 0
    for t in s.execute(select(Team).where(Team.event_id == c.event.id, Team.status != "dissolved",
                                          Team.deleted_at.is_(None))).scalars():
        ch = s.execute(select(Charter).where(Charter.team_id == t.id)).scalar_one_or_none()
        updated = s.execute(select(TrackerEntry).where(TrackerEntry.team_id == t.id,
                                                       TrackerEntry.status != "not_started")).scalars().all()
        ratio = 0.5 * (1 if ch and ch.status == "complete" else 0) + 0.5 * min(1.0, len(updated) / days)
        marks = round(cr.max_marks * ratio, 2)
        row = s.execute(select(Score).where(Score.criterion_id == cr.id, Score.team_id == t.id,
                                            Score.student_id == "", Score.judge_user_id == "system:process")
                        ).scalar_one_or_none()
        if not row:
            row = Score(event_id=c.event.id, criterion_id=cr.id, team_id=t.id, student_id="",
                        judge_user_id="system:process", marks=marks, source="auto")
            s.add(row)
        row.marks = marks
        row.comment = f"charter {'complete' if ch and ch.status == 'complete' else 'incomplete'}; " \
                      f"tracker updated {len(updated)}/{days} days"
        n += 1
    audit(s, c.user_id, c.event.id, "score", c.event.id, "auto_process", None, {"teams": n})
    return {"teams": n}


# ---------------------------------------------------------------- quiz (FR-EVAL-1)
def _quiz_open(c: Ctx) -> bool:
    return c.event.state == "judging" or bool(settings_of(c.event).get("quiz_open"))


def quiz_status(s: Session, c: Ctx) -> dict:
    st = c.require_student()
    qa = s.execute(select(QuizAttempt).where(QuizAttempt.event_id == c.event.id,
                                             QuizAttempt.student_id == st.id)).scalar_one_or_none()
    return {"configured": bool(c.event.quiz_assessment_id), "open": _quiz_open(c),
            "attempt": {"submitted": bool(qa and qa.submitted_at), "percentage": qa.percentage if qa else None}
            if qa else None}


def quiz_start(s: Session, c: Ctx) -> dict:
    st = c.require_student()
    if not c.event.quiz_assessment_id:
        raise conflict("NO_QUIZ", "This event has no quiz")
    if not _quiz_open(c):
        raise conflict("QUIZ_CLOSED", "The quiz is not open")
    qa = s.execute(select(QuizAttempt).where(QuizAttempt.event_id == c.event.id,
                                             QuizAttempt.student_id == st.id)).scalar_one_or_none()
    if qa and qa.submitted_at:
        raise conflict("QUIZ_DONE", "You have already taken the quiz")
    out = clients.quiz_start(c.event.quiz_assessment_id, c.user_id)
    if not out.get("attempt_id"):
        raise conflict("QUIZ_UNAVAILABLE", "The quiz could not be started")
    if not qa:
        s.add(QuizAttempt(event_id=c.event.id, student_id=st.id, attempt_id=out["attempt_id"]))
    else:
        qa.attempt_id = out["attempt_id"]
    return out


def quiz_submit(s: Session, c: Ctx, answers: dict) -> dict:
    st = c.require_student()
    qa = s.execute(select(QuizAttempt).where(QuizAttempt.event_id == c.event.id,
                                             QuizAttempt.student_id == st.id)).scalar_one_or_none()
    if not qa:
        raise conflict("QUIZ_NOT_STARTED", "Start the quiz first")
    if qa.submitted_at:
        raise conflict("QUIZ_DONE", "You have already taken the quiz")
    res = clients.quiz_submit(qa.attempt_id, c.user_id, answers or {})
    qa.percentage = float(res.get("percentage") or 0)
    qa.submitted_at = now()
    record_quiz(s, c, st, qa.percentage)
    return {"percentage": qa.percentage}


def record_quiz(s: Session, c: Ctx, st: Student, pct: float) -> None:
    cr = next((x for x in _criteria(s, c.event.id) if x.key == "quiz"), None)
    if not cr:
        return
    t = active_team_of(s, c.event.id, st.id)
    marks = round(cr.max_marks * max(0.0, min(100.0, pct)) / 100.0, 2)
    row = s.execute(select(Score).where(Score.criterion_id == cr.id, Score.student_id == st.id,
                                        Score.judge_user_id == "system:quiz")).scalar_one_or_none()
    if not row:
        row = Score(event_id=c.event.id, criterion_id=cr.id, team_id=t.id if t else "", student_id=st.id,
                    judge_user_id="system:quiz", marks=marks, source="quiz")
        s.add(row)
    row.marks = marks


# ---------------------------------------------------------------- results
def results(s: Session, ev, include_unpublished: bool = False) -> dict:
    crit = _criteria(s, ev.id)
    by = {cr.id: cr for cr in crit}
    scores = list(s.execute(select(Score).where(Score.event_id == ev.id)).scalars())
    mods = {(m.criterion_id, m.team_id, m.student_id): m.marks
            for m in s.execute(select(Moderation).where(Moderation.event_id == ev.id)).scalars()}
    teams = list(s.execute(select(Team).where(Team.event_id == ev.id, Team.status != "dissolved",
                                              Team.deleted_at.is_(None)).order_by(Team.seq)).scalars())

    def value(cid: str, team_id: str, student_id: str = "") -> tuple[float | None, int]:
        m = mods.get((cid, team_id, student_id))
        if m is not None:
            return m, -1
        if by[cid].key == "quiz":
            q = [x.marks for x in scores if x.criterion_id == cid and x.student_id == student_id]
            return (q[0] if q else None), len(q)
        judged = [x.marks for x in scores if x.criterion_id == cid and x.team_id == team_id
                  and x.student_id == student_id and x.source == "judge"]
        if judged:
            return round(sum(judged) / len(judged), 2), len(judged)
        auto = [x.marks for x in scores if x.criterion_id == cid and x.team_id == team_id
                and x.student_id == student_id and x.source == "auto"]
        return (auto[0] if auto else None), 0

    board, lookup, students = [], {}, []
    for t in teams:
        crit_vals = {}
        team_total = 0.0
        missing = []
        for cr in crit:
            if cr.scope != "team":
                continue
            v, n = value(cr.id, t.id)
            crit_vals[cr.id] = v
            if v is None:
                missing.append(cr.name)
            team_total += v or 0
        members = []
        for m in team_members(s, t.id):
            st = s.get(Student, m.student_id)
            ind = {}
            ind_total = 0.0
            for cr in crit:
                if cr.scope == "individual":
                    v, _ = value(cr.id, t.id, m.student_id)
                    ind[cr.id] = v
                    ind_total += v or 0
            members.append({"student_id": m.student_id, "name": student_name(st), "roll_no": st.roll_no,
                            "individual": ind, "total": round(team_total + ind_total, 2)})
            students.append({"student_id": m.student_id, "name": student_name(st), "roll_no": st.roll_no,
                             "team_code": t.code, "team_marks": round(team_total, 2),
                             "individual": ind, "total": round(team_total + ind_total, 2)})
        avg_ind = (sum(x["total"] for x in members) / len(members) - team_total) if members else 0
        row = {"team_id": t.id, "team_code": t.code, "name": t.name, "criteria": crit_vals,
               "team_total": round(team_total, 2), "avg_individual": round(avg_ind, 2),
               "rank_score": round(team_total + avg_ind, 2), "members": members, "missing": missing}
        board.append(row)
        lookup[t.id] = row
    board.sort(key=lambda r: -r["rank_score"])
    for i, r in enumerate(board, start=1):
        r["rank"] = i
    max_total = sum(cr.max_marks for cr in crit)
    return {"rubric": [{"id": cr.id, "name": cr.name, "max_marks": cr.max_marks, "scope": cr.scope,
                        "key": cr.key} for cr in crit],
            "max_total": max_total, "leaderboard": board, "students": students, "team_lookup": lookup,
            "published": ev.results_published_at is not None,
            "published_at": iso(ev.results_published_at)}


def leaderboard(s: Session, c: Ctx) -> dict:
    staff_view = c.has("admin", "hod", "event_coordinator")
    if not staff_view and not c.event.results_published_at:
        raise conflict("RESULTS_NOT_PUBLISHED", "Results are not published yet")
    if not staff_view and not (c.is_student or c.is_staff):
        raise Forbidden("Not permitted", code="FORBIDDEN_ROLE")
    r = results(s, c.event)
    r.pop("team_lookup", None)
    if not staff_view:
        r.pop("students", None)   # each student sees their own marks via my_marks
    return r


def my_marks(s: Session, c: Ctx) -> dict:
    st = c.require_student()
    if not c.event.results_published_at:
        raise conflict("RESULTS_NOT_PUBLISHED", "Results are not published yet")
    r = results(s, c.event)
    mine = next((x for x in r["students"] if x["student_id"] == st.id), None)
    t = active_team_of(s, c.event.id, st.id)
    team = r["team_lookup"].get(t.id) if t else None
    return {"rubric": r["rubric"], "max_total": r["max_total"], "me": mine,
            "team": {k: team[k] for k in ("team_code", "criteria", "team_total", "rank")} if team else None}


def publish(s: Session, c: Ctx, force: bool = False) -> dict:
    """FR-EVAL-5: the admin publishes; never automatic."""
    c.require("admin")
    if state_idx(c.event.state) < state_idx("judging"):
        raise conflict("NOT_JUDGED", "Publish results after judging")
    r = results(s, c.event)
    missing = [{"team_code": x["team_code"], "missing": x["missing"]} for x in r["leaderboard"] if x["missing"]]
    if missing and not force:
        raise conflict("SCORES_MISSING", "Some teams have criteria with no marks", {"missing": missing})
    c.event.results_published_at = now()
    if state_idx(c.event.state) < state_idx("results_published"):
        c.event.state = "results_published"
    audit(s, c.user_id, c.event.id, "results", c.event.id, "publish", None,
          {"teams": len(r["leaderboard"]), "missing": missing})
    from .messaging import system_dm
    users = [st.user_id for st in s.execute(select(Student).where(
        Student.id.in_([x["student_id"] for x in r["students"]]))).scalars() if st.user_id]
    system_dm(s, c.event, users, "Results are published. Open the event to see your marks.",
              sender=c.event.name)
    return {"published_at": iso(c.event.results_published_at), "teams": len(r["leaderboard"])}
