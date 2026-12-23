"""Offers and onboarding, soft-skills modules and LinkedIn profile review.

Offers: a student records each offer (company, role, CTC or stipend, dates,
letter link); the placement cell verifies it. Verified offers drive the
college's placement numbers, which are exported for reports. Pre-joining tasks
can be added by the student or, for every offer from one company, by staff.
A student can mark only one offer as joined.

Soft skills: short workplace modules (email etiquette, teamwork, professional
behaviour, LinkedIn, time management, meetings), each with a five-question
quiz; 80% passes. LinkedIn review checks a headline and About section by rules,
with AI suggestions when AI is on.
"""
from __future__ import annotations

import re
import statistics
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound
from lare_common.exports import to_xlsx_book
from lare_common.security import new_id

from . import speech
from .models import Learner, Offer, SoftSkillProgress

PLATFORM = ("super_admin", "company_admin")
STAFF = ("super_admin", "company_admin", "college_admin", "tpo", "principal", "dean", "hod")
STATUS_NEXT = {
    "received": {"accepted", "declined"},
    "accepted": {"joined", "declined"},
    "declined": set(),
    "joined": set(),
    "revoked": set(),
}
_URL = re.compile(r"^https://\S{4,}$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PASS_PCT = 80.0


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _iso(d):
    if d is None:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()


def _learner(s: Session, user_id: str) -> Learner | None:
    return s.execute(select(Learner).where(Learner.user_id == user_id)).scalars().first()


def _date(v: str | None, label: str) -> str | None:
    if not v:
        return None
    if not _DATE.match(v):
        raise BadRequest(f"{label} must be a date (YYYY-MM-DD)", code="bad_date")
    try:
        date.fromisoformat(v)
    except ValueError as e:
        raise BadRequest(f"{label} is not a real date", code="bad_date") from e
    return v


def _staff_scope(ident, college_id: str | None) -> str | None:
    if ident.has_role(*PLATFORM):
        return college_id or None
    mine = list(ident.college_ids or [])
    if college_id and college_id not in mine:
        raise Forbidden("You can only see your own college", code="college_out_of_scope")
    if not mine:
        raise Forbidden("Your account is not linked to a college", code="no_college")
    return college_id or mine[0]


def _can_staff(ident, o: Offer) -> bool:
    return ident.has_role(*PLATFORM) or (ident.has_role(*STAFF) and o.college_id in (ident.college_ids or []))


def offer_out(o: Offer, lr: Learner | None = None, staff: bool = False) -> dict:
    out = {"id": o.id, "company": o.company, "role": o.role, "offer_type": o.offer_type, "ctc_lpa": o.ctc_lpa,
           "stipend_month": o.stipend_month, "location": o.location, "offer_date": o.offer_date,
           "joining_date": o.joining_date, "letter_url": o.letter_url, "status": o.status,
           "verified": bool(o.verified_at), "verified_at": _iso(o.verified_at), "staff_note": o.staff_note,
           "tasks": o.tasks or [], "created_at": _iso(o.created_at)}
    if staff:
        out["student"] = {"user_id": o.user_id, "name": lr.full_name if lr else None,
                          "roll_no": lr.roll_no if lr else None, "branch_id": lr.branch_id if lr else None}
    return out


def _apply(o: Offer, data, sent: set[str]) -> None:
    for k in ("company", "role", "location"):
        if k in sent:
            v = (getattr(data, k) or "").strip()
            if k in ("company", "role") and not v:
                raise BadRequest(f"{k.title()} is required", code="required")
            setattr(o, k, v[:255] or None)
    if "offer_type" in sent and data.offer_type:
        o.offer_type = data.offer_type
    for k in ("ctc_lpa", "stipend_month"):
        if k in sent:
            setattr(o, k, getattr(data, k))
    if "offer_date" in sent:
        o.offer_date = _date(data.offer_date, "Offer date")
    if "joining_date" in sent:
        o.joining_date = _date(data.joining_date, "Joining date")
    if "letter_url" in sent:
        u = (data.letter_url or "").strip()
        if u and not _URL.match(u):
            raise BadRequest("The offer letter link must start with https://", code="bad_url")
        o.letter_url = u or None
    if o.offer_type in ("full_time", "ppo") and o.ctc_lpa is None:
        raise BadRequest("Give the CTC in lakhs a year", code="ctc_required")


def add_offer(s: Session, ident, data) -> dict:
    lr = _learner(s, ident.user_id)
    if len(s.execute(select(Offer.id).where(Offer.user_id == ident.user_id)).scalars().all()) >= 20:
        raise Conflict("You can record at most 20 offers", code="too_many_offers")
    o = Offer(user_id=ident.user_id, college_id=lr.college_id if lr else (ident.college_ids or [None])[0],
              company="", role="", offer_type="full_time", tasks=[])
    _apply(o, data, data.model_fields_set | {"company", "role"})
    s.add(o)
    s.flush()
    return offer_out(o)


def my_offers(s: Session, ident) -> list[dict]:
    return [offer_out(o) for o in s.execute(select(Offer).where(Offer.user_id == ident.user_id)
                                            .order_by(Offer.created_at.desc())).scalars()]


def _own(s: Session, ident, oid: str) -> Offer:
    o = s.get(Offer, oid)
    if not o or o.user_id != ident.user_id:
        raise NotFound("Offer not found", code="offer_not_found")
    return o


def patch_offer(s: Session, ident, oid: str, data) -> dict:
    o = _own(s, ident, oid)
    sent = data.model_fields_set
    details = sent - {"status", "joining_date"}
    if details and o.verified_at:
        raise Conflict("A verified offer's details can only be changed by the placement cell", code="offer_verified")
    if "status" in sent and data.status and data.status != o.status:
        if data.status not in STATUS_NEXT.get(o.status, set()):
            raise Conflict(f"An offer that is {o.status} cannot become {data.status}", code="bad_offer_status")
        if data.status == "joined":
            other = s.execute(select(Offer.id).where(Offer.user_id == ident.user_id, Offer.status == "joined",
                                                     Offer.id != o.id)).first()
            if other:
                raise Conflict("You have already marked another offer as joined", code="already_joined")
        o.status = data.status
    _apply(o, data, sent - {"status"})
    s.flush()
    return offer_out(o)


def delete_offer(s: Session, ident, oid: str) -> None:
    o = _own(s, ident, oid)
    if o.verified_at:
        raise Conflict("A verified offer cannot be deleted; ask the placement cell", code="offer_verified")
    s.delete(o)


def _task(data) -> dict:
    title = (data.title or "").strip()
    if len(title) < 3:
        raise BadRequest("Give the task a title", code="required")
    link = (data.link or "").strip()
    if link and not _URL.match(link):
        raise BadRequest("Task links must start with https://", code="bad_url")
    return {"id": new_id(), "title": title[:255], "due": _date(data.due, "Due date"), "link": link or None,
            "done": False}


def add_task(s: Session, ident, oid: str, data) -> dict:
    o = s.get(Offer, oid)
    if not o or not (o.user_id == ident.user_id or _can_staff(ident, o)):
        raise NotFound("Offer not found", code="offer_not_found")
    tasks = list(o.tasks or [])
    if len(tasks) >= 30:
        raise Conflict("An offer can have at most 30 tasks", code="too_many_tasks")
    t = _task(data)
    t["added_by"] = "staff" if o.user_id != ident.user_id else "student"
    tasks.append(t)
    o.tasks = tasks
    s.flush()
    return offer_out(o)


def set_task(s: Session, ident, oid: str, tid: str, done: bool | None, remove: bool = False) -> dict:
    o = _own(s, ident, oid)
    tasks = list(o.tasks or [])
    hit = [t for t in tasks if t.get("id") == tid]
    if not hit:
        raise NotFound("Task not found", code="task_not_found")
    if remove:
        if hit[0].get("added_by") == "staff":
            raise Forbidden("Tasks set by the placement cell cannot be removed", code="forbidden")
        tasks = [t for t in tasks if t.get("id") != tid]
    else:
        tasks = [{**t, "done": bool(done)} if t.get("id") == tid else t for t in tasks]
    o.tasks = tasks
    s.flush()
    return offer_out(o)


# ---------------------------------------------------------------- staff
def _rows(s: Session, college: str | None, status: str | None = None, verified: str | None = None):
    q = select(Offer)
    if college:
        q = q.where(Offer.college_id == college)
    if status:
        q = q.where(Offer.status == status)
    if verified == "yes":
        q = q.where(Offer.verified_at.is_not(None))
    elif verified == "no":
        q = q.where(Offer.verified_at.is_(None))
    offers = list(s.execute(q.order_by(Offer.created_at.desc())).scalars())
    uids = {o.user_id for o in offers}
    learners = {lr.user_id: lr for lr in s.execute(select(Learner).where(Learner.user_id.in_(uids))).scalars()} if uids else {}
    return offers, learners


def staff_list(s: Session, ident, college_id: str | None, status: str | None, verified: str | None) -> list[dict]:
    college = _staff_scope(ident, college_id)
    offers, learners = _rows(s, college, status, verified)
    return [offer_out(o, learners.get(o.user_id), staff=True) for o in offers[:1000]]


def verify(s: Session, ident, oid: str, data) -> dict:
    o = s.get(Offer, oid)
    if not o or not _can_staff(ident, o):
        raise NotFound("Offer not found", code="offer_not_found")
    if data.verified:
        o.verified_by, o.verified_at = ident.user_id, _now()
    else:
        o.verified_by, o.verified_at = None, None
    if data.revoke:
        o.status = "revoked"
    if data.note is not None:
        o.staff_note = data.note.strip()[:1000] or None
    s.flush()
    return offer_out(o)


def bulk_task(s: Session, ident, data) -> dict:
    college = _staff_scope(ident, data.college_id)
    q = select(Offer).where(Offer.company.ilike(data.company.strip()), Offer.status.in_(("received", "accepted")))
    if college:
        q = q.where(Offer.college_id == college)
    n = 0
    for o in s.execute(q).scalars():
        tasks = list(o.tasks or [])
        if len(tasks) >= 30:
            continue
        tasks.append({**_task(data), "added_by": "staff"})
        o.tasks = tasks
        n += 1
    s.flush()
    return {"offers_updated": n}


def summary(s: Session, ident, college_id: str | None) -> dict:
    college = _staff_scope(ident, college_id)
    offers, learners = _rows(s, college)
    live = [o for o in offers if o.status not in ("declined", "revoked")]
    verified = [o for o in live if o.verified_at]
    ft = [o.ctc_lpa for o in verified if o.offer_type in ("full_time", "ppo") and o.ctc_lpa]
    companies: dict[str, dict] = {}
    for o in verified:
        c = companies.setdefault(o.company.strip().lower(), {"company": o.company.strip(), "offers": 0, "students": set(), "max_ctc": None})
        c["offers"] += 1
        c["students"].add(o.user_id)
        if o.ctc_lpa:
            c["max_ctc"] = max(c["max_ctc"] or 0, o.ctc_lpa)
    eligible = None
    if college:
        eligible = len(list(s.execute(select(Learner.id).where(Learner.college_id == college,
                                                               Learner.year_no >= 4, Learner.status == "active")).scalars()))
    placed = {o.user_id for o in verified if o.offer_type in ("full_time", "ppo")}
    return {
        "college_id": college, "offers": len(live), "verified": len(verified), "pending": len(live) - len(verified),
        "students_placed": len(placed), "final_year_students": eligible,
        "placement_pct": round(100 * len(placed) / eligible, 1) if eligible else None,
        "multiple_offers": sum(1 for u in placed if sum(1 for o in verified if o.user_id == u) > 1),
        "highest_ctc": max(ft) if ft else None, "median_ctc": round(statistics.median(ft), 2) if ft else None,
        "average_ctc": round(sum(ft) / len(ft), 2) if ft else None,
        "internships": sum(1 for o in verified if o.offer_type == "internship"),
        "joined": sum(1 for o in verified if o.status == "joined"),
        "companies": sorted([{**c, "students": len(c["students"])} for c in companies.values()],
                            key=lambda c: -c["offers"]),
    }


def workbook(s: Session, ident, college_id: str | None) -> tuple[bytes, str]:
    sm = summary(s, ident, college_id)
    offers, learners = _rows(s, sm["college_id"])
    rows = []
    for o in offers:
        lr = learners.get(o.user_id)
        rows.append([lr.roll_no if lr else "", lr.full_name if lr else "", o.company, o.role, o.offer_type,
                     o.ctc_lpa, o.stipend_month, o.location or "", o.offer_date or "", o.joining_date or "", o.status,
                     "Yes" if o.verified_at else "No"])
    summary_rows = [[k.replace("_", " ").capitalize(), v] for k, v in sm.items() if k not in ("companies", "college_id")]
    data = to_xlsx_book([
        ("Summary", ["Measure", "Value"], summary_rows),
        ("Offers", ["Roll no", "Name", "Company", "Role", "Type", "CTC (LPA)", "Stipend / month", "Location",
                    "Offer date", "Joining date", "Status", "Verified"], rows),
        ("Companies", ["Company", "Offers", "Students", "Highest CTC (LPA)"],
         [[c["company"], c["offers"], c["students"], c["max_ctc"]] for c in sm["companies"]]),
    ])
    return data, "placements.xlsx"


# ---------------------------------------------------------------- soft skills
def _q(text, options, answer, why):
    return {"q": text, "options": options, "answer": answer, "why": why}


MODULES = {
    "email-etiquette": {
        "title": "Email etiquette", "minutes": 12,
        "lessons": [
            ("Subject lines", ["Say what the email is about and what you need: 'Leave request: 23-24 Dec'.",
                               "Change the subject when the topic changes."]),
            ("Structure", ["Greeting, one line of context, the request, the details, a polite close.",
                           "One topic per email; use short paragraphs or a list."]),
            ("Tone", ["Write as you would speak to a senior colleague: polite and plain.",
                      "Avoid chat words (pls, u), all capitals and several exclamation marks."]),
            ("Reply-all and CC", ["CC people who need to know; use reply-all only when everyone needs the reply.",
                                  "Use BCC for large external lists to protect addresses."]),
        ],
        "quiz": [
            _q("Which subject line is best?", ["Hi", "Urgent!!!", "Request: access to the test server", "Question"], 2,
               "It says what the email is about and what is needed."),
            _q("When should you use reply-all?", ["Always", "When every person on the thread needs your reply", "Never", "Only to managers"], 1,
               "Reply-all sends your message to everyone; use it only when they all need it."),
            _q("Which close is most professional?", ["Cya", "Regards, Priya", "Thx", "Bye!!"], 1, "A short formal close with your name."),
            _q("You need help with two unrelated issues. You should:", ["Write one long email", "Write two emails", "Call instead", "Post on social media"], 1,
               "One topic per email keeps threads easy to track."),
            _q("What should you use for a mailing list of 200 external people?", ["To", "CC", "BCC", "Reply-all"], 2,
               "BCC keeps recipients' addresses private."),
        ],
    },
    "teamwork": {
        "title": "Teamwork", "minutes": 10,
        "lessons": [
            ("Working in a team", ["Agree goals, owners and deadlines at the start.",
                                   "Share progress early, including problems."]),
            ("Disagreeing well", ["Disagree about the idea, not the person.",
                                  "Offer an alternative with a reason, then support the team's decision."]),
            ("Credit and help", ["Give credit by name in meetings.", "Ask for help after a fair attempt; offer help when you can."]),
        ],
        "quiz": [
            _q("You will miss a deadline. When should you tell the team?", ["After the deadline", "As soon as you know", "Never", "Only if asked"], 1,
               "Early warning lets the team re-plan."),
            _q("A teammate's idea has a flaw. Best response:", ["Ignore it", "Point out the flaw and suggest an alternative", "Laugh", "Tell the manager privately"], 1,
               "Address the idea with a constructive alternative."),
            _q("The team chose an approach you argued against. You should:", ["Work against it", "Support the decision", "Leave the team", "Complain to others"], 1,
               "Disagree, then commit."),
            _q("A colleague solved a hard bug for you. In the stand-up you:", ["Say nothing", "Thank them by name", "Take credit", "Mention it next month"], 1,
               "Credit by name builds trust."),
            _q("When should you ask for help?", ["Immediately, before trying", "After a fair attempt", "Never", "Only at the deadline"], 1,
               "Try first, then ask with what you have tried."),
        ],
    },
    "professional-behaviour": {
        "title": "Professional behaviour", "minutes": 10,
        "lessons": [
            ("Reliability", ["Be on time; tell people early if you will be late.", "Do what you said you would, or say early that you cannot."]),
            ("Confidentiality", ["Do not share company code, data or client names outside work.",
                                 "Never post internal screenshots on social media."]),
            ("Feedback", ["Listen fully, ask what to change, thank the person.", "Act on it and follow up."]),
        ],
        "quiz": [
            _q("You will be 15 minutes late to a meeting. You should:", ["Arrive quietly", "Message the organiser before it starts", "Skip it", "Blame traffic later"], 1,
               "Tell people early."),
            _q("Can you post a screenshot of your company's internal dashboard on LinkedIn?", ["Yes", "Only if it looks good", "No", "Only on weekends"], 2,
               "Internal information stays internal."),
            _q("Your lead gives critical feedback on your code. Best first response:", ["Argue", "Listen and ask what to change", "Ignore it", "Complain"], 1,
               "Understand before responding."),
            _q("You promised a report by Friday but cannot finish. You:", ["Say nothing", "Tell your lead early with a new date", "Send half without a note", "Ask a friend to do it"], 1,
               "Reset expectations early."),
            _q("A client asks you for another client's details. You:", ["Share them", "Politely decline", "Share some", "Ask a colleague to share"], 1,
               "Client information is confidential."),
        ],
    },
    "linkedin": {
        "title": "LinkedIn profile building", "minutes": 12,
        "lessons": [
            ("Headline", ["Say what you do and what you are good at: 'Final-year CSE student | Java, Spring Boot | Built a 2,000-user app'.",
                          "Avoid only 'Student at X college'."]),
            ("About section", ["Three short paragraphs: who you are, what you have built, what you are looking for.",
                               "Use numbers: users, accuracy, time saved."]),
            ("Proof", ["Add projects with links, certificates and your coding ratings.", "Ask your guide or trainer for a recommendation."]),
            ("Activity", ["Post about what you learn or build once or twice a month.", "Comment thoughtfully; avoid only 'Congrats'."]),
        ],
        "quiz": [
            _q("Which headline is strongest?", ["Student", "Looking for job", "Final-year ECE | Embedded C, IoT | Built a smart-meter prototype", "Hi there"], 2,
               "It shows field, skills and proof."),
            _q("What makes an About section credible?", ["Long adjectives", "Specific results with numbers", "Quotes", "Emojis"], 1,
               "Numbers and outcomes are believable."),
            _q("Where should a project link go?", ["Nowhere", "In the Projects or Featured section", "Only in messages", "In the headline only"], 1,
               "Featured and Projects make proof easy to find."),
            _q("A good way to stay visible is:", ["Post daily memes", "Share what you built or learned once or twice a month", "Never post", "Send everyone requests"], 1,
               "Regular, useful posts work best."),
            _q("Who is a good person to ask for a recommendation?", ["A random connection", "Your project guide or trainer", "A celebrity", "Yourself"], 1,
               "Someone who has seen your work."),
        ],
    },
    "time-management": {
        "title": "Time management", "minutes": 8,
        "lessons": [
            ("Plan the day", ["List three important tasks first thing; do the hardest when you are fresh.",
                              "Block time for focused work and silence notifications."]),
            ("Estimate and buffer", ["Break work into pieces of under half a day.", "Add a buffer of about a fifth for surprises."]),
        ],
        "quiz": [
            _q("When is it usually best to do your hardest task?", ["Late night", "When you are most alert", "Never", "After meetings"], 1, "Match hard work to high energy."),
            _q("A task is estimated at 'about a week'. Better approach:", ["Accept it", "Break it into pieces under half a day", "Double it", "Skip planning"], 1,
               "Small pieces estimate better."),
            _q("Notifications during focused work should be:", ["On", "Off or muted", "Louder", "Forwarded"], 1, "Interruptions cost focus."),
            _q("A sensible buffer for estimates is about:", ["0%", "20%", "300%", "1000%"], 1, "A fifth covers most surprises."),
            _q("How many top tasks should you set for the day?", ["One to three", "Twenty", "None", "Everything"], 0, "A short list gets done."),
        ],
    },
    "meetings": {
        "title": "Meetings and calls", "minutes": 8,
        "lessons": [
            ("Before", ["Read the agenda; prepare one or two points.", "Test your microphone and camera for online calls."]),
            ("During", ["Mute when not speaking; keep updates short: done, next, blocked.", "Note decisions and owners."]),
            ("After", ["Send a short summary with action items when you organised the meeting."]),
        ],
        "quiz": [
            _q("A good stand-up update covers:", ["Your weekend", "Done, next, blocked", "Others' mistakes", "Everything in detail"], 1, "Short and useful."),
            _q("On a large call when not speaking you should:", ["Unmute", "Mute", "Leave", "Type loudly"], 1, "Mute to avoid noise."),
            _q("After a meeting you organised, send:", ["Nothing", "A summary with action items", "A meme", "The full recording only"], 1, "Summaries make decisions stick."),
            _q("Before joining an online interview call, you should:", ["Test your audio and video", "Join late", "Use mobile data in a crowd", "Eat"], 0,
               "Avoid technical surprises."),
            _q("What should you record during a meeting?", ["Decisions and owners", "Nothing", "Only jokes", "Who arrived late"], 0, "Decisions and owners are what matter."),
        ],
    },
}


def modules(s: Session, ident) -> list[dict]:
    prog = {p.module_key: p for p in s.execute(select(SoftSkillProgress).where(
        SoftSkillProgress.user_id == ident.user_id)).scalars()}
    return [{"key": k, "title": m["title"], "minutes": m["minutes"], "lessons": len(m["lessons"]),
             "best": prog[k].best if k in prog else None, "passed": bool(k in prog and prog[k].passed_at)}
            for k, m in MODULES.items()]


def module(key: str) -> dict:
    m = MODULES.get(key)
    if not m:
        raise NotFound("Module not found", code="module_not_found")
    return {"key": key, "title": m["title"], "minutes": m["minutes"],
            "lessons": [{"title": t, "points": pts} for t, pts in m["lessons"]],
            "quiz": [{"q": x["q"], "options": x["options"]} for x in m["quiz"]], "pass_pct": PASS_PCT}


def submit_quiz(s: Session, ident, key: str, answers: list) -> dict:
    m = MODULES.get(key)
    if not m:
        raise NotFound("Module not found", code="module_not_found")
    if not isinstance(answers, list) or len(answers) != len(m["quiz"]):
        raise BadRequest("Answer every question", code="answers_incomplete")
    results = []
    right = 0
    for q, a in zip(m["quiz"], answers):
        ok = a == q["answer"]
        right += ok
        results.append({"correct": ok, "answer": q["answer"], "why": q["why"]})
    pct = round(100 * right / len(m["quiz"]), 1)
    p = s.execute(select(SoftSkillProgress).where(SoftSkillProgress.user_id == ident.user_id,
                                                  SoftSkillProgress.module_key == key)).scalars().first()
    if not p:
        lr = _learner(s, ident.user_id)
        p = SoftSkillProgress(user_id=ident.user_id, module_key=key, best=0.0, attempts=0,
                              college_id=lr.college_id if lr else None)
        s.add(p)
    p.attempts = (p.attempts or 0) + 1
    p.best = max(p.best or 0.0, pct)
    if pct >= PASS_PCT and not p.passed_at:
        p.passed_at = _now()
    s.flush()
    return {"score": pct, "passed": pct >= PASS_PCT, "best": p.best, "results": results}


def soft_summary(s: Session, ident, college_id: str | None) -> dict:
    college = _staff_scope(ident, college_id)
    q = select(SoftSkillProgress)
    if college:
        q = q.where(SoftSkillProgress.college_id == college)
    rows = list(s.execute(q).scalars())
    out = []
    for k, m in MODULES.items():
        r = [x for x in rows if x.module_key == k]
        out.append({"key": k, "title": m["title"], "started": len(r), "passed": sum(1 for x in r if x.passed_at),
                    "average_best": round(sum(x.best for x in r) / len(r), 1) if r else None})
    return {"college_id": college, "modules": out}


# ---------------------------------------------------------------- LinkedIn review
def linkedin_review(headline: str, about: str) -> dict:
    headline, about = (headline or "").strip(), (about or "").strip()
    if not headline and not about:
        raise BadRequest("Paste your headline or About section", code="empty")
    issues, good = [], []
    score = 100
    if not headline:
        issues.append("Add a headline.")
        score -= 25
    else:
        if len(headline) < 30:
            issues.append("Your headline is short: add your field, two or three skills and one result.")
            score -= 15
        if "|" in headline or "," in headline:
            good.append("The headline separates field and skills.")
        if re.fullmatch(r"(?i)\s*(student|fresher|looking for (a )?job)[^|,]*", headline):
            issues.append("Say what you do and can do, not only 'student' or 'looking for a job'.")
            score -= 15
    words = len(re.findall(r"[A-Za-z']+", about))
    if not about:
        issues.append("Add an About section of 80 to 250 words.")
        score -= 25
    else:
        if words < 60:
            issues.append(f"Your About section is {words} words; aim for 80 to 250.")
            score -= 10
        elif words > 300:
            issues.append(f"Your About section is {words} words; keep it under 250.")
            score -= 5
        else:
            good.append("Good length for the About section.")
        if re.search(r"\d", about):
            good.append("Uses numbers to show results.")
        else:
            issues.append("Add numbers: users, accuracy, rank, time saved.")
            score -= 10
        if not re.search(r"(?i)\b(built|developed|designed|created|led|won|improved|deployed)\b", about):
            issues.append("Use action words such as built, led, improved, deployed.")
            score -= 5
        if not re.search(r"(?i)\b(looking for|open to|seeking|interested in)\b", about):
            issues.append("End with what you are looking for (role, field, location).")
            score -= 5
        if re.search(r"(?i)\b(hardworking|passionate|dedicated|go-getter)\b", about) and not re.search(r"\d", about):
            issues.append("Back adjectives like 'passionate' with evidence.")
            score -= 5
    out = {"score": max(0, score), "good": good, "issues": issues, "suggested_headline": None, "graded_by": "rules"}
    ai = speech.ai_json(
        "You review LinkedIn profiles of Indian engineering students. Be specific and brief.",
        f"Headline: {headline[:300]}\nAbout:\n{about[:3000]}\n\n"
        'Return JSON only: {"issues": ["..."], "suggested_headline": "...", "suggested_about": "..."}', 900)
    if ai:
        out["issues"] = out["issues"] + [str(x) for x in (ai.get("issues") or [])][:5]
        out["suggested_headline"] = str(ai.get("suggested_headline") or "")[:220] or None
        out["suggested_about"] = str(ai.get("suggested_about") or "")[:3000] or None
        out["graded_by"] = "ai"
    return out
