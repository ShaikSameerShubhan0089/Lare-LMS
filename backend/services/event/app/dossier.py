"""The IQAC activity file: one PDF per completed activity, in the order the
college files it with its IQAC for NAAC and NBA.

Each activity type has its own structure (activity_types.py): a workshop has
permission, circular, poster, inauguration, a day-wise report and the closing
ceremony; an industrial visit has the request to the industry, its acceptance,
parents' consent, the faculty who went, the visit report and the thanks
letter; a sports meet has fixtures, results and the prize distribution; an NSS
camp has the place and beneficiaries, a day-wise report and news clippings.

Most of each file is drafted from the event's own records (dates, venue,
sessions, trainers, attendance, feedback, pre/post tests, winners'
certificates); staff check the drafts and add photos and scans. Photos are
event_photos rows tagged with the part they belong to ("day" + day_no for the
day-wise report, None for the gallery).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden

from . import activity_types as AT
from .core import Ctx, audit, aware, now, rules_of, student_name, user_label
from .models import (
    Attendance, Certificate, Enrollment, EventDossier, EventPhoto, EventRole, EventSession, SessionFeedback,
    SessionMaterial, Student,
)


# Who prepares the file: the activity's coordinators, the HOD and the cell
# chairperson; trainers write the day-wise report. The Principal / Dean
# ("head") and the IQAC coordinator read it, download it and verify it.
EDITORS = ("admin", "event_coordinator", "hod", "cell_chair", "trainer")
FULL_EDITORS = ("admin", "event_coordinator", "hod", "cell_chair")
VIEWERS = EDITORS + ("head", "iqac")
DOWNLOADERS = FULL_EDITORS + ("head", "iqac")
VERIFIERS = ("iqac", "head")
# Colleges are in India; sessions are stored in UTC and shown in IST.
IST = timezone(timedelta(hours=5, minutes=30), "IST")
ROLE_NAME = {"admin": "Event admin", "event_coordinator": "Coordinator", "hod": "HOD", "trainer": "Trainer",
             "mentor": "Mentor", "judge": "Judge", "industry_mentor": "Industry mentor"}


# ---------------------------------------------------------------- helpers
def _local(d: datetime | None) -> datetime | None:
    d = aware(d)
    return d.astimezone(IST) if d else None


def _fmt_day(iso_day: str | None) -> str:
    try:
        return date.fromisoformat(iso_day).strftime("%d %b %Y")
    except (TypeError, ValueError):
        return iso_day or ""


def _n_days(ev) -> int:
    try:
        return max(1, (date.fromisoformat(ev.end_date) - date.fromisoformat(ev.start_date)).days + 1)
    except (TypeError, ValueError):
        return 1


def _day_date(ev, day_no: int) -> str:
    try:
        return (date.fromisoformat(ev.start_date) + timedelta(days=day_no - 1)).isoformat()
    except (TypeError, ValueError):
        return ""


def _need_editor(c: Ctx) -> None:
    if not (c.has(*EDITORS) or c.is_super):
        raise Forbidden("Only event staff prepare the activity file", code="FORBIDDEN_ROLE")


def _row(s: Session, c: Ctx) -> EventDossier:
    d = s.execute(select(EventDossier).where(EventDossier.event_id == c.event.id)).scalar_one_or_none()
    if d is None:
        d = EventDossier(event_id=c.event.id, data={})
        s.add(d)
        s.flush()
    return d


def _records(s: Session, c: Ctx) -> dict:
    """What the event's own records say, day by day."""
    ev = c.event
    sessions = list(s.execute(select(EventSession).where(
        EventSession.event_id == ev.id, EventSession.status != "cancelled", EventSession.is_demo.is_(False))
        .order_by(EventSession.starts_at)).scalars())
    enrolled = list(s.execute(select(Enrollment, Student).join(Student, Student.id == Enrollment.student_id).where(
        Enrollment.event_id == ev.id, Enrollment.status != "removed")).all())
    batch_of = {st.id: en.batch for en, st in enrolled}
    present = list(s.execute(select(Attendance.session_id, Attendance.student_id).where(
        Attendance.event_id == ev.id, Attendance.status == "present")).all())
    by_session: dict[str, set] = defaultdict(set)
    for sid, stid in present:
        by_session[sid].add(stid)
    materials: dict[str, list] = defaultdict(list)
    for m in s.execute(select(SessionMaterial).where(SessionMaterial.event_id == ev.id)).scalars():
        materials[m.session_id].append(m.title)
    fb = list(s.execute(select(SessionFeedback).where(SessionFeedback.event_id == ev.id)).scalars())
    fb_by: dict[str, list] = defaultdict(list)
    for f in fb:
        fb_by[f.session_id].append(f)
    names: dict[str, str] = {}

    def trainer(uid):
        if uid and uid not in names:
            names[uid] = user_label(s, ev.id, uid)
        return names.get(uid) if uid else None

    held_now = now()
    n = max([_n_days(ev)] + [x.day_no or 1 for x in sessions])
    days = []
    for d in range(1, n + 1):
        rows = []
        for x in (x for x in sessions if (x.day_no or 1) == d):
            expected = sum(1 for b in batch_of.values() if not x.batch or x.batch == b)
            held = x.status == "closed" or (aware(x.ends_at) and aware(x.ends_at) <= held_now)
            fbs = fb_by.get(x.id, [])
            st, en = _local(x.starts_at), _local(x.ends_at)
            rows.append({"id": x.id, "time": f"{st:%I:%M %p} - {en:%I:%M %p}" if st and en else "",
                         "name": x.name or x.code, "trainer": trainer(x.trainer_id), "room": x.room,
                         "batch": x.batch, "held": bool(held), "expected": expected,
                         "present": len(by_session.get(x.id, ())), "materials": materials.get(x.id, []),
                         "rating": round(sum(f.session_rating for f in fbs) / len(fbs), 2) if fbs else None})
        days.append({"day_no": d, "date": _day_date(ev, d), "sessions": rows})

    # per-student attendance over held sessions
    held_ids = [r["id"] for dd in days for r in dd["sessions"] if r["held"]]
    held_set = set(held_ids)
    att: dict[str, int] = defaultdict(int)
    for sid, stid in present:
        if sid in held_set:
            att[stid] += 1
    sess_by_id = {x.id: x for x in sessions}
    people = []
    for en, st in enrolled:
        due = sum(1 for sid in held_ids if not sess_by_id[sid].batch or sess_by_id[sid].batch == en.batch)
        people.append({"roll_no": st.roll_no, "name": student_name(st), "branch": st.branch,
                       "year": st.year, "section": st.section, "attended": att.get(st.id, 0), "due": due,
                       "pct": round(100 * att.get(st.id, 0) / due, 1) if due else None})
    people.sort(key=lambda r: (r["roll_no"] or ""))
    certs = s.execute(select(Certificate.id).where(Certificate.event_id == ev.id,
                                                   Certificate.revoked_at.is_(None))).all()
    exp_total = sum(r["expected"] for dd in days for r in dd["sessions"] if r["held"])
    pres_total = sum(r["present"] for dd in days for r in dd["sessions"] if r["held"])
    minimum = float(rules_of(ev).get("min_attendance_pct") or 75)
    try:
        from . import crt_tests
        tests = crt_tests.report(s, c)
        conf = tests.get("configured") or {}
        tests = {k: tests.get(k) for k in ("took_both", "avg_pre", "avg_post", "avg_gain", "improved")}
        tests["configured"] = bool(conf.get("pre") and conf.get("post"))
    except Exception:  # noqa: BLE001 — tests are optional
        tests = {"configured": False}

    def avg(v):
        return round(sum(v) / len(v), 2) if v else None
    trainer_names = sorted({v for v in names.values() if v})
    staff = []
    for r in s.execute(select(EventRole).where(EventRole.event_id == ev.id)).scalars():
        if r.role in ROLE_NAME and r.role != "admin":
            staff.append({"name": r.display_name or trainer(r.user_id) or "", "role": ROLE_NAME[r.role]})
    roll = {st.id: st for _, st in enrolled}
    winners = []
    for w in s.execute(select(Certificate).where(Certificate.event_id == ev.id, Certificate.revoked_at.is_(None),
                                                 Certificate.type.in_(("winner", "special")))).scalars():
        st = roll.get(w.student_id)
        winners.append({"title": w.title or w.type.title(), "name": w.name_on_cert, "roll_no": w.roll_no,
                        "branch": " ".join(str(x) for x in (st.branch, st.year) if x) if st else ""})
    return {
        "staff": staff, "winners": winners,
        "days": days, "people": people, "trainers": trainer_names,
        "stats": {"enrolled": len(enrolled), "sessions": sum(len(dd["sessions"]) for dd in days),
                  "held": len(held_ids), "attendance_pct": round(100 * pres_total / exp_total, 1) if exp_total else None,
                  "minimum": minimum, "met_minimum": sum(1 for p in people if p["pct"] is not None and p["pct"] >= minimum),
                  "certificates": len(certs), "feedback": len(fb),
                  "session_avg": avg([f.session_rating for f in fb]), "trainer_avg": avg([f.trainer_rating for f in fb]),
                  "tests": tests},
    }




def _template(c: Ctx, saved: dict) -> dict:
    return AT.get(saved.get("template") or c.event.type)


def _coordinator(rec: dict, data: dict) -> str:
    return data.get("coordinator") or next((x["name"] for x in rec["staff"] if x["role"] == "Coordinator" and x["name"]), "")


def _an(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def _dept(ev, data: dict) -> str:
    return (data.get("department") or ", ".join(ev.branches or [])).strip()


def _organiser(ev, data: dict) -> str:
    """'the Department of CSE', the cell that created it, or the college."""
    dept = _dept(ev, data)
    if dept:
        return f"the Department of {dept}"
    who = (ev.created_as or "").strip()
    if who and not who.lower().startswith(("principal", "dean", "college admin", "lare")):
        return who if who.lower().startswith("the ") else f"the {who}"
    return ev.college_name or "the college"


def _cap(t: str) -> str:
    return t[:1].upper() + t[1:]


def _letter_draft(variant: str, c: Ctx, rec: dict, data: dict, t: dict) -> dict:
    ev = c.event
    n = len(rec["days"])
    noun = t["noun"]
    dept = _dept(ev, data)
    org = _organiser(ev, data)
    venue = ev.venue or "the college"
    college = ev.college_name or "the college"
    coord = _coordinator(rec, data)
    desig = data.get("coordinator_designation") or "Programme coordinator"
    span = f"from {_fmt_day(ev.start_date)} to {_fmt_day(ev.end_date)}" if n > 1 else f"on {_fmt_day(ev.start_date)}"
    length = f"{n}-day " if n > 1 else ""
    visit = data.get("visit") or {}
    rp = data.get("resource") or {}
    company = visit.get("company") or "the industry"
    count = visit.get("count") or rec["stats"]["enrolled"] or "our"
    who = rp.get("name") or ", ".join(rec["trainers"]) or "the resource person"
    base = {"from_name": coord, "from_designation": desig}
    if variant == "permission":
        if t["type"] == "industrial_visit":
            subject = f"Request for permission to take students on an industrial visit to {company}"
            body = (f"Respected Sir / Madam,\n\n{_cap(org)} proposes to take {count} students on an "
                    f"industrial visit to {company}{', ' + visit['location'] if visit.get('location') else ''} {span}, "
                    "accompanied by faculty members. The visit will help the students see the practices of the industry "
                    "related to their course.\n\nWe kindly request your permission for the visit and for the "
                    "transport.\n\nThanking you,")
        else:
            subject = f"Request for permission to conduct {_an(length or noun)} {length}{noun} on \"{ev.name}\""
            body = (f"Respected Sir / Madam,\n\n{_cap(org)} proposes to conduct {_an(length or noun)} {length}"
                    f"{noun} on \"{ev.name}\" {span} at {venue}"
                    + (f", with {', '.join(rec['trainers'])} as resource person(s)" if rec["trainers"] else "") + ". "
                    + (f"{ev.description.strip()} " if ev.description else "")
                    + f"\n\nWe kindly request your permission to conduct the programme and to use {venue} for it."
                    "\n\nThanking you,")
        return {**base, "to": f"The Principal,\n{college}", "through": f"The Head of the Department, {dept}" if dept else "",
                "subject": subject, "body": body, "approved_by": "Principal"}
    if variant == "request":
        return {**base, "to": f"The HR Manager / Plant Head,\n{company}" + (f"\n{visit['location']}" if visit.get("location") else ""),
                "subject": "Request for permission for an industrial visit",
                "body": (f"Dear Sir / Madam,\n\nWe, {org}, {college}, wish to bring {count} students "
                         f"with faculty members to visit {company} {span}. The visit will give our students first-hand "
                         "exposure to industrial practice. We assure you that the students will follow every rule and "
                         "safety instruction of your organisation.\n\nWe request you to kindly permit the visit and let "
                         "us know a convenient date and time.\n\nThanking you,")}
    if variant == "invite":
        to = "\n".join(x for x in [rp.get("name"), ", ".join(x for x in [rp.get("designation"), rp.get("organisation")] if x)] if x)
        return {**base, "to": to or "The resource person",
                "subject": f"Invitation to address our students on \"{ev.name}\"",
                "body": (f"Respected Sir / Madam,\n\n{_cap(org)}, {college}, is organising {_an(noun)} {noun} "
                         f"on \"{ev.name}\" {span} at {venue}. Considering your expertise, we are pleased to invite you "
                         "as the resource person for the programme.\n\nWe look forward to your kind acceptance."
                         "\n\nThanking you,")}
    if variant == "thanks":
        if t["type"] == "industrial_visit":
            to, what = f"The HR Manager / Plant Head,\n{company}", f"for permitting our students to visit {company} {span}"
        else:
            to, what = who, f"for sharing your knowledge with our students at the {noun} on \"{ev.name}\" {span}"
        return {**base, "to": to, "subject": "Letter of thanks",
                "body": (f"Respected Sir / Madam,\n\nOn behalf of {org}, {college}, we thank you {what}. "
                         "The students found it very useful and we look forward to your continued support."
                         "\n\nThanking you,")}
    return base


def _circular_draft(c: Ctx, rec: dict, data: dict, t: dict) -> dict:
    ev = c.event
    n = len(rec["days"])
    noun = t["noun"]
    dept = _dept(ev, data)
    who = f"the Department of {dept}" if dept else "the college"
    span = f"from {_fmt_day(ev.start_date)} to {_fmt_day(ev.end_date)}" if n > 1 else f"on {_fmt_day(ev.start_date)}"
    first = next((r for dd in rec["days"] for r in dd["sessions"]), None)
    timing = f", {first['time']}" if first and first["time"] else ""
    length = f"{n}-day " if n > 1 else ""
    where = f" at {ev.venue}" if ev.venue else ""
    extra = {
        "industrial_visit": " Students going on the visit must submit the consent form signed by a parent, carry their "
                            "college ID card, wear formal dress and follow the instructions of the faculty and the industry.",
        "sports": " Students who wish to take part must register their names and events with the Physical Director.",
        "nss": " All NSS volunteers must attend. Volunteers are requested to carry their NSS ID.",
        "ncc": " All cadets must attend in uniform.",
        "hackathon": " Students must register their teams before the event.",
        "technical": " Interested students must register before the event.",
        "non_technical": " Interested students must register before the event.",
        "cultural": " Interested students must register their names and items with the coordinators.",
        "celebration": " All students and staff are requested to attend.",
    }.get(t["type"], f" Attendance will be taken. Certificates will be issued to students with at least "
                     f"{rec['stats']['minimum']:.0f}% attendance.")
    title = "an industrial visit" if t["type"] == "industrial_visit" else f"{_an(length or noun)} {length}{noun} on \"{ev.name}\""
    subject = f"{length}{noun} on \"{ev.name}\"" if t["type"] != "industrial_visit" else f"Industrial visit: {ev.name}"
    return {"subject": subject[:1].upper() + subject[1:],
            "body": (f"All the students of {who} are hereby informed that {title} will be held "
                     f"{span}{timing}{where}.{extra}"),
            "issued_by": "Principal"}


def _prefill(kind: str | None, rec: dict) -> list[dict]:
    if kind == "winners":
        return [{"event": "", "position": w["title"], "name": w["name"], "roll_no": w["roll_no"], "branch": w["branch"]}
                for w in rec["winners"]]
    if kind == "staff":
        return [{"name": x["name"], "designation": x["role"], "department": ""} for x in rec["staff"]
                if x["role"] in ("Coordinator", "HOD", "Mentor", "Trainer")]
    if kind == "sessions":
        return [{"event": r["name"], "game": r["name"], "date": _fmt_day(dd["date"]), "time": r["time"],
                 "venue": r["room"] or "", "coordinator": r["trainer"] or "", "category": r["batch"] or "", "teams": ""}
                for dd in rec["days"] for r in dd["sessions"]]
    return []


def _lines(v) -> list[str]:
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [x.strip(" -\u2022\t") for x in str(v or "").splitlines() if x.strip(" -\u2022\t")]


def _narrative_draft(c: Ctx, rec: dict, data: dict, t: dict) -> dict:
    """The event report, drafted from the event's records in plain words for staff to edit."""
    ev = c.event
    noun = t["noun"]
    n = len(rec["days"]) or 1
    org = _organiser(ev, data)
    college = ev.college_name or "the college"
    collab = (data.get("organised_by") or "").strip()
    span = (f"from **{_fmt_day(ev.start_date)}** to **{_fmt_day(ev.end_date)}**" if n > 1 and ev.end_date != ev.start_date
            else f"on **{_fmt_day(ev.start_date)}**")
    length = f"{n}-day " if n > 1 else ""
    stats = rec["stats"]
    people = stats["enrolled"]
    rp = data.get("resource") or {}
    rp_name = rp.get("name") or (rec["trainers"][0] if rec["trainers"] else "")
    rp_desc = ", ".join(x for x in (rp.get("designation"), rp.get("organisation")) if x)
    coord = _coordinator(rec, data)
    desig = data.get("coordinator_designation") or "Programme coordinator"
    venue = f" at {ev.venue}" if ev.venue else ""
    who = f"{people} students" if people else "the students"
    intro = (f"{_cap(org)}{', in collaboration with ' + collab if collab else ''}, {college}, organised "
             f"{_an(length or noun)} {length}{noun} on **\"{ev.name}\"** {span}{venue}. The programme was attended by "
             f"{who}" + (f" of **{', '.join(ev.branches)}**" if ev.branches else "") + ".")
    if ev.description:
        intro += "\n" + ev.description.strip()
    objectives = _lines(data.get("objectives")) or [
        f"To introduce the participants to **{ev.name}** and its importance in their field.",
        "To give the participants practical knowledge from "
        + (f"**{rp_name}**" if rp_name else "experts in the field") + ".",
        "To encourage the participants to apply what they learn in their studies, projects and careers.",
    ]
    inaug = (data.get("inauguration") or {}).get("summary") or (
        f"The {noun} began with an inaugural session in the presence of the Principal, the Head of the Department, "
        "faculty members and the participants. The coordinator welcomed the gathering"
        + (f" and introduced the resource person, **{rp_name}**" if rp_name else "") + ".")
    resource = (f"The session was delivered by **{rp_name}**" + (f", **{rp_desc}**" if rp_desc else "") + "."
                if rp_name else "")
    day_notes = [d.get("summary") for d in (data.get("days") or {}).values() if isinstance(d, dict) and d.get("summary")]
    talk = (data.get("talk") or {}).get("summary") or (data.get("fest") or {}).get("summary") \
        or (data.get("matches") or {}).get("summary") or (data.get("visit") or {}).get("summary")
    topics = [r["name"] for dd in rec["days"] for r in dd["sessions"] if r["name"]]
    highlights = talk or " ".join(day_notes) or (
        f"The {noun} covered " + ", ".join(topics[:8]) + "." if topics else "")
    interaction = ("The participants took part in the question-and-answer session and clarified their doubts with "
                   + (f"**{rp_name}**" if rp_name else "the resource person") + ".")
    if stats["feedback"]:
        interaction += (f" {stats['feedback']} feedback responses were received"
                        + (f", with an average rating of **{stats['session_avg']} out of 5**" if stats["session_avg"] else "")
                        + ".")
    outcomes = _lines(data.get("outcomes")) or [
        f"Understood the key ideas of **{ev.name}**.",
        "Gained practical knowledge they can use in their studies and projects.",
        "Became aware of the opportunities and careers related to the topic.",
    ]
    impact = ""
    if stats["attendance_pct"] is not None:
        impact = (f"The overall attendance was **{stats['attendance_pct']}%**, and {stats['met_minimum']} participants "
                  f"attended at least {stats['minimum']:.0f}% of the sessions.")
        if stats["certificates"]:
            impact += f" {stats['certificates']} certificates were issued."
    tests = stats.get("tests") or {}
    if tests.get("configured") and tests.get("took_both"):
        impact += (f" The average score rose from {tests.get('avg_pre')}% in the pre-test to {tests.get('avg_post')}% "
                   "in the post-test.")
    thanks = (f"The programme concluded with a vote of thanks by **{coord}**, {desig}, " if coord
              else "The programme concluded with a vote of thanks, ") + (
        "who thanked the Management, the Principal, " + ("the resource person, " if rp_name else "")
        + "the faculty members and all the participants.")
    conclusion = (f"The {noun} on **\"{ev.name}\"** was informative and useful to the participants. "
                  f"{_cap(org)} will continue to organise such programmes for its students.")
    # "Report on Expert Talk on “X”", or just "Report on “X”" when the name already says what it was.
    title = (f"Report on \u201c{ev.name}\u201d" if noun.lower() in (ev.name or "").lower()
             else f"Report on {_cap(noun)} on \u201c{ev.name}\u201d")
    held = (f"Held from {_fmt_day(ev.start_date)} to {_fmt_day(ev.end_date)}" if n > 1 and ev.end_date != ev.start_date
            else f"Held on {_fmt_day(ev.start_date)}")
    return {"title": title, "organised_by_line": _cap(org) if not org.startswith("the Department") else org.replace("the ", "", 1),
            "collaboration": f"in Collaboration with {collab}" if collab else "", "held": held,
            "introduction": intro, "objectives": "\n".join(objectives), "inaugural": inaug, "resource_person": resource,
            "highlights": highlights, "interaction": interaction, "links": "", "outcomes": "\n".join(outcomes),
            "impact": impact, "vote_of_thanks": thanks, "conclusion": conclusion,
            "gallery_caption": "Glimpses of the programme"}


def _drafts(c: Ctx, rec: dict, data: dict, t: dict) -> dict:
    """Ready-to-edit wording built from the event's details, per part."""
    ev = c.event
    out: dict = {"coordinator": _coordinator(rec, data),
                 "signatories": [{"role": "Programme coordinator", "name": _coordinator(rec, data)},
                                 {"role": "Head of the Department", "name": ""},
                                 {"role": "IQAC coordinator", "name": ""}, {"role": "Principal", "name": ""}]}
    for p in t["parts"]:
        k = p["key"]
        if p["kind"] == "narrative":
            out[k] = _narrative_draft(c, rec, data, t)
        elif p["kind"] == "letter":
            out[k] = _letter_draft(p["variant"], c, rec, data, t)
        elif p["kind"] == "circular":
            out[k] = _circular_draft(c, rec, data, t)
        elif p["kind"] == "ceremony":
            when = ev.end_date if k == "closing" else ev.start_date
            out[k] = {"date": when, "venue": ev.venue,
                      "agenda": [{"time": "", "item": i, "by": b} for i, b in AT.AGENDAS.get(p.get("agenda"), AT.AGENDAS["inauguration"])]}
        elif p["kind"] == "report":
            keys = {f[0] for f in p["fields"]}
            d = {}
            if "date" in keys:
                d["date"] = ev.start_date
            if "venue" in keys:
                d["venue"] = ev.venue
            for ck in ("count", "registrations", "volunteers", "players"):
                if ck in keys and rec["stats"]["enrolled"]:
                    d[ck] = str(rec["stats"]["enrolled"])
            first = next((r for dd in rec["days"] for r in dd["sessions"]), None)
            if "time" in keys and first:
                d["time"] = first["time"]
            if k == "resource" and rec["trainers"] and "name" in keys:
                d["name"] = rec["trainers"][0]
            out[k] = d
        elif p["kind"] == "table":
            out[k] = {"rows": _prefill(p.get("prefill"), rec)}
        elif p["kind"] == "days":
            days = {}
            for dd in rec["days"]:
                held = dd["sessions"]
                topics = "; ".join(r["name"] for r in held if r["name"])
                people = sorted({r["trainer"] for r in held if r["trainer"]})
                att = [f"{r['present']} of {r['expected']}" for r in held if r["held"]]
                mats = [m for r in held for m in r["materials"]]
                summary = (f"Day {dd['day_no']} ({_fmt_day(dd['date'])}) covered {topics or 'the planned activities'}"
                           + (f", handled by {', '.join(people)}" if people else "") + "."
                           + (f" Attendance: {'; '.join(att)}." if att else "")
                           + (f" Material shared: {', '.join(mats)}." if mats else ""))
                days[str(dd["day_no"])] = {"topics": topics, "resource_person": ", ".join(people), "summary": summary,
                                           "outcomes": ""}
            out["days"] = days
    return out


def _merge(draft, saved):
    """Saved values win; empty saved values fall back to the draft."""
    if isinstance(draft, dict) and isinstance(saved, dict):
        out = dict(draft)
        for k, v in saved.items():
            out[k] = _merge(draft.get(k), v) if k in draft else v
        return out
    if saved in (None, "", [], {}):
        return draft
    return saved


def _photos(s: Session, c: Ctx, with_data: bool = False) -> list:
    rows = s.execute(select(EventPhoto).where(EventPhoto.event_id == c.event.id)
                     .order_by(EventPhoto.created_at)).scalars().all()
    return list(rows) if with_data else [
        {"id": p.id, "section": p.section, "day_no": p.day_no, "caption": p.caption} for p in rows]


def _has_photo(photos, section, day=None) -> bool:
    for p in photos:
        sec = p["section"] if isinstance(p, dict) else p.section
        dn = p["day_no"] if isinstance(p, dict) else p.day_no
        if sec == section and (day is None or dn == day):
            return True
    return False


def _part_state(p: dict, file: dict, rec: dict, photos) -> tuple[bool, bool, str]:
    """(done, has_content, hint) for one part."""
    k, kind = p["key"], p["kind"]
    d = file.get(k) or {}
    pic = _has_photo(photos, k)
    if kind == "narrative":
        ok = bool((d.get("introduction") or "").strip() and (d.get("highlights") or "").strip()) and pic
        return ok, True, "Check the report, write the session highlights and add photos for the gallery."
    if kind == "letter":
        typed = bool(d.get("approved_on") if p["variant"] == "permission" else d.get("date"))
        return pic or typed, pic or typed, ("Add the approval date, or upload the signed letter." if p["variant"] == "permission"
                                            else "Add the letter date, or upload the signed copy.")
    if kind == "circular":
        return pic or bool(d.get("date")), pic or bool(d.get("date")), "Add the date and number, or upload the signed circular."
    if kind == "image":
        return pic, pic, p.get("hint") or "Upload it."
    if kind == "ceremony":
        ok = bool(d.get("summary")) and pic
        return ok, ok or bool(d.get("summary")) or pic, "Write the report and add photos."
    if kind == "report":
        ok = bool(d.get("summary")) and (pic or not p.get("photos"))
        filled = any(v for kk, v in d.items() if kk != "summary") or bool(d.get("summary"))
        return ok, filled or pic, "Write the report" + (" and add photos." if p.get("photos") else ".")
    if kind == "table":
        rows = [r for r in d.get("rows") or [] if any(str(v).strip() for v in r.values())]
        return bool(rows), bool(rows), "Add at least one row."
    if kind == "participants":
        return rec["stats"]["enrolled"] > 0, rec["stats"]["enrolled"] > 0, "Add the participants to the roster."
    return True, True, ""


def _checklist(t: dict, file: dict, rec: dict, photos) -> list[dict]:
    out = []
    for p in t["parts"]:
        if p["kind"] in ("summary", "signatures"):
            continue
        if p["kind"] == "days":
            for dd in rec["days"]:
                d = file.get("days", {}).get(str(dd["day_no"])) or {}
                out.append({"key": f"day-{dd['day_no']}", "part": "days", "label": f"Day {dd['day_no']} report and photos",
                            "done": bool(d.get("summary")) and _has_photo(photos, "day", dd["day_no"]),
                            "required": True, "hint": "Check the report and add that day's photos."})
            continue
        done, _, hint = _part_state(p, file, rec, photos)
        out.append({"key": p["key"], "part": p["key"], "label": p["title"], "done": done,
                    "required": p.get("required", True), "hint": hint})
    return out


# ---------------------------------------------------------------- API
def _assemble(s: Session, c: Ctx):
    rec = _records(s, c)
    saved = dict(_row(s, c).data or {})
    t = _template(c, saved)
    file = _merge(_drafts(c, rec, saved, t), saved)
    return rec, saved, t, file


def get(s: Session, c: Ctx) -> dict:
    if not (c.has(*VIEWERS) or c.is_super):
        raise Forbidden("Only event staff see the activity file", code="FORBIDDEN_ROLE")
    rec, saved, t, file = _assemble(s, c)
    photos = _photos(s, c)
    checks = _checklist(t, file, rec, photos)
    req = [x for x in checks if x["required"]]
    return {"template": AT.public(t["type"]), "types": AT.catalogue(), "levels": AT.LEVELS,
            "file": file, "records": {"days": rec["days"], "stats": rec["stats"], "trainers": rec["trainers"]},
            "photos": photos, "checklist": checks, "ready": all(x["done"] for x in req),
            "can_download": c.has(*DOWNLOADERS) or c.is_super,
            "can_edit_all": c.has(*FULL_EDITORS) or c.is_super,
            "can_edit": c.has(*EDITORS) or c.is_super,
            "can_verify": c.has(*VERIFIERS) or c.is_super,
            "verified": _verified(s, c), "verify_note": _row(s, c).verify_note}


def _verified(s: Session, c: Ctx) -> dict | None:
    row = _row(s, c)
    if not row.verified_at:
        return None
    return {"at": row.verified_at.isoformat(), "by": user_label(s, c.event.id, row.verified_by) if row.verified_by else None,
            "note": row.verify_note}


def verify(s: Session, c: Ctx, verified: bool, note: str | None) -> dict:
    """The IQAC coordinator (or the Principal) marks the file received and checked."""
    if not (c.has(*VERIFIERS) or c.is_super):
        raise Forbidden("Only the IQAC coordinator or the Principal verify activity files", code="FORBIDDEN_ROLE")
    row = _row(s, c)
    before = {"verified_at": row.verified_at.isoformat() if row.verified_at else None}
    if verified:
        row.verified_at, row.verified_by = now(), c.user_id
    else:
        row.verified_at = row.verified_by = None
    row.verify_note = (note or "").strip()[:1000] or None
    audit(s, c.user_id, c.event.id, "dossier", row.id, "verify", before,
          {"verified": verified}, note)
    s.flush()
    return get(s, c)


def register(s: Session, user_id: str, platform_roles, college_ids, college_id: str,
             frm: str | None = None, to: str | None = None) -> list[dict]:
    """Every activity of a college with its file's progress, for the IQAC."""
    from .core import PLATFORM_ADMIN, build_ctx, institution_access
    from .models import Event
    acc = institution_access(s, user_id, platform_roles, college_ids).get(college_id) or {}
    if not (PLATFORM_ADMIN & set(platform_roles or []) or acc.get("head") or acc.get("iqac")):
        raise Forbidden("Only the IQAC coordinator, Principal or Dean see the activity register", code="FORBIDDEN_ROLE")
    q = select(Event).where(Event.college_id == college_id, Event.deleted_at.is_(None))
    if frm:
        q = q.where(Event.end_date >= frm)
    if to:
        q = q.where(Event.start_date <= to)
    out = []
    for ev in s.execute(q.order_by(Event.start_date.desc()).limit(500)).scalars():
        c = build_ctx(s, ev.id, user_id, platform_roles, advance=False, college_ids=college_ids)
        rec, saved, t, file = _assemble(s, c)
        checks = [x for x in _checklist(t, file, rec, _photos(s, c)) if x["required"]]
        row = _row(s, c)
        out.append({"id": ev.id, "name": ev.name, "type": t["type"], "type_label": t["label"], "group": t["group"],
                    "start_date": ev.start_date, "end_date": ev.end_date, "branches": ev.branches or [],
                    "state": ev.state, "approval": ev.approval_status or "approved", "created_as": ev.created_as,
                    "participants": rec["stats"]["enrolled"], "done": sum(1 for x in checks if x["done"]),
                    "required": len(checks), "naac": t["naac"], "nba": t["nba"],
                    "verified_at": row.verified_at.isoformat() if row.verified_at else None,
                    "verified_by": user_label(s, ev.id, row.verified_by) if row.verified_by else None})
    return out


def save(s: Session, c: Ctx, data: dict) -> dict:
    _need_editor(c)
    row = _row(s, c)
    cur = dict(row.data or {})
    t = AT.get(data.get("template") or cur.get("template") or c.event.type)
    if data.get("template") and data["template"] not in AT.TYPES:
        raise BadRequest("Unknown activity type", code="BAD_TEMPLATE")
    allowed = set(AT.DETAIL_FIELDS) | {p["key"] for p in t["parts"]} | {"signatories", "days"}
    bad = [k for k in data if k not in allowed]
    if bad:
        raise BadRequest(f"Unknown part: {bad[0]}", code="BAD_FIELD")
    # Trainers write the day-wise report; the rest is for the coordinators.
    if not (c.has(*FULL_EDITORS) or c.is_super) and set(data) - {"days"}:
        raise Forbidden("Trainers can edit only the day-wise report", code="FORBIDDEN_ROLE")
    for k, v in data.items():
        if k == "days":
            if not isinstance(v, dict):
                raise BadRequest("Days are keyed by day number", code="BAD_FIELD")
            days = dict(cur.get("days") or {})
            for dk, dv in v.items():
                if not str(dk).isdigit() or not isinstance(dv, dict):
                    raise BadRequest("Days are keyed by day number", code="BAD_FIELD")
                days[str(int(dk))] = {**(days.get(str(int(dk))) or {}), **dv}
            cur["days"] = days
        elif isinstance(v, dict) and isinstance(cur.get(k), dict):
            cur[k] = {**cur[k], **v}
        else:
            cur[k] = v
    if len(str(cur)) > 400_000:
        raise BadRequest("The file is too long", code="TOO_LONG")
    row.data = cur
    row.updated_by = c.user_id
    if row.verified_at:   # a changed file needs the IQAC to check it again
        row.verified_at = row.verified_by = None
        row.verify_note = "Changed after verification; check again."
    audit(s, c.user_id, c.event.id, "dossier", row.id, "update", None, {"parts": sorted(data)})
    s.flush()
    return get(s, c)


# ---------------------------------------------------------------- the file (PDF and Word)
def _letter_block(d: dict, kind: str, college: str) -> tuple:
    """A typed letter or circular; the letterhead is already on every page."""
    if kind == "circular":
        return ("letter", {"ref": d.get("ref_no"), "date": _fmt_day(d.get("date")) if d.get("date") else "",
                           "heading": "CIRCULAR", "subject": d.get("subject"), "body": d.get("body"),
                           "sign_right": ("", d.get("issued_by") or "Principal", ""),
                           "note": "Copy to: all class teachers, notice boards, the IQAC."})
    frm = ", ".join(x for x in (d.get("from_name"), d.get("from_designation")) if x)
    out = {"ref": d.get("ref_no"), "date": _fmt_day(d.get("date")) if d.get("date") else "",
           "to": "To,\n" + _cap(d.get("to") or ""), "through": f"Through: {d['through']}" if d.get("through") else "",
           "from": f"From: {frm}" if frm else "", "subject": d.get("subject"), "body": d.get("body"),
           "sign_left": ("Yours faithfully,", d.get("from_name") or d.get("from_designation") or "",
                         d.get("from_designation") if d.get("from_name") else "")}
    if kind == "permission":
        out["sign_right"] = ("Approved / Permitted", d.get("approved_by") or "Principal",
                             f"on {_fmt_day(d['approved_on'])}" if d.get("approved_on") else "")
    return ("letter", out)


def _layout(s: Session, c: Ctx):
    if not (c.has(*DOWNLOADERS) or c.is_super):
        raise Forbidden("Only the coordinators, HOD, cell chairperson, Principal and IQAC download the activity file",
                        code="FORBIDDEN_ROLE")
    from .filedoc import Head
    from .studio import brand_for_pdf
    ev = c.event
    rec, saved, t, f = _assemble(s, c)
    photos = _photos(s, c, with_data=True)

    def by(sec, day=None):
        return [p for p in photos if p.section == sec and (day is None or p.day_no == day)]
    brand = brand_for_pdf(s, ev.college_id)
    college = (brand.college_name if brand and brand.college_name else ev.college_name) or ""
    dept = _dept(ev, f)
    head = Head(college=college, dept_line=f"Department of {dept}" if dept else "",
                tagline=(brand.tagline if brand else "") or "", accreditation=(brand.accreditation if brand else "") or "",
                address=(brand.address if brand else "") or "", contact=(brand.contact if brand else "") or "",
                logo=brand.logo if brand else None,
                letterhead=brand.letterhead if brand and brand.use_letterhead else None,
                primary=(brand.primary_color if brand else None) or "#1b2a5a",
                accent=(brand.accent_color if brand else None) or "#b91c1c")
    n = len(rec["days"])
    nr = f.get("narrative") or {}
    B: list[tuple] = []

    # ---- the report
    B.append(("title", [(nr.get("title") or ev.name, 12.5, True)] + [
        (x, 12, True) for x in ("Organised by", nr.get("organised_by_line"), nr.get("collaboration"), nr.get("held")) if x]))
    for key, label, kind in AT.NARRATIVE_SECTIONS:
        v = (nr.get(key) or "").strip()
        if key == "links":
            continue
        if not v:
            continue
        B.append(("h", label))
        if kind == "list":
            B.append(("ol", _lines(v)))
        elif kind == "bullets":
            B.append(("ul", _lines(v)))
        else:
            for para in [x for x in v.split("\n") if x.strip()]:
                B.append(("p", para.strip()))
        if key == "interaction":
            gal = by("narrative")
            if gal:
                B.append(("h", "Photo Gallery"))
                B.append(("gallery", [(ph.data, ph.caption or nr.get("gallery_caption") or "") for ph in gal]))
            links = _lines(nr.get("links"))
            if links:
                B.append(("h", "Links"))
                for u in links:
                    B.append(("p", u))
    sig = [(x.get("name") or "", x.get("role") or "") for x in (f.get("signatories") or []) if x.get("role")]
    B.append(("sign", sig))

    # ---- annexures: only the parts that have something in them
    no = 0

    def annex(title):
        nonlocal no
        no += 1
        B.append(("annex", f"Annexure {no}: {title}"))

    for p in t["parts"]:
        k, kind = p["key"], p["kind"]
        d = f.get(k) or {}
        pics = by(k)
        if kind in ("narrative", "signatures"):
            continue
        if kind in ("letter", "circular"):
            annex(p["title"])
            if pics:
                for i, ph in enumerate(pics):
                    if i:
                        annex(p["title"] + " (continued)")
                    B.append(("image", ph.data, ph.caption or ""))
            else:
                variant = "circular" if kind == "circular" else ("permission" if p["variant"] == "permission" else "letter")
                B.append(_letter_block(d, variant, college))
        elif kind == "image":
            if not pics:
                continue
            annex(p["title"])
            if p.get("full", True):
                for i, ph in enumerate(pics):
                    if i:
                        annex(p["title"] + " (continued)")
                    B.append(("image", ph.data, ph.caption or ""))
            else:
                B.append(("gallery", [(ph.data, ph.caption or "") for ph in pics]))
        elif kind == "ceremony":
            agenda = [a for a in (d.get("agenda") or []) if (a.get("item") or "").strip()]
            has_detail = d.get("summary") or pics or d.get("chief_guest") or any((a.get("time") or "").strip() for a in agenda)
            if not has_detail:
                continue
            annex(p["title"])
            B.append(("kv", [("Date", _fmt_day(d.get("date"))), ("Time", d.get("time")), ("Venue", d.get("venue")),
                             ("Chief guest", d.get("chief_guest")), ("Dignitaries", d.get("guests"))]))
            if agenda:
                B.append(("h", "Agenda"))
                B.append(("table", ["Time", "Programme", "By"],
                          [[a.get("time") or "", a.get("item"), a.get("by") or ""] for a in agenda], [16, 50, 34]))
            if d.get("summary"):
                B.append(("h", "Report"))
                B += [("p", x) for x in d["summary"].split("\n") if x.strip()]
            if pics:
                B.append(("gallery", [(ph.data, ph.caption or "") for ph in pics]))
        elif kind == "report":
            rows = [(fld[1], _fmt_day(d.get(fld[0])) if len(fld) > 2 and fld[2] == "date" else str(d.get(fld[0])))
                    for fld in p["fields"] if d.get(fld[0])]
            if not (d.get("summary") or pics):     # date and venue alone repeat the report
                continue
            annex(p["title"])
            B.append(("kv", rows))
            if d.get("summary"):
                B.append(("h", p.get("label") or "Report"))
                B += [("p", x) for x in d["summary"].split("\n") if x.strip()]
            if pics:
                B.append(("gallery", [(ph.data, ph.caption or "") for ph in pics]))
        elif kind == "table":
            cols = p["columns"]
            rows = [r for r in d.get("rows") or [] if any(str(v).strip() for v in r.values())]
            if not rows:
                continue
            body = [[str(i + 1)] + [str(r.get(c_[0], "") or "") for c_ in cols] for i, r in enumerate(rows)]
            if p.get("total"):
                tot = 0.0
                for r in rows:
                    try:
                        tot += float(str(r.get(p["total"]) or 0).replace(",", ""))
                    except ValueError:
                        pass
                body.append([""] + ["Total" if i == 0 else (f"{tot:,.2f}" if c_[0] == p["total"] else "")
                                    for i, c_ in enumerate(cols)])
            annex(p["title"])
            B.append(("table", ["S. No."] + [c_[1] for c_ in cols], body, [7] + [93 / len(cols)] * len(cols)))
            if pics:
                B.append(("gallery", [(ph.data, ph.caption or "") for ph in pics]))
        elif kind == "days":
            for dd in rec["days"]:
                dn = dd["day_no"]
                dv = (f.get("days") or {}).get(str(dn)) or {}
                sess = dd["sessions"]
                if not (sess or dv.get("summary") or by("day", dn)):
                    continue
                annex(f"Day {dn} report ({_fmt_day(dd['date'])})" if n > 1 else f"Report of the day ({_fmt_day(dd['date'])})")
                B.append(("kv", [("Topics", dv.get("topics")), ("Resource person", dv.get("resource_person"))]))
                if sess:
                    B.append(("table", ["Time", "Session", "Resource person", "Venue", "Present"],
                              [[r["time"], r["name"], r["trainer"] or "", r["room"] or "",
                                f"{r['present']} / {r['expected']}" if r["held"] else "Not held"] for r in sess],
                              [22, 30, 22, 14, 12]))
                if dv.get("summary"):
                    B.append(("h", "Report"))
                    B += [("p", x) for x in dv["summary"].split("\n") if x.strip()]
                if dv.get("outcomes"):
                    B.append(("h", "Outcomes"))
                    B += [("p", x) for x in dv["outcomes"].split("\n") if x.strip()]
                if by("day", dn):
                    B.append(("gallery", [(ph.data, ph.caption or "") for ph in by("day", dn)]))
        elif kind == "participants":
            if not rec["people"]:
                continue
            annex(p["title"])
            B.append(("table", ["S. No.", "Roll No.", "Name", "Branch", "Year / Sec", "Attended", "%"],
                      [[str(i + 1), r["roll_no"] or "", r["name"] or "", r["branch"] or "",
                        f"{r['year'] or ''} {r['section'] or ''}".strip(),
                        f"{r['attended']} / {r['due']}" if r["due"] else "-",
                        "" if r["pct"] is None else str(r["pct"])] for i, r in enumerate(rec["people"])],
                      [8, 15, 29, 12, 12, 13, 8]))
        elif kind == "summary":
            st = rec["stats"]
            if not st["enrolled"]:
                continue
            tt = st.get("tests") or {}
            dash = "-"
            annex(p["title"])
            rows = [["Participants", st["enrolled"]], ["Sessions planned / held", f"{st['sessions']} / {st['held']}"],
                    ["Overall attendance", f"{st['attendance_pct']}%" if st["attendance_pct"] is not None else dash],
                    [f"Participants with {st['minimum']:.0f}% attendance or more", st["met_minimum"]],
                    ["Certificates issued", st["certificates"]], ["Feedback responses", st["feedback"]],
                    ["Average session rating (out of 5)", st["session_avg"] if st["session_avg"] is not None else dash],
                    ["Average resource person rating (out of 5)", st["trainer_avg"] if st["trainer_avg"] is not None else dash]]
            if tt.get("configured") and tt.get("took_both"):
                rows += [["Pre-test average", f"{tt.get('avg_pre')}%"], ["Post-test average", f"{tt.get('avg_post')}%"],
                         ["Average improvement", f"{tt.get('avg_gain')} points"]]
            B.append(("table", ["Measure", "Value"], [[a, str(b)] for a, b in rows], [65, 35]))
    gallery = [ph for ph in photos if not ph.section]
    if gallery:
        annex("More photos")
        B.append(("gallery", [(ph.data, ph.caption or "") for ph in gallery]))
    head.footer_left = ""
    safe = "".join(ch if ch.isalnum() else "-" for ch in ev.name)[:50].strip("-")
    return head, B, f"{ev.name} - report", f"Report-{safe}-{ev.start_date}"


def build_pdf(s: Session, c: Ctx) -> tuple[bytes, str]:
    from .filedoc import to_pdf
    head, blocks, title, name = _layout(s, c)
    return to_pdf(head, blocks, title), name + ".pdf"


def build_docx(s: Session, c: Ctx) -> tuple[bytes, str]:
    from .filedoc import to_docx
    head, blocks, title, name = _layout(s, c)
    return to_docx(head, blocks, title), name + ".docx"
