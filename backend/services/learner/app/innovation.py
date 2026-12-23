"""Patent and startup track.

A student (with up to four teammates) records an idea on the patent or startup
path: problem, solution, what is new, prior art found, and a readiness
checklist. The checklist gives a rule-based readiness score with advice (AI
advice too when AI is on). The student submits it to the college's IPR /
incubation cell (faculty, HOD, college admin), who accepts it, asks for changes
or declines it. Once accepted, milestones are recorded (patent: provisional
filed, complete filed, published, granted; startup: incubated, registered,
funded). Milestones recorded or confirmed by staff are "verified" and count in
the college's NAAC / NBA evidence. The patent track exports an invention
disclosure form (Word) for the IPR cell.
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date, datetime, timezone
from urllib.parse import quote_plus
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound
from lare_common.exports import to_xlsx_book
from lare_common.security import new_id

from . import speech
from .models import InnovationCase, Learner

PLATFORM = ("super_admin", "company_admin")
CELL = ("super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty")
MAX_MEMBERS = 5
MAX_CASES = 5
EDITABLE = ("draft", "changes_requested")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# key, question, weight, critical
CHECKLISTS = {
    "patent": [
        ("novel", "A patent and paper search found nothing that does the same thing in the same way", 25, True),
        ("inventive", "It is not an obvious change that an expert in the field would think of at once", 15, False),
        ("industrial", "It can be made or used in an industry (not only an idea)", 10, False),
        ("not_excluded", "It is not only software, an algorithm, a business method, a mathematical method or traditional knowledge (Section 3 of the Patents Act)", 20, True),
        ("technical_effect", "If software is involved, it works with hardware or gives a measurable technical improvement", 10, False),
        ("not_disclosed", "It has not yet been made public in a paper, demo video, public GitHub repository or competition", 15, True),
        ("prototype", "A working prototype or detailed drawings exist", 5, False),
    ],
    "startup": [
        ("interviews", "Number of potential customers interviewed", 20, True),          # integer, 10+ counts in full
        ("customer", "A clear first customer group that feels the problem strongly", 15, True),
        ("mvp", "A working minimum product exists", 15, False),
        ("users", "Real users have tried it and given feedback", 15, False),
        ("revenue", "A revenue model is written down (who pays, how much)", 10, False),
        ("team", "At least two committed founders with complementary skills", 10, False),
        ("competition", "You know three competitors or alternatives and how you differ", 10, False),
        ("ip", "You know what to protect (patent, design, trademark, copyright)", 5, False),
    ],
}
MILESTONES = {
    "patent": [("idf_submitted", "Disclosure given to the IPR cell"), ("provisional_filed", "Provisional application filed"),
               ("complete_filed", "Complete specification filed"), ("published", "Application published"),
               ("examination", "Examination requested"), ("granted", "Patent granted")],
    "startup": [("pitched", "Pitched to the incubation cell"), ("incubated", "Admitted to an incubator"),
                ("registered", "Company registered or DPIIT recognised"), ("grant", "Grant or prize won"),
                ("funded", "Investment raised"), ("revenue", "First paying customer")],
}
NAAC_KEYS = {"provisional_filed", "complete_filed", "published", "granted", "incubated", "registered", "funded"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: datetime | None) -> str | None:
    if not d:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()


def _learner(s: Session, user_id: str) -> Learner | None:
    return s.execute(select(Learner).where(Learner.user_id == user_id)).scalars().first()


def _is_cell(c: InnovationCase, ident) -> bool:
    return ident.has_role(*PLATFORM) or (ident.has_role(*CELL) and c.college_id in (ident.college_ids or []))


def _role(c: InnovationCase, ident) -> str | None:
    if c.owner_id == ident.user_id:
        return "owner"
    if any(m.get("user_id") == ident.user_id for m in c.members or []):
        return "member"
    if _is_cell(c, ident):
        return "cell"
    if ident.has_role("tpo") and c.college_id in (ident.college_ids or []):
        return "staff"      # placement officer: read only
    return None


def _case(s: Session, ident, cid: str) -> tuple[InnovationCase, str]:
    c = s.get(InnovationCase, cid)
    role = _role(c, ident) if c else None
    if not c or not role:
        raise NotFound("Not found", code="innovation_not_found")
    return c, role


def _txt(v: str | None, n: int) -> str | None:
    v = (v or "").strip()
    return v[:n] or None


# ---------------------------------------------------------------- readiness
def readiness(c: InnovationCase) -> dict:
    ans = c.checklist or {}
    score, missing, critical_missing = 0.0, [], []
    for key, q, w, crit in CHECKLISTS[c.track]:
        v = ans.get(key)
        if key == "interviews":
            n = int(v or 0)
            got = w * min(n, 10) / 10
            if n < 10:
                missing.append(f"Interview at least 10 potential customers (you have {n}).")
                if n < 5:
                    critical_missing.append(key)
        else:
            got = w if v else 0
            if not v:
                missing.append(q)
                if crit:
                    critical_missing.append(key)
        score += got
    words = len(re.findall(r"\w+", f"{c.problem or ''} {c.solution or ''} {c.novelty or ''}"))
    advice = []
    if c.track == "patent":
        if len(c.prior_art or []) < 3:
            advice.append("Record at least three closest patents or papers and say how yours differs from each.")
        if "not_disclosed" in critical_missing:
            advice.append("Your idea may already be public. Talk to the IPR cell now; public disclosure can block a patent.")
        if "not_excluded" in critical_missing:
            advice.append("Pure software or business methods are not patentable in India. Describe the technical system and its effect, or consider copyright and a startup instead.")
        advice.append("Do not publish a paper, a demo video or a public repository before the provisional application is filed.")
    else:
        if not (c.market or "").strip():
            advice.append("Describe your first customers and who pays, how much and how often.")
        advice.append("Talk to the college incubation cell about pre-incubation support, mentors and seed grants.")
    if words < 120:
        advice.append("Explain the problem, the solution and what is new in more detail (at least 120 words in all).")
    ready = not critical_missing and score >= 60 and words >= 120
    return {"score": round(score), "ready": ready, "missing": missing, "advice": advice,
            "checklist": [{"key": k, "question": q, "weight": w, "critical": cr, "number": k == "interviews"}
                          for k, q, w, cr in CHECKLISTS[c.track]]}


def ai_advice(s: Session, ident, cid: str) -> dict:
    c, _ = _case(s, ident, cid)
    r = speech.ai_json(
        "You advise Indian engineering students on turning a project into a patent or a startup. "
        "Be honest about weaknesses and practical about next steps. Mention Indian rules (Patents Act Section 3, "
        "provisional filing, Startup India / DPIIT) only where relevant.",
        f"Track: {c.track}\nTitle: {c.title}\nProblem: {(c.problem or '')[:1500]}\nSolution: {(c.solution or '')[:2500]}\n"
        f"What is new: {(c.novelty or '')[:1500]}\nMarket: {(c.market or '')[:1000]}\n"
        f"Prior art: {[p.get('title') for p in c.prior_art or []][:10]}\n\n"
        'Return JSON only: {"strengths": ["..."], "risks": ["..."], "next_steps": ["..."]}', 800)
    if not isinstance(r, dict) or not r.get("next_steps"):
        rd = readiness(c)
        return {"by_ai": False, "strengths": [], "risks": rd["missing"][:5], "next_steps": rd["advice"]}
    return {"by_ai": True, **{k: [str(x)[:400] for x in (r.get(k) or [])][:6] for k in ("strengths", "risks", "next_steps")}}


def prior_art_links(q: str) -> dict:
    q = (q or "").strip()
    if len(q) < 3:
        raise BadRequest("Give a few words to search", code="query_too_short")
    e = quote_plus(q[:200])
    return {"links": [
        {"name": "Google Patents", "url": f"https://patents.google.com/?q={e}"},
        {"name": "WIPO Patentscope", "url": f"https://patentscope.wipo.int/search/en/result.jsf?query={e}"},
        {"name": "Indian Patent Office (search page)", "url": "https://iprsearch.ipindia.gov.in/PublicSearch"},
        {"name": "Espacenet", "url": f"https://worldwide.espacenet.com/patent/search?q={e}"},
    ], "tip": "Search with several synonyms. Record the closest results with how your idea differs."}


# ---------------------------------------------------------------- output
def case_out(c: InnovationCase, role: str, full: bool = True) -> dict:
    labels = dict(MILESTONES[c.track])
    out = {"id": c.id, "track": c.track, "title": c.title, "status": c.status, "owner_id": c.owner_id,
           "members": c.members or [], "guide_name": c.guide_name, "review_note": c.review_note,
           "milestones": [{**m, "label": labels.get(m.get("key"), m.get("key"))} for m in c.milestones or []],
           "updated_at": _iso(c.updated_at), "role": role,
           "can_edit": role in ("owner", "member") and c.status in EDITABLE,
           "can_review": role == "cell" and c.status == "submitted",
           "is_cell": role == "cell"}
    out["readiness"] = readiness(c)
    if full:
        out.update({"problem": c.problem, "solution": c.solution, "novelty": c.novelty, "market": c.market,
                    "source": c.source, "prior_art": c.prior_art or [], "checklist": c.checklist or {},
                    "history": c.history or [], "milestone_options": [{"key": k, "label": v} for k, v in MILESTONES[c.track]]})
    return out


# ---------------------------------------------------------------- student actions
def mine(s: Session, ident) -> list[dict]:
    rows = s.execute(select(InnovationCase).order_by(InnovationCase.updated_at.desc())).scalars()
    return [case_out(c, _role(c, ident), full=False) for c in rows
            if c.owner_id == ident.user_id or any(m.get("user_id") == ident.user_id for m in c.members or [])]


def create(s: Session, ident, data) -> dict:
    lr = _learner(s, ident.user_id)
    if not lr or not lr.college_id:
        raise Forbidden("Your student profile is not set up", code="no_learner")
    n = s.execute(select(InnovationCase.id).where(InnovationCase.owner_id == ident.user_id)).all()
    if len(n) >= MAX_CASES:
        raise Conflict(f"You can have at most {MAX_CASES} ideas on this track", code="innovation_limit")
    if not data.title:
        raise BadRequest("Give the idea a title", code="title_required")
    c = InnovationCase(id=new_id(), college_id=lr.college_id, owner_id=ident.user_id, track=data.track or "patent",
                       title=data.title.strip(), checklist={}, prior_art=[], milestones=[],
                       members=[{"user_id": lr.user_id, "name": lr.full_name, "roll_no": lr.roll_no}],
                       history=[{"status": "draft", "at": _now().isoformat(), "by": ident.user_id}])
    _apply(c, data, data.model_fields_set - {"track", "title"})
    s.add(c)
    s.flush()
    return case_out(c, "owner")


def _apply(c: InnovationCase, data, sent: set[str]) -> None:
    for k, n in (("problem", 5000), ("solution", 8000), ("novelty", 5000), ("market", 5000), ("source", 300)):
        if k in sent:
            setattr(c, k, _txt(getattr(data, k), n))
    if "title" in sent and data.title:
        c.title = data.title.strip()
    if "prior_art" in sent and data.prior_art is not None:
        arts = []
        for p in data.prior_art:
            url = (p.url or "").strip() or None
            if url and not re.match(r"^https?://\S+$", url):
                raise BadRequest("Prior-art links must start with http:// or https://", code="bad_url")
            arts.append({"title": p.title.strip(), "url": url, "note": _txt(p.note, 1000)})
        c.prior_art = arts
    if "checklist" in sent and data.checklist is not None:
        keys = {k for k, *_ in CHECKLISTS[c.track]}
        out = {}
        for k, v in data.checklist.items():
            if k not in keys:
                continue
            out[k] = max(0, min(int(v), 1000)) if k == "interviews" else bool(v)
        c.checklist = out


def get(s: Session, ident, cid: str) -> dict:
    c, role = _case(s, ident, cid)
    return case_out(c, role)


def save(s: Session, ident, cid: str, data) -> dict:
    c, role = _case(s, ident, cid)
    if role not in ("owner", "member"):
        raise Forbidden("Only the team can edit this", code="not_team")
    if c.status not in EDITABLE:
        raise Conflict("It is with the cell; it can be edited again if changes are requested", code="not_editable")
    sent = data.model_fields_set
    if "track" in sent and data.track and data.track != c.track:
        if c.milestones:
            raise Conflict("The track cannot change after milestones are recorded", code="track_locked")
        c.track, c.checklist = data.track, {}
    _apply(c, data, sent - {"track"})
    c.updated_at = _now()
    s.flush()
    return case_out(c, role)


def delete(s: Session, ident, cid: str) -> None:
    c, role = _case(s, ident, cid)
    if role != "owner":
        raise Forbidden("Only the owner can delete this", code="not_owner")
    if c.status == "accepted":
        raise Conflict("An accepted idea cannot be deleted", code="accepted")
    s.delete(c)


def add_member(s: Session, ident, cid: str, roll_no: str) -> dict:
    c, role = _case(s, ident, cid)
    if role != "owner":
        raise Forbidden("Only the owner can add teammates", code="not_owner")
    if len(c.members or []) >= MAX_MEMBERS:
        raise Conflict(f"At most {MAX_MEMBERS} people per idea", code="team_full")
    lr = s.execute(select(Learner).where(Learner.college_id == c.college_id,
                                         Learner.roll_no.ilike(roll_no.strip()))).scalars().first()
    if not lr or not lr.user_id:
        raise NotFound("No student with that roll number in your college", code="student_not_found")
    if any(m.get("user_id") == lr.user_id for m in c.members or []):
        raise Conflict("Already in the team", code="already_member")
    c.members = [*(c.members or []), {"user_id": lr.user_id, "name": lr.full_name, "roll_no": lr.roll_no}]
    c.updated_at = _now()
    return case_out(c, role)


def remove_member(s: Session, ident, cid: str, uid: str) -> dict:
    c, role = _case(s, ident, cid)
    if role != "owner" and uid != ident.user_id:
        raise Forbidden("Only the owner can remove teammates", code="not_owner")
    if uid == c.owner_id:
        raise BadRequest("The owner cannot be removed", code="owner")
    c.members = [m for m in c.members or [] if m.get("user_id") != uid]
    c.updated_at = _now()
    return case_out(c, role)


def submit(s: Session, ident, cid: str, note: str | None) -> dict:
    c, role = _case(s, ident, cid)
    if role not in ("owner", "member"):
        raise Forbidden("Only the team can submit", code="not_team")
    if c.status not in EDITABLE:
        raise Conflict("Already submitted", code="not_editable")
    rd = readiness(c)
    if not (c.problem and c.solution and c.novelty):
        raise BadRequest("Fill in the problem, the solution and what is new first", code="incomplete")
    c.status = "submitted"
    c.history = [*(c.history or []), {"status": "submitted", "at": _now().isoformat(), "by": ident.user_id,
                                      "note": _txt(note, 2000), "score": rd["score"]}]
    c.updated_at = _now()
    return case_out(c, role)


# ---------------------------------------------------------------- cell (staff)
def queue(s: Session, ident, status: str | None, track: str | None) -> list[dict]:
    if not ident.has_role(*CELL, "tpo"):
        raise Forbidden("Staff only", code="staff_only")
    q = select(InnovationCase).order_by(InnovationCase.updated_at.desc())
    if not ident.has_role(*PLATFORM):
        q = q.where(InnovationCase.college_id.in_(ident.college_ids or [""]))
    if status:
        q = q.where(InnovationCase.status == status)
    if track:
        q = q.where(InnovationCase.track == track)
    return [case_out(c, "cell" if _is_cell(c, ident) else "staff", full=False)
            for c in s.execute(q.limit(500)).scalars() if c.status != "draft"]


def take_up(s: Session, ident, cid: str, name: str | None) -> dict:
    c, role = _case(s, ident, cid)
    if not _is_cell(c, ident):
        raise Forbidden("Only the IPR / incubation cell can take this up", code="not_cell")
    c.guide_id, c.guide_name = ident.user_id, _txt(name, 255) or c.guide_name or "IPR / incubation cell"
    c.updated_at = _now()
    return case_out(c, role)


def review(s: Session, ident, cid: str, data) -> dict:
    c, role = _case(s, ident, cid)
    if not _is_cell(c, ident):
        raise Forbidden("Only the IPR / incubation cell can review", code="not_cell")
    if c.status != "submitted":
        raise Conflict("Nothing to review", code="not_submitted")
    if data.decision != "accepted" and not (data.note or "").strip():
        raise BadRequest("Say what to change or why it was declined", code="note_required")
    if not c.guide_id:
        c.guide_id = ident.user_id
    if data.name:
        c.guide_name = data.name.strip()[:255]
    c.guide_name = c.guide_name or "IPR / incubation cell"
    c.status, c.review_note = data.decision, _txt(data.note, 3000)
    c.history = [*(c.history or []), {"status": data.decision, "at": _now().isoformat(), "by": ident.user_id,
                                      "note": c.review_note}]
    c.updated_at = _now()
    return case_out(c, role)


def add_milestone(s: Session, ident, cid: str, data) -> dict:
    c, role = _case(s, ident, cid)
    if c.status != "accepted":
        raise Conflict("Milestones are recorded after the cell accepts the idea", code="not_accepted")
    if role == "staff":
        raise Forbidden("Not permitted", code="not_cell")
    keys = dict(MILESTONES[c.track])
    if data.key not in keys:
        raise BadRequest("Unknown milestone", code="bad_milestone")
    if not _DATE.match(data.on):
        raise BadRequest("Date must be YYYY-MM-DD", code="bad_date")
    try:
        d = date.fromisoformat(data.on)
    except ValueError as e:
        raise BadRequest("Date must be YYYY-MM-DD", code="bad_date") from e
    if d > date.today():
        raise BadRequest("The date cannot be in the future", code="future_date")
    if data.key in ("provisional_filed", "complete_filed", "published", "granted", "registered") and not (data.ref or "").strip():
        raise BadRequest("Give the application, patent or registration number", code="ref_required")
    ms = [m for m in c.milestones or [] if m.get("key") != data.key]
    ms.append({"id": new_id(), "key": data.key, "on": data.on, "ref": _txt(data.ref, 255), "note": _txt(data.note, 1000),
               "by": ident.user_id, "verified": role == "cell"})
    c.milestones = sorted(ms, key=lambda m: m["on"])
    c.updated_at = _now()
    return case_out(c, role)


def verify_milestone(s: Session, ident, cid: str, mid: str, verified: bool) -> dict:
    c, role = _case(s, ident, cid)
    if not _is_cell(c, ident):
        raise Forbidden("Only the cell can verify milestones", code="not_cell")
    found = False
    ms = []
    for m in c.milestones or []:
        if m.get("id") == mid:
            m = {**m, "verified": verified, "verified_by": ident.user_id}
            found = True
        ms.append(m)
    if not found:
        raise NotFound("Milestone not found", code="milestone_not_found")
    c.milestones = ms
    c.updated_at = _now()
    return case_out(c, role)


def delete_milestone(s: Session, ident, cid: str, mid: str) -> dict:
    c, role = _case(s, ident, cid)
    m = next((x for x in c.milestones or [] if x.get("id") == mid), None)
    if not m:
        raise NotFound("Milestone not found", code="milestone_not_found")
    if m.get("verified") and not _is_cell(c, ident):
        raise Forbidden("A verified milestone can only be removed by the cell", code="verified")
    if role == "staff":
        raise Forbidden("Not permitted", code="not_cell")
    c.milestones = [x for x in c.milestones if x.get("id") != mid]
    c.updated_at = _now()
    return case_out(c, role)


# ---------------------------------------------------------------- reports
def evidence_rows(s: Session, college_id: str, a: str, b: str) -> list[list]:
    """Verified patent and startup milestones in [a, b] for NAAC / NBA evidence."""
    rows = []
    for c in s.execute(select(InnovationCase).where(InnovationCase.college_id == college_id,
                                                    InnovationCase.status == "accepted")).scalars():
        labels = dict(MILESTONES[c.track])
        for m in c.milestones or []:
            if m.get("verified") and m.get("key") in NAAC_KEYS and a <= (m.get("on") or "") <= b:
                rows.append([c.title, "Patent" if c.track == "patent" else "Startup", labels.get(m["key"], m["key"]),
                             m["on"], m.get("ref"), ", ".join(x.get("name") or "" for x in c.members or []), c.guide_name])
    rows.sort(key=lambda r: r[3])
    return rows


def summary(s: Session, ident, college_id: str | None) -> dict:
    if not ident.has_role(*CELL, "tpo"):
        raise Forbidden("Staff only", code="staff_only")
    cols = ident.college_ids or []
    college = college_id or (cols[0] if cols else None)
    if not college or (college not in cols and not ident.has_role(*PLATFORM)):
        raise Forbidden("Not your college", code="college_scope")
    cases = list(s.execute(select(InnovationCase).where(InnovationCase.college_id == college)).scalars())
    count = {k: 0 for k in ("submitted", "accepted", "changes_requested", "declined")}
    for c in cases:
        if c.status in count:
            count[c.status] += 1
    ms = {}
    for c in cases:
        for m in c.milestones or []:
            if m.get("verified"):
                ms[m["key"]] = ms.get(m["key"], 0) + 1
    return {"college_id": college, "by_status": count, "patents": sum(1 for c in cases if c.track == "patent" and c.status != "draft"),
            "startups": sum(1 for c in cases if c.track == "startup" and c.status != "draft"), "milestones": ms}


def register(s: Session, ident, college_id: str | None) -> tuple[bytes, str]:
    sm = summary(s, ident, college_id)
    rows = []
    for c in s.execute(select(InnovationCase).where(InnovationCase.college_id == sm["college_id"])
                       .order_by(InnovationCase.created_at)).scalars():
        if c.status == "draft":
            continue
        labels = dict(MILESTONES[c.track])
        done = "; ".join(f"{labels.get(m['key'], m['key'])} {m['on']}{' (' + m['ref'] + ')' if m.get('ref') else ''}"
                         f"{'' if m.get('verified') else ' [unverified]'}" for m in c.milestones or [])
        rows.append([c.title, c.track, c.status, ", ".join(f"{m.get('name')} ({m.get('roll_no')})" for m in c.members or []),
                     c.guide_name, readiness(c)["score"], done, _iso(c.updated_at)[:10]])
    data = to_xlsx_book([("Innovation register", ["Title", "Track", "Status", "Team", "Cell reviewer", "Readiness",
                                                  "Milestones", "Updated"], rows)])
    return data, f"innovation-register-{sm['college_id']}.xlsx"


def disclosure_docx(s: Session, ident, cid: str) -> tuple[bytes, str]:
    c, _ = _case(s, ident, cid)
    if c.track != "patent":
        raise BadRequest("The disclosure form is for the patent track", code="not_patent")

    def para(t: str, bold=False, size=22, center=False) -> str:
        rp = ("<w:b/>" if bold else "") + f'<w:sz w:val="{size}"/>'
        jc = '<w:jc w:val="center"/>' if center else ""
        out = []
        for line in (t or "").split("\n"):
            out.append(f'<w:p><w:pPr><w:spacing w:after="100"/>{jc}</w:pPr><w:r><w:rPr>{rp}</w:rPr>'
                       f'<w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>')
        return "".join(out)

    body = [para("INVENTION DISCLOSURE FORM", True, 32, True), para(c.title, True, 26, True)]
    inventors = ", ".join("%s (%s)" % (m.get("name"), m.get("roll_no")) for m in c.members or [])
    body.append(para("Inventors: " + inventors))
    if c.guide_name:
        body.append(para(f"Reviewed by: {c.guide_name}"))
    sections = [("1. Field of the invention", c.source or ""), ("2. Problem addressed", c.problem),
                ("3. Description of the invention", c.solution), ("4. What is new and inventive", c.novelty)]
    for h, t in sections:
        body += [para(h, True, 24), para(t or "Not given.")]
    body.append(para("5. Closest prior art and how this differs", True, 24))
    for i, p in enumerate(c.prior_art or [], 1):
        link = " (%s)" % p["url"] if p.get("url") else ""
        body.append(para("%d. %s%s: %s" % (i, p.get("title"), link, p.get("note") or "")))
    if not c.prior_art:
        body.append(para("None recorded."))
    body.append(para("6. Self-assessment", True, 24))
    ans = c.checklist or {}
    for key, q, _, _ in CHECKLISTS["patent"]:
        body.append(para(f"{'Yes' if ans.get(key) else 'No / not sure'}: {q}"))
    body.append(para("7. Public disclosure", True, 24))
    body.append(para("The inventors confirm the invention has not been published, demonstrated in public or offered for "
                     "sale, except as listed here: ____________________"))
    body.append(para("\nSignatures of inventors and date:\n\n\n"))
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(body) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1200" w:right="1200" '
           'w:bottom="1200" w:left="1200" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
    safe = re.sub(r"[^A-Za-z0-9]+", "-", c.title).strip("-")[:60] or "invention"
    return buf.getvalue(), f"disclosure-{safe}.docx"
