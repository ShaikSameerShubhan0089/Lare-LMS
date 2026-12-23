"""Offline programs run on campus: planner, trainer tools, feedback, impact report.

A CRT, FDP, SDP or workshop is an event. This module adds what a trainer and the
LARE program manager need around it:

* planner: rooms, batches and trainers per session, clash checks, and publishing
  the schedule to students (each student sees only their batch);
* trainer tools: material links and quick polls per session, from a phone;
* session feedback: students who attended rate the session and the trainer once;
  a rating of 2 or below alerts the event admins and the program managers;
* impact report: attendance, pre/post improvement, certificates and feedback, as
  JSON for the page and as a workbook for college management.
"""
from __future__ import annotations

import re
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound
from lare_common.exports import to_xlsx_book

from . import crt_tests
from .core import Ctx, audit, conflict, iso, now, aware, rules_of, settings_of, student_name, user_label
from .messaging import notify
from .models import (
    Attendance, Certificate, Enrollment, EventRole, EventSession, PollVote, SessionFeedback,
    SessionMaterial, SessionPoll, Student,
)
from .setup import session_out

PLANNERS = ("admin", "event_coordinator")
LOW_RATING = 2
MAX_BATCHES = 20
_URL = re.compile(r"^https?://[^\s]{3,}$", re.I)


# ---------------------------------------------------------------- helpers
def _session(s: Session, c: Ctx, sid: str) -> EventSession:
    se = s.get(EventSession, sid)
    if not se or se.event_id != c.event.id:
        raise NotFound("Session not found", code="SESSION_NOT_FOUND")
    return se


def _can_run(c: Ctx, se: EventSession) -> bool:
    return c.has(*PLANNERS) or c.is_super or (c.has("trainer") and se.trainer_id == c.user_id)


def _need_run(c: Ctx, se: EventSession) -> None:
    if not _can_run(c, se):
        raise Forbidden("Only this session's trainer or the event admin can do this", code="FORBIDDEN_ROLE")


def _enrolled(s: Session, c: Ctx) -> list[tuple[Enrollment, Student]]:
    return list(s.execute(select(Enrollment, Student).join(Student, Student.id == Enrollment.student_id).where(
        Enrollment.event_id == c.event.id, Enrollment.status != "removed")).all())


def _for_batch(se: EventSession, batch: str | None) -> bool:
    return not se.batch or se.batch == batch


def _overlaps(a: EventSession, b: EventSession) -> bool:
    return aware(a.starts_at) < aware(b.ends_at) and aware(b.starts_at) < aware(a.ends_at)


def clashes(rows: list[EventSession]) -> list[dict]:
    """Two live sessions at the same time with the same trainer, the same room, or
    a batch that would have to be in both."""
    live = [x for x in rows if x.status != "cancelled"]
    out = []
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if not _overlaps(a, b):
                continue
            if a.trainer_id and a.trainer_id == b.trainer_id:
                out.append({"kind": "trainer", "sessions": [a.id, b.id], "detail": "Same trainer"})
            if a.room and b.room and a.room.strip().lower() == b.room.strip().lower():
                out.append({"kind": "room", "sessions": [a.id, b.id], "detail": f"Room {a.room}"})
            if not a.batch or not b.batch or a.batch == b.batch:
                label = a.batch or b.batch or "all students"
                out.append({"kind": "batch", "sessions": [a.id, b.id], "detail": f"Batch {label}"})
    return out


# ---------------------------------------------------------------- planner
def plan(s: Session, c: Ctx) -> dict:
    if not (c.is_staff or c.is_super):
        raise Forbidden("Only event staff can see the planner", code="FORBIDDEN_ROLE")
    rows = list(s.execute(select(EventSession).where(EventSession.event_id == c.event.id)
                          .order_by(EventSession.starts_at)).scalars())
    trainers = [{"user_id": r.user_id, "name": r.display_name or user_label(s, c.event.id, r.user_id)}
                for r in s.execute(select(EventRole).where(EventRole.event_id == c.event.id,
                                                           EventRole.role == "trainer")).scalars()]
    names = {t["user_id"]: t["name"] for t in trainers}
    counts: dict[str, int] = defaultdict(int)
    for en, _st in _enrolled(s, c):
        counts[en.batch or ""] += 1
    batches = [{"name": b, "students": counts.get(b, 0)} for b in settings_of(c.event).get("batches") or []]
    return {
        "published": bool(settings_of(c.event).get("schedule_published")),
        "sessions": [{**session_out(x), "trainer_name": names.get(x.trainer_id) if x.trainer_id else None}
                     for x in rows],
        "trainers": trainers, "batches": batches, "unbatched": counts.get("", 0),
        "clashes": clashes(rows), "can_edit": c.has(*PLANNERS) or c.is_super,
    }


def _need_planner(c: Ctx) -> None:
    if not (c.has(*PLANNERS) or c.is_super):
        raise Forbidden("Only the event admin or coordinator can plan sessions", code="FORBIDDEN_ROLE")


def set_session(s: Session, c: Ctx, sid: str, data) -> dict:
    _need_planner(c)
    se = _session(s, c, sid)
    sent = data.model_fields_set
    if "room" in sent:
        se.room = (data.room or "").strip()[:128] or None
    if "batch" in sent:
        b = (data.batch or "").strip() or None
        if b and b not in (settings_of(c.event).get("batches") or []):
            raise BadRequest("Add the batch before assigning sessions to it", code="UNKNOWN_BATCH")
        se.batch = b
    if "trainer_id" in sent:
        tid = data.trainer_id or None
        if tid and not s.execute(select(EventRole.id).where(
                EventRole.event_id == c.event.id, EventRole.user_id == tid, EventRole.role == "trainer")).first():
            raise BadRequest("That person is not a trainer of this event", code="NOT_TRAINER")
        se.trainer_id = tid
    s.flush()
    audit(s, c.user_id, c.event.id, "session", se.id, "plan", None,
          {"room": se.room, "batch": se.batch, "trainer_id": se.trainer_id})
    return session_out(se)


def set_batches(s: Session, c: Ctx, data) -> dict:
    """Name the batches and either split students evenly by roll number or move
    named students into a batch."""
    _need_planner(c)
    names = []
    for n in data.names or []:
        n = n.strip()[:64]
        if n and n not in names:
            names.append(n)
    if len(names) > MAX_BATCHES:
        raise BadRequest(f"At most {MAX_BATCHES} batches", code="TOO_MANY_BATCHES")
    settings = dict(settings_of(c.event))
    settings["batches"] = names
    c.event.settings = settings
    rows = _enrolled(s, c)
    if data.split and names:
        ordered = sorted(rows, key=lambda r: ((r[1].branch or ""), r[1].roll_no or ""))
        per = -(-len(ordered) // len(names))
        for i, (en, _st) in enumerate(ordered):
            en.batch = names[min(i // max(per, 1), len(names) - 1)]
    for sid, b in (data.assign or {}).items():
        if b and b not in names:
            raise BadRequest(f"Unknown batch {b}", code="UNKNOWN_BATCH")
        for en, st in rows:
            if st.id == sid:
                en.batch = b or None
    for en, _st in rows:
        if en.batch and en.batch not in names:
            en.batch = None
    for se in s.execute(select(EventSession).where(EventSession.event_id == c.event.id)).scalars():
        if se.batch and se.batch not in names:
            se.batch = None
    s.flush()
    audit(s, c.user_id, c.event.id, "event", c.event.id, "batches", None, {"names": names})
    return plan(s, c)


def batch_roster(s: Session, c: Ctx) -> list[dict]:
    _need_planner(c)
    return [{"student_id": st.id, "roll_no": st.roll_no, "name": student_name(st), "branch": st.branch,
             "batch": en.batch} for en, st in sorted(_enrolled(s, c), key=lambda r: r[1].roll_no or "")]


def publish(s: Session, c: Ctx, published: bool) -> dict:
    _need_planner(c)
    rows = list(s.execute(select(EventSession).where(EventSession.event_id == c.event.id)).scalars())
    if published and not rows:
        raise conflict("NO_SESSIONS", "Add sessions before publishing the schedule")
    if published:
        hard = [x for x in clashes(rows) if x["kind"] in ("trainer", "room")]
        if hard:
            raise conflict("SCHEDULE_CLASH", "Fix the trainer and room clashes first", {"clashes": hard})
    settings = dict(settings_of(c.event))
    was = bool(settings.get("schedule_published"))
    settings["schedule_published"] = bool(published)
    c.event.settings = settings
    if published and not was:
        for en, st in _enrolled(s, c):
            if st.user_id and en.status in ("claimed", "active"):
                notify(s, st.user_id, c.event.id, f"Schedule published: {c.event.name}",
                       "Your session timings, rooms and trainers are ready.", f"/wem/events/{c.event.id}",
                       kind="schedule")
    audit(s, c.user_id, c.event.id, "event", c.event.id, "publish_schedule", None, {"published": published})
    return {"published": bool(published)}


# ---------------------------------------------------------------- student view
def my_schedule(s: Session, c: Ctx) -> dict:
    st = c.require_student()
    if not settings_of(c.event).get("schedule_published"):
        return {"published": False, "batch": c.enrollment.batch, "sessions": []}
    rows = [x for x in s.execute(select(EventSession).where(EventSession.event_id == c.event.id)
                                 .order_by(EventSession.starts_at)).scalars()
            if _for_batch(x, c.enrollment.batch)]
    ids = [x.id for x in rows]
    mats: dict[str, list] = defaultdict(list)
    polls: dict[str, list] = defaultdict(list)
    given, present, voted = set(), set(), {}
    if ids:
        for m in s.execute(select(SessionMaterial).where(SessionMaterial.session_id.in_(ids))
                           .order_by(SessionMaterial.created_at)).scalars():
            mats[m.session_id].append({"id": m.id, "title": m.title, "url": m.url})
        for p in s.execute(select(SessionPoll).where(SessionPoll.session_id.in_(ids), SessionPoll.status == "open")
                           .order_by(SessionPoll.created_at)).scalars():
            polls[p.session_id].append(p)
        given = set(s.execute(select(SessionFeedback.session_id).where(
            SessionFeedback.student_id == st.id, SessionFeedback.session_id.in_(ids))).scalars())
        present = set(s.execute(select(Attendance.session_id).where(
            Attendance.student_id == st.id, Attendance.status == "present",
            Attendance.session_id.in_(ids))).scalars())
        pids = [p.id for ps in polls.values() for p in ps]
        if pids:
            voted = dict(s.execute(select(PollVote.poll_id, PollVote.option).where(
                PollVote.student_id == st.id, PollVote.poll_id.in_(pids))).all())
    t = now()
    names: dict[str, str] = {}
    out = []
    for x in rows:
        if x.trainer_id and x.trainer_id not in names:
            names[x.trainer_id] = user_label(s, c.event.id, x.trainer_id)
        started = aware(x.starts_at) <= t
        out.append({**session_out(x), "trainer_name": names.get(x.trainer_id) if x.trainer_id else None,
                    "materials": mats.get(x.id, []), "attended": x.id in present,
                    "feedback_given": x.id in given,
                    "can_feedback": started and x.id in present and x.id not in given and x.status != "cancelled",
                    "polls": [{"id": p.id, "question": p.question, "options": p.options,
                               "my_vote": voted.get(p.id)} for p in polls.get(x.id, [])]})
    return {"published": True, "batch": c.enrollment.batch, "sessions": out}


# ---------------------------------------------------------------- trainer tools
def trainer_sessions(s: Session, c: Ctx) -> list[dict]:
    if not (c.has(*PLANNERS, "trainer") or c.is_super):
        raise Forbidden("Only trainers and event admins can open the trainer view", code="FORBIDDEN_ROLE")
    q = select(EventSession).where(EventSession.event_id == c.event.id, EventSession.status != "cancelled")
    if not (c.has(*PLANNERS) or c.is_super):
        q = q.where(EventSession.trainer_id == c.user_id)
    rows = list(s.execute(q.order_by(EventSession.starts_at)).scalars())
    ids = [x.id for x in rows]
    present = dict(s.execute(select(Attendance.session_id, func.count(Attendance.id)).where(
        Attendance.session_id.in_(ids), Attendance.status == "present").group_by(Attendance.session_id)).all()) if ids else {}
    fb = {r[0]: (r[1], r[2]) for r in s.execute(select(
        SessionFeedback.session_id, func.count(SessionFeedback.id), func.avg(SessionFeedback.session_rating)).where(
        SessionFeedback.session_id.in_(ids)).group_by(SessionFeedback.session_id)).all()} if ids else {}
    return [{**session_out(x), "present": int(present.get(x.id, 0)),
             "feedback_count": int(fb.get(x.id, (0, None))[0]),
             "feedback_avg": round(float(fb[x.id][1]), 2) if x.id in fb and fb[x.id][1] is not None else None}
            for x in rows]


def session_detail(s: Session, c: Ctx, sid: str) -> dict:
    se = _session(s, c, sid)
    _need_run(c, se)
    mats = [{"id": m.id, "title": m.title, "url": m.url} for m in s.execute(
        select(SessionMaterial).where(SessionMaterial.session_id == se.id).order_by(SessionMaterial.created_at)).scalars()]
    polls = [poll_out(s, p) for p in s.execute(select(SessionPoll).where(SessionPoll.session_id == se.id)
                                               .order_by(SessionPoll.created_at)).scalars()]
    return {"session": session_out(se), "materials": mats, "polls": polls,
            "feedback": feedback_summary(s, c, sid)}


def add_material(s: Session, c: Ctx, sid: str, data) -> dict:
    se = _session(s, c, sid)
    _need_run(c, se)
    url = data.url.strip()
    if not _URL.match(url):
        raise BadRequest("Give a full link that starts with http:// or https://", code="BAD_URL")
    if s.execute(select(func.count(SessionMaterial.id)).where(SessionMaterial.session_id == se.id)).scalar_one() >= 30:
        raise conflict("TOO_MANY", "A session can have at most 30 materials")
    m = SessionMaterial(session_id=se.id, event_id=c.event.id, title=data.title.strip()[:255], url=url[:1000],
                        added_by=c.user_id)
    s.add(m)
    s.flush()
    return {"id": m.id, "title": m.title, "url": m.url}


def delete_material(s: Session, c: Ctx, mid: str) -> dict:
    m = s.get(SessionMaterial, mid)
    if not m or m.event_id != c.event.id:
        raise NotFound("Material not found", code="NOT_FOUND")
    _need_run(c, _session(s, c, m.session_id))
    s.delete(m)
    return {"deleted": True}


def poll_out(s: Session, p: SessionPoll, *, results: bool = True) -> dict:
    out = {"id": p.id, "session_id": p.session_id, "question": p.question, "options": p.options,
           "status": p.status, "correct": p.correct}
    if results:
        counts = dict(s.execute(select(PollVote.option, func.count(PollVote.id)).where(
            PollVote.poll_id == p.id).group_by(PollVote.option)).all())
        out["counts"] = [int(counts.get(i, 0)) for i in range(len(p.options))]
        out["votes"] = sum(out["counts"])
    return out


def create_poll(s: Session, c: Ctx, sid: str, data) -> dict:
    se = _session(s, c, sid)
    _need_run(c, se)
    opts = [o.strip()[:200] for o in data.options if o and o.strip()]
    if len(opts) < 2:
        raise BadRequest("A poll needs at least two options", code="POLL_OPTIONS")
    if data.correct is not None and not 0 <= data.correct < len(opts):
        raise BadRequest("The correct option is out of range", code="POLL_CORRECT")
    p = SessionPoll(session_id=se.id, event_id=c.event.id, question=data.question.strip()[:500], options=opts,
                    correct=data.correct, created_by=c.user_id)
    s.add(p)
    s.flush()
    return poll_out(s, p)


def close_poll(s: Session, c: Ctx, pid: str, status: str) -> dict:
    p = s.get(SessionPoll, pid)
    if not p or p.event_id != c.event.id:
        raise NotFound("Poll not found", code="NOT_FOUND")
    _need_run(c, _session(s, c, p.session_id))
    p.status = "closed" if status == "closed" else "open"
    return poll_out(s, p)


def vote(s: Session, c: Ctx, pid: str, option: int) -> dict:
    st = c.require_student()
    p = s.get(SessionPoll, pid)
    if not p or p.event_id != c.event.id:
        raise NotFound("Poll not found", code="NOT_FOUND")
    se = _session(s, c, p.session_id)
    if not _for_batch(se, c.enrollment.batch):
        raise Forbidden("This poll is for another batch", code="OTHER_BATCH")
    if p.status != "open":
        raise conflict("POLL_CLOSED", "This poll is closed")
    if not 0 <= option < len(p.options):
        raise BadRequest("Pick one of the options", code="POLL_OPTION")
    v = s.execute(select(PollVote).where(PollVote.poll_id == p.id, PollVote.student_id == st.id)).scalar_one_or_none()
    if v:
        raise conflict("ALREADY_VOTED", "You have already answered this poll")
    s.add(PollVote(poll_id=p.id, student_id=st.id, option=option))
    s.flush()
    return {"poll_id": p.id, "my_vote": option}


# ---------------------------------------------------------------- feedback
def _managers(s: Session, c: Ctx) -> set[str]:
    ids = set(settings_of(c.event).get("program_manager_ids") or [])
    ids.update(s.execute(select(EventRole.user_id).where(EventRole.event_id == c.event.id,
                                                         EventRole.role == "admin")).scalars())
    if c.event.created_by:
        ids.add(c.event.created_by)
    return {i for i in ids if i}


def give_feedback(s: Session, c: Ctx, sid: str, data) -> dict:
    st = c.require_student()
    se = _session(s, c, sid)
    if se.status == "cancelled":
        raise conflict("SESSION_CANCELLED", "This session was cancelled")
    if aware(se.starts_at) > now():
        raise conflict("NOT_STARTED", "You can rate a session once it has started")
    if not s.execute(select(Attendance.id).where(Attendance.session_id == se.id, Attendance.student_id == st.id,
                                                 Attendance.status == "present")).first():
        raise Forbidden("Only students marked present can rate this session", code="NOT_PRESENT")
    if s.execute(select(SessionFeedback.id).where(SessionFeedback.session_id == se.id,
                                                  SessionFeedback.student_id == st.id)).first():
        raise conflict("ALREADY_RATED", "You have already rated this session")
    fb = SessionFeedback(session_id=se.id, event_id=c.event.id, student_id=st.id, trainer_id=se.trainer_id,
                         session_rating=data.session_rating, trainer_rating=data.trainer_rating,
                         comment=(data.comment or "").strip()[:2000] or None)
    s.add(fb)
    s.flush()
    if min(fb.session_rating, fb.trainer_rating) <= LOW_RATING:
        label = se.name or se.code
        body = f"{label}: session {fb.session_rating}/5, trainer {fb.trainer_rating}/5."
        if fb.comment:
            body += f' "{fb.comment[:200]}"'
        for uid in _managers(s, c):
            notify(s, uid, c.event.id, f"Low rating in {c.event.name}", body,
                   f"/wem/events/{c.event.id}/programs", kind="low_rating")
    return {"session_id": se.id, "saved": True}


def feedback_summary(s: Session, c: Ctx, sid: str) -> dict:
    se = _session(s, c, sid)
    if not (_can_run(c, se) or c.has("hod")):
        raise Forbidden("Only event staff can see feedback", code="FORBIDDEN_ROLE")
    rows = list(s.execute(select(SessionFeedback).where(SessionFeedback.session_id == se.id)
                          .order_by(SessionFeedback.created_at.desc())).scalars())

    def avg(vals):
        return round(sum(vals) / len(vals), 2) if vals else None
    dist = [0] * 5
    for r in rows:
        dist[r.session_rating - 1] += 1
    # Comments carry no names, so students can be candid about their trainer.
    return {"count": len(rows), "session_avg": avg([r.session_rating for r in rows]),
            "trainer_avg": avg([r.trainer_rating for r in rows]), "distribution": dist,
            "comments": [{"text": r.comment, "rating": r.session_rating, "at": iso(r.created_at)}
                         for r in rows if r.comment][:50]}


# ---------------------------------------------------------------- impact report
def impact(s: Session, c: Ctx) -> dict:
    if not (c.is_staff or c.is_super):
        raise Forbidden("Only event staff can see the impact report", code="FORBIDDEN_ROLE")
    ev = c.event
    enrolled = _enrolled(s, c)
    batch_of = {st.id: en.batch for en, st in enrolled}
    sessions = list(s.execute(select(EventSession).where(EventSession.event_id == ev.id,
                                                         EventSession.status != "cancelled")
                              .order_by(EventSession.starts_at)).scalars())
    held = [x for x in sessions if x.status == "closed" or aware(x.ends_at) <= now()]
    ids = [x.id for x in sessions]
    present_rows = list(s.execute(select(Attendance.session_id, Attendance.student_id).where(
        Attendance.event_id == ev.id, Attendance.status == "present")).all()) if ids else []
    present_by_session: dict[str, int] = defaultdict(int)
    present_by_student: dict[str, int] = defaultdict(int)
    held_ids = {x.id for x in held}
    for sid, stid in present_rows:
        present_by_session[sid] += 1
        if sid in held_ids:
            present_by_student[stid] += 1
    fb_rows = list(s.execute(select(SessionFeedback).where(SessionFeedback.event_id == ev.id)).scalars())
    fb_by_session: dict[str, list] = defaultdict(list)
    for f in fb_rows:
        fb_by_session[f.session_id].append(f)

    def avg(vals):
        vals = [v for v in vals if v is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    names: dict[str, str] = {}
    session_rows = []
    for x in sessions:
        expected = sum(1 for b in batch_of.values() if _for_batch(x, b))
        p = present_by_session.get(x.id, 0)
        fbs = fb_by_session.get(x.id, [])
        if x.trainer_id and x.trainer_id not in names:
            names[x.trainer_id] = user_label(s, ev.id, x.trainer_id)
        session_rows.append({
            "id": x.id, "day_no": x.day_no, "code": x.code, "name": x.name, "starts_at": iso(x.starts_at),
            "batch": x.batch, "room": x.room, "trainer": names.get(x.trainer_id) if x.trainer_id else None,
            "held": x.id in held_ids, "expected": expected, "present": p,
            "attendance_pct": round(100 * p / expected, 1) if expected and x.id in held_ids else None,
            "feedback_count": len(fbs), "session_avg": avg([f.session_rating for f in fbs]),
            "trainer_avg": avg([f.trainer_rating for f in fbs]),
        })
    minimum = float(rules_of(ev)["min_attendance_pct"])
    met = 0
    for en, st in enrolled:
        due = sum(1 for x in held if _for_batch(x, en.batch))
        if due and 100 * present_by_student.get(st.id, 0) / due >= minimum:
            met += 1
    expected_total = sum(r["expected"] for r in session_rows if r["held"])
    present_total = sum(r["present"] for r in session_rows if r["held"])
    trainers: dict[str, list] = defaultdict(list)
    for f in fb_rows:
        if f.trainer_id:
            trainers[f.trainer_id].append(f.trainer_rating)
    for tid in trainers:
        names.setdefault(tid, user_label(s, ev.id, tid))
    certs = s.execute(select(Certificate.type, func.count(Certificate.id)).where(
        Certificate.event_id == ev.id, Certificate.revoked_at.is_(None)).group_by(Certificate.type)).all()
    tests = crt_tests.report(s, c)
    return {
        "event": {"id": ev.id, "name": ev.name, "type": ev.type, "start_date": ev.start_date,
                  "end_date": ev.end_date, "college_name": ev.college_name, "venue": ev.venue},
        "enrolled": len(enrolled),
        "sessions_planned": len(sessions), "sessions_held": len(held),
        "attendance_pct": round(100 * present_total / expected_total, 1) if expected_total else None,
        "min_attendance_pct": minimum, "met_attendance": met,
        "tests": {k: tests[k] for k in ("configured", "took_pre", "took_post", "took_both", "avg_pre",
                                        "avg_post", "avg_gain", "improved", "bands")},
        "certificates": {t: int(n) for t, n in certs}, "certificates_total": sum(int(n) for _t, n in certs),
        "feedback": {"count": len(fb_rows), "session_avg": avg([f.session_rating for f in fb_rows]),
                     "trainer_avg": avg([f.trainer_rating for f in fb_rows]),
                     "low": sum(1 for f in fb_rows if min(f.session_rating, f.trainer_rating) <= LOW_RATING)},
        "trainers": sorted([{"user_id": t, "name": names[t], "ratings": len(v), "avg": avg(v)}
                            for t, v in trainers.items()], key=lambda r: -(r["avg"] or 0)),
        "sessions": session_rows,
        "students": tests["students"],
    }


def impact_workbook(s: Session, c: Ctx) -> tuple[bytes, str]:
    d = impact(s, c)
    t = d["tests"]
    summary = [
        ["Program", d["event"]["name"]], ["Type", d["event"]["type"].upper()],
        ["Dates", f'{d["event"]["start_date"]} to {d["event"]["end_date"]}'],
        ["Students enrolled", d["enrolled"]], ["Sessions held", f'{d["sessions_held"]} of {d["sessions_planned"]}'],
        ["Average attendance %", d["attendance_pct"]],
        [f'Students with {d["min_attendance_pct"]:.0f}% attendance', d["met_attendance"]],
        ["Average pre-test %", t["avg_pre"]], ["Average post-test %", t["avg_post"]],
        ["Average improvement (points)", t["avg_gain"]], ["Students who improved", t["improved"]],
        ["Certificates issued", d["certificates_total"]],
        ["Feedback responses", d["feedback"]["count"]], ["Average session rating (of 5)", d["feedback"]["session_avg"]],
        ["Average trainer rating (of 5)", d["feedback"]["trainer_avg"]],
    ]
    sessions = [[r["day_no"], r["code"], r["name"] or "", (r["starts_at"] or "")[:16].replace("T", " "),
                 r["batch"] or "All", r["room"] or "", r["trainer"] or "", r["expected"], r["present"],
                 r["attendance_pct"], r["feedback_count"], r["session_avg"], r["trainer_avg"]]
                for r in d["sessions"]]
    students = [[x["roll_no"], x["name"], x["branch"] or "", x["pre"], x["post"], x["gain"]] for x in d["students"]]
    trainers = [[x["name"], x["ratings"], x["avg"]] for x in d["trainers"]]
    data = to_xlsx_book([
        ("Summary", ["Measure", "Value"], summary),
        ("Sessions", ["Day", "Code", "Session", "Starts", "Batch", "Room", "Trainer", "Expected", "Present",
                      "Attendance %", "Ratings", "Session avg", "Trainer avg"], sessions),
        ("Improvement", ["Roll no", "Name", "Branch", "Pre %", "Post %", "Gain"], students),
        ("Trainers", ["Trainer", "Ratings", "Average"], trainers),
    ])
    return data, f"impact-{d['event']['name']}.xlsx"
