"""Academics: core CS tracks, doubt forum, AI notes and flashcards, live and
recorded classes, weak-topic alerts, explanations in Telugu / Hindi / English,
and the academic calendar.

Core tracks: short lessons with key points and a three-question quiz per topic
(DSA, DBMS, OS, networks, OOP). The best score per topic is kept.

Weak-topic alerts: a topic scored below 50% after two tries, or a subject
average below 50% over three or more topics, raises an alert. The student and
their mentor see it, and the mentor can share a plain-language note with the
parent. A later score of 70% or more closes it.

Doubt forum: students post doubts per subject or lesson inside their college;
peers and faculty answer, answers are upvoted, and the asker or faculty accept
the best one. The AI tutor can add an answer in English, Telugu or Hindi; with
AI off, doubts on core subjects get the matching lesson's key points.

Notes and flashcards: from a core lesson or pasted text (a chapter, lecture
transcript or PDF text), AI writes notes, flashcards and a quiz in the chosen
language; without AI, key sentences become notes and cloze cards. Cards are
reviewed with spaced repetition (boxes 1-5).

Classes: faculty schedule a class in the built-in video room (Jitsi) or with a
meeting link, and attach the recording later. Joins are recorded.

Calendar: college entries (exams, holidays, deadlines, programs) by staff,
personal entries by anyone, plus scheduled classes; reminders for the next
three days and an .ics download.
"""
from __future__ import annotations

import re
import secrets
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound, TooManyRequests
from lare_common.security import new_id

from . import speech
from .core_tracks import TRACKS, topic as core_topic
from .models import (
    AcademicAlert, CalendarEntry, ClassJoin, ClassSession, CoreProgress, Doubt, DoubtAnswer, DoubtVote, Learner,
    StreamSelection, StudyDeck,
)

PLATFORM = ("super_admin", "company_admin")
STAFF = ("super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "trainer")
LANG_NAME = {"en": "English", "te": "Telugu", "hi": "Hindi"}
SUBJECTS = {**{k: v["title"] for k, v in TRACKS.items()}, "maths": "Mathematics", "physics": "Physics",
            "chemistry": "Chemistry", "electronics": "Electronics", "programming": "Programming",
            "aptitude": "Aptitude", "other": "Other"}
BOX_DAYS = [0, 1, 3, 7, 14]
_HITS: dict[str, list[float]] = {}
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: datetime | None) -> str | None:
    if not d:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _limit(key: str, n: int, label: str) -> None:
    now = time.time()
    hits = [t for t in _HITS.get(key, []) if now - t < 3600]
    if len(hits) >= n:
        raise TooManyRequests(f"{label} limit reached. Try again in a while.", code="rate_limited")
    hits.append(now)
    _HITS[key] = hits


def _learner(s: Session, uid: str) -> Learner | None:
    return s.execute(select(Learner).where(Learner.user_id == uid)).scalars().first()


def _staff(ident) -> bool:
    return ident.has_role(*STAFF)


def _college(s: Session, ident) -> str:
    lr = _learner(s, ident.user_id) if ident.has_role("student") else None
    if lr and lr.college_id:
        return lr.college_id
    cols = ident.college_ids or []
    if not cols:
        raise Forbidden("Your account is not linked to a college", code="no_college")
    return cols[0]


def _in_college(ident, college_id: str | None) -> bool:
    return ident.has_role(*PLATFORM) or (college_id in (ident.college_ids or []))


def _mentor(s: Session, lr: Learner | None) -> str | None:
    if not lr:
        return None
    sel = s.get(StreamSelection, lr.id)
    return sel.mentor_user_id if sel else None


def _txt(v: str | None, n: int) -> str | None:
    v = (v or "").strip()
    return v[:n] or None


# ---------------------------------------------------------------- core tracks
def _progress(s: Session, uid: str) -> dict[tuple[str, str], CoreProgress]:
    return {(p.track, p.topic): p for p in s.execute(select(CoreProgress).where(CoreProgress.user_id == uid)).scalars()}


def tracks(s: Session, ident) -> list[dict]:
    prog = _progress(s, ident.user_id)
    out = []
    for key, t in TRACKS.items():
        topics = []
        for k, title, *_ in t["topics"]:
            p = prog.get((key, k))
            topics.append({"key": k, "title": title, "best_pct": p.best_pct if p and p.attempts else None,
                           "attempts": p.attempts if p else 0, "read": bool(p and p.read_at)})
        done = [x["best_pct"] for x in topics if x["best_pct"] is not None]
        out.append({"key": key, "title": t["title"], "topics": topics,
                    "avg_pct": round(sum(done) / len(done), 1) if done else None,
                    "mastered": sum(1 for v in done if v >= 70), "total": len(topics)})
    return out


def topic_detail(s: Session, ident, track: str, key: str) -> dict:
    t = core_topic(track, key)
    if not t:
        raise NotFound("Topic not found", code="topic_not_found")
    k, title, lesson, points, quiz = t
    p = _progress(s, ident.user_id).get((track, k))
    if ident.has_role("student"):
        if not p:
            lr = _learner(s, ident.user_id)
            p = CoreProgress(id=new_id(), user_id=ident.user_id, college_id=lr.college_id if lr else None,
                             track=track, topic=k, best_pct=0, last_pct=0, attempts=0)
            s.add(p)
        p.read_at = p.read_at or _now()
    return {"track": track, "track_title": TRACKS[track]["title"], "key": k, "title": title, "lesson": lesson,
            "points": points, "quiz": [{"q": q, "options": o} for q, o, _, _ in quiz],
            "best_pct": p.best_pct if p and p.attempts else None, "attempts": p.attempts if p else 0,
            "topics": [{"key": x[0], "title": x[1]} for x in TRACKS[track]["topics"]]}


def submit_core(s: Session, ident, track: str, key: str, answers: list[int]) -> dict:
    t = core_topic(track, key)
    if not t:
        raise NotFound("Topic not found", code="topic_not_found")
    quiz = t[4]
    if len(answers) != len(quiz):
        raise BadRequest("Answer every question", code="answers_missing")
    results, right = [], 0
    for (q, opts, ans, why), a in zip(quiz, answers):
        ok = a == ans
        right += ok
        results.append({"correct": ok, "answer": ans, "explain": why})
    pct = round(100 * right / len(quiz), 1)
    lr = _learner(s, ident.user_id)
    p = _progress(s, ident.user_id).get((track, key))
    if not p:
        p = CoreProgress(id=new_id(), user_id=ident.user_id, college_id=lr.college_id if lr else None,
                         track=track, topic=key, best_pct=0, last_pct=0, attempts=0)
        s.add(p)
    p.attempts = (p.attempts or 0) + 1
    p.last_pct = pct
    p.best_pct = max(p.best_pct or 0, pct)
    p.updated_at = _now()
    s.flush()
    alerts = _check_weak(s, ident.user_id, lr, track)
    return {"score_pct": pct, "best_pct": p.best_pct, "attempts": p.attempts, "results": results, "new_alerts": alerts}


# ---------------------------------------------------------------- weak-topic alerts
def _check_weak(s: Session, uid: str, lr: Learner | None, track: str) -> int:
    prog = [p for (tr, _), p in _progress(s, uid).items() if tr == track and p.attempts]
    open_ = {(a.subject, a.topic): a for a in s.execute(select(AcademicAlert).where(
        AcademicAlert.user_id == uid, AcademicAlert.subject == track, AcademicAlert.resolved.is_(False))).scalars()}
    titles = {k: title for k, title, *_ in TRACKS[track]["topics"]}
    mentor = _mentor(s, lr)
    made = 0
    for p in prog:
        a = open_.get((track, p.topic))
        if p.best_pct >= 70 and a:
            a.resolved = True
        elif p.best_pct < 50 and p.attempts >= 2 and not a:
            s.add(AcademicAlert(id=new_id(), user_id=uid, college_id=lr.college_id if lr else None, mentor_id=mentor,
                                subject=track, topic=p.topic, level="warn",
                                message=f"Scored {p.best_pct:g}% in {titles.get(p.topic, p.topic)} after {p.attempts} tries. "
                                        f"Reread the lesson, post a doubt, and try again."))
            made += 1
    if len(prog) >= 3:
        avg = sum(p.best_pct for p in prog) / len(prog)
        a = open_.get((track, None))
        if avg < 50 and not a:
            s.add(AcademicAlert(id=new_id(), user_id=uid, college_id=lr.college_id if lr else None, mentor_id=mentor,
                                subject=track, topic=None, level="high",
                                message=f"Average {avg:.0f}% across {len(prog)} topics in {TRACKS[track]['title']}. "
                                        f"This subject needs attention before exams and interviews."))
            made += 1
        elif avg >= 70 and a:
            a.resolved = True
    s.flush()
    return made


def _alert_out(a: AcademicAlert, lr: Learner | None = None) -> dict:
    subject = SUBJECTS.get(a.subject, a.subject)
    topic_title = None
    if a.topic and a.subject in TRACKS:
        topic_title = next((t[1] for t in TRACKS[a.subject]["topics"] if t[0] == a.topic), a.topic)
    out = {"id": a.id, "subject": a.subject, "subject_title": subject, "topic": a.topic, "topic_title": topic_title,
           "level": a.level, "message": a.message, "resolved": a.resolved, "created_at": _iso(a.created_at),
           "student_seen": a.student_seen, "mentor_seen": a.mentor_seen}
    if lr:
        name = lr.full_name or lr.roll_no
        out["student"] = {"user_id": lr.user_id, "name": name, "roll_no": lr.roll_no, "year_no": lr.year_no}
        msg = (f"Dear parent, this is a note from {name}'s mentor. {name} needs extra practice in "
               f"{topic_title + ' (' + subject + ')' if topic_title else subject}. {a.message} "
               f"Please encourage regular study this week.")
        out["parent_note"] = msg
        out["parent_share_url"] = "https://wa.me/?text=" + quote(msg)
    return out


def my_alerts(s: Session, ident) -> list[dict]:
    rows = list(s.execute(select(AcademicAlert).where(AcademicAlert.user_id == ident.user_id)
                          .order_by(AcademicAlert.created_at.desc()).limit(50)).scalars())
    out = [_alert_out(a) for a in rows]
    for a in rows:
        a.student_seen = True
    return out


def mentor_alerts(s: Session, ident, include_resolved: bool) -> list[dict]:
    if not _staff(ident):
        raise Forbidden("Staff only", code="staff_only")
    q = select(AcademicAlert).order_by(AcademicAlert.created_at.desc()).limit(500)
    if not include_resolved:
        q = q.where(AcademicAlert.resolved.is_(False))
    if ident.has_role(*PLATFORM):
        pass
    elif ident.has_role("college_admin", "principal", "dean", "hod"):
        q = q.where(or_(AcademicAlert.college_id.in_(ident.college_ids or [""]), AcademicAlert.mentor_id == ident.user_id))
    else:
        q = q.where(AcademicAlert.mentor_id == ident.user_id)
    rows = list(s.execute(q).scalars())
    learners = {lr.user_id: lr for lr in s.execute(select(Learner).where(
        Learner.user_id.in_({a.user_id for a in rows} or {""}))).scalars()}
    return [_alert_out(a, learners.get(a.user_id)) for a in rows]


def mark_alert(s: Session, ident, aid: str, resolved: bool | None) -> dict:
    a = s.get(AcademicAlert, aid)
    if not a:
        raise NotFound("Alert not found", code="alert_not_found")
    if a.user_id == ident.user_id:
        a.student_seen = True
    elif a.mentor_id == ident.user_id or (_staff(ident) and _in_college(ident, a.college_id)):
        a.mentor_seen = True
        if resolved is not None:
            a.resolved = resolved
    else:
        raise NotFound("Alert not found", code="alert_not_found")
    return _alert_out(a)


# ---------------------------------------------------------------- doubt forum
def _doubt_out(d: Doubt, voted: set[str], uid: str) -> dict:
    return {"id": d.id, "subject": d.subject, "subject_title": SUBJECTS.get(d.subject, d.subject),
            "lesson_ref": d.lesson_ref, "title": d.title, "body": d.body, "status": d.status, "votes": d.votes,
            "answers": d.answers, "author_name": d.author_name, "mine": d.user_id == uid, "voted": d.id in voted,
            "created_at": _iso(d.created_at)}


def subjects() -> list[dict]:
    return [{"key": k, "title": v} for k, v in SUBJECTS.items()]


def list_doubts(s: Session, ident, subject: str | None, q: str | None, status: str | None, mine: bool,
                lesson_ref: str | None) -> list[dict]:
    college = _college(s, ident)
    stmt = select(Doubt).where(Doubt.college_id == college)
    if subject:
        stmt = stmt.where(Doubt.subject == subject)
    if status in ("open", "resolved"):
        stmt = stmt.where(Doubt.status == status)
    if mine:
        stmt = stmt.where(Doubt.user_id == ident.user_id)
    if lesson_ref:
        stmt = stmt.where(Doubt.lesson_ref == lesson_ref)
    if q:
        like = f"%{q.strip()[:100]}%"
        stmt = stmt.where(or_(Doubt.title.ilike(like), Doubt.body.ilike(like)))
    rows = list(s.execute(stmt.order_by(Doubt.created_at.desc()).limit(200)).scalars())
    voted = set(s.execute(select(DoubtVote.target_id).where(DoubtVote.user_id == ident.user_id,
                                                            DoubtVote.target_id.in_([d.id for d in rows] or [""]))).scalars())
    return [_doubt_out(d, voted, ident.user_id) for d in rows]


def create_doubt(s: Session, ident, data) -> dict:
    college = _college(s, ident)
    if data.subject not in SUBJECTS:
        raise BadRequest("Choose a subject", code="bad_subject")
    _limit(f"doubt:{ident.user_id}", 10, "Doubt")
    lr = _learner(s, ident.user_id)
    d = Doubt(id=new_id(), college_id=college, user_id=ident.user_id, author_name=(lr.full_name if lr else None) or "Student",
              subject=data.subject, lesson_ref=_txt(data.lesson_ref, 128), title=data.title.strip(), body=data.body.strip(),
              status="open", votes=0, answers=0)
    s.add(d)
    s.flush()
    return _doubt_out(d, set(), ident.user_id)


def _doubt(s: Session, ident, did: str) -> Doubt:
    d = s.get(Doubt, did)
    if not d or not (_in_college(ident, d.college_id) or d.college_id == _college(s, ident)):
        raise NotFound("Doubt not found", code="doubt_not_found")
    return d


def _answer_out(a: DoubtAnswer, voted: set[str], uid: str) -> dict:
    return {"id": a.id, "kind": a.kind, "author_name": a.author_name, "body": a.body, "votes": a.votes,
            "accepted": a.accepted, "language": a.language, "mine": a.user_id == uid, "voted": a.id in voted,
            "created_at": _iso(a.created_at)}


def get_doubt(s: Session, ident, did: str) -> dict:
    d = _doubt(s, ident, did)
    ans = list(s.execute(select(DoubtAnswer).where(DoubtAnswer.doubt_id == d.id)).scalars())
    ans.sort(key=lambda a: (not a.accepted, -a.votes, _aware(a.created_at)))
    ids = [d.id] + [a.id for a in ans]
    voted = set(s.execute(select(DoubtVote.target_id).where(DoubtVote.user_id == ident.user_id,
                                                            DoubtVote.target_id.in_(ids))).scalars())
    out = _doubt_out(d, voted, ident.user_id)
    out["answer_list"] = [_answer_out(a, voted, ident.user_id) for a in ans]
    out["can_accept"] = d.user_id == ident.user_id or (_staff(ident) and _in_college(ident, d.college_id))
    out["can_delete"] = out["can_accept"]
    out["ai_languages"] = sorted({a.language for a in ans if a.kind == "ai" and a.language})
    return out


def answer(s: Session, ident, did: str, body: str) -> dict:
    d = _doubt(s, ident, did)
    _limit(f"answer:{ident.user_id}", 40, "Answer")
    lr = _learner(s, ident.user_id)
    staff = _staff(ident) and not ident.has_role("student")
    a = DoubtAnswer(id=new_id(), doubt_id=d.id, user_id=ident.user_id, kind="faculty" if staff else "student",
                    author_name=(lr.full_name if lr else None) or ("Faculty" if staff else "Student"), body=body.strip())
    s.add(a)
    d.answers = (d.answers or 0) + 1
    s.flush()
    return get_doubt(s, ident, did)


def _lesson_fallback(d: Doubt) -> str | None:
    if d.subject not in TRACKS:
        return None
    words = set(re.findall(r"[a-z]{3,}", f"{d.title} {d.body}".lower()))
    best, score = None, 0
    for k, title, lesson, points, _ in TRACKS[d.subject]["topics"]:
        text = f"{title} {' '.join(lesson)} {' '.join(points)}".lower()
        sc = sum(1 for w in words if w in text)
        if sc > score:
            best, score = (title, lesson, points), sc
    if not best or score < 2:
        return None
    title, lesson, points = best
    return (f"From the LARE lesson \"{title}\":\n\n" + "\n".join(f"- {p}" for p in points) + "\n\n" + lesson[0]
            + "\n\n(AI tutor is offline; this is the closest lesson. Faculty or classmates can add more.)")


def ai_answer(s: Session, ident, did: str, language: str) -> dict:
    d = _doubt(s, ident, did)
    if s.execute(select(DoubtAnswer.id).where(DoubtAnswer.doubt_id == d.id, DoubtAnswer.kind == "ai",
                                              DoubtAnswer.language == language)).first():
        raise Conflict("The AI tutor has already answered in this language", code="ai_answered")
    _limit(f"ai:{ident.user_id}", 20, "AI tutor")
    lang = LANG_NAME[language]
    r = speech.ai_json(
        "You are LARE Tutor helping Indian engineering students. Explain clearly and step by step, with a small "
        "example. Keep technical terms in English. If the question is unclear, say what is missing.",
        f"Subject: {SUBJECTS.get(d.subject, d.subject)}\nDoubt: {d.title}\n{d.body[:4000]}\n\n"
        f"Answer in {lang}" + (" using the native script" if language != "en" else "")
        + '. Return JSON only: {"answer": "..."}', 1200)
    text = str(r.get("answer") or "").strip() if isinstance(r, dict) else ""
    if not text:
        text = _lesson_fallback(d) or ""
        if not text:
            raise Conflict("The AI tutor is not available right now. Faculty and classmates can answer.",
                           code="ai_unavailable")
    a = DoubtAnswer(id=new_id(), doubt_id=d.id, user_id=None, kind="ai", author_name="LARE AI tutor",
                    language=language, body=text[:8000])
    s.add(a)
    d.answers = (d.answers or 0) + 1
    s.flush()
    return get_doubt(s, ident, did)


def vote(s: Session, ident, target_id: str) -> dict:
    d = s.get(Doubt, target_id)
    a = None if d else s.get(DoubtAnswer, target_id)
    if a:
        d = s.get(Doubt, a.doubt_id)
    if not d:
        raise NotFound("Not found", code="not_found")
    _doubt(s, ident, d.id)
    obj = a or d
    if obj.user_id == ident.user_id:
        raise BadRequest("You cannot vote for your own post", code="own_post")
    v = s.execute(select(DoubtVote).where(DoubtVote.user_id == ident.user_id, DoubtVote.target_id == target_id)).scalars().first()
    if v:
        s.delete(v)
        obj.votes = max(0, (obj.votes or 0) - 1)
    else:
        s.add(DoubtVote(id=new_id(), user_id=ident.user_id, target_id=target_id))
        obj.votes = (obj.votes or 0) + 1
    s.flush()
    return {"id": target_id, "votes": obj.votes, "voted": not v}


def accept(s: Session, ident, did: str, aid: str) -> dict:
    d = _doubt(s, ident, did)
    if not (d.user_id == ident.user_id or (_staff(ident) and _in_college(ident, d.college_id))):
        raise Forbidden("Only the asker or faculty can accept an answer", code="not_allowed")
    target = s.get(DoubtAnswer, aid)
    if not target or target.doubt_id != d.id:
        raise NotFound("Answer not found", code="answer_not_found")
    for a in s.execute(select(DoubtAnswer).where(DoubtAnswer.doubt_id == d.id)).scalars():
        a.accepted = a.id == aid
    d.status = "resolved"
    s.flush()
    return get_doubt(s, ident, did)


def delete_post(s: Session, ident, did: str, aid: str | None) -> None:
    d = _doubt(s, ident, did)
    staff = _staff(ident) and _in_college(ident, d.college_id)
    if aid:
        a = s.get(DoubtAnswer, aid)
        if not a or a.doubt_id != d.id:
            raise NotFound("Answer not found", code="answer_not_found")
        if not (a.user_id == ident.user_id or staff or (a.kind == "ai" and d.user_id == ident.user_id)):
            raise Forbidden("Not your answer", code="not_allowed")
        s.delete(a)
        d.answers = max(0, (d.answers or 0) - 1)
        return
    if not (d.user_id == ident.user_id or staff):
        raise Forbidden("Not your doubt", code="not_allowed")
    s.delete(d)


# ---------------------------------------------------------------- notes and flashcards
_STOP = set("""a an the and or of to in on for with by is are was were be been it this that these those as at from
which who what when where how why can will would should could may might not no yes into than then there their its
also such use used using each other more most very one two three your you we our they them he she his her""".split())


def _sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text)
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if 6 <= len(x.split()) <= 45]


def rule_deck(text: str) -> dict:
    sents = _sentences(text)
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9+#-]{2,}", text.lower()) if w not in _STOP]
    freq = Counter(words)
    scored = sorted(enumerate(sents), key=lambda p: -sum(freq[w] for w in re.findall(r"[a-z][a-z0-9+#-]{2,}", p[1].lower()) if w not in _STOP) / (len(p[1].split()) ** 0.5))
    top = sorted(scored[:8], key=lambda p: p[0])
    notes = [x for _, x in top]
    keyterms = [w for w, _ in freq.most_common(40)]
    cards = []
    for x in sents:
        m = re.match(r"^(?:An?|The)?\s*([A-Za-z][\w\s()/-]{1,40}?)\s+(?:is|are|means|refers to)\s+(.{8,})$", x)
        if m and len(cards) < 15:
            cards.append({"q": f"What is {m.group(1).strip()}?", "a": m.group(2).rstrip(".")})
    for x in notes:
        if len(cards) >= 15:
            break
        hit = next((w for w in keyterms if re.search(rf"\b{re.escape(w)}\b", x, re.I)), None)
        if hit:
            cards.append({"q": re.sub(rf"\b{re.escape(hit)}\b", "_____", x, count=1, flags=re.I), "a": hit})
    quiz = []
    for c in cards:
        if "_____" not in c["q"] or len(quiz) >= 5:
            continue
        wrong = [w for w in keyterms if w != c["a"].lower()][:12]
        opts = [c["a"]] + wrong[len(quiz):len(quiz) + 3]
        if len(opts) < 4:
            continue
        k = len(c["q"]) % 4
        opts[0], opts[k] = opts[k], opts[0]
        quiz.append({"q": c["q"], "options": opts, "answer": k})
    return {"notes": notes, "cards": cards, "quiz": quiz}


def make_deck(s: Session, ident, data) -> dict:
    if data.track and data.topic:
        t = core_topic(data.track, data.topic)
        if not t:
            raise NotFound("Topic not found", code="topic_not_found")
        text = "\n".join(t[2]) + "\n" + ". ".join(t[3]) + "."
        title = data.title or t[1]
        source = f"{TRACKS[data.track]['title']}: {t[1]}"
    else:
        text = (data.text or "").strip()
        if len(text.split()) < 40:
            raise BadRequest("Paste at least 40 words of notes, a chapter or a lecture transcript", code="text_too_short")
        title = (data.title or text.split(".")[0])[:120]
        source = "Pasted text"
    _limit(f"deck:{ident.user_id}", 15, "Notes")
    if s.execute(select(func.count(StudyDeck.id)).where(StudyDeck.user_id == ident.user_id)).scalar_one() >= 100:
        raise Conflict("You have 100 decks. Delete some first.", code="deck_limit")
    lang = data.language
    r = speech.ai_json(
        "You turn study material into revision notes for Indian engineering students. Be accurate and concise; "
        "keep technical terms in English.",
        f"Material:\n{text[:12000]}\n\nWrite in {LANG_NAME[lang]}{' (native script)' if lang != 'en' else ''}. "
        'Return JSON only: {"notes": ["6-10 short bullet notes"], "flashcards": [{"q": "...", "a": "..."}], '
        '"quiz": [{"q": "...", "options": ["4 options"], "answer": 0}]}', 1800)
    by_ai = False
    if isinstance(r, dict) and r.get("notes") and r.get("flashcards"):
        notes = [str(x)[:500] for x in r["notes"]][:12]
        cards = [{"q": str(c.get("q"))[:400], "a": str(c.get("a"))[:600]} for c in r["flashcards"] if isinstance(c, dict) and c.get("q")][:25]
        quiz = []
        for q in r.get("quiz") or []:
            if isinstance(q, dict) and isinstance(q.get("options"), list) and len(q["options"]) == 4 and q.get("answer") in (0, 1, 2, 3):
                quiz.append({"q": str(q["q"])[:400], "options": [str(o)[:200] for o in q["options"]], "answer": q["answer"]})
        by_ai = True
    else:
        rd = rule_deck(text)
        notes, cards, quiz = rd["notes"], rd["cards"], rd["quiz"]
        lang = "en"
    if not notes:
        raise BadRequest("Could not find enough sentences to make notes", code="no_notes")
    today = date.today().isoformat()
    d = StudyDeck(id=new_id(), user_id=ident.user_id, title=title, source=source, language=lang, notes=notes,
                  cards=[{**c, "box": 1, "due": today} for c in cards], quiz=quiz, by_ai=by_ai)
    s.add(d)
    s.flush()
    return deck_out(d)


def deck_out(d: StudyDeck, full: bool = True) -> dict:
    today = date.today().isoformat()
    out = {"id": d.id, "title": d.title, "source": d.source, "language": d.language, "by_ai": d.by_ai,
           "cards": len(d.cards or []), "due": sum(1 for c in d.cards or [] if c.get("due", today) <= today),
           "mastered": sum(1 for c in d.cards or [] if c.get("box", 1) >= 5), "created_at": _iso(d.created_at)}
    if full:
        out.update({"notes": d.notes or [], "card_list": d.cards or [], "quiz": d.quiz or []})
    return out


def decks(s: Session, ident) -> list[dict]:
    return [deck_out(d, False) for d in s.execute(select(StudyDeck).where(StudyDeck.user_id == ident.user_id)
                                                  .order_by(StudyDeck.created_at.desc())).scalars()]


def _deck(s: Session, ident, did: str) -> StudyDeck:
    d = s.get(StudyDeck, did)
    if not d or d.user_id != ident.user_id:
        raise NotFound("Deck not found", code="deck_not_found")
    return d


def get_deck(s: Session, ident, did: str) -> dict:
    return deck_out(_deck(s, ident, did))


def delete_deck(s: Session, ident, did: str) -> None:
    s.delete(_deck(s, ident, did))


def review_card(s: Session, ident, did: str, index: int, knew: bool) -> dict:
    d = _deck(s, ident, did)
    cards = list(d.cards or [])
    if index >= len(cards):
        raise NotFound("Card not found", code="card_not_found")
    c = dict(cards[index])
    box = min(5, c.get("box", 1) + 1) if knew else 1
    c["box"] = box
    c["due"] = (date.today() + timedelta(days=BOX_DAYS[box - 1])).isoformat()
    cards[index] = c
    d.cards = cards
    return deck_out(d)


def explain(s: Session, ident, text: str, language: str) -> dict:
    _limit(f"ai:{ident.user_id}", 20, "AI tutor")
    r = speech.ai_json(
        "You are LARE Tutor. Explain the concept simply for an engineering student who studied in a regional-medium "
        "school. Use a real-life example. Keep technical terms in English and explain them.",
        f"Concept or question: {text[:4000]}\n\nExplain in {LANG_NAME[language]}"
        + (" (native script)" if language != "en" else "") + '. Return JSON only: {"explanation": "...", "example": "..."}', 1000)
    if not isinstance(r, dict) or not r.get("explanation"):
        raise Conflict("The AI tutor is not available right now", code="ai_unavailable")
    return {"language": language, "explanation": str(r["explanation"])[:6000], "example": str(r.get("example") or "")[:2000]}


# ---------------------------------------------------------------- classes
def _https(v: str | None, label: str) -> str | None:
    v = (v or "").strip()
    if not v:
        return None
    if not re.match(r"^https://\S+$", v):
        raise BadRequest(f"{label} must start with https://", code="bad_url")
    return v[:1000]


def _parse_dt(v: str) -> datetime:
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError as e:
        raise BadRequest("Give a valid start time", code="bad_time") from e
    return _aware(d)


def room_url(c: ClassSession) -> str | None:
    return f"https://meet.jit.si/{c.room}" if c.room else c.meeting_url


def class_out(c: ClassSession, ident, joins: int | None = None) -> dict:
    start = _aware(c.starts_at)
    end = start + timedelta(minutes=c.minutes or 60)
    now = _now()
    state = "cancelled" if c.cancelled else "live" if start - timedelta(minutes=10) <= now <= end else "upcoming" if now < start else "ended"
    out = {"id": c.id, "title": c.title, "subject": c.subject, "subject_title": SUBJECTS.get(c.subject or "", c.subject),
           "audience": c.audience, "year_no": c.year_no, "lesson_ref": c.lesson_ref, "starts_at": _iso(start),
           "ends_at": _iso(end), "minutes": c.minutes, "teacher_name": c.teacher_name, "built_in": bool(c.room),
           "recording_url": c.recording_url, "notes": c.notes, "state": state,
           "can_edit": c.teacher_id == ident.user_id or (ident.has_role("college_admin", "hod", "principal", *PLATFORM)
                                                         and _in_college(ident, c.college_id))}
    if out["can_edit"] or state == "live":
        out["join_url"] = room_url(c)
    if joins is not None:
        out["joins"] = joins
    return out


def list_classes(s: Session, ident, scope: str | None) -> list[dict]:
    college = _college(s, ident)
    q = select(ClassSession).where(ClassSession.college_id == college,
                                   ClassSession.starts_at >= _now() - timedelta(days=60))
    if scope == "mine" and _staff(ident):
        q = q.where(ClassSession.teacher_id == ident.user_id)
    rows = list(s.execute(q.order_by(ClassSession.starts_at)).scalars())
    if ident.has_role("student"):
        lr = _learner(s, ident.user_id)
        if lr and lr.year_no:
            rows = [c for c in rows if not c.year_no or c.year_no == lr.year_no]
    counts = {}
    if _staff(ident) and rows:
        counts = dict(s.execute(select(ClassJoin.class_id, func.count(ClassJoin.id))
                                .where(ClassJoin.class_id.in_([c.id for c in rows])).group_by(ClassJoin.class_id)).all())
    return [class_out(c, ident, counts.get(c.id, 0) if _staff(ident) else None) for c in rows]


def save_class(s: Session, ident, cid: str | None, data) -> dict:
    if not _staff(ident):
        raise Forbidden("Only faculty can schedule classes", code="staff_only")
    sent = data.model_fields_set
    if cid:
        c = s.get(ClassSession, cid)
        if not c or not class_out(c, ident)["can_edit"]:
            raise NotFound("Class not found", code="class_not_found")
    else:
        if not (data.title and data.starts_at):
            raise BadRequest("Give a title and a start time", code="class_incomplete")
        c = ClassSession(id=new_id(), college_id=_college(s, ident), teacher_id=ident.user_id,
                         teacher_name=None, title=data.title.strip(), starts_at=_parse_dt(data.starts_at), minutes=60)
        s.add(c)
    if "title" in sent and data.title:
        c.title = data.title.strip()
    if "starts_at" in sent and data.starts_at:
        c.starts_at = _parse_dt(data.starts_at)
    for k, n in (("subject", 64), ("audience", 128), ("lesson_ref", 128), ("notes", 5000)):
        if k in sent:
            setattr(c, k, _txt(getattr(data, k), n))
    if "year_no" in sent:
        c.year_no = data.year_no
    if "minutes" in sent and data.minutes:
        c.minutes = data.minutes
    if "meeting_url" in sent:
        c.meeting_url = _https(data.meeting_url, "Meeting link")
    if "recording_url" in sent:
        c.recording_url = _https(data.recording_url, "Recording link")
    if "built_in_room" in sent:
        if data.built_in_room and not c.room:
            c.room = f"LARE-{secrets.token_urlsafe(12).replace('_', '').replace('-', '')[:16]}"
        elif data.built_in_room is False:
            c.room = None
    if "cancelled" in sent and data.cancelled is not None:
        c.cancelled = data.cancelled
    if not c.room and not c.meeting_url:
        raise BadRequest("Use the built-in room or give a meeting link", code="no_room")
    if "teacher_name" in sent and data.teacher_name:
        c.teacher_name = data.teacher_name.strip()[:255]
    c.teacher_name = c.teacher_name or "Faculty"
    s.flush()
    return class_out(c, ident, 0)


def join_class(s: Session, ident, cid: str) -> dict:
    c = s.get(ClassSession, cid)
    if not c or c.college_id != _college(s, ident) or c.cancelled:
        raise NotFound("Class not found", code="class_not_found")
    st = class_out(c, ident)["state"]
    if st == "live":
        kind, url = "live", room_url(c)
    elif st == "ended" and c.recording_url:
        kind, url = "recording", c.recording_url
    elif st == "upcoming":
        raise Conflict("The class has not started yet. Join from 10 minutes before the start.", code="not_started")
    else:
        raise Conflict("The class has ended and no recording is attached yet.", code="no_recording")
    if ident.has_role("student"):
        j = s.execute(select(ClassJoin).where(ClassJoin.class_id == c.id, ClassJoin.user_id == ident.user_id)).scalars().first()
        if not j:
            s.add(ClassJoin(id=new_id(), class_id=c.id, user_id=ident.user_id, kind=kind))
        elif j.kind == "recording" and kind == "live":
            j.kind = "live"
    return {"kind": kind, "url": url, "built_in": bool(c.room) and kind == "live", "room": c.room if kind == "live" else None}


def class_attendance(s: Session, ident, cid: str) -> list[dict]:
    c = s.get(ClassSession, cid)
    if not c or not class_out(c, ident)["can_edit"]:
        raise NotFound("Class not found", code="class_not_found")
    joins = list(s.execute(select(ClassJoin).where(ClassJoin.class_id == c.id)).scalars())
    learners = {lr.user_id: lr for lr in s.execute(select(Learner).where(
        Learner.user_id.in_([j.user_id for j in joins] or [""]))).scalars()}
    return [{"user_id": j.user_id, "name": (learners.get(j.user_id).full_name if learners.get(j.user_id) else None),
             "roll_no": learners.get(j.user_id).roll_no if learners.get(j.user_id) else None,
             "kind": j.kind, "joined_at": _iso(j.joined_at)} for j in sorted(joins, key=lambda j: _aware(j.joined_at))]


# ---------------------------------------------------------------- calendar
def _check_day(v: str | None, label: str) -> str | None:
    if not v:
        return None
    if not _DATE.match(v):
        raise BadRequest(f"{label} must be YYYY-MM-DD", code="bad_date")
    try:
        date.fromisoformat(v)
    except ValueError as e:
        raise BadRequest(f"{label} must be a real date", code="bad_date") from e
    return v


def add_entry(s: Session, ident, data) -> dict:
    college = _college(s, ident)
    personal = data.personal or not _staff(ident) or data.kind == "personal"
    _check_day(data.starts_on, "Start date")
    _check_day(data.ends_on, "End date")
    if data.ends_on and data.ends_on < data.starts_on:
        raise BadRequest("The end date is before the start date", code="bad_range")
    e = CalendarEntry(id=new_id(), college_id=college, owner_id=ident.user_id if personal else None,
                      created_by=ident.user_id, kind="personal" if personal and data.kind not in ("assignment", "exam") else data.kind,
                      title=data.title.strip(), starts_on=data.starts_on, ends_on=data.ends_on, at_time=data.at_time,
                      audience=_txt(data.audience, 128), year_no=data.year_no, notes=_txt(data.notes, 3000))
    s.add(e)
    s.flush()
    return _entry_out(e, ident)


def _entry_out(e: CalendarEntry, ident) -> dict:
    return {"id": e.id, "source": "calendar", "kind": e.kind, "title": e.title, "starts_on": e.starts_on,
            "ends_on": e.ends_on, "at_time": e.at_time, "audience": e.audience, "year_no": e.year_no, "notes": e.notes,
            "personal": bool(e.owner_id),
            "can_delete": e.created_by == ident.user_id or (not e.owner_id and _staff(ident) and _in_college(ident, e.college_id))}


def delete_entry(s: Session, ident, eid: str) -> None:
    e = s.get(CalendarEntry, eid)
    if not e or (e.owner_id and e.owner_id != ident.user_id) or not _entry_out(e, ident)["can_delete"]:
        raise NotFound("Entry not found", code="entry_not_found")
    s.delete(e)


def feed(s: Session, ident, frm: str | None, to: str | None) -> dict:
    college = _college(s, ident)
    a = _check_day(frm, "From") or (date.today() - timedelta(days=7)).isoformat()
    b = _check_day(to, "To") or (date.today() + timedelta(days=60)).isoformat()
    if b < a or (date.fromisoformat(b) - date.fromisoformat(a)).days > 400:
        raise BadRequest("Choose a range of up to 400 days", code="bad_range")
    year = None
    if ident.has_role("student"):
        lr = _learner(s, ident.user_id)
        year = lr.year_no if lr else None
    rows = s.execute(select(CalendarEntry).where(
        CalendarEntry.college_id == college,
        or_(CalendarEntry.owner_id.is_(None), CalendarEntry.owner_id == ident.user_id),
        CalendarEntry.starts_on <= b,
        or_(CalendarEntry.ends_on >= a, CalendarEntry.starts_on >= a))).scalars()
    items = [_entry_out(e, ident) for e in rows if not (year and e.year_no and e.year_no != year)]
    da = datetime.fromisoformat(a + "T00:00:00+00:00")
    db = datetime.fromisoformat(b + "T23:59:59+00:00")
    for c in s.execute(select(ClassSession).where(ClassSession.college_id == college, ClassSession.starts_at >= da,
                                                  ClassSession.starts_at <= db, ClassSession.cancelled.is_(False))).scalars():
        if year and c.year_no and c.year_no != year:
            continue
        st = _aware(c.starts_at)
        items.append({"id": c.id, "source": "class", "kind": "class", "title": c.title, "starts_on": st.date().isoformat(),
                      "ends_on": None, "at_time": st.strftime("%H:%M"), "starts_at": _iso(st), "audience": c.audience,
                      "year_no": c.year_no, "notes": c.teacher_name, "personal": False, "can_delete": False})
    items.sort(key=lambda x: (x["starts_on"], x.get("at_time") or ""))
    today = date.today().isoformat()
    soon = (date.today() + timedelta(days=3)).isoformat()
    reminders = [x for x in items if today <= x["starts_on"] <= soon or (x.get("ends_on") and x["starts_on"] <= today <= x["ends_on"])]
    return {"from": a, "to": b, "items": items, "reminders": reminders, "can_add_college": _staff(ident)}


def ics(s: Session, ident) -> bytes:
    f = feed(s, ident, (date.today() - timedelta(days=30)).isoformat(), (date.today() + timedelta(days=365)).isoformat())

    def esc(t: str | None) -> str:
        return (t or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//LARE//Academic calendar//EN", "CALSCALE:GREGORIAN"]
    stamp = _now().strftime("%Y%m%dT%H%M%SZ")
    for x in f["items"]:
        lines += ["BEGIN:VEVENT", f"UID:{x['id']}@lare", f"DTSTAMP:{stamp}", f"SUMMARY:{esc(x['title'])}"]
        if x.get("starts_at"):
            st = datetime.fromisoformat(x["starts_at"]).astimezone(timezone.utc)
            lines.append(f"DTSTART:{st.strftime('%Y%m%dT%H%M%SZ')}")
        else:
            d0 = date.fromisoformat(x["starts_on"])
            d1 = date.fromisoformat(x["ends_on"]) if x.get("ends_on") else d0
            lines += [f"DTSTART;VALUE=DATE:{d0.strftime('%Y%m%d')}", f"DTEND;VALUE=DATE:{(d1 + timedelta(days=1)).strftime('%Y%m%d')}"]
        if x.get("notes"):
            lines.append(f"DESCRIPTION:{esc(x['notes'])}")
        lines += ["BEGIN:VALARM", "TRIGGER:-PT12H", "ACTION:DISPLAY", f"DESCRIPTION:{esc(x['title'])}", "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n").encode()
