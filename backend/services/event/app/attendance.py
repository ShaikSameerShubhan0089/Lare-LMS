"""Sessions and attendance (FR-ATT). Students check themselves in from their own
login; team leaders cannot mark others (P4, P5).

QR tokens are signed with a per-session secret and expire 30 seconds after they
are shown (NFR-9). The trainer screen refreshes the QR every 15 seconds so a
code being scanned always has time left. The 6-digit code rotates every 30
seconds; the current and previous code are accepted.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import math
import time
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import bulk, messaging
from .core import (
    Ctx, Gone, active_team_of, audit, aware, conflict, iso, need_reason, norm_roll, now, parse_dt,
    rules_of, student_name,
)
from .models import (
    Attendance, AttendanceCorrection, Enrollment, EventSession, Student, Team, TeamMember,
)
from .setup import session_out

QR_TTL = 30
QR_REFRESH = 15
CODE_WINDOW = 30
MARKERS = ("admin", "event_coordinator", "trainer")


def _sign(se: EventSession, msg: str) -> str:
    return hmac.new(se.secret.encode(), msg.encode(), hashlib.sha256).hexdigest()


def qr_token(se: EventSession, ts: int | None = None) -> str:
    ts = int(ts if ts is not None else time.time())
    return f"{ts}.{_sign(se, f'{se.id}:{ts}')[:24]}"


def code6(se: EventSession, window: int | None = None) -> str:
    w = int(window if window is not None else time.time() // CODE_WINDOW)
    return f"{int(_sign(se, f'code:{w}')[:12], 16) % 1_000_000:06d}"


def _valid_token(se: EventSession, token: str) -> bool:
    try:
        ts_s, sig = token.split(".", 1)
        ts = int(ts_s)
    except (ValueError, AttributeError):
        return False
    age = time.time() - ts
    if age < -5 or age > QR_TTL:
        return False
    return hmac.compare_digest(sig, _sign(se, f"{se.id}:{ts}")[:24])


def _valid_code(se: EventSession, code: str) -> bool:
    w = int(time.time() // CODE_WINDOW)
    c = (code or "").strip()
    return any(hmac.compare_digest(c, code6(se, x)) for x in (w, w - 1))


def qr_svg(text: str) -> str:
    import qrcode
    import qrcode.image.svg
    q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M,
                      image_factory=qrcode.image.svg.SvgPathImage)
    q.add_data(text)
    q.make(fit=True)
    buf = io.BytesIO()
    q.make_image().save(buf)
    return buf.getvalue().decode()


def _session(s: Session, c: Ctx, session_id: str) -> EventSession:
    se = s.get(EventSession, session_id)
    if not se or se.event_id != c.event.id:
        raise NotFound("Session not found", code="SESSION_NOT_FOUND")
    return se


def _window_end(c: Ctx, se: EventSession):
    """BR-9: from the session start to N minutes after it. If the trainer opens
    the session late, the window counts from when it was opened."""
    anchor = max(aware(se.starts_at), aware(se.opened_at) or aware(se.starts_at))
    return anchor + timedelta(minutes=int(rules_of(c.event)["checkin_window_min"]))


def open_session(s: Session, c: Ctx, session_id: str) -> dict:
    c.require(*MARKERS)
    se = _session(s, c, session_id)
    if se.status == "cancelled":
        raise conflict("SESSION_CANCELLED", "This session was cancelled")
    if c.event.state in ("draft", "closed"):
        raise conflict("EVENT_NOT_RUNNING", "The event is not running")
    if se.status != "open":
        se.status, se.opened_at, se.closed_at = "open", now(), None
        audit(s, c.user_id, c.event.id, "session", se.id, "open", None, {"status": "open"})
    return session_out(se)


def qr(s: Session, c: Ctx, session_id: str, origin: str) -> dict:
    c.require(*MARKERS)
    se = _session(s, c, session_id)
    if se.status != "open":
        raise Gone("The session is not open", code="SESSION_CLOSED")
    tok = qr_token(se)
    url = f"{origin.rstrip('/')}/wem/checkin?s={se.id}&t={tok}"
    end = _window_end(c, se)
    return {"session": session_out(se), "token": tok, "url": url, "svg": qr_svg(url),
            "code": code6(se), "ttl": QR_TTL, "refresh_in": QR_REFRESH,
            "code_refresh_in": CODE_WINDOW - int(time.time()) % CODE_WINDOW,
            "window_ends_at": iso(end), "window_open": now() <= end, "live": live(s, c, session_id, summary=True)}


def close_session(s: Session, c: Ctx, session_id: str) -> dict:
    """Closing marks everyone who did not check in as absent (BR-9)."""
    c.require(*MARKERS)
    se = _session(s, c, session_id)
    if se.status == "cancelled":
        raise conflict("SESSION_CANCELLED", "This session was cancelled")
    marked = {sid for (sid,) in s.execute(select(Attendance.student_id).where(Attendance.session_id == se.id))}
    n = 0
    for (sid,) in s.execute(select(Enrollment.student_id).where(
            Enrollment.event_id == c.event.id, Enrollment.status.in_(("claimed", "active", "invited")))):
        if sid not in marked:
            s.add(Attendance(session_id=se.id, event_id=c.event.id, student_id=sid, status="absent",
                             method="auto", marked_by="system"))
            n += 1
    se.status, se.closed_at = "closed", now()
    audit(s, c.user_id, c.event.id, "session", se.id, "close", None, {"absent_marked": n})
    return {**session_out(se), "absent_marked": n}


def _distance_m(lat1, lng1, lat2, lng2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def checkin(s: Session, c: Ctx, session_id: str, data) -> dict:
    """FR-ATT-2/3, NFR-9."""
    st = c.require_student()
    se = _session(s, c, session_id)
    if se.status != "open":
        raise Gone("This session is not open for check-in", code="SESSION_CLOSED")
    t = now()
    if t > _window_end(c, se):
        raise Gone("Check-in for this session has closed; ask the trainer", code="SESSION_CLOSED")
    method = None
    if data.token:
        if not _valid_token(se, data.token):
            raise BadRequest("This QR code has expired; scan the current one", code="QR_EXPIRED")
        method = "qr"
    elif data.code:
        if not _valid_code(se, data.code):
            raise BadRequest("Wrong or expired code", code="CODE_INVALID")
        method = "code"
    else:
        raise BadRequest("Scan the QR code or enter the code", code="CODE_REQUIRED")
    geo = rules_of(c.event).get("geo")
    if geo:
        if data.lat is None or data.lng is None:
            raise BadRequest("Allow location access to check in", code="LOCATION_REQUIRED")
        d = _distance_m(geo["lat"], geo["lng"], data.lat, data.lng)
        if d > float(geo.get("radius_m") or 200):
            raise Forbidden(f"You are {int(d)} m from the venue", code="OUT_OF_RANGE")
    existing = s.execute(select(Attendance).where(Attendance.session_id == se.id,
                                                  Attendance.student_id == st.id)).scalar_one_or_none()
    if existing and existing.status == "present":
        if data.device_id and existing.device_id and data.device_id != existing.device_id:
            existing.flagged = True
            existing.flag_reason = "second device tried to check in"
        return {"status": "present", "already": True, "flagged": existing.flagged,
                "marked_at": iso(existing.marked_at)}
    flag = None
    if data.device_id:
        other = s.execute(select(Attendance).where(Attendance.session_id == se.id,
                                                   Attendance.device_id == data.device_id,
                                                   Attendance.student_id != st.id)).scalars().first()
        if other:
            flag = "same device used by another student"
            other.flagged, other.flag_reason = True, flag
    if existing:   # an earlier 'absent' (e.g. imported) is overwritten by a real check-in
        existing.status, existing.method, existing.marked_by, existing.marked_at = "present", method, st.user_id, t
        existing.device_id, existing.flagged, existing.flag_reason = data.device_id, bool(flag), flag
        row = existing
    else:
        row = Attendance(session_id=se.id, event_id=c.event.id, student_id=st.id, status="present",
                         method=method, marked_by=st.user_id, marked_at=t, device_id=data.device_id,
                         flagged=bool(flag), flag_reason=flag)
        try:
            with s.begin_nested():
                s.add(row)
                s.flush()
        except IntegrityError:   # a parallel request from the same student won the race
            row = s.execute(select(Attendance).where(Attendance.session_id == se.id,
                                                     Attendance.student_id == st.id)).scalar_one()
            return {"status": row.status, "already": True, "flagged": row.flagged, "marked_at": iso(row.marked_at)}
    return {"status": "present", "already": False, "flagged": bool(flag), "marked_at": iso(t),
            "session": {"code": se.code, "day_no": se.day_no}}


def live(s: Session, c: Ctx, session_id: str, summary: bool = False) -> dict:
    """FR-ATT-4: live count and list by team."""
    c.require(*MARKERS, "hod")
    se = _session(s, c, session_id)
    rows = {a.student_id: a for a in s.execute(select(Attendance).where(Attendance.session_id == se.id)).scalars()}
    students = list(s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id).where(
        Enrollment.event_id == c.event.id, Enrollment.status.in_(("claimed", "active", "invited")))).scalars())
    present = sum(1 for a in rows.values() if a.status == "present")
    out = {"present": present, "total": len(students), "absent": len(students) - present,
           "flagged": sum(1 for a in rows.values() if a.flagged)}
    if summary:
        return out
    team_of: dict[str, Team] = {}
    for m, t in s.execute(select(TeamMember, Team).join(Team, Team.id == TeamMember.team_id).where(
            TeamMember.event_id == c.event.id, TeamMember.left_at.is_(None))).all():
        team_of[m.student_id] = t
    groups: dict[str, dict] = {}
    for st in students:
        t = team_of.get(st.id)
        key = t.code if t else "No team"
        g = groups.setdefault(key, {"team": key, "team_id": t.id if t else None, "present": 0, "students": []})
        a = rows.get(st.id)
        status = a.status if a else "not_marked"
        g["present"] += status == "present"
        g["students"].append({"student_id": st.id, "name": student_name(st), "roll_no": st.roll_no,
                              "status": status, "method": a.method if a else None,
                              "marked_at": iso(a.marked_at) if a else None,
                              "flagged": a.flagged if a else False,
                              "flag_reason": a.flag_reason if a else None,
                              "reason": a.reason if a else None})
    out["teams"] = sorted(groups.values(), key=lambda g: (g["team"] == "No team", g["team"]))
    out["session"] = session_out(se)
    return out


def _set_mark(s: Session, c: Ctx, se: EventSession, student_id: str, status: str, method: str,
              reason: str, rec: bulk.Recorder | None = None, at=None) -> Attendance:
    en = s.execute(select(Enrollment).where(Enrollment.event_id == c.event.id,
                                            Enrollment.student_id == student_id)).scalar_one_or_none()
    if not en or en.status == "removed":
        raise BadRequest("The student is not enrolled in this event", code="NOT_ENROLLED")
    a = s.execute(select(Attendance).where(Attendance.session_id == se.id,
                                           Attendance.student_id == student_id)).scalar_one_or_none()
    before = {"status": a.status, "method": a.method} if a else None
    if a:
        if rec:
            rec.changed(a)
        a.status, a.method, a.marked_by, a.reason = status, method, c.user_id, reason
        a.marked_at = at or now()
    else:
        a = Attendance(session_id=se.id, event_id=c.event.id, student_id=student_id, status=status,
                       method=method, marked_by=c.user_id, marked_at=at or now(), reason=reason)
        s.add(a)
        s.flush()
        if rec:
            rec.created(a)
    audit(s, c.user_id, c.event.id, "attendance", a.id, "mark", before,
          {"status": status, "method": method, "session": se.code, "student_id": student_id}, reason)
    return a


def mark(s: Session, c: Ctx, session_id: str, student_id: str, data) -> dict:
    """FR-ATT-5 / FR-STF-6: by hand, with a reason."""
    c.require(*MARKERS)
    reason = need_reason(data.reason)
    se = _session(s, c, session_id)
    if se.status == "cancelled":
        raise conflict("SESSION_CANCELLED", "This session was cancelled")
    a = _set_mark(s, c, se, student_id, data.status, "manual", reason)
    return {"student_id": student_id, "status": a.status}


def bulk_mark(s: Session, c: Ctx, session_id: str, data) -> dict:
    """Offline sync from the trainer screen (NFR-7) and CSV import (FR-ATT-8)."""
    c.require(*MARKERS)
    reason = need_reason(data.reason or ("offline marks synced" if data.method == "manual" else None))
    se = _session(s, c, session_id)
    if se.status == "cancelled":
        raise conflict("SESSION_CANCELLED", "This session was cancelled")
    bulk.require_confirm(len(data.marks), data.confirm, "attendance records")
    rec = bulk.Recorder()
    errors = []
    for m in data.marks:
        try:
            with s.begin_nested():
                _set_mark(s, c, se, m.student_id, m.status, data.method, reason, rec,
                          parse_dt(m.marked_at) if m.marked_at else None)
        except BadRequest as e:
            errors.append({"student_id": m.student_id, "error": e.message})
    op = rec.save(s, c, f"attendance_{data.method}", len(data.marks) - len(errors), reason)
    if se.status == "planned":
        se.status, se.opened_at = "closed", se.opened_at or now()
        se.closed_at = now()
    return {"saved": len(data.marks) - len(errors), "errors": errors, "bulk_op_id": op.id}


def import_csv(s: Session, c: Ctx, session_id: str, body: dict) -> dict:
    """CSV with roll_no and status (present/absent, P/A, 1/0)."""
    from .roster import _decode_upload
    from .schemas import BulkMarkIn
    table = _decode_upload(body)
    if len(table) < 2:
        raise BadRequest("The file has no rows", code="EMPTY_FILE")
    head = [h.strip().lower().replace(" ", "_") for h in table[0]]
    try:
        ri = next(i for i, h in enumerate(head) if h in ("roll_no", "roll", "rollno", "roll_number"))
        si = next(i for i, h in enumerate(head) if h in ("status", "attendance", "present"))
    except StopIteration as e:
        raise BadRequest("Need columns roll_no and status", code="MISSING_COLUMNS") from e
    by_roll = {st.roll_no: st.id for st in s.execute(select(Student).where(
        Student.college_id == c.event.college_id)).scalars()}
    marks, unknown = [], []
    for r in table[1:]:
        roll = norm_roll(r[ri] if ri < len(r) else "")
        val = (r[si] if si < len(r) else "").strip().lower()
        if roll not in by_roll:
            unknown.append(roll)
            continue
        status = "present" if val in ("present", "p", "1", "yes", "y") else "absent"
        marks.append({"student_id": by_roll[roll], "status": status})
    if unknown and not body.get("ignore_unknown"):
        raise conflict("UNKNOWN_ROLLS", f"{len(unknown)} roll number(s) are not on the roster",
                       {"unknown": unknown[:100]})
    data = BulkMarkIn(marks=marks, reason=body.get("reason") or "imported from CSV", method="import",
                      confirm=body.get("confirm"))
    return bulk_mark(s, c, session_id, data)


def my_attendance(s: Session, c: Ctx) -> dict:
    st = c.require_student()
    from . import reports
    pct = reports.attendance_percentages(s, c.event).get(st.id, {"present": 0, "held": 0, "pct": 0.0})
    rows = {a.session_id: a for a in s.execute(select(Attendance).where(
        Attendance.event_id == c.event.id, Attendance.student_id == st.id)).scalars()}
    corr = {x.session_id: x for x in s.execute(select(AttendanceCorrection).where(
        AttendanceCorrection.event_id == c.event.id, AttendanceCorrection.student_id == st.id)).scalars()}
    sessions = []
    for se in s.execute(select(EventSession).where(EventSession.event_id == c.event.id)
                        .order_by(EventSession.starts_at)).scalars():
        a = rows.get(se.id)
        cr = corr.get(se.id)
        sessions.append({**session_out(se), "my_status": a.status if a else None,
                         "method": a.method if a else None,
                         "correction": {"status": cr.status, "reason": cr.decision_reason} if cr else None,
                         "can_request_correction": bool(se.status == "closed" and (not a or a.status == "absent")
                                                        and not cr and se.closed_at
                                                        and now() - aware(se.closed_at) <= timedelta(hours=24))})
    minimum = float(rules_of(c.event)["min_attendance_pct"])
    return {**pct, "minimum": minimum, "below_minimum": pct["held"] > 0 and pct["pct"] < minimum,
            "sessions": sessions}


def request_correction(s: Session, c: Ctx, session_id: str, reason: str) -> dict:
    """FR-ATT-6: within 24 hours of the session."""
    st = c.require_student()
    se = _session(s, c, session_id)
    end = aware(se.closed_at) or aware(se.ends_at)
    if now() - end > timedelta(hours=24):
        raise conflict("CORRECTION_WINDOW_CLOSED", "Corrections can be requested within 24 hours")
    if s.execute(select(AttendanceCorrection.id).where(AttendanceCorrection.session_id == se.id,
                                                       AttendanceCorrection.student_id == st.id)).first():
        raise conflict("REQUEST_PENDING", "You already asked for a correction for this session")
    cr = AttendanceCorrection(session_id=se.id, event_id=c.event.id, student_id=st.id, reason=reason)
    s.add(cr)
    s.flush()
    if se.trainer_id:
        messaging.notify(s, se.trainer_id, c.event.id, f"Attendance correction: {student_name(st)} ({se.code})",
                         reason, f"/wem/events/{c.event.id}/manage?tab=attendance")
    return {"id": cr.id, "status": cr.status}


def list_corrections(s: Session, c: Ctx) -> list[dict]:
    c.require(*MARKERS, "hod")
    out = []
    for cr in s.execute(select(AttendanceCorrection).where(AttendanceCorrection.event_id == c.event.id)
                        .order_by(AttendanceCorrection.created_at.desc())).scalars():
        st, se = s.get(Student, cr.student_id), s.get(EventSession, cr.session_id)
        out.append({"id": cr.id, "student_id": cr.student_id, "name": student_name(st) if st else None,
                    "roll_no": st.roll_no if st else None, "session": se.code if se else None,
                    "day_no": se.day_no if se else None, "reason": cr.reason, "status": cr.status,
                    "decision_reason": cr.decision_reason, "at": iso(cr.created_at)})
    return out


def decide_correction(s: Session, c: Ctx, cr_id: str, data) -> dict:
    c.require(*MARKERS)
    cr = s.get(AttendanceCorrection, cr_id)
    if not cr or cr.event_id != c.event.id:
        raise NotFound("Request not found", code="REQUEST_NOT_FOUND")
    if cr.status != "pending":
        raise conflict("ALREADY_DECIDED", "Already decided")
    reason = (data.reason or "").strip() or ("correction approved" if data.decision == "approve" else None)
    if data.decision == "approve":
        _set_mark(s, c, s.get(EventSession, cr.session_id), cr.student_id, "present", "manual",
                  f"correction: {cr.reason}"[:512])
    else:
        need_reason(reason)
    cr.status = "approved" if data.decision == "approve" else "rejected"
    cr.decided_by, cr.decision_reason = c.user_id, reason
    st = s.get(Student, cr.student_id)
    messaging.notify(s, st.user_id if st else None, c.event.id, f"Attendance correction {cr.status}", reason,
                     f"/wem/events/{c.event.id}?tab=attendance")
    return {"id": cr.id, "status": cr.status}


def today_sessions(s: Session, c: Ctx) -> list[dict]:
    t = now()
    rows = s.execute(select(EventSession).where(EventSession.event_id == c.event.id,
                                                EventSession.starts_at >= t - timedelta(hours=14),
                                                EventSession.starts_at <= t + timedelta(hours=14))
                     .order_by(EventSession.starts_at)).scalars()
    return [{**session_out(se), **(live(s, c, se.id, summary=True) if c.has(*MARKERS, "hod") else {})}
            for se in rows]


def base64_svg(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
