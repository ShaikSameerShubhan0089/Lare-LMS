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
from .pdfgen import A4, Pdf, wrap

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


def _letter_draft(variant: str, c: Ctx, rec: dict, data: dict, t: dict) -> dict:
    ev = c.event
    n = len(rec["days"])
    noun = t["noun"]
    dept = data.get("department") or ", ".join(ev.branches or []) or "the department"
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
            body = (f"Respected Sir / Madam,\n\nThe Department of {dept} proposes to take {count} students on an "
                    f"industrial visit to {company}{', ' + visit['location'] if visit.get('location') else ''} {span}, "
                    "accompanied by faculty members. The visit will help the students see the practices of the industry "
                    "related to their course.\n\nWe kindly request your permission for the visit and for the "
                    "transport.\n\nThanking you,")
        else:
            subject = f"Request for permission to conduct {_an(length or noun)} {length}{noun} on \"{ev.name}\""
            body = (f"Respected Sir / Madam,\n\nThe Department of {dept} proposes to conduct {_an(length or noun)} {length}"
                    f"{noun} on \"{ev.name}\" {span} at {venue}"
                    + (f", with {', '.join(rec['trainers'])} as resource person(s)" if rec["trainers"] else "") + ". "
                    + (f"{ev.description.strip()} " if ev.description else "")
                    + f"\n\nWe kindly request your permission to conduct the programme and to use {venue} for it."
                    "\n\nThanking you,")
        return {**base, "to": f"The Principal,\n{college}", "through": f"The Head of the Department, {dept}",
                "subject": subject, "body": body, "approved_by": "Principal"}
    if variant == "request":
        return {**base, "to": f"The HR Manager / Plant Head,\n{company}" + (f"\n{visit['location']}" if visit.get("location") else ""),
                "subject": "Request for permission for an industrial visit",
                "body": (f"Dear Sir / Madam,\n\nWe, the Department of {dept}, {college}, wish to bring {count} students "
                         f"with faculty members to visit {company} {span}. The visit will give our students first-hand "
                         "exposure to industrial practice. We assure you that the students will follow every rule and "
                         "safety instruction of your organisation.\n\nWe request you to kindly permit the visit and let "
                         "us know a convenient date and time.\n\nThanking you,")}
    if variant == "invite":
        to = "\n".join(x for x in [rp.get("name"), ", ".join(x for x in [rp.get("designation"), rp.get("organisation")] if x)] if x)
        return {**base, "to": to or "The resource person",
                "subject": f"Invitation to address our students on \"{ev.name}\"",
                "body": (f"Respected Sir / Madam,\n\nThe Department of {dept}, {college}, is organising {_an(noun)} {noun} "
                         f"on \"{ev.name}\" {span} at {venue}. Considering your expertise, we are pleased to invite you "
                         "as the resource person for the programme.\n\nWe look forward to your kind acceptance."
                         "\n\nThanking you,")}
    if variant == "thanks":
        if t["type"] == "industrial_visit":
            to, what = f"The HR Manager / Plant Head,\n{company}", f"for permitting our students to visit {company} {span}"
        else:
            to, what = who, f"for sharing your knowledge with our students at the {noun} on \"{ev.name}\" {span}"
        return {**base, "to": to, "subject": "Letter of thanks",
                "body": (f"Respected Sir / Madam,\n\nOn behalf of the Department of {dept}, {college}, we thank you {what}. "
                         "The students found it very useful and we look forward to your continued support."
                         "\n\nThanking you,")}
    return base


def _circular_draft(c: Ctx, rec: dict, data: dict, t: dict) -> dict:
    ev = c.event
    n = len(rec["days"])
    noun = t["noun"]
    dept = data.get("department") or ", ".join(ev.branches or []) or "the department"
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
            "body": (f"All the students of the Department of {dept} are hereby informed that {title} will be held "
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


def _drafts(c: Ctx, rec: dict, data: dict, t: dict) -> dict:
    """Ready-to-edit wording built from the event's details, per part."""
    ev = c.event
    out: dict = {"coordinator": _coordinator(rec, data),
                 "signatories": [{"role": "Programme coordinator", "name": _coordinator(rec, data)},
                                 {"role": "Head of the Department", "name": ""},
                                 {"role": "IQAC coordinator", "name": ""}, {"role": "Principal", "name": ""}]}
    for p in t["parts"]:
        k = p["key"]
        if p["kind"] == "letter":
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


# ---------------------------------------------------------------- PDF
NAVY = (0.09, 0.16, 0.36)
GREY = (0.4, 0.42, 0.48)
M = 48  # page margin


class _Doc:
    """Flowing A4 portrait writer on top of the small Pdf class."""

    def __init__(self, title: str, footer: str):
        self.pdf = Pdf(title)
        self.footer = footer
        self.n = 0
        self.y = 0.0
        self.W, self.H = A4

    def new_page(self):
        self.pdf.page(A4)
        self.n += 1
        self.y = self.H - M
        self.pdf.text(M, 26, self.footer, 7.5, "F3", color=GREY)
        self.pdf.text(self.W - M, 26, f"Page {self.n}", 7.5, "F1", "right", GREY)

    def need(self, h: float):
        if self.y - h < M:
            self.new_page()

    def part(self, no: str, title: str):
        self.new_page()
        self.pdf.rect(0, self.H - 78, self.W, 78, fill=NAVY)
        self.pdf.text(M, self.H - 40, no, 10, "F2", color=(0.98, 0.78, 0.3))
        self.pdf.text(M, self.H - 62, title, 18, "F2", color=(1, 1, 1))
        self.y = self.H - 104

    def h(self, t: str, size: float = 12):
        self.need(size * 2.4)
        self.y -= 4
        self.pdf.text(M, self.y, t, size, "F2", color=NAVY)
        self.y -= size * 1.7

    def para(self, t: str, size: float = 10.5, font: str = "F1"):
        for line in wrap(t or "", size, self.W - 2 * M, font):
            self.need(size * 1.5)
            self.pdf.text(M, self.y, line, size, font)
            self.y -= size * 1.45
        self.y -= 4

    def kv(self, rows: list[tuple[str, str]], size: float = 10):
        for k, v in rows:
            if not v:
                continue
            lines = wrap(str(v), size, self.W - 2 * M - 150)
            self.need(size * 1.5 * len(lines))
            self.pdf.text(M, self.y, k, size, "F2", color=GREY)
            for ln in lines:
                self.pdf.text(M + 150, self.y, ln, size)
                self.y -= size * 1.45
        self.y -= 6

    def table(self, head: list[str], rows: list[list], widths: list[float], size: float = 9):
        total = self.W - 2 * M
        cols = [w * total / sum(widths) for w in widths]

        def header():
            self.need(size * 2.2 * 2)
            self.pdf.rect(M, self.y - size * 0.6, total, size * 1.9, fill=(0.93, 0.94, 0.97))
            x = M
            for t, w in zip(head, cols):
                self.pdf.text(x + 4, self.y + size * 0.15, t, size, "F2")
                x += w
            self.y -= size * 2.1
        header()
        if not rows:
            self.pdf.text(M + 4, self.y, "No records.", size, "F3", color=GREY)
            self.y -= size * 2
            return
        for i, r in enumerate(rows):
            cells = [wrap("" if v is None else str(v), size, w - 8) for v, w in zip(r, cols)]
            hgt = max(len(c) for c in cells) * size * 1.35 + 4
            if self.y - hgt < M:
                self.new_page()
                header()
            if i % 2:
                self.pdf.rect(M, self.y - hgt + size * 1.0, total, hgt, fill=(0.98, 0.98, 0.99))
            x = M
            for lines, w in zip(cells, cols):
                yy = self.y
                for ln in lines:
                    self.pdf.text(x + 4, yy, ln, size)
                    yy -= size * 1.35
                x += w
            self.y -= hgt
        self.y -= 8

    def photos(self, photos: list, per_row: int = 2):
        if not photos:
            return
        gap = 14
        bw = (self.W - 2 * M - gap * (per_row - 1)) / per_row
        bh = bw * 0.72
        for i, ph in enumerate(photos):
            col = i % per_row
            if col == 0:
                self.need(bh + 28)
            x = M + col * (bw + gap)
            top = self.y
            try:
                im = self.pdf.add_image(ph.data)
                self.pdf.rect(x, top - bh, bw, bh, fill=(0.96, 0.96, 0.97))
                self.pdf.image_fit(im, x, top - bh, bw, bh)
            except Exception:  # noqa: BLE001
                self.pdf.text(x, top - 20, "(image could not be embedded)", 9, "F3", color=GREY)
            if ph.caption:
                self.pdf.text(x + bw / 2, top - bh - 12, ph.caption[:80], 8.5, "F3", "center", GREY)
            if col == per_row - 1 or i == len(photos) - 1:
                self.y = top - bh - 26

    def full_image(self, ph, caption: str | None = None):
        """One scan or the poster, as large as the page allows."""
        self.need(200)
        try:
            im = self.pdf.add_image(ph.data)
            box_h = self.y - M - 20
            self.pdf.image_fit(im, M, M + 20, self.W - 2 * M, box_h)
        except Exception:  # noqa: BLE001
            self.pdf.text(M, self.y - 20, "(image could not be embedded)", 9, "F3", color=GREY)
        if caption or ph.caption:
            self.pdf.text(self.W / 2, M + 6, (caption or ph.caption)[:100], 8.5, "F3", "center", GREY)
        self.y = M


def _rgb(hex_: str | None, d=NAVY):
    try:
        return tuple(int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    except (TypeError, ValueError, IndexError):
        return d


def _brand_img(doc: _Doc, key: str):
    """The college's letterhead or logo as a PDF image, added once per file."""
    b = getattr(doc, "brand", None)
    data = getattr(b, key, None) if b else None
    if not data:
        return None
    cache = doc.__dict__.setdefault("_imgs", {})
    if key not in cache:
        try:
            cache[key] = doc.pdf.add_image(data)
        except Exception:  # noqa: BLE001 — a bad image must not break the file
            cache[key] = None
    return cache[key]


def _letterhead(doc: _Doc, college: str, dept_line: str | None):
    """The college's own letterhead image when it has one, else its logo, name,
    tagline and address set like a letterhead."""
    p, b = doc.pdf, getattr(doc, "brand", None)
    color = _rgb(b.primary_color) if b else NAVY
    img = _brand_img(doc, "letterhead") if b and b.use_letterhead else None
    if img:
        meta = next(i for i in p.images if i["name"] == img)
        w = doc.W - 2 * M
        h = min(130, w * meta["h"] / max(1, meta["w"]))
        p.image_fit(img, M, doc.y - h + 12, w, h)
        doc.y -= h - 4
    else:
        logo = _brand_img(doc, "logo")
        top = doc.y
        if logo:
            p.image_fit(logo, M, top - 48, 58, 58)
        name = (b.college_name if b and b.college_name else college) or ""
        p.text(doc.W / 2, doc.y, name, 14, "F2", "center", color)
        doc.y -= 15
        for line in [x for x in ((b.tagline, b.accreditation) if b else ()) if x]:
            p.text(doc.W / 2, doc.y, line, 9, "F3", "center", GREY)
            doc.y -= 12
        if b and b.address:
            p.text(doc.W / 2, doc.y, b.address[:110], 8.5, "F1", "center", GREY)
            doc.y -= 11
        if b and b.contact:
            p.text(doc.W / 2, doc.y, b.contact[:110], 8.5, "F1", "center", GREY)
            doc.y -= 11
        if logo:
            doc.y = min(doc.y, top - 54)
    if dept_line:
        doc.y -= 2
        p.text(doc.W / 2, doc.y, dept_line, 10, "F2" if img else "F1", "center", GREY)
        doc.y -= 12
    p.line(M, doc.y, doc.W - M, doc.y, color, 1.2)
    if b and b.accent_color:
        p.line(M, doc.y - 2.5, doc.W - M, doc.y - 2.5, _rgb(b.accent_color), 0.6)
    doc.y -= 22


def _letter(doc: _Doc, college: str, d: dict, kind: str):
    """A typed letter or circular on the college's letterhead."""
    p = doc.pdf
    _letterhead(doc, college, d.get("department_line"))
    ref = d.get("ref_no") or ""
    p.text(M, doc.y, f"Ref: {ref}" if ref else "", 10)
    p.text(doc.W - M, doc.y, f"Date: {_fmt_day(d.get('date'))}" if d.get("date") else "", 10, "F1", "right")
    doc.y -= 26
    if kind == "circular":
        p.text(doc.W / 2, doc.y, "CIRCULAR", 13, "F2", "center")
        doc.y -= 22
    else:
        doc.para("To,\n" + (d.get("to") or ""))
        if d.get("through"):
            doc.para("Through: " + d["through"])
        frm = ", ".join(x for x in (d.get("from_name"), d.get("from_designation")) if x)
        if frm:
            doc.para(f"From: {frm}")
    if d.get("subject"):
        doc.para("Subject: " + d["subject"], 10.5, "F2")
    doc.para(d.get("body") or "")
    doc.y -= 30
    if kind == "circular":
        doc.need(60)
        p.text(doc.W - M, doc.y, d.get("issued_by") or "Principal", 10.5, "F2", "right")
        doc.y -= 30
        doc.para("Copy to: all class teachers, notice boards, the IQAC.", 9, "F3")
    else:
        doc.need(90)
        p.text(M, doc.y, "Yours faithfully,", 10.5)
        p.text(M, doc.y - 40, d.get("from_name") or d.get("from_designation") or "", 10.5, "F2")
        if d.get("from_designation") and d.get("from_name"):
            p.text(M, doc.y - 54, d["from_designation"], 9, "F1", color=GREY)
        if kind != "permission":
            doc.y -= 70
            return
        p.text(doc.W - M, doc.y, "Approved / Permitted", 10.5, "F2", "right")
        p.text(doc.W - M, doc.y - 40, d.get("approved_by") or "Principal", 10.5, "F2", "right")
        if d.get("approved_on"):
            p.text(doc.W - M, doc.y - 54, f"on {_fmt_day(d['approved_on'])}", 9, "F1", "right", GREY)
        doc.y -= 70


def _ceremony(doc: _Doc, d: dict, photos: list):
    doc.kv([("Date", _fmt_day(d.get("date"))), ("Time", d.get("time")), ("Venue", d.get("venue")),
            ("Chief guest", d.get("chief_guest")), ("Dignitaries", d.get("guests"))])
    doc.h("Agenda", 11)
    agenda = [a for a in (d.get("agenda") or []) if (a.get("item") or "").strip()]
    doc.table(["Time", "Programme", "By"], [[a.get("time"), a.get("item"), a.get("by")] for a in agenda], [14, 52, 34])
    if d.get("summary"):
        doc.h("Report", 11)
        doc.para(d["summary"])
    if photos:
        doc.h("Photos", 11)
        doc.photos(photos)




def _scans(doc: _Doc, photos: list, full: bool = True):
    if full:
        for i, ph in enumerate(photos):
            if i:
                doc.new_page()
            doc.full_image(ph)
    else:
        doc.photos(photos)


def _render_part(doc: _Doc, p: dict, f: dict, rec: dict, by, college: str, dept: str, t: dict):
    k, kind = p["key"], p["kind"]
    d = f.get(k) or {}
    head = {**d, "department_line": f"Department of {dept}" if dept else ""}
    if kind == "letter":
        if by(k):
            _scans(doc, by(k))
        else:
            _letter(doc, college, head, "permission" if p["variant"] == "permission" else "letter")
    elif kind == "circular":
        if by(k):
            _scans(doc, by(k))
        else:
            _letter(doc, college, head, "circular")
    elif kind == "image":
        if by(k):
            _scans(doc, by(k), p.get("full", True))
        else:
            doc.para("Not attached.", 10, "F3")
    elif kind == "ceremony":
        _ceremony(doc, d, by(k))
    elif kind == "report":
        rows = []
        for fld in p["fields"]:
            v = d.get(fld[0])
            if v:
                rows.append((fld[1], _fmt_day(v) if (len(fld) > 2 and fld[2] == "date") else str(v)))
        doc.kv(rows)
        if not rows and not d.get("summary") and not by(k):
            doc.para("Not written yet.", 10, "F3")
        if d.get("summary"):
            doc.h(p.get("label") or "Report", 11)
            doc.para(d["summary"])
        if by(k):
            doc.h("Photos", 11)
            doc.photos(by(k))
    elif kind == "table":
        cols = p["columns"]
        rows = [r for r in d.get("rows") or [] if any(str(v).strip() for v in r.values())]
        body = [[i + 1] + [r.get(c[0], "") for c in cols] for i, r in enumerate(rows)]
        if p.get("total"):
            tot = 0.0
            for r in rows:
                try:
                    tot += float(str(r.get(p["total"]) or 0).replace(",", ""))
                except ValueError:
                    pass
            body.append([""] + ["Total" if i == 0 else (f"{tot:,.2f}" if c[0] == p["total"] else "")
                                for i, c in enumerate(cols)])
        doc.table(["#"] + [c[1] for c in cols], body, [5] + [95 / len(cols)] * len(cols))
        if by(k):
            doc.photos(by(k))
    elif kind == "participants":
        doc.table(["#", "Roll no", "Name", "Branch", "Year / Sec", "Attended", "%"],
                  [[i + 1, r["roll_no"], r["name"], r["branch"] or "", f"{r['year'] or ''} {r['section'] or ''}".strip(),
                    f"{r['attended']} / {r['due']}" if r["due"] else "-", r["pct"] if r["pct"] is not None else ""]
                   for i, r in enumerate(rec["people"])], [5, 15, 30, 12, 12, 13, 8], 8.5)
    elif kind == "summary":
        st = rec["stats"]
        tt = st.get("tests") or {}
        dash = "-"
        doc.table(["Measure", "Value"], [
            ["Participants", st["enrolled"]], ["Sessions planned / held", f"{st['sessions']} / {st['held']}"],
            ["Overall attendance", f"{st['attendance_pct']}%" if st["attendance_pct"] is not None else dash],
            [f"Participants with {st['minimum']:.0f}% attendance or more", st["met_minimum"]],
            ["Certificates issued", st["certificates"]], ["Feedback responses", st["feedback"]],
            ["Average session rating (out of 5)", st["session_avg"] if st["session_avg"] is not None else dash],
            ["Average resource person rating (out of 5)", st["trainer_avg"] if st["trainer_avg"] is not None else dash],
        ] + ([["Pre-test average", f"{tt.get('avg_pre')}%"], ["Post-test average", f"{tt.get('avg_post')}%"],
              ["Average improvement", f"{tt.get('avg_gain')} points"]] if tt.get("configured") and tt.get("took_both") else []),
            [60, 40])
        if f.get("outcomes"):
            doc.h("Outcomes", 12)
            doc.para(f["outcomes"])


def _included(p: dict, f: dict, rec: dict, photos) -> bool:
    if p["kind"] in ("signatures",):
        return False
    if p.get("required", True) or p["kind"] in ("summary", "days"):
        return True
    return _part_state(p, f, rec, photos)[1]


def build_pdf(s: Session, c: Ctx) -> tuple[bytes, str]:
    if not (c.has(*DOWNLOADERS) or c.is_super):
        raise Forbidden("Only the coordinators, HOD, cell chairperson, Principal and IQAC download the activity file",
                        code="FORBIDDEN_ROLE")
    ev = c.event
    rec, saved, t, f = _assemble(s, c)
    photos = _photos(s, c, with_data=True)

    def by(sec, day=None):
        return [p for p in photos if p.section == sec and (day is None or p.day_no == day)]
    n = len(rec["days"])
    college = ev.college_name or ""
    dept = f.get("department") or ", ".join(ev.branches or [])
    parts = [p for p in t["parts"] if _included(p, f, rec, photos)]
    title = "IQAC ACTIVITY FILE"
    doc = _Doc(f"{ev.name} - activity file", f"{ev.name} · {college} · {t['label']} file for IQAC")
    from .studio import brand_for_pdf
    doc.brand = brand_for_pdf(s, ev.college_id)
    if doc.brand and doc.brand.college_name:
        college = doc.brand.college_name

    # cover
    doc.new_page()
    p, W, H = doc.pdf, doc.W, doc.H
    p.rect(0, H - 300, W, 300, fill=_rgb(doc.brand.primary_color) if doc.brand else NAVY)
    logo = _brand_img(doc, "logo")
    if logo:
        p.rect(W / 2 - 34, H - 62, 68, 52, fill=(1, 1, 1))
        p.image_fit(logo, W / 2 - 30, H - 58, 60, 44)
    p.text(W / 2, H - 80, college, 16, "F2", "center", (1, 1, 1))
    if dept:
        p.text(W / 2, H - 102, f"Department of {dept}", 11, "F1", "center", (0.85, 0.88, 0.95))
    p.text(W / 2, H - 150, title, 12, "F2", "center", (0.98, 0.78, 0.3))
    yy = H - 182
    for line in wrap(ev.name, 22, W - 2 * M, "F2")[:3]:
        p.text(W / 2, yy, line, 22, "F2", "center", (1, 1, 1))
        yy -= 28
    p.text(W / 2, yy - 4, (f"{n}-day " if n > 1 else "") + t["label"], 11, "F3", "center", (0.85, 0.88, 0.95))
    doc.y = H - 340
    dates = f"{_fmt_day(ev.start_date)} to {_fmt_day(ev.end_date)}" if ev.end_date != ev.start_date else _fmt_day(ev.start_date)
    criteria = f.get("criteria") or ("NAAC: " + "; ".join(t["naac"]) + "\nNBA: " + "; ".join(t["nba"]))
    doc.kv([("Activity type", t["label"]), ("Dates", dates), ("Venue", ev.venue),
            ("Organised by", f.get("organised_by")), ("Level", f.get("level")),
            ("Academic year", f.get("academic_year")), ("Coordinator", f.get("coordinator")),
            ("Resource persons", ", ".join(rec["trainers"])), ("Participants", str(rec["stats"]["enrolled"] or "")),
            ("Evidence for", criteria), ("Submitted to", "Internal Quality Assurance Cell (IQAC)")], 10.5)
    doc.h("Contents", 12)
    for i, q in enumerate(parts, 1):
        doc.para(f"{i}. {q['title']}" + (f" (Day 1 to Day {n})" if q["kind"] == "days" else ""), 10.5)
    doc.para(f"{len(parts) + 1}. Signatures", 10.5)
    if f.get("objectives"):
        doc.h("Objectives", 12)
        doc.para(f["objectives"])

    for i, q in enumerate(parts, 1):
        if q["kind"] == "days":
            for dd in rec["days"]:
                dn = dd["day_no"]
                d = (f.get("days") or {}).get(str(dn)) or {}
                doc.part(f"PART {i} · DAY {dn} OF {n}", f"Day {dn} · {_fmt_day(dd['date'])}")
                doc.kv([("Topics", d.get("topics")), ("Resource person", d.get("resource_person"))])
                rows = [[r["time"], r["name"], r["trainer"] or "",
                         (r["room"] or "") + (f" ({r['batch']})" if r["batch"] else ""),
                         f"{r['present']} / {r['expected']}" if r["held"] else "Not held",
                         r["rating"] if r["rating"] is not None else ""] for r in dd["sessions"]]
                doc.h("Sessions", 11)
                doc.table(["Time", "Session", "Resource person", "Room", "Present", "Rating"], rows, [24, 28, 19, 11, 10, 8])
                if d.get("summary"):
                    doc.h("Report", 11)
                    doc.para(d["summary"])
                if d.get("outcomes"):
                    doc.h("Outcomes", 11)
                    doc.para(d["outcomes"])
                if by("day", dn):
                    doc.h("Photos", 11)
                    doc.photos(by("day", dn))
            continue
        doc.part(f"PART {i}", q["title"])
        _render_part(doc, q, f, rec, by, college, dept, t)

    gallery = [ph for ph in photos if not ph.section]
    doc.part(f"PART {len(parts) + 1}", "Signatures" if not gallery else "More photos and signatures")
    if gallery:
        doc.photos(gallery)
    doc.need(160)
    sig = [x for x in (f.get("signatories") or []) if x.get("role")]
    cols = 4 if len(sig) >= 4 else max(1, len(sig))
    cw = (W - 2 * M) / cols
    top = doc.y - 50
    for j, x in enumerate(sig[:8]):
        cx = M + (j % cols) * cw + cw / 2
        ty = top - (j // cols) * 80
        p.line(cx - cw / 2 + 10, ty, cx + cw / 2 - 10, ty, GREY, 0.6)
        p.text(cx, ty - 12, x.get("name") or "", 9.5, "F2", "center")
        p.text(cx, ty - 24, x.get("role") or "", 8.5, "F1", "center", GREY)
    safe = "".join(ch if ch.isalnum() else "-" for ch in ev.name)[:50].strip("-")
    return doc.pdf.output(), f"Activity-file-{safe}-{ev.start_date}.pdf"
