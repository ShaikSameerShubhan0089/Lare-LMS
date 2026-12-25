"""Dashboards, exports and the final report (FR-ADM, FR-STF-4), plus the
student's own data export and data retention (NFR-11)."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden
from lare_common.exports import to_xlsx

from .core import (
    Ctx, active_team_of, audit, aware, iso, mask_email, mask_phone, now, rules_of, student_name,
)
from .models import (
    Attendance, AuditEntry, Certificate, Charter, Enrollment, EnrollmentRequest, Event, EventPhoto,
    EventSession, Project, Student, Submission, Team, TeamMember, TrackerEntry,
)
from .pdfgen import A4, A4_LANDSCAPE, Pdf


# ---------------------------------------------------------------- shared numbers
def event_day_no(ev: Event) -> int:
    d = (date.today() - date.fromisoformat(ev.start_date)).days + 1
    last = (date.fromisoformat(ev.end_date) - date.fromisoformat(ev.start_date)).days + 1
    return max(1, min(d, last))


def attendance_percentages(s: Session, ev: Event) -> dict[str, dict]:
    """BR-10: present ÷ held (closed sessions; cancelled ones never count)."""
    held = [sid for (sid,) in s.execute(select(EventSession.id).where(
        EventSession.event_id == ev.id, EventSession.status == "closed"))]
    n = len(held)
    present = dict(s.execute(select(Attendance.student_id, func.count(Attendance.id)).where(
        Attendance.session_id.in_(held), Attendance.status == "present")
        .group_by(Attendance.student_id)).all()) if held else {}
    out = {}
    for (sid,) in s.execute(select(Enrollment.student_id).where(Enrollment.event_id == ev.id,
                                                                Enrollment.status != "removed")):
        p = int(present.get(sid, 0))
        out[sid] = {"present": p, "held": n, "pct": round(100.0 * p / n, 1) if n else 0.0}
    return out


def team_codes(s: Session, ev: Event) -> dict[str, str]:
    return {sid: code for sid, code in s.execute(
        select(TeamMember.student_id, Team.code).join(Team, Team.id == TeamMember.team_id).where(
            TeamMember.event_id == ev.id, TeamMember.left_at.is_(None)))}


def _sessions(s: Session, ev: Event) -> list[EventSession]:
    return list(s.execute(select(EventSession).where(EventSession.event_id == ev.id)
                          .order_by(EventSession.starts_at)).scalars())


# ---------------------------------------------------------------- dashboards
def dashboard(s: Session, c: Ctx) -> dict:
    """FR-ADM-1 / HOD dashboard (§2.1). The Principal / Dean and the IQAC read it too."""
    c.require("admin", "hod", "event_coordinator", "head", "iqac")
    ev = c.event
    enrol = dict(s.execute(select(Enrollment.status, func.count(Enrollment.id)).where(
        Enrollment.event_id == ev.id).group_by(Enrollment.status)).all())
    roster = sum(v for k, v in enrol.items() if k != "removed")
    registered = enrol.get("claimed", 0) + enrol.get("active", 0)
    teams = list(s.execute(select(Team).where(Team.event_id == ev.id, Team.deleted_at.is_(None),
                                              Team.status != "dissolved")).scalars())
    proj = dict(s.execute(select(Project.status, func.count(Project.id)).where(
        Project.event_id == ev.id).group_by(Project.status)).all())
    pct = attendance_percentages(s, ev)
    minimum = float(rules_of(ev)["min_attendance_pct"])
    below = [sid for sid, v in pct.items() if v["held"] and v["pct"] < minimum]
    sess = []
    for se in _sessions(s, ev):
        pres = s.execute(select(func.count(Attendance.id)).where(Attendance.session_id == se.id,
                                                                 Attendance.status == "present")).scalar_one()
        sess.append({"id": se.id, "code": se.code, "day_no": se.day_no, "status": se.status,
                     "starts_at": iso(se.starts_at), "present": pres, "of": roster, "is_demo": se.is_demo})
    submitted = s.execute(select(func.count(func.distinct(Submission.team_id))).where(
        Submission.event_id == ev.id)).scalar_one()
    certs = s.execute(select(func.count(Certificate.id)).where(Certificate.event_id == ev.id,
                                                               Certificate.revoked_at.is_(None))).scalar_one()
    in_team = len(team_codes(s, ev))
    below_rows = []
    for sid in below[:200]:
        st = s.get(Student, sid)
        below_rows.append({"student_id": sid, "name": student_name(st), "roll_no": st.roll_no,
                           "pct": pct[sid]["pct"]})
    return {
        "state": ev.state, "roster": roster, "registered": registered,
        "not_registered": enrol.get("invited", 0),
        "teams_formed": len(teams), "teams_locked": sum(1 for t in teams if t.status == "locked"),
        "students_in_team": in_team, "students_without_team": max(0, registered - in_team),
        "projects": {"submitted": proj.get("submitted", 0), "approved": proj.get("approved", 0),
                     "returned": proj.get("returned", 0),
                     "none": len(teams) - sum(proj.get(k, 0) for k in ("submitted", "approved", "returned"))},
        "attendance_by_session": sess, "below_minimum": below_rows, "below_minimum_count": len(below),
        "minimum": minimum, "submissions": submitted, "results_published": ev.results_published_at is not None,
        "certificates": {"issued": certs, "approved": ev.certs_approved_at is not None},
        "roster_approved": ev.roster_approved_at is not None,
    }


def coordinator_dashboard(s: Session, c: Ctx) -> dict:
    """§2.1 Event Coordinator dashboard."""
    c.require("admin", "event_coordinator", "hod")
    ev = c.event
    from .attendance import today_sessions
    from .messaging import group_user_ids
    not_registered = [{"student_id": st.id, "roll_no": st.roll_no, "name": student_name(st)}
                      for st in s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id)
                                          .where(Enrollment.event_id == ev.id, Enrollment.status == "invited")
                                          .order_by(Student.roll_no).limit(300)).scalars()]
    codes = team_codes(s, ev)
    no_team = [{"student_id": st.id, "roll_no": st.roll_no, "name": student_name(st)}
               for st in s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id)
                                   .where(Enrollment.event_id == ev.id,
                                          Enrollment.status.in_(("claimed", "active")))).scalars()
               if st.id not in codes]
    teams = list(s.execute(select(Team).where(Team.event_id == ev.id, Team.deleted_at.is_(None),
                                              Team.status != "dissolved").order_by(Team.seq)).scalars())
    proj = {p.team_id: p.status for p in s.execute(select(Project).where(Project.event_id == ev.id)).scalars()}
    day = event_day_no(ev)
    tracked = {tid for (tid,) in s.execute(select(TrackerEntry.team_id).where(
        TrackerEntry.day_no == day, TrackerEntry.status != "not_started"))}
    subs = {tid for (tid,) in s.execute(select(Submission.team_id).where(Submission.event_id == ev.id))}
    requests = s.execute(select(func.count(EnrollmentRequest.id)).where(
        EnrollmentRequest.event_id == ev.id, EnrollmentRequest.status == "pending")).scalar_one()
    return {
        "today": today_sessions(s, c), "day_no": day,
        "not_registered": not_registered, "no_team": no_team,
        "pending_requests": requests,
        "teams_no_project": [{"team_id": t.id, "code": t.code} for t in teams if proj.get(t.id) in (None, "draft")],
        "teams_returned": [{"team_id": t.id, "code": t.code} for t in teams if proj.get(t.id) == "returned"],
        "teams_no_tracker_today": [{"team_id": t.id, "code": t.code} for t in teams if t.id not in tracked],
        "pending_submissions": [{"team_id": t.id, "code": t.code} for t in teams if t.id not in subs],
        "groups": {k: len(group_user_ids(s, ev, k)) for k in ("not_in_team", "teams_no_project",
                                                              "below_attendance", "no_submission")},
    }


def staff_events(s: Session, user_id: str, platform_roles: list[str]) -> list[dict]:
    """GET /staff/me/events — only events the staff member is assigned to."""
    from .setup import list_events
    return [e for e in list_events(s, user_id, platform_roles)
            if set(e.get("my_roles", [])) & {"admin", "hod", "cell_chair", "event_coordinator", "trainer", "mentor", "judge"}]


# ---------------------------------------------------------------- exports (FR-ADM-2)
def _roster_rows(s: Session, c: Ctx) -> tuple[list[str], list[list]]:
    pct = attendance_percentages(s, c.event)
    codes = team_codes(s, c.event)
    head = ["Roll No", "Name", "Certificate name", "Branch", "Year", "Section", "Email", "Phone",
            "Status", "Team", "Attendance %"]
    rows = []
    for st, en in s.execute(select(Student, Enrollment).join(Enrollment, Enrollment.student_id == Student.id)
                            .where(Enrollment.event_id == c.event.id).order_by(Student.roll_no)).all():
        rows.append([st.roll_no, st.full_name, student_name(st), st.branch or "", st.year or "",
                     st.section or "", st.email if c.sees_pii else mask_email(st.email),
                     st.phone if c.sees_pii else mask_phone(st.phone), en.status, codes.get(st.id, ""),
                     pct.get(st.id, {}).get("pct", 0)])
    return head, rows


def _team_rows(s: Session, c: Ctx):
    head = ["Team", "Name", "Status", "Leader", "Members", "Size", "Mentor", "Project", "Project status"]
    from .core import team_members, user_label
    rows = []
    for t in s.execute(select(Team).where(Team.event_id == c.event.id, Team.deleted_at.is_(None))
                       .order_by(Team.seq)).scalars():
        ms = team_members(s, t.id)
        names = [f"{s.get(Student, m.student_id).roll_no} {student_name(s.get(Student, m.student_id))}"
                 + (f" ({m.role})" if m.role else "") for m in ms]
        leader = s.get(Student, t.leader_student_id) if t.leader_student_id else None
        p = s.execute(select(Project).where(Project.team_id == t.id)).scalar_one_or_none()
        rows.append([t.code, t.name or "", t.status, student_name(leader) if leader else "", "; ".join(names),
                     len(ms), user_label(s, c.event.id, t.mentor_user_id) if t.mentor_user_id else "",
                     p.title if p else "", p.status if p else ""])
    return head, rows


def _attendance_rows(s: Session, c: Ctx):
    sess = [se for se in _sessions(s, c.event) if se.status != "cancelled"]
    head = ["Roll No", "Name", "Team"] + [f"D{se.day_no} {se.code}" for se in sess] + ["Present", "Held", "%"]
    marks = {(a.session_id, a.student_id): a.status for a in s.execute(select(Attendance).where(
        Attendance.event_id == c.event.id)).scalars()}
    pct = attendance_percentages(s, c.event)
    codes = team_codes(s, c.event)
    rows = []
    for st in s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id).where(
            Enrollment.event_id == c.event.id, Enrollment.status != "removed").order_by(Student.roll_no)).scalars():
        cells = [{"present": "P", "absent": "A"}.get(marks.get((se.id, st.id)), "-") for se in sess]
        p = pct.get(st.id, {"present": 0, "held": 0, "pct": 0})
        rows.append([st.roll_no, student_name(st), codes.get(st.id, "")] + cells + [p["present"], p["held"], p["pct"]])
    return head, rows


def _project_rows(s: Session, c: Ctx):
    head = ["Team", "Title", "Area", "Status", "AI tool", "Problem", "Mentor comment", "Version", "Submitted"]
    rows = []
    for p, t in s.execute(select(Project, Team).join(Team, Team.id == Project.team_id).where(
            Project.event_id == c.event.id).order_by(Team.seq)).all():
        rows.append([t.code, p.title, p.area or "", p.status, p.ai_tool or "", (p.problem or "")[:300],
                     p.mentor_comment or "", p.version_no, iso(p.submitted_at) or ""])
    return head, rows


def _marks_rows(s: Session, c: Ctx):
    from .evaluation import results
    r = results(s, c.event, include_unpublished=True)
    crit = r["rubric"]
    head = ["Rank", "Team", "Roll No", "Name"] + [f"{x['name']} /{x['max_marks']:g}" for x in crit] + ["Total"]
    rows = []
    for t in r["leaderboard"]:
        for m in t["members"]:
            vals = [t["criteria"].get(x["id"]) if x["scope"] == "team" else m["individual"].get(x["id"])
                    for x in crit]
            rows.append([t["rank"], t["team_code"], m["roll_no"], m["name"]]
                        + ["" if v is None else v for v in vals] + [m["total"]])
    return head, rows


def _cert_rows(s: Session, c: Ctx):
    head = ["Certificate No", "Roll No", "Name on certificate", "Type", "Issued", "Emailed", "Status"]
    rows = [[x.certificate_no, x.roll_no, x.name_on_cert, x.type, iso(x.issued_at)[:10],
             iso(x.emailed_at)[:10] if x.emailed_at else "", "revoked" if x.revoked_at else "valid"]
            for x in s.execute(select(Certificate).where(Certificate.event_id == c.event.id)
                               .order_by(Certificate.certificate_no)).scalars()]
    return head, rows


EXPORTS = {"roster": (_roster_rows, [9, 18, 18, 7, 4, 4, 20, 11, 7, 6, 7]),
           "teams": (_team_rows, [5, 12, 7, 14, 50, 4, 12, 20, 9]),
           "attendance": (_attendance_rows, None),
           "projects": (_project_rows, [5, 20, 10, 8, 10, 35, 20, 5, 12]),
           "marks": (_marks_rows, None),
           "certificates": (_cert_rows, [16, 10, 24, 10, 9, 9, 7])}


def export(s: Session, c: Ctx, kind: str, fmt: str) -> tuple[bytes, str, str]:
    c.require("admin", "hod", "event_coordinator")
    if kind not in EXPORTS:
        raise BadRequest("Unknown report", code="BAD_REPORT", details={"reports": list(EXPORTS)})
    fn, widths = EXPORTS[kind]
    head, rows = fn(s, c)
    name = f"{c.event.code_prefix}-{kind}"
    audit(s, c.user_id, c.event.id, "report", kind, "export", None, {"format": fmt, "rows": len(rows)})
    if fmt == "pdf":
        pdf = Pdf(f"{c.event.name} — {kind}")
        if widths is None:
            widths = [8, 16, 5] + [3] * (len(head) - 6) + [4, 4, 4] if kind == "attendance" \
                else [3, 5, 9, 16] + [6] * (len(head) - 5) + [5]
        pdf.table(f"{c.event.name} — {kind.title()}", head, rows, widths,
                  subtitle=f"{c.event.college_name or ''} · {c.event.start_date} to {c.event.end_date} · "
                           f"generated {now():%d %b %Y %H:%M} UTC")
        return pdf.output(), f"{name}.pdf", "application/pdf"
    return (to_xlsx(head, rows, sheet=kind[:31]), f"{name}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def final_report(s: Session, c: Ctx) -> tuple[bytes, str]:
    """FR-ADM-5: attendance summary, projects, results, photos."""
    c.require("admin", "hod", "event_coordinator")
    ev = c.event
    d = dashboard(s, c)
    pdf = Pdf(f"{ev.name} — final report")
    pdf.page(A4)
    W, H = A4
    navy = (0.09, 0.16, 0.36)
    pdf.rect(0, H - 120, W, 120, fill=navy)
    pdf.text(40, H - 60, ev.name, 22, "F2", color=(1, 1, 1))
    pdf.text(40, H - 84, f"{ev.college_name or ''}  ·  {ev.start_date} to {ev.end_date}"
             + (f"  ·  {ev.venue}" if ev.venue else ""), 10, color=(0.85, 0.88, 0.95))
    pdf.text(40, H - 104, f"Final report · generated {now():%d %b %Y}", 9, "F3", color=(0.85, 0.88, 0.95))
    y = H - 160
    stats = [("Roster", d["roster"]), ("Registered", d["registered"]), ("Teams", d["teams_formed"]),
             ("Projects approved", d["projects"]["approved"]), ("Submissions", d["submissions"]),
             ("Certificates", d["certificates"]["issued"])]
    for i, (k, v) in enumerate(stats):
        x = 40 + (i % 3) * 172
        yy = y - (i // 3) * 64
        pdf.rect(x, yy - 44, 160, 52, fill=(0.95, 0.96, 0.99))
        pdf.text(x + 12, yy - 12, k, 9, color=(0.4, 0.42, 0.48))
        pdf.text(x + 12, yy - 34, str(v), 18, "F2")
    y -= 150
    pdf.text(40, y, "Attendance by session", 13, "F2")
    y -= 18
    for row in d["attendance_by_session"]:
        if y < 60:
            pdf.page(A4)
            y = H - 60
        share = (row["present"] / row["of"]) if row["of"] else 0
        pdf.text(40, y, f"Day {row['day_no']} {row['code']}" + (" (demo)" if row["is_demo"] else ""), 9)
        pdf.rect(170, y - 2, 300, 9, fill=(0.92, 0.93, 0.95))
        pdf.rect(170, y - 2, 300 * share, 9, fill=(0.2, 0.45, 0.85))
        pdf.text(480, y, f"{row['present']}/{row['of']}  {row['status']}", 9)
        y -= 15
    pdf.text(40, y - 8, f"Students below {d['minimum']:.0f}% attendance: {d['below_minimum_count']}", 10, "F3")
    head, rows = _project_rows(s, c)
    pdf.table("Projects", head, rows, [5, 20, 10, 8, 10, 35, 20, 5, 12])
    if ev.results_published_at:
        from .evaluation import results
        r = results(s, ev)
        pdf.table("Results (team leaderboard)", ["Rank", "Team", "Name", "Team marks", "Avg individual", "Score"],
                  [[x["rank"], x["team_code"], x["name"] or "", x["team_total"], x["avg_individual"], x["rank_score"]]
                   for x in r["leaderboard"]], [4, 6, 20, 8, 8, 8])
    photos = list(s.execute(select(EventPhoto).where(EventPhoto.event_id == ev.id)).scalars())
    for i, ph in enumerate(photos):
        if i % 2 == 0:
            pdf.page(A4)
            pdf.text(40, H - 50, "Photos", 14, "F2")
        top = H - 80 - (i % 2) * 370
        try:
            im = pdf.add_image(ph.data)
            pdf.image_fit(im, 40, top - 330, W - 80, 320)
        except Exception:  # noqa: BLE001
            pdf.text(40, top - 20, "(image could not be embedded)", 9, "F3")
        if ph.caption:
            pdf.text(W / 2, top - 344, ph.caption, 9, "F3", "center")
    return pdf.output(), f"{ev.code_prefix}-final-report.pdf"


# ---------------------------------------------------------------- audit trail
def audit_log(s: Session, c: Ctx, entity: str | None = None, limit: int = 200, before: str | None = None) -> list[dict]:
    c.require("admin", "hod")
    q = select(AuditEntry).where(AuditEntry.event_id == c.event.id)
    if entity:
        q = q.where(AuditEntry.entity == entity)
    if before:
        from .core import parse_dt
        q = q.where(AuditEntry.at < parse_dt(before))
    from .core import user_label
    names: dict[str, str] = {}
    out = []
    for a in s.execute(q.order_by(AuditEntry.at.desc()).limit(min(limit, 500))).scalars():
        if a.actor_user_id not in names:
            names[a.actor_user_id] = "System" if a.actor_user_id == "system" else user_label(s, c.event.id, a.actor_user_id)
        out.append({"id": a.id, "at": iso(a.at), "actor": names[a.actor_user_id], "actor_user_id": a.actor_user_id,
                    "entity": a.entity, "entity_id": a.entity_id, "action": a.action, "before": a.before,
                    "after": a.after, "reason": a.reason})
    return out


# ---------------------------------------------------------------- privacy (NFR-11)
def my_data(s: Session, user_id: str) -> dict:
    """Everything WEM holds about a student, for download."""
    st_rows = list(s.execute(select(Student).where(Student.user_id == user_id)).scalars())
    out = {"generated_at": iso(now()), "roster_entries": [], "events": []}
    for st in st_rows:
        out["roster_entries"].append({k: getattr(st, k) for k in (
            "roll_no", "full_name", "confirmed_name", "branch", "year", "section", "email", "phone")})
        for en in s.execute(select(Enrollment).where(Enrollment.student_id == st.id)).scalars():
            ev = s.get(Event, en.event_id)
            t = active_team_of(s, en.event_id, st.id)
            att = [{"session": se.code, "day": se.day_no, "status": a.status, "method": a.method,
                    "at": iso(a.marked_at)}
                   for a, se in s.execute(select(Attendance, EventSession).join(
                       EventSession, EventSession.id == Attendance.session_id).where(
                       Attendance.student_id == st.id, Attendance.event_id == en.event_id)).all()]
            certs = [{"no": x.certificate_no, "type": x.type, "issued": iso(x.issued_at)}
                     for x in s.execute(select(Certificate).where(Certificate.student_id == st.id,
                                                                  Certificate.event_id == en.event_id)).scalars()]
            out["events"].append({"event": ev.name if ev else en.event_id, "status": en.status,
                                  "consent_at": iso(en.consent_at), "team": t.code if t else None,
                                  "attendance": att, "certificates": certs})
    return out


def purge_expired(s: Session) -> int:
    """Anonymise students of events that ended more than `retention_years` ago,
    unless the college asked to keep the data (event.keep_data)."""
    n = 0
    today = date.today()
    for ev in s.execute(select(Event).where(Event.anonymised_at.is_(None), Event.keep_data.is_(False))).scalars():
        years = int(rules_of(ev).get("retention_years") or 3)
        try:
            end = date.fromisoformat(ev.end_date)
        except ValueError:
            continue
        if today < end + timedelta(days=365 * years):
            continue
        done = 0
        for en in s.execute(select(Enrollment).where(Enrollment.event_id == ev.id)).scalars():
            st = s.get(Student, en.student_id)
            later = s.execute(select(func.count(Enrollment.id)).join(Event, Event.id == Enrollment.event_id).where(
                Enrollment.student_id == st.id, Event.end_date > ev.end_date)).scalar_one()
            if st and not later:   # still active in a later event: keep the identity
                st.email = f"anon-{st.id[:8]}@removed.invalid"
                st.phone = "0000000000"
                st.full_name = st.confirmed_name = "Removed"
                done += 1
        n += done
        ev.anonymised_at = now()
        audit(s, "system", ev.id, "event", ev.id, "anonymise", None, {"students": done}, "retention period ended")
    return n
