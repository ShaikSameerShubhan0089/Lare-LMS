"""Roster (FR-ROS) and student onboarding (FR-ONB).

Students never type their roll number into a free form that creates data: they
choose themselves from the college roster and prove it with an OTP sent to the
roster email (P1)."""
from __future__ import annotations

import base64
import re
from datetime import timedelta

from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound, TooManyRequests

from . import bulk, clients, messaging
from .core import (
    Ctx, active_team_of, audit, conflict, get_event, hash_code, iso, mask_email, need_reason,
    norm_roll, now, otp6, roll_o_flag, rules_of, settings_of, snap, student_name, student_out,
)
from .models import (
    ClaimOtp, Enrollment, EnrollmentRequest, Event, NameCorrection, Student,
)
from .xlsx import read_table

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
HEADERS = {
    "roll_no": ("roll_no", "roll number", "rollno", "roll", "hall ticket", "hall_ticket", "regd no",
                "registration number", "reg no", "pin"),
    "full_name": ("full_name", "full name", "name", "student name", "name as on id card",
                  "full name as on id card"),
    "branch": ("branch", "department", "dept"),
    "year": ("year", "yr", "study year"),
    "section": ("section", "sec"),
    "email": ("email", "college email", "college_email", "email id", "mail"),
    "phone": ("phone", "mobile", "phone number", "mobile number", "contact"),
}
STUDENT_FIELDS = ["roll_no", "full_name", "branch", "year", "section", "email", "phone",
                  "active", "user_id", "confirmed_name"]


# ---------------------------------------------------------------- upload
def _map_headers(header: list[str]) -> dict[str, int]:
    norm = [re.sub(r"[^a-z ]", "", h.lower().replace("_", " ")).strip() for h in header]
    out = {}
    for key, names in HEADERS.items():
        for i, h in enumerate(norm):
            if h in {re.sub(r"[^a-z ]", "", n.replace("_", " ")) for n in names}:
                out[key] = i
                break
    return out


def _decode_upload(body: dict) -> list[list[str]]:
    if body.get("csv_text"):
        return read_table("x.csv", body["csv_text"].encode("utf-8"))
    raw = body.get("content_base64")
    if not raw:
        raise BadRequest("Upload a CSV or Excel file", code="NO_FILE")
    try:
        data = base64.b64decode(raw.split(",", 1)[-1])
    except Exception as e:  # noqa: BLE001
        raise BadRequest("File could not be read", code="BAD_FILE") from e
    if len(data) > 5 * 1024 * 1024:
        raise BadRequest("File is larger than 5 MB", code="FILE_TOO_LARGE")
    try:
        return read_table(body.get("filename") or "", data)
    except ValueError as e:
        raise BadRequest(str(e), code="BAD_FILE") from e


def preview(s: Session, c: Ctx, body: dict) -> dict:
    """FR-ROS-2: validate, normalise, flag; save nothing."""
    c.require("admin")
    table = _decode_upload(body)
    if len(table) < 2:
        raise BadRequest("The file has no student rows", code="EMPTY_FILE")
    cols = _map_headers(table[0])
    missing = [k for k in ("roll_no", "full_name", "email", "phone") if k not in cols]
    if missing:
        raise BadRequest("Missing columns: " + ", ".join(missing), code="MISSING_COLUMNS",
                         details={"missing": missing, "found": table[0]})
    ev = c.event
    existing = {st.roll_no: st for st in s.execute(select(Student).where(
        Student.college_id == ev.college_id, Student.deleted_at.is_(None))).scalars()}
    seen: dict[str, int] = {}
    rows = []
    for n, r in enumerate(table[1:], start=2):
        def g(k):
            i = cols.get(k)
            return (r[i] if i is not None and i < len(r) else "").strip()
        raw_roll = g("roll_no")
        roll = norm_roll(raw_roll)
        row = {"line": n, "roll_no": roll, "raw_roll": raw_roll, "full_name": re.sub(r"\s+", " ", g("full_name")),
               "branch": g("branch") or None, "section": g("section") or None,
               "email": g("email").lower(), "phone": re.sub(r"[^\d+]", "", g("phone")),
               "year": None, "errors": [], "warnings": [], "status": "new"}
        y = g("year")
        if y:
            m = re.search(r"\d", y)
            row["year"] = int(m.group(0)) if m else None
            if row["year"] is None:
                row["errors"].append("year is not a number")
        if not roll:
            row["errors"].append("roll number is empty")
        elif not re.fullmatch(r"[A-Z0-9/-]+", roll):
            row["errors"].append("roll number has characters other than letters and digits")
        if roll and roll_o_flag(roll):
            row["errors"].append("letter O where a digit is expected — check the roll number")
        if raw_roll and raw_roll != roll:
            row["warnings"].append(f"normalised from '{raw_roll}'")
        if not row["full_name"]:
            row["errors"].append("name is empty")
        if not _EMAIL.match(row["email"]):
            row["errors"].append("email is missing or invalid")
        if len(re.sub(r"\D", "", row["phone"])) < 10:
            row["errors"].append("phone is missing or too short")
        if roll in seen:
            row["errors"].append(f"duplicate roll number (also on line {seen[roll]})")
            for prev in rows:
                if prev["roll_no"] == roll and "duplicate roll number" not in " ".join(prev["errors"]):
                    prev["errors"].append(f"duplicate roll number (also on line {n})")
        elif roll:
            seen[roll] = n
        if roll in existing:
            st = existing[roll]
            diff = [k for k in ("full_name", "branch", "year", "section", "email", "phone")
                    if row[k] not in (None, "") and str(getattr(st, k) or "") != str(row[k])]
            row["status"] = "update" if diff else "existing"
            row["changes"] = diff
            if st.user_id and "email" in diff:
                row["warnings"].append("student already claimed; email change is kept for records")
        rows.append(row)
    errors = sum(1 for r in rows if r["errors"])
    return {"rows": rows, "total": len(rows), "errors": errors,
            "new": sum(1 for r in rows if r["status"] == "new"),
            "updates": sum(1 for r in rows if r["status"] == "update"),
            "columns": {k: table[0][i] for k, i in cols.items()}}


def commit(s: Session, c: Ctx, body: dict) -> dict:
    c.require("admin")
    ev = c.event
    if ev.state == "closed":
        raise conflict("EVENT_CLOSED", "The event is closed")
    p = preview(s, c, body)
    if p["errors"]:
        raise conflict("ROSTER_HAS_ERRORS", f"{p['errors']} row(s) have errors; nothing was saved",
                       {"rows": [r for r in p["rows"] if r["errors"]][:200]})
    changes = sum(1 for r in p["rows"] if r["status"] in ("new", "update"))
    enrol_new = 0
    existing = {st.roll_no: st for st in s.execute(select(Student).where(
        Student.college_id == ev.college_id)).scalars()}
    enrolled = {e.student_id: e for e in s.execute(select(Enrollment).where(
        Enrollment.event_id == ev.id)).scalars()}
    for r in p["rows"]:
        st = existing.get(r["roll_no"])
        if not st or enrolled.get(st.id) is None or enrolled[st.id].status == "removed":
            enrol_new += 1
    total = max(changes, enrol_new)
    bulk.require_confirm(total, body.get("confirm"), "roster records")
    rec = bulk.Recorder()
    for r in p["rows"]:
        st = existing.get(r["roll_no"])
        if st is None:
            st = Student(college_id=ev.college_id, roll_no=r["roll_no"], full_name=r["full_name"],
                         branch=r["branch"], year=r["year"], section=r["section"], email=r["email"],
                         phone=r["phone"])
            s.add(st)
            s.flush()
            rec.created(st)
        elif r["status"] == "update" or st.deleted_at:
            rec.changed(st)
            for k in ("full_name", "branch", "year", "section", "phone"):
                if r[k] not in (None, ""):
                    setattr(st, k, r[k])
            if not st.user_id:
                st.email = r["email"]
            st.deleted_at = None
        en = enrolled.get(st.id)
        if en is None:
            en = Enrollment(event_id=ev.id, student_id=st.id, source="import",
                            status="claimed" if st.user_id else "invited",
                            claimed_at=now() if st.user_id else None)
            s.add(en)
            s.flush()
            rec.created(en)
            if st.user_id:
                messaging.on_student_enrolled(s, ev, st)
        elif en.status == "removed":
            rec.changed(en)
            en.status = "claimed" if st.user_id else "invited"
    if ev.roster_approved_at:   # a changed roster needs a fresh HOD approval
        ev.roster_approved_at = None
        ev.roster_approved_by = None
    op = rec.save(s, c, "roster_commit", total, body.get("reason"))
    audit(s, c.user_id, ev.id, "roster", ev.id, "commit", None,
          {"rows": p["total"], "new": p["new"], "updates": p["updates"], "bulk_op": op.id})
    return {"saved": p["total"], "new": p["new"], "updates": p["updates"], "bulk_op_id": op.id}


# ---------------------------------------------------------------- list / edit
def list_roster(s: Session, c: Ctx, q: str | None = None, status: str | None = None) -> list[dict]:
    if not c.has("admin", "hod", "event_coordinator", "trainer", "mentor"):
        raise Forbidden("Staff only", code="FORBIDDEN_ROLE")
    from . import reports
    pct = reports.attendance_percentages(s, c.event)
    team_of = reports.team_codes(s, c.event)
    qq = (select(Student, Enrollment).join(Enrollment, Enrollment.student_id == Student.id)
          .where(Enrollment.event_id == c.event.id))
    if status:
        qq = qq.where(Enrollment.status == status)
    out = []
    for st, en in s.execute(qq.order_by(Student.roll_no)).all():
        if q and q.lower() not in f"{st.roll_no} {st.full_name}".lower():
            continue
        d = student_out(st, c)
        d.update({"enrollment_status": en.status, "name_confirmed": en.name_confirmed,
                  "consent": en.consent_at is not None, "team": team_of.get(st.id),
                  "attendance": pct.get(st.id), "source": en.source or "import"})
        out.append(d)
    return out


def search_students(s: Session, c: Ctx, q: str) -> list[dict]:
    """Roster search for team invites (FR-TEAM-2): enrolled, claimed students only;
    name and roll number, never contact details."""
    c.require_student() if not c.is_staff else None
    q = (q or "").strip()
    if len(q) < 2:
        return []
    from . import reports
    team_of = reports.team_codes(s, c.event)
    rows = s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id).where(
        Enrollment.event_id == c.event.id, Enrollment.status.in_(("claimed", "active")),
        Student.active.is_(True),
        (Student.roll_no.ilike(f"%{norm_roll(q)}%")) | (Student.full_name.ilike(f"%{q}%")))
        .order_by(Student.roll_no).limit(20)).scalars()
    return [{"id": st.id, "roll_no": st.roll_no, "name": student_name(st), "branch": st.branch,
             "team": team_of.get(st.id)} for st in rows]


def edit_student(s: Session, c: Ctx, student_id: str, data) -> dict:
    """FR-ROS-4: add/edit/deactivate with a reason; audited."""
    c.require("admin")
    reason = need_reason(data.reason)
    st = s.get(Student, student_id)
    if not st or st.college_id != c.event.college_id:
        raise NotFound("Student not found", code="STUDENT_NOT_FOUND")
    before = snap(st, STUDENT_FIELDS)
    for k in ("full_name", "branch", "year", "section", "phone"):
        v = getattr(data, k)
        if v is not None:
            setattr(st, k, v)
    if data.email is not None:
        if not _EMAIL.match(data.email):
            raise BadRequest("Invalid email", code="BAD_EMAIL")
        st.email = data.email.lower()
    if data.active is not None:
        st.active = data.active
    audit(s, c.user_id, c.event.id, "student", st.id, "update", before, snap(st, STUDENT_FIELDS), reason)
    return student_out(st, c)


def add_student(s: Session, c: Ctx, data, reason: str | None) -> dict:
    c.require("admin")
    r = need_reason(reason)
    roll = norm_roll(data.roll_no)
    if roll_o_flag(roll):
        raise BadRequest("Letter O where a digit is expected in the roll number", code="ROLL_LETTER_O")
    if not _EMAIL.match(data.email):
        raise BadRequest("Invalid email", code="BAD_EMAIL")
    ev = c.event
    st = s.execute(select(Student).where(Student.college_id == ev.college_id,
                                         Student.roll_no == roll)).scalar_one_or_none()
    if st and s.execute(select(Enrollment.id).where(Enrollment.event_id == ev.id,
                                                    Enrollment.student_id == st.id)).first():
        raise conflict("ROLL_EXISTS", "This roll number is already on the roster")
    if not st:
        st = Student(college_id=ev.college_id, roll_no=roll, full_name=data.full_name.strip(),
                     branch=data.branch, year=data.year, section=data.section,
                     email=data.email.lower(), phone=data.phone)
        s.add(st)
        s.flush()
    en = Enrollment(event_id=ev.id, student_id=st.id, source="staff", status="claimed" if st.user_id else "invited")
    s.add(en)
    s.flush()
    if st.user_id:
        messaging.on_student_enrolled(s, ev, st)
    audit(s, c.user_id, ev.id, "student", st.id, "create", None, snap(st, STUDENT_FIELDS), r)
    return student_out(st, c)


def bulk_set_active(s: Session, c: Ctx, student_ids: list[str], active: bool, reason: str | None,
                    confirm: int | None) -> dict:
    c.require("admin")
    r = need_reason(reason)
    ids = list(dict.fromkeys(student_ids))
    rows = [st for st in (s.get(Student, i) for i in ids) if st and st.college_id == c.event.college_id
            and st.active != active]
    bulk.require_confirm(len(rows), confirm, "students")
    rec = bulk.Recorder()
    for st in rows:
        rec.changed(st)
        st.active = active
    op = rec.save(s, c, "roster_activate" if active else "roster_deactivate", len(rows), r)
    audit(s, c.user_id, c.event.id, "roster", c.event.id, "bulk_active", None,
          {"active": active, "count": len(rows), "bulk_op": op.id}, r)
    return {"changed": len(rows), "bulk_op_id": op.id}


def remove_enrollment(s: Session, c: Ctx, student_id: str, reason: str | None) -> dict:
    c.require("admin")
    r = need_reason(reason)
    en = s.execute(select(Enrollment).where(Enrollment.event_id == c.event.id,
                                            Enrollment.student_id == student_id)).scalar_one_or_none()
    if not en:
        raise NotFound("Not on this roster", code="STUDENT_NOT_FOUND")
    if active_team_of(s, c.event.id, student_id):
        raise conflict("IN_TEAM", "Move the student out of their team first")
    before = {"status": en.status}
    en.status = "removed"
    audit(s, c.user_id, c.event.id, "enrollment", en.id, "remove", before, {"status": "removed"}, r)
    return {"status": "removed"}


def approve_roster(s: Session, c: Ctx, reason: str | None = None) -> dict:
    """FR-ROS-3 / FR-STF-5: the HOD approves; a Super Admin may override with a reason."""
    if not c.has("hod"):
        if not c.is_super:
            raise Forbidden("Only the HOD approves the roster", code="FORBIDDEN_ROLE")
        need_reason(reason)
    ev = c.event
    n = s.execute(select(func.count(Enrollment.id)).where(Enrollment.event_id == ev.id,
                                                          Enrollment.status != "removed")).scalar_one()
    if not n:
        raise conflict("ROSTER_EMPTY", "There is no roster to approve")
    ev.roster_approved_at, ev.roster_approved_by = now(), c.user_id
    audit(s, c.user_id, ev.id, "roster", ev.id, "approve", None, {"students": n}, reason)
    return {"approved_at": iso(ev.roster_approved_at), "students": n}


# ---------------------------------------------------------------- claim (FR-ONB-2)
def _find_for_claim(s: Session, ev: Event, roll_no: str) -> tuple[Student, Enrollment]:
    roll = norm_roll(roll_no)
    st = s.execute(select(Student).where(Student.college_id == ev.college_id, Student.roll_no == roll,
                                         Student.deleted_at.is_(None))).scalar_one_or_none()
    en = None
    if st:
        en = s.execute(select(Enrollment).where(Enrollment.event_id == ev.id,
                                                Enrollment.student_id == st.id)).scalar_one_or_none()
    if not st or not en or en.status == "removed" or not st.active:
        raise NotFound("This roll number is not on the event roster", code="NOT_IN_ROSTER")
    return st, en


def claim_start(s: Session, ev: Event, roll_no: str, caller_user_id: str | None) -> dict:
    if ev.state in ("draft", "closed"):
        raise conflict("REGISTRATION_CLOSED", "Registration is not open for this event")
    if settings_of(ev).get("require_roster_approval") and not ev.roster_approved_at:
        raise conflict("ROSTER_NOT_APPROVED", "The roster is waiting for HOD approval")
    st, _ = _find_for_claim(s, ev, roll_no)
    # A different signed-in account may not take a claimed entry. A signed-out
    # student re-entering is fine: the OTP goes to the roster email, and verify
    # only succeeds if that mailbox's account is the one that claimed it.
    if st.user_id and caller_user_id and st.user_id != caller_user_id:
        raise conflict("ROLL_ALREADY_CLAIMED", "This roll number is already claimed by another account")
    limit = int(rules_of(ev).get("otp_per_hour") or 5)
    recent = s.execute(select(func.count(ClaimOtp.id)).where(
        ClaimOtp.student_id == st.id, ClaimOtp.created_at >= now() - timedelta(hours=1))).scalar_one()
    if recent >= limit:
        raise TooManyRequests("Too many codes requested; try again in an hour", code="OTP_LIMIT")
    code = otp6()
    s.add(ClaimOtp(student_id=st.id, event_id=ev.id, code_hash=hash_code(code),
                   expires_at=now() + timedelta(minutes=10)))
    clients.send_email(st.email, "wem_claim_otp", {"name": st.full_name, "code": code,
                                                    "event": ev.name, "roll_no": st.roll_no})
    out = {"sent_to": mask_email(st.email), "name_hint": st.full_name[:1] + "…"}
    if current_app.config["LARE"].DEBUG:
        out["dev_code"] = code
    return out


def claim_verify(s: Session, ev: Event, roll_no: str, code: str, caller_user_id: str | None) -> dict:
    st, en = _find_for_claim(s, ev, roll_no)
    otp = s.execute(select(ClaimOtp).where(ClaimOtp.student_id == st.id, ClaimOtp.used_at.is_(None))
                    .order_by(ClaimOtp.created_at.desc()).limit(1)).scalar_one_or_none()
    from .core import aware
    if not otp or aware(otp.expires_at) < now():
        raise conflict("OTP_EXPIRED", "The code has expired; request a new one")
    if otp.attempts >= 5:
        raise TooManyRequests("Too many wrong codes; request a new one", code="OTP_LOCKED")
    if otp.code_hash != hash_code(code.strip()):
        otp.attempts += 1
        s.commit()   # keep the failed attempt even though we raise
        raise BadRequest("Wrong code", code="OTP_WRONG")
    otp.used_at = now()
    tokens = None
    if caller_user_id:
        if st.user_id and st.user_id != caller_user_id:
            raise conflict("ROLL_ALREADY_CLAIMED", "This roll number is already claimed by another account")
        other = s.execute(select(Student).where(Student.user_id == caller_user_id,
                                                Student.id != st.id)).scalar_one_or_none()
        if other:
            raise conflict("ACCOUNT_ALREADY_LINKED",
                           f"Your account is already linked to roll number {other.roll_no}")
        user_id = caller_user_id
    else:
        tokens = clients.student_session(st.email, student_name(st))
        user_id = tokens.get("user_id")
        if not user_id:
            raise conflict("SIGNIN_FAILED", "Could not sign you in; try again")
        if st.user_id and st.user_id != user_id:
            # The code went to the roster email, so this person owns it: move
            # the roll number to the account for that email (it was linked to
            # some other account, e.g. a staff member signed in while testing).
            audit(s, user_id, ev.id, "student", st.id, "relink", {"user_id": st.user_id},
                  {"user_id": user_id}, "signed in with the code sent to the roster email")
            st.user_id = None
    first = st.user_id is None
    st.user_id = user_id
    s.flush()
    for e in s.execute(select(Enrollment).where(Enrollment.student_id == st.id,
                                                Enrollment.status == "invited")).scalars():
        e.status, e.claimed_at = "claimed", now()
        evx = s.get(Event, e.event_id)
        if evx:
            messaging.on_student_enrolled(s, evx, st)
    if en.status == "claimed":
        messaging.on_student_enrolled(s, ev, st)
    if first:
        audit(s, user_id, ev.id, "student", st.id, "claim", None, {"user_id": user_id})
    out = {"claimed": True, "event_id": ev.id, "student": student_out(st, pii=True)}
    if tokens:
        out["tokens"] = {k: tokens.get(k) for k in ("access_token", "refresh_token", "expires_in")}
    return out


def my_profile(s: Session, c: Ctx) -> dict:
    st = c.require_student()
    pending = s.execute(select(NameCorrection).where(NameCorrection.event_id == c.event.id,
                                                     NameCorrection.student_id == st.id,
                                                     NameCorrection.status == "pending")).scalar_one_or_none()
    team = active_team_of(s, c.event.id, st.id)
    return {"student": student_out(st, pii=True), "name_confirmed": c.enrollment.name_confirmed,
            "team_id": team.id if team else None,
            "consent_at": iso(c.enrollment.consent_at),
            "pending_name_change": pending.requested_name if pending else None}


def give_consent(s: Session, c: Ctx) -> dict:
    """FR-ONB-5 (DPDP): shown once per event."""
    c.require_student()
    if not c.enrollment.consent_at:
        c.enrollment.consent_at = now()
        c.enrollment.status = "active" if c.enrollment.status == "claimed" else c.enrollment.status
        audit(s, c.user_id, c.event.id, "enrollment", c.enrollment.id, "consent", None,
              {"consent_at": iso(c.enrollment.consent_at)})
    return {"consent_at": iso(c.enrollment.consent_at)}


def confirm_name(s: Session, c: Ctx, data) -> dict:
    """FR-ONB-4: confirm the certificate name or ask for a correction."""
    st = c.require_student()
    if data.requested_name and data.requested_name.strip() != student_name(st):
        name = re.sub(r"\s+", " ", data.requested_name.strip())
        if len(name) < 2:
            raise BadRequest("Name is too short", code="BAD_NAME")
        old = s.execute(select(NameCorrection).where(NameCorrection.event_id == c.event.id,
                                                     NameCorrection.student_id == st.id,
                                                     NameCorrection.status == "pending")).scalar_one_or_none()
        if old:
            old.requested_name = name
        else:
            s.add(NameCorrection(event_id=c.event.id, student_id=st.id, current_name=student_name(st),
                                 requested_name=name))
        return {"status": "requested", "requested_name": name}
    c.enrollment.name_confirmed = True
    if not st.confirmed_name:
        st.confirmed_name = st.full_name
    return {"status": "confirmed", "name": student_name(st)}


def list_name_corrections(s: Session, c: Ctx) -> list[dict]:
    c.require("admin", "event_coordinator", "hod")
    out = []
    for nc in s.execute(select(NameCorrection).where(NameCorrection.event_id == c.event.id)
                        .order_by(NameCorrection.created_at.desc())).scalars():
        st = s.get(Student, nc.student_id)
        out.append({"id": nc.id, "student_id": nc.student_id, "roll_no": st.roll_no if st else None,
                    "current_name": nc.current_name, "requested_name": nc.requested_name,
                    "status": nc.status, "reason": nc.reason, "at": iso(nc.created_at)})
    return out


def decide_name(s: Session, c: Ctx, nc_id: str, data) -> dict:
    """BR-13: a changed name needs the admin's approval."""
    c.require("admin")
    nc = s.get(NameCorrection, nc_id)
    if not nc or nc.event_id != c.event.id:
        raise NotFound("Request not found", code="REQUEST_NOT_FOUND")
    if nc.status != "pending":
        raise conflict("ALREADY_DECIDED", "This request was already decided")
    st = s.get(Student, nc.student_id)
    if data.decision == "approve":
        before = {"confirmed_name": st.confirmed_name}
        st.confirmed_name = nc.requested_name
        en = s.execute(select(Enrollment).where(Enrollment.event_id == c.event.id,
                                                Enrollment.student_id == st.id)).scalar_one_or_none()
        if en:
            en.name_confirmed = True
        audit(s, c.user_id, c.event.id, "student", st.id, "name_change", before,
              {"confirmed_name": st.confirmed_name}, data.reason or "name correction approved")
    else:
        need_reason(data.reason)
    nc.status = "approved" if data.decision == "approve" else "rejected"
    nc.decided_by, nc.reason = c.user_id, data.reason
    messaging.notify(s, st.user_id, c.event.id,
                     f"Your name correction was {nc.status}", data.reason, f"/wem/events/{c.event.id}")
    return {"id": nc.id, "status": nc.status}


# ---------------------------------------------------------------- "I am not listed" (FR-ONB-3)
def request_listing(s: Session, ev: Event, user_id: str, data) -> dict:
    roll = norm_roll(data.roll_no)
    if s.execute(select(Student.id).where(Student.user_id == user_id,
                                          Student.college_id == ev.college_id)).first():
        raise conflict("ACCOUNT_ALREADY_LINKED", "Your account is already on this college's roster")
    if s.execute(select(EnrollmentRequest.id).where(EnrollmentRequest.event_id == ev.id,
                                                    EnrollmentRequest.user_id == user_id,
                                                    EnrollmentRequest.status == "pending")).first():
        raise conflict("REQUEST_PENDING", "You already have a pending request")
    if not _EMAIL.match(data.email):
        raise BadRequest("Invalid email", code="BAD_EMAIL")
    r = EnrollmentRequest(event_id=ev.id, user_id=user_id, roll_no=roll, full_name=data.full_name.strip(),
                          branch=data.branch, year=data.year, section=data.section,
                          email=data.email.lower(), phone=data.phone, proof_file_id=data.proof_file_id,
                          note=data.note)
    s.add(r)
    s.flush()
    from .models import EventRole
    for role in s.execute(select(EventRole).where(EventRole.event_id == ev.id,
                                                  EventRole.role.in_(("admin", "event_coordinator")))).scalars():
        messaging.notify(s, role.user_id, ev.id, f"'I am not listed' request: {r.full_name} ({roll})",
                         None, f"/wem/events/{ev.id}/manage?tab=roster")
    return {"id": r.id, "status": r.status}


def my_listing_request(s: Session, ev: Event, user_id: str) -> dict | None:
    r = s.execute(select(EnrollmentRequest).where(EnrollmentRequest.event_id == ev.id,
                                                  EnrollmentRequest.user_id == user_id)
                  .order_by(EnrollmentRequest.created_at.desc()).limit(1)).scalar_one_or_none()
    return {"id": r.id, "status": r.status, "reason": r.reason, "roll_no": r.roll_no} if r else None


def list_requests(s: Session, c: Ctx) -> list[dict]:
    c.require("admin", "event_coordinator", "hod")
    rows = s.execute(select(EnrollmentRequest).where(EnrollmentRequest.event_id == c.event.id)
                     .order_by(EnrollmentRequest.created_at.desc())).scalars()
    return [{"id": r.id, "roll_no": r.roll_no, "full_name": r.full_name, "branch": r.branch,
             "year": r.year, "section": r.section,
             "email": r.email if c.is_admin else mask_email(r.email),
             "phone": r.phone if c.is_admin else None, "proof_file_id": r.proof_file_id,
             "note": r.note, "status": r.status, "reason": r.reason, "at": iso(r.created_at)} for r in rows]


def decide_request(s: Session, c: Ctx, req_id: str, data) -> dict:
    """FR-STF-6: the Event Coordinator (or admin) approves or rejects."""
    c.require("admin", "event_coordinator")
    r = s.get(EnrollmentRequest, req_id)
    if not r:
        raise NotFound("Request not found", code="REQUEST_NOT_FOUND")
    ev = get_event(s, r.event_id)
    if ev.id != c.event.id:
        raise NotFound("Request not found", code="REQUEST_NOT_FOUND")
    if r.status != "pending":
        raise conflict("ALREADY_DECIDED", "This request was already decided")
    if data.decision == "reject":
        need_reason(data.reason)
        r.status = "rejected"
    else:
        if roll_o_flag(r.roll_no):
            raise conflict("ROLL_LETTER_O", "Fix the roll number (letter O) before approving")
        st = s.execute(select(Student).where(Student.college_id == ev.college_id,
                                             Student.roll_no == r.roll_no)).scalar_one_or_none()
        if st and st.user_id and st.user_id != r.user_id:
            raise conflict("ROLL_ALREADY_CLAIMED", "That roll number is already claimed by another account")
        if not st:
            st = Student(college_id=ev.college_id, roll_no=r.roll_no, full_name=r.full_name,
                         branch=r.branch, year=r.year, section=r.section, email=r.email, phone=r.phone)
            s.add(st)
            s.flush()
        st.user_id = r.user_id
        en = s.execute(select(Enrollment).where(Enrollment.event_id == ev.id,
                                                Enrollment.student_id == st.id)).scalar_one_or_none()
        if not en:
            en = Enrollment(event_id=ev.id, student_id=st.id, source="request")
            s.add(en)
        en.status, en.claimed_at = "claimed", now()
        s.flush()
        messaging.on_student_enrolled(s, ev, st)
        r.status = "approved"
    r.decided_by, r.decided_at, r.reason = c.user_id, now(), data.reason
    audit(s, c.user_id, ev.id, "enrollment_request", r.id, r.status, {"status": "pending"},
          {"status": r.status, "roll_no": r.roll_no}, data.reason)
    messaging.notify(s, r.user_id, ev.id, f"Your request to join {ev.name} was {r.status}",
                     data.reason, f"/wem/events/{ev.id}")
    return {"id": r.id, "status": r.status}


# ---------------------------------------------------------------- walk-in (colleges without an MOU)
def _walkin_open(ev: Event) -> None:
    if not settings_of(ev).get("walkin"):
        raise Forbidden("This event takes only students on its roster", code="WALKIN_OFF")
    if ev.state in ("draft", "closed"):
        raise conflict("REGISTRATION_CLOSED", "Registration is not open for this event")


def walkin_start(s: Session, ev: Event, data, caller_user_id: str | None) -> dict:
    """A student not on the roster registers themselves: we hold their details
    and email a code; nothing is added until they enter it. A roll number that
    is already on the roster goes the usual way (code to the roster email)."""
    _walkin_open(ev)
    roll = norm_roll(data.roll_no)
    if roll_o_flag(roll):
        raise BadRequest("Letter O where a digit is expected in the roll number", code="ROLL_LETTER_O")
    email = data.email.strip().lower()
    if not _EMAIL.match(email):
        raise BadRequest("Invalid email", code="BAD_EMAIL")
    phone = re.sub(r"[^\d+]", "", data.phone or "")
    if len(re.sub(r"\D", "", phone)) < 10:
        raise BadRequest("Enter a 10-digit mobile number", code="BAD_PHONE")
    st = s.execute(select(Student).where(Student.college_id == ev.college_id, Student.roll_no == roll,
                                         Student.deleted_at.is_(None))).scalar_one_or_none()
    if st:
        en = s.execute(select(Enrollment).where(Enrollment.event_id == ev.id,
                                                Enrollment.student_id == st.id)).scalar_one_or_none()
        if en and en.status != "removed":
            return {**claim_start(s, ev, roll, caller_user_id), "on_roster": True}
        if st.email.lower() != email:
            # The roll number belongs to someone the college already knows: the
            # code must go to that person's email, never to a new one.
            raise conflict("ROLL_TAKEN", "This roll number is registered with another email; ask the organisers")
    from .models import WalkinOtp
    limit = int(rules_of(ev).get("otp_per_hour") or 5)
    recent = s.execute(select(func.count(WalkinOtp.id)).where(
        WalkinOtp.event_id == ev.id, WalkinOtp.email == email,
        WalkinOtp.created_at >= now() - timedelta(hours=1))).scalar_one()
    if recent >= limit:
        raise TooManyRequests("Too many codes requested; try again in an hour", code="OTP_LIMIT")
    code = otp6()
    details = {"roll_no": roll, "full_name": data.full_name.strip(), "branch": (data.branch or "").strip() or None,
               "year": data.year, "section": (data.section or "").strip() or None, "phone": phone}
    s.add(WalkinOtp(event_id=ev.id, email=email, details=details, code_hash=hash_code(code),
                    expires_at=now() + timedelta(minutes=10)))
    clients.send_email(email, "wem_claim_otp", {"name": details["full_name"], "code": code,
                                                "event": ev.name, "roll_no": roll})
    out = {"sent_to": mask_email(email), "on_roster": False}
    if current_app.config["LARE"].DEBUG:
        out["dev_code"] = code
    return out


def walkin_verify(s: Session, ev: Event, email: str, code: str, caller_user_id: str | None) -> dict:
    """The code is right: add the student to the college roster and this event,
    then sign them in exactly as a roster claim does."""
    from .core import aware
    from .models import WalkinOtp
    _walkin_open(ev)
    email = email.strip().lower()
    w = s.execute(select(WalkinOtp).where(WalkinOtp.event_id == ev.id, WalkinOtp.email == email,
                                          WalkinOtp.used_at.is_(None))
                  .order_by(WalkinOtp.created_at.desc()).limit(1)).scalar_one_or_none()
    if not w or aware(w.expires_at) < now():
        raise conflict("OTP_EXPIRED", "The code has expired; request a new one")
    if w.attempts >= 5:
        raise TooManyRequests("Too many wrong codes; request a new one", code="OTP_LOCKED")
    if w.code_hash != hash_code(code.strip()):
        w.attempts += 1
        s.commit()   # keep the failed attempt even though we raise
        raise BadRequest("Wrong code", code="OTP_WRONG")
    w.used_at = now()
    d = w.details or {}
    st = s.execute(select(Student).where(Student.college_id == ev.college_id, Student.roll_no == d["roll_no"],
                                         Student.deleted_at.is_(None))).scalar_one_or_none()
    if st and st.email.lower() != email:
        raise conflict("ROLL_TAKEN", "This roll number is registered with another email; ask the organisers")
    if not st:
        st = Student(college_id=ev.college_id, roll_no=d["roll_no"], full_name=d["full_name"], branch=d.get("branch"),
                     year=d.get("year"), section=d.get("section"), email=email, phone=d.get("phone") or "")
        s.add(st)
        s.flush()
        audit(s, caller_user_id or "walkin", ev.id, "student", st.id, "create", None,
              snap(st, ["roll_no", "full_name", "branch", "year", "section"]), "walk-in registration")
    en = s.execute(select(Enrollment).where(Enrollment.event_id == ev.id,
                                            Enrollment.student_id == st.id)).scalar_one_or_none()
    if not en:
        s.add(Enrollment(event_id=ev.id, student_id=st.id, status="invited", source="form"))
    elif en.status == "removed":
        raise Forbidden("The organisers removed you from this event", code="REMOVED")
    s.flush()
    # The email is proven: hand over to the roster claim with a one-time code.
    inner = otp6()
    s.add(ClaimOtp(student_id=st.id, event_id=ev.id, code_hash=hash_code(inner),
                   expires_at=now() + timedelta(minutes=2)))
    s.flush()
    return claim_verify(s, ev, st.roll_no, inner, caller_user_id)
