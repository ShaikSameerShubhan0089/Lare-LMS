"""Certificates (FR-CERT, BR-11, BR-13). Generated from the verified roster with
the name each student confirmed, only for students who meet the rules, only
after the HOD approves the list (FR-STF-5) (P8)."""
from __future__ import annotations

import io
import zipfile
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import Forbidden, NotFound

from . import bulk, clients, messaging
from .core import (
    Ctx, active_team_of, audit, conflict, iso, need_reason, now, rules_of, state_idx, student_name,
)
from .models import (
    Attendance, CertAsset, Certificate, Enrollment, Event, EventSession, Student, Submission,
)
from .pdfgen import A4_LANDSCAPE, Pdf, fit

TYPE_TITLE = {"participation": "Certificate of Participation", "winner": "Certificate of Achievement",
              "special": "Certificate of Special Mention"}


def eligibility(s: Session, ev: Event) -> list[dict]:
    """BR-11: attendance ≥ minimum, team submitted, present on the demo day."""
    from .reports import attendance_percentages
    minimum = float(rules_of(ev)["min_attendance_pct"])
    pct = attendance_percentages(s, ev)
    demo = [se.id for se in s.execute(select(EventSession).where(
        EventSession.event_id == ev.id, EventSession.is_demo.is_(True),
        EventSession.status == "closed")).scalars()]
    submitted = {tid for (tid,) in s.execute(select(Submission.team_id).where(Submission.event_id == ev.id))}
    out = []
    rows = s.execute(select(Student, Enrollment).join(Enrollment, Enrollment.student_id == Student.id).where(
        Enrollment.event_id == ev.id, Enrollment.status.in_(("claimed", "active")))
        .order_by(Student.roll_no)).all()
    for st, en in rows:
        reasons = []
        p = pct.get(st.id, {"pct": 0.0, "held": 0, "present": 0})
        if p["held"] == 0 or p["pct"] < minimum:
            reasons.append(f"attendance {p['pct']:.0f}% is below {minimum:.0f}%")
        t = active_team_of(s, ev.id, st.id)
        if not t:
            reasons.append("not in a team")
        elif t.id not in submitted:
            reasons.append("team did not submit")
        if demo:
            present_demo = s.execute(select(func.count(Attendance.id)).where(
                Attendance.session_id.in_(demo), Attendance.student_id == st.id,
                Attendance.status == "present")).scalar_one()
            if not present_demo:
                reasons.append("absent from the demo")
        if not st.active:
            reasons.append("roster entry deactivated")
        out.append({"student_id": st.id, "roll_no": st.roll_no, "name": student_name(st),
                    "name_confirmed": en.name_confirmed, "team_code": t.code if t else None,
                    "attendance_pct": p["pct"], "eligible": not reasons, "reasons": reasons})
    return out


def planned_list(s: Session, ev: Event) -> list[dict]:
    """What would be issued: participation for every eligible student, plus the
    winner / special-mention awards the admin set."""
    el = {x["student_id"]: x for x in eligibility(s, ev)}
    items = [{"student_id": k, "type": "participation", "title": TYPE_TITLE["participation"]}
             for k, v in el.items() if v["eligible"]]
    from .core import team_members
    for a in ev.awards or []:
        ids = list(a.get("student_ids") or [])
        if a.get("team_id"):
            ids += [m.student_id for m in team_members(s, a["team_id"])]
        for sid in dict.fromkeys(ids):
            if sid in el and el[sid]["eligible"]:
                items.append({"student_id": sid, "type": a["type"], "title": a["title"]})
    items.sort(key=lambda x: (x["student_id"], x["type"]))
    return items


def _key(items: list[dict]) -> list[str]:
    return sorted(f"{x['student_id']}:{x['type']}:{x['title']}" for x in items)


def overview(s: Session, c: Ctx) -> dict:
    c.require("admin", "hod", "event_coordinator")
    el = eligibility(s, c.event)
    plan = planned_list(s, c.event)
    names = {x["student_id"]: x for x in el}
    approved = c.event.certs_approved_list
    issued = [cert_out(x) for x in s.execute(select(Certificate).where(Certificate.event_id == c.event.id)
                                             .order_by(Certificate.certificate_no)).scalars()]
    return {"eligibility": el, "eligible": sum(1 for x in el if x["eligible"]), "total": len(el),
            "planned": [{**x, "name": names[x["student_id"]]["name"], "roll_no": names[x["student_id"]]["roll_no"]}
                        for x in plan],
            "awards": c.event.awards or [], "approved_at": iso(c.event.certs_approved_at),
            "approval_current": approved is not None and _key(plan) == approved,
            "issued": issued, "signatures": s.execute(select(func.count(CertAsset.id)).where(
                CertAsset.active.is_(True))).scalar_one()}


def set_awards(s: Session, c: Ctx, awards: list) -> dict:
    c.require("admin")
    before = c.event.awards
    c.event.awards = [a.model_dump() for a in awards]
    c.event.certs_approved_at = None   # the list changed: the HOD approves again
    c.event.certs_approved_list = None
    audit(s, c.user_id, c.event.id, "awards", c.event.id, "set", {"awards": before}, {"awards": c.event.awards})
    return {"awards": c.event.awards}


def approve(s: Session, c: Ctx, reason: str | None = None) -> dict:
    """FR-STF-5: the HOD approves the final list."""
    if "hod" not in c.roles:
        if not c.is_super:
            raise Forbidden("Only the HOD approves the certificate list", code="FORBIDDEN_ROLE")
        need_reason(reason)
    plan = planned_list(s, c.event)
    if not plan:
        raise conflict("NO_ELIGIBLE", "No student is eligible yet")
    c.event.certs_approved_at, c.event.certs_approved_by = now(), c.user_id
    c.event.certs_approved_list = _key(plan)
    audit(s, c.user_id, c.event.id, "certificates", c.event.id, "approve", None, {"count": len(plan)}, reason)
    return {"approved_at": iso(c.event.certs_approved_at), "count": len(plan)}


def generate(s: Session, c: Ctx, data) -> dict:
    """FR-CERT-1/2/5: one transaction; idempotent (already-issued ones are kept)."""
    c.require("admin")
    ev = c.event
    if state_idx(ev.state) < state_idx("results_published"):
        raise conflict("RESULTS_NOT_PUBLISHED", "Publish the results first")
    if not ev.certs_approved_at:
        raise conflict("CERTS_NOT_APPROVED", "The HOD must approve the certificate list first")
    plan = planned_list(s, ev)
    if _key(plan) != (ev.certs_approved_list or []):
        raise conflict("CERT_LIST_CHANGED", "The list changed after the HOD approved it; ask for approval again")
    have = {(x.student_id, x.type) for x in s.execute(select(Certificate).where(
        Certificate.event_id == ev.id, Certificate.revoked_at.is_(None))).scalars()}
    todo = [x for x in plan if (x["student_id"], x["type"]) not in have]
    bulk.require_confirm(len(todo), data.confirm, "certificates")
    seq = s.execute(select(func.count(Certificate.id)).where(Certificate.event_id == ev.id)).scalar_one()
    year = ev.start_date[:4]
    rec = bulk.Recorder()
    made = []
    for x in todo:
        st = s.get(Student, x["student_id"])
        seq += 1
        cert = s.execute(select(Certificate).where(Certificate.event_id == ev.id,
                                                   Certificate.student_id == st.id,
                                                   Certificate.type == x["type"])).scalar_one_or_none()
        if cert:   # was revoked earlier: re-issue under a new number
            rec.changed(cert)
            cert.revoked_at = None
            cert.certificate_no = f"LARE-{ev.code_prefix}-{year}-{seq:04d}"
            cert.issued_at = now()
        else:
            cert = Certificate(event_id=ev.id, student_id=st.id, type=x["type"], title=x["title"],
                               certificate_no=f"LARE-{ev.code_prefix}-{year}-{seq:04d}",
                               name_on_cert=student_name(st), roll_no=st.roll_no)
            s.add(cert)
            s.flush()
            rec.created(cert)
        made.append((cert, st))
    op = rec.save(s, c, "certificates_generate", len(made), None)
    emailed = 0
    if data.email:
        for cert, st in made:
            if clients.send_email(st.email, "wem_certificate", {
                    "name": cert.name_on_cert, "event": ev.name, "certificate_no": cert.certificate_no,
                    "link": f"{clients.APP_URL}/wem/verify/{cert.certificate_no}"}):
                cert.emailed_at = now()
                emailed += 1
            messaging.notify(s, st.user_id, ev.id, "Your certificate is ready", cert.title,
                             f"/wem/events/{ev.id}?tab=certificate")
    audit(s, c.user_id, ev.id, "certificates", ev.id, "generate", None,
          {"issued": len(made), "bulk_op": op.id})
    return {"issued": len(made), "emailed": emailed, "bulk_op_id": op.id}


def cert_out(x: Certificate) -> dict:
    return {"id": x.id, "certificate_no": x.certificate_no, "student_id": x.student_id, "type": x.type,
            "title": x.title, "name": x.name_on_cert, "roll_no": x.roll_no, "issued_at": iso(x.issued_at),
            "emailed_at": iso(x.emailed_at), "revoked_at": iso(x.revoked_at), "revoke_reason": x.revoke_reason}


def revoke(s: Session, c: Ctx, cert_id: str, reason: str | None) -> dict:
    c.require("admin")
    r = need_reason(reason)
    x = s.get(Certificate, cert_id)
    if not x or x.event_id != c.event.id:
        raise NotFound("Certificate not found", code="CERT_NOT_FOUND")
    x.revoked_at, x.revoke_reason = now(), r
    audit(s, c.user_id, c.event.id, "certificate", x.id, "revoke", {"revoked": False}, {"revoked": True}, r)
    return cert_out(x)


def mine(s: Session, c: Ctx) -> list[dict]:
    st = c.require_student()
    return [cert_out(x) for x in s.execute(select(Certificate).where(
        Certificate.event_id == c.event.id, Certificate.student_id == st.id,
        Certificate.revoked_at.is_(None))).scalars()]


def get_for_download(s: Session, c: Ctx, cert_id: str) -> Certificate:
    x = s.get(Certificate, cert_id)
    if not x or x.event_id != c.event.id:
        raise NotFound("Certificate not found", code="CERT_NOT_FOUND")
    if not (c.has("admin", "hod", "event_coordinator") or (c.student and c.student.id == x.student_id)):
        raise Forbidden("Not your certificate", code="FORBIDDEN_ROLE")
    if x.revoked_at:
        raise conflict("CERT_REVOKED", "This certificate was revoked")
    return x


def _fmt_dates(ev: Event) -> str:
    a, b = date.fromisoformat(ev.start_date), date.fromisoformat(ev.end_date)
    if a == b:
        return a.strftime("%d %B %Y")
    if a.year == b.year and a.month == b.month:
        return f"{a.day} to {b.day} {b.strftime('%B %Y')}"
    return f"{a.strftime('%d %B %Y')} to {b.strftime('%d %B %Y')}"


def render_pdf(s: Session, x: Certificate, ev: Event, pdf: Pdf | None = None) -> bytes | None:
    own = pdf is None
    pdf = pdf or Pdf(f"{x.certificate_no}")
    pdf.page(A4_LANDSCAPE)
    W, H = A4_LANDSCAPE
    navy, gold, ink = (0.09, 0.16, 0.36), (0.78, 0.6, 0.18), (0.12, 0.14, 0.2)
    pdf.rect(18, 18, W - 36, H - 36, stroke=navy, lw=3)
    pdf.rect(28, 28, W - 56, H - 56, stroke=gold, lw=1)
    pdf.rect(28, H - 92, W - 56, 64, fill=navy)
    pdf.text(W / 2, H - 58, "LARE IT CLOUD SOLUTIONS", 20, "F2", "center", (1, 1, 1))
    pdf.text(W / 2, H - 78, (ev.college_name or "").upper()[:90], 10, "F1", "center", (0.85, 0.88, 0.95))
    pdf.text(W / 2, H - 140, x.title or TYPE_TITLE.get(x.type, "Certificate"), 28, "F2", "center", navy)
    pdf.text(W / 2, H - 178, "This is to certify that", 13, "F3", "center", ink)
    name = fit(x.name_on_cert, 30, W - 160, "F2")
    pdf.text(W / 2, H - 222, name, 30, "F2", "center", ink)
    pdf.line(W / 2 - 220, H - 232, W / 2 + 220, H - 232, gold, 1.2)
    pdf.text(W / 2, H - 252, f"Roll No. {x.roll_no}", 11, "F1", "center", (0.35, 0.38, 0.45))
    kind = {"workshop": "the workshop", "hackathon": "the hackathon", "bootcamp": "the bootcamp",
            "internship": "the internship", "crt": "the campus recruitment training",
            "fdp": "the faculty development programme", "sdp": "the skill development programme",
            "seminar": "the seminar", "guest_lecture": "the guest lecture", "conference": "the conference",
            "industrial_visit": "the industrial visit", "sports": "the sports meet", "nss": "the NSS programme",
            "ncc": "the NCC programme", "cultural": "the cultural programme", "technical": "the technical event",
            "awareness": "the awareness programme", "career_guidance": "the career guidance programme",
            "alumni": "the alumni interaction", "extension": "the outreach programme"}.get(ev.type, "the event")
    verb = "participated in" if x.type == "participation" else "has been recognised in"
    body = f"has successfully {verb} {kind} “{ev.name}”, held from {_fmt_dates(ev)}" \
        + (f" at {ev.venue}" if ev.venue else "") + "."
    pdf.paragraph(110, H - 290, body.replace("“", '"').replace("”", '"'), 13, W - 220, "F1", align="center")
    # signatures of the LARE company directors (FR-CERT-2)
    sigs = list(s.execute(select(CertAsset).where(CertAsset.active.is_(True))
                          .order_by(CertAsset.sort_order).limit(3)).scalars())
    slot_w = 190
    xs = [W / 2 - slot_w / 2] if len(sigs) == 1 else (
        [W / 2 - slot_w - 40, W / 2 + 40] if len(sigs) == 2 else [90, W / 2 - slot_w / 2, W - 90 - slot_w])
    for sx, sig in zip(xs, sigs):
        try:
            im = pdf.add_image(sig.data)
            pdf.image_fit(im, sx + 20, 120, slot_w - 40, 48)
        except Exception:  # noqa: BLE001 — a bad image must not stop the certificate
            pass
        pdf.line(sx, 114, sx + slot_w, 114, ink, 0.8)
        pdf.text(sx + slot_w / 2, 100, sig.name, 10, "F2", "center", ink)
        if sig.title:
            pdf.text(sx + slot_w / 2, 87, sig.title, 9, "F1", "center", (0.4, 0.42, 0.48))
    # verification QR + number (FR-CERT-3)
    url = f"{clients.APP_URL}/wem/verify/{x.certificate_no}" if clients.APP_URL else f"/wem/verify/{x.certificate_no}"
    pdf.qr(url, W - 130, 40, 72)
    pdf.text(48, 58, f"Certificate No. {x.certificate_no}", 9, "F2", color=ink)
    pdf.text(48, 46, f"Issued {x.issued_at:%d %b %Y}  ·  Verify: {url}"[:120], 8, "F1", color=(0.4, 0.42, 0.48))
    return pdf.output() if own else None


def download(s: Session, c: Ctx, cert_id: str) -> tuple[bytes, str]:
    x = get_for_download(s, c, cert_id)
    return render_pdf(s, x, c.event), f"{x.certificate_no}.pdf"


def zip_all(s: Session, c: Ctx) -> tuple[bytes, str]:
    """FR-CERT-5: bulk download for the admin."""
    c.require("admin", "hod")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for x in s.execute(select(Certificate).where(Certificate.event_id == c.event.id,
                                                     Certificate.revoked_at.is_(None))
                           .order_by(Certificate.certificate_no)).scalars():
            z.writestr(f"{x.roll_no}_{x.type}_{x.certificate_no}.pdf", render_pdf(s, x, c.event))
    return buf.getvalue(), f"certificates-{c.event.code_prefix}.zip"


def verify(s: Session, certificate_no: str) -> dict:
    """NFR-12: only name, event, dates and certificate number."""
    x = s.execute(select(Certificate).where(Certificate.certificate_no == certificate_no.strip().upper()
                                            )).scalar_one_or_none()
    if not x:
        raise NotFound("No certificate with this number", code="CERT_NOT_FOUND")
    ev = s.get(Event, x.event_id)
    return {"certificate_no": x.certificate_no, "name": x.name_on_cert, "event": ev.name if ev else None,
            "title": x.title, "start_date": ev.start_date if ev else None, "end_date": ev.end_date if ev else None,
            "valid": x.revoked_at is None, "status": "revoked" if x.revoked_at else "valid"}
