"""Project report templates: abstract, SRS, design document, test plan, user manual
and final report.

The team writes each document section by section from a template. Guidance
(from the template, or from AI when it is configured) suggests what a section
should cover, as points and questions, never as prose to paste: the students
write. Submitting freezes a version for the guide (the team's mentor), who
comments on sections, quoting the words a comment is about, and approves the
document or asks for changes. Any version exports to Word (.docx) or PDF with
a title page, a certificate page and a table of contents."""
from __future__ import annotations

import io
import logging
import re
import zipfile
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import messaging
from .core import (
    Ctx, conflict, get_team, iso, now, require_team_access, student_name, team_members,
    user_label,
)
from .models import (
    Project, ProjectReport, ProjectReportComment, ProjectReportVersion, Student, Team,
)
from .pdfgen import A4, Pdf, text_width, wrap

log = logging.getLogger("lare-wem")


def _s(key: str, title: str, guide: str, points: list[str], optional: bool = False) -> dict:
    return {"key": key, "title": title, "guide": guide, "points": points, "optional": optional}


TEMPLATES: dict[str, dict] = {
    "abstract": {
        "name": "Abstract", "doc_title": "Project Abstract",
        "about": "A one-page summary of the project for the guide and the review panel.",
        "sections": [
            _s("abstract", "Abstract", "150–300 words in four moves: context, problem, what you built, and the result.", [
                "One or two sentences on the context: who has the problem and why it matters.",
                "The exact problem your project solves.",
                "Your approach: the main idea, method or technology.",
                "The outcome: what works, and any number that shows it (accuracy, time saved, users).",
            ]),
            _s("keywords", "Keywords", "Four to six terms a reader would search for.", [
                "The domain (for example healthcare, agriculture).",
                "The main technique (for example image classification, REST API).",
                "The main tools or platforms.",
            ]),
        ],
    },
    "srs": {
        "name": "SRS", "doc_title": "Software Requirements Specification",
        "about": "What the system must do and how well, before design starts (IEEE 830 style).",
        "sections": [
            _s("introduction", "Introduction", "Purpose of this document, scope of the product, and definitions.", [
                "Purpose: who reads this document and why.",
                "Scope: what the product will and will not do.",
                "Definitions, acronyms and abbreviations used later.",
                "References: standards, papers or documents you rely on.",
            ]),
            _s("overall", "Overall Description", "The product in context, its users and its limits.", [
                "Product perspective: is it standalone or part of a larger system?",
                "User classes: who uses it, and what each needs.",
                "Operating environment: devices, browsers, OS, hardware.",
                "Design and implementation constraints.",
                "Assumptions and dependencies.",
            ]),
            _s("functional", "Functional Requirements", "Numbered, testable statements of what the system does.", [
                "Number each requirement (FR-1, FR-2 …) so tests can refer to it.",
                "Write each as 'The system shall …' with one behaviour per line.",
                "Group them by feature or user role.",
                "Give inputs, processing and outputs for the main ones.",
            ]),
            _s("nonfunctional", "Non-functional Requirements", "How well the system must work.", [
                "Performance: response times and load you expect.",
                "Security and privacy: login, roles, data protection.",
                "Usability and accessibility.",
                "Reliability, availability and maintainability.",
            ]),
            _s("interfaces", "External Interfaces", "Everything the system talks to.", [
                "User interfaces: main screens (sketches can go in an appendix).",
                "Hardware interfaces, if any.",
                "Software interfaces: APIs, databases, third-party services.",
            ]),
            _s("usecases", "Use Cases", "The main user journeys.", [
                "List the actors.",
                "For each main use case: precondition, main flow, alternate flows, postcondition.",
                "Mention the use-case diagram figure if you have one.",
            ], optional=True),
        ],
    },
    "design": {
        "name": "Design document", "doc_title": "System Design Document",
        "about": "How the system is built: architecture, modules, data and interfaces.",
        "sections": [
            _s("architecture", "Architecture Overview", "The big picture and why you chose it.", [
                "The architecture style (client–server, layered, microservices …) and why.",
                "The main components and how they communicate.",
                "Refer to the architecture diagram figure.",
            ]),
            _s("modules", "Module Design", "Each module's responsibility.", [
                "One short subsection per module: purpose, inputs, outputs.",
                "Which requirements (FR numbers) each module covers.",
                "Important classes or functions.",
            ]),
            _s("data", "Data Design", "What you store and how.", [
                "Entities and their key attributes (refer to the ER diagram).",
                "Tables or collections with primary and foreign keys.",
                "Data you do not store, and why (privacy).",
            ]),
            _s("interface_design", "Interface Design", "Screens and APIs.", [
                "The main screens and the flow between them.",
                "API endpoints: method, path, request and response.",
            ]),
            _s("algorithms", "Key Algorithms and Flows", "The logic that matters most.", [
                "The core algorithm or model, step by step.",
                "Sequence of calls for the most important feature.",
                "Time or space complexity where it matters.",
            ]),
            _s("stack", "Technology Stack", "Tools and why each was chosen.", [
                "Front end, back end, database, hosting.",
                "Libraries or models used, with versions.",
                "Alternatives you considered.",
            ]),
        ],
    },
    "test_plan": {
        "name": "Test plan", "doc_title": "Test Plan and Report",
        "about": "How you test the system, the cases you ran, and what you found.",
        "sections": [
            _s("objectives", "Objectives and Scope", "What testing must show, and what is out of scope.", [
                "The features and requirements under test.",
                "What you will not test, and why.",
            ]),
            _s("strategy", "Test Strategy", "Levels and types of testing.", [
                "Unit, integration, system and acceptance testing: which you do and how.",
                "Manual or automated, and with which tools.",
                "How test data is prepared.",
            ]),
            _s("environment", "Test Environment", "Where tests run.", [
                "Hardware, OS, browsers and devices.",
                "Test accounts and data sets.",
            ]),
            _s("cases", "Test Cases", "The cases themselves.", [
                "One line per case: ID, requirement, steps, input, expected result, actual result, pass or fail.",
                "Cover normal, boundary and error inputs.",
            ]),
            _s("criteria", "Entry and Exit Criteria", "When testing starts and when it is done.", [
                "What must be ready before testing starts.",
                "The pass rate or conditions that end testing.",
            ]),
            _s("results", "Results and Defects", "What happened.", [
                "Cases run, passed and failed.",
                "Defects found: severity, status and fix.",
                "What is still open.",
            ]),
        ],
    },
    "user_manual": {
        "name": "User manual", "doc_title": "User Manual",
        "about": "How an end user installs and uses the product.",
        "sections": [
            _s("intro", "Introduction", "What the product is for and who should read this manual.", [
                "The product in two sentences.",
                "Who the manual is for.",
            ]),
            _s("requirements", "System Requirements", "What the user needs before starting.", [
                "Supported devices, OS and browsers.",
                "Accounts, permissions or internet access needed.",
            ]),
            _s("install", "Installation and Setup", "Step by step.", [
                "Numbered steps a first-time user can follow.",
                "Configuration the user must do.",
                "How to check the installation worked.",
            ]),
            _s("start", "Getting Started", "The first five minutes.", [
                "How to sign in or open the app.",
                "A tour of the main screen.",
            ]),
            _s("features", "Using the Features", "One subsection per task.", [
                "Write each as a task the user wants to do: 'To add a … , …'.",
                "Numbered steps with the screen names in bold.",
                "Refer to screenshots as figures.",
            ]),
            _s("troubleshooting", "Troubleshooting and FAQ", "Common problems and fixes.", [
                "Error messages the user may see, and what to do.",
                "Frequently asked questions.",
                "Where to get help.",
            ]),
        ],
    },
    "final_report": {
        "name": "Final report", "doc_title": "Project Report",
        "about": "The complete project report submitted at the end.",
        "sections": [
            _s("abstract", "Abstract", "150–300 words: context, problem, approach, result.", [
                "Context and problem in two sentences.",
                "What you built and how.",
                "The main result, with a number if you have one.",
            ]),
            _s("introduction", "Introduction", "Background and motivation.", [
                "The domain and why the problem matters.",
                "Who benefits.",
                "How the rest of the report is organised.",
            ]),
            _s("literature", "Literature Survey", "What others have done.", [
                "Five or more existing works, papers or products.",
                "For each: what it does and its limitation.",
                "The gap your project fills.",
            ]),
            _s("problem", "Problem Statement and Objectives", "Exactly what you set out to do.", [
                "The problem in one paragraph.",
                "Numbered, measurable objectives.",
            ]),
            _s("requirements", "System Requirements", "Hardware, software and functional requirements.", [
                "Hardware and software requirements.",
                "A summary of the functional and non-functional requirements (refer to the SRS).",
            ]),
            _s("design", "System Design", "Architecture, modules and data.", [
                "Architecture diagram and explanation.",
                "Module descriptions.",
                "Data design (ER diagram, tables).",
            ]),
            _s("implementation", "Implementation", "How you built it.", [
                "Technology stack and why.",
                "The important parts of the code, explained (short snippets only).",
                "Challenges you met and how you solved them.",
            ]),
            _s("testing", "Testing", "How you checked it works.", [
                "Testing approach.",
                "A summary table of test cases and results.",
            ]),
            _s("results", "Results and Discussion", "What you achieved.", [
                "Screenshots or outputs, as figures.",
                "Measurements against your objectives.",
                "What worked well and what did not.",
            ]),
            _s("conclusion", "Conclusion and Future Scope", "Wrap up.", [
                "What the project achieved, objective by objective.",
                "Limitations.",
                "Concrete next steps.",
            ]),
            _s("references", "References", "Everything you cited.", [
                "One consistent style (IEEE is common): [1] Author, 'Title', Venue, Year.",
                "Cite each reference in the text.",
            ]),
        ],
    },
}
ORDER = ["abstract", "srs", "design", "test_plan", "user_manual", "final_report"]
STAFF = ("admin", "event_coordinator", "trainer", "hod")
MAX_TOTAL = 400_000


# ---------------------------------------------------------------- access
def _template(kind: str) -> dict:
    t = TEMPLATES.get(kind)
    if not t:
        raise NotFound("Unknown document type", code="REPORT_KIND_NOT_FOUND")
    return t


def _member(s: Session, c: Ctx, t: Team) -> bool:
    return bool(c.student and any(m.student_id == c.student.id for m in team_members(s, t.id)))


def _guide(c: Ctx, t: Team) -> bool:
    return c.has(*STAFF) or ("mentor" in c.roles and t.mentor_user_id == c.user_id) or \
        ("industry_mentor" in c.roles and t.industry_mentor_id == c.user_id)


def _team(s: Session, c: Ctx, team_id: str) -> Team:
    t = get_team(s, team_id)
    require_team_access(s, c, t)
    return t


def _row(s: Session, t: Team, kind: str) -> ProjectReport | None:
    return s.execute(select(ProjectReport).where(ProjectReport.team_id == t.id,
                                                 ProjectReport.kind == kind)).scalar_one_or_none()


def _member_user_ids(s: Session, t: Team) -> list[str]:
    out = []
    for m in team_members(s, t.id):
        st = s.get(Student, m.student_id)
        if st and st.user_id:
            out.append(st.user_id)
    return out


# ---------------------------------------------------------------- output
def _bodies(r: ProjectReport | None) -> dict[str, str]:
    return {x.get("key"): x.get("body") or "" for x in ((r.sections if r else None) or [])}


def _sections(tpl: dict, bodies: dict[str, str]) -> list[dict]:
    return [{"key": x["key"], "title": x["title"], "guide": x["guide"], "points": x["points"],
             "optional": x["optional"], "body": bodies.get(x["key"], "")} for x in tpl["sections"]]


def _words(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def catalog(s: Session, c: Ctx, team_id: str) -> dict:
    t = _team(s, c, team_id)
    rows = {r.kind: r for r in s.execute(select(ProjectReport).where(ProjectReport.team_id == t.id)).scalars()}
    open_comments = {}
    if rows:
        for rid, in s.execute(select(ProjectReportComment.report_id).where(
                ProjectReportComment.report_id.in_([r.id for r in rows.values()]),
                ProjectReportComment.resolved.is_(False))):
            open_comments[rid] = open_comments.get(rid, 0) + 1
    out = []
    for k in ORDER:
        tpl, r = TEMPLATES[k], rows.get(k)
        b = _bodies(r)
        req = [x for x in tpl["sections"] if not x["optional"]]
        filled = sum(1 for x in req if b.get(x["key"], "").strip())
        out.append({"kind": k, "name": tpl["name"], "doc_title": tpl["doc_title"], "about": tpl["about"],
                    "status": r.status if r else "not_started", "version_no": r.version_no if r else 0,
                    "sections": len(tpl["sections"]), "filled": filled, "required": len(req),
                    "words": sum(_words(v) for v in b.values()),
                    "open_comments": open_comments.get(r.id, 0) if r else 0,
                    "updated_at": iso(r.updated_at) if r else None})
    return {"team_id": t.id, "documents": out, "can_write": _member(s, c, t), "can_review": _guide(c, t)}


def _comment_out(x: ProjectReportComment) -> dict:
    return {"id": x.id, "version_no": x.version_no, "section_key": x.section_key, "quote": x.quote,
            "body": x.body, "author": x.author_name, "staff": x.staff, "resolved": x.resolved,
            "at": iso(x.created_at)}


def _editable(r: ProjectReport | None) -> bool:
    return r is None or r.status in ("draft", "changes_requested")


def get(s: Session, c: Ctx, team_id: str, kind: str) -> dict:
    t = _team(s, c, team_id)
    tpl = _template(kind)
    r = _row(s, t, kind)
    versions = []
    comments = []
    if r:
        versions = [{"version_no": v.version_no, "at": iso(v.created_at), "by": v.submitted_by}
                    for v in s.execute(select(ProjectReportVersion).where(ProjectReportVersion.report_id == r.id)
                                       .order_by(ProjectReportVersion.version_no.desc())).scalars()]
        comments = [_comment_out(x) for x in s.execute(select(ProjectReportComment).where(
            ProjectReportComment.report_id == r.id).order_by(ProjectReportComment.created_at)).scalars()]
    proj = s.execute(select(Project.title).where(Project.team_id == t.id)).scalar_one_or_none()
    member = _member(s, c, t)
    return {"kind": kind, "name": tpl["name"], "doc_title": tpl["doc_title"], "about": tpl["about"],
            "title": (r.title if r and r.title else None) or proj or "",
            "status": r.status if r else "not_started", "version_no": r.version_no if r else 0,
            "guide_note": r.guide_note if r else None,
            "submitted_at": iso(r.submitted_at) if r else None, "reviewed_at": iso(r.reviewed_at) if r else None,
            "sections": _sections(tpl, _bodies(r)), "versions": versions, "comments": comments,
            "can_write": member and _editable(r), "can_submit": member and _editable(r),
            "can_review": _guide(c, t) and bool(r) and r.status == "submitted",
            "can_comment": member or _guide(c, t), "updated_at": iso(r.updated_at) if r else None}


# ---------------------------------------------------------------- writing
def _need_writer(s: Session, c: Ctx, t: Team) -> None:
    if not _member(s, c, t):
        raise Forbidden("Only the team writes its documents", code="NOT_TEAM_MEMBER")
    if c.event.state == "closed":
        raise conflict("WORKSPACE_CLOSED", "The workspace is read-only now")


def save(s: Session, c: Ctx, team_id: str, kind: str, data) -> dict:
    t = _team(s, c, team_id)
    tpl = _template(kind)
    _need_writer(s, c, t)
    r = _row(s, t, kind)
    if not _editable(r):
        raise conflict("REPORT_LOCKED", "This document is with the guide. Wait for the review to edit it again.")
    keys = {x["key"] for x in tpl["sections"]}
    bad = [x.key for x in data.sections if x.key not in keys]
    if bad:
        raise BadRequest("Unknown section", code="BAD_SECTION", details={"sections": bad})
    if not r:
        r = ProjectReport(team_id=t.id, event_id=c.event.id, kind=kind, sections=[], status="draft")
        s.add(r)
    bodies = _bodies(r)
    for x in data.sections:
        bodies[x.key] = x.body
    if sum(len(v) for v in bodies.values()) > MAX_TOTAL:
        raise BadRequest("The document is too long", code="REPORT_TOO_LONG")
    r.sections = [{"key": k["key"], "body": bodies.get(k["key"], "")} for k in tpl["sections"]]
    if data.title is not None:
        r.title = data.title.strip() or None
    r.updated_by = c.user_id
    s.flush()
    return get(s, c, team_id, kind)


def submit(s: Session, c: Ctx, team_id: str, kind: str) -> dict:
    t = _team(s, c, team_id)
    tpl = _template(kind)
    _need_writer(s, c, t)
    r = _row(s, t, kind)
    if not _editable(r) or not r:
        raise conflict("REPORT_LOCKED" if r else "REPORT_EMPTY",
                       "Already submitted" if r else "Write the document before submitting it")
    b = _bodies(r)
    missing = [x["title"] for x in tpl["sections"] if not x["optional"] and not b.get(x["key"], "").strip()]
    if missing:
        raise conflict("REPORT_INCOMPLETE", "Fill in every section before submitting", {"missing": missing})
    r.version_no += 1
    r.status, r.submitted_by, r.submitted_at = "submitted", c.user_id, now()
    s.add(ProjectReportVersion(report_id=r.id, version_no=r.version_no, title=r.title,
                               sections=list(r.sections), submitted_by=c.user_id))
    s.flush()
    if t.mentor_user_id:
        messaging.notify(s, t.mentor_user_id, c.event.id, f"{t.code} submitted the {tpl['name']} for review",
                         f"Version {r.version_no}", f"/wem/events/{c.event.id}/manage?tab=teams")
    return get(s, c, team_id, kind)


def review(s: Session, c: Ctx, team_id: str, kind: str, data) -> dict:
    t = _team(s, c, team_id)
    tpl = _template(kind)
    if not _guide(c, t):
        raise Forbidden("Only the team's guide reviews its documents", code="NOT_TEAM_MENTOR")
    r = _row(s, t, kind)
    if not r or r.status != "submitted":
        raise conflict("REPORT_NOT_SUBMITTED", "There is no submitted version to review")
    if data.decision == "changes_requested" and not (data.note or "").strip():
        unresolved = s.execute(select(ProjectReportComment.id).where(
            ProjectReportComment.report_id == r.id, ProjectReportComment.resolved.is_(False))).first()
        if not unresolved:
            raise BadRequest("Say what to change: add a note or comments", code="NOTE_REQUIRED")
    r.status, r.guide_note = data.decision, (data.note or "").strip() or None
    r.reviewed_by, r.reviewed_at = c.user_id, now()
    s.flush()
    word = "approved" if data.decision == "approved" else "returned with changes"
    for uid in _member_user_ids(s, t):
        messaging.notify(s, uid, c.event.id, f"Your {tpl['name']} was {word}", r.guide_note,
                         f"/wem/events/{c.event.id}?tab=reports")
    return get(s, c, team_id, kind)


def add_comment(s: Session, c: Ctx, team_id: str, kind: str, data) -> dict:
    t = _team(s, c, team_id)
    tpl = _template(kind)
    staff = _guide(c, t)
    if not (staff or _member(s, c, t)):
        raise Forbidden("Only the team and its guide comment", code="FORBIDDEN_ROLE")
    if data.section_key not in {x["key"] for x in tpl["sections"]}:
        raise BadRequest("Unknown section", code="BAD_SECTION")
    r = _row(s, t, kind)
    if not r:
        raise conflict("REPORT_EMPTY", "Nothing has been written yet")
    x = ProjectReportComment(report_id=r.id, version_no=r.version_no, section_key=data.section_key,
                             quote=(data.quote or "").strip()[:500] or None, body=data.body.strip(),
                             user_id=c.user_id, author_name=user_label(s, c.event.id, c.user_id), staff=staff)
    s.add(x)
    s.flush()
    return _comment_out(x)


def resolve_comment(s: Session, c: Ctx, team_id: str, kind: str, cid: str, resolved: bool) -> dict:
    t = _team(s, c, team_id)
    _template(kind)
    r = _row(s, t, kind)
    x = s.get(ProjectReportComment, cid)
    if not r or not x or x.report_id != r.id:
        raise NotFound("Comment not found", code="COMMENT_NOT_FOUND")
    if not (_guide(c, t) or _member(s, c, t)):
        raise Forbidden("Not permitted", code="FORBIDDEN_ROLE")
    x.resolved, x.resolved_by = resolved, (c.user_id if resolved else None)
    s.flush()
    return _comment_out(x)


def version(s: Session, c: Ctx, team_id: str, kind: str, n: int) -> dict:
    t = _team(s, c, team_id)
    tpl = _template(kind)
    r = _row(s, t, kind)
    v = r and s.execute(select(ProjectReportVersion).where(ProjectReportVersion.report_id == r.id,
                                                           ProjectReportVersion.version_no == n)).scalar_one_or_none()
    if not v:
        raise NotFound("Version not found", code="VERSION_NOT_FOUND")
    b = {x.get("key"): x.get("body") or "" for x in v.sections or []}
    return {"version_no": v.version_no, "title": v.title, "at": iso(v.created_at),
            "sections": [{"key": x["key"], "title": x["title"], "body": b.get(x["key"], "")} for x in tpl["sections"]]}


# ---------------------------------------------------------------- guidance
def guide(s: Session, c: Ctx, team_id: str, kind: str, section_key: str) -> dict:
    """Points and questions for one section. AI tailors them to the project when it is
    configured; the template's own points are the fallback. Never prose to paste."""
    t = _team(s, c, team_id)
    tpl = _template(kind)
    sec = next((x for x in tpl["sections"] if x["key"] == section_key), None)
    if not sec:
        raise BadRequest("Unknown section", code="BAD_SECTION")
    base = {"section_key": section_key, "title": sec["title"], "guide": sec["guide"],
            "points": sec["points"], "ai": False}
    p = s.execute(select(Project).where(Project.team_id == t.id)).scalar_one_or_none()
    if not p:
        return base
    system = ("You are a project guide at an engineering college. Students are writing a section of a project "
              "document. Suggest the STRUCTURE only: 4 to 7 short bullet points or questions the section must "
              "answer, specific to their project. Never write sentences they could paste into the report.")
    prompt = (f"Document: {tpl['doc_title']}\nSection: {sec['title']} — {sec['guide']}\n"
              f"Project title: {p.title}\nProblem: {(p.problem or '')[:1500]}\n"
              f"Users: {(p.target_users or '')[:500]}\nWhat the AI does: {(p.ai_does or '')[:500]}\n"
              f"Features: {', '.join(f.get('name', '') for f in (p.features or [])[:12])}\n"
              'Return JSON only: {"points": ["...", "..."]}')
    try:
        from lare_common.ai import build_client_from_env
        parsed, res = build_client_from_env().complete_json(
            system=system, messages=[{"role": "user", "content": prompt}], fallback={}, max_tokens=500)
        pts = [str(x).strip()[:300] for x in (parsed or {}).get("points") or [] if str(x).strip()]
        if pts and not getattr(res, "stub", True):
            return {**base, "points": pts[:8], "ai": True}
    except Exception:  # noqa: BLE001
        log.warning("AI section guidance failed; using the template")
    return base


# ---------------------------------------------------------------- export
def _export_data(s: Session, c: Ctx, t: Team, kind: str, n: int | None) -> dict:
    tpl = _template(kind)
    r = _row(s, t, kind)
    if not r:
        raise conflict("REPORT_EMPTY", "Nothing has been written yet")
    if n:
        v = version(s, c, t.id, kind, n)
        title, secs = v["title"], v["sections"]
    else:
        b = _bodies(r)
        title = r.title
        secs = [{"key": x["key"], "title": x["title"], "body": b.get(x["key"], "")} for x in tpl["sections"]]
    proj = s.execute(select(Project.title).where(Project.team_id == t.id)).scalar_one_or_none()
    members = []
    for m in team_members(s, t.id):
        st = s.get(Student, m.student_id)
        if st:
            members.append((student_name(st), st.roll_no))
    return {
        "doc_title": tpl["doc_title"], "title": title or proj or t.name or t.code,
        "members": members, "team": t.code, "event": c.event.name,
        "college": c.event.college_name or "", "guide": user_label(s, c.event.id, t.mentor_user_id) if t.mentor_user_id else "",
        "date": now().strftime("%B %Y"), "version": n or r.version_no,
        "sections": [x for x in secs if (x["body"] or "").strip()],
        "diagrams": _diagram_images(s, t.id),
    }


def _diagram_images(s: Session, team_id: str) -> dict:
    from .project_track import diagram_images
    return diagram_images(s, team_id)


def _png_size(png: bytes) -> tuple[int, int]:
    import struct
    w, h = struct.unpack(">II", png[16:24])
    return max(w, 1), max(h, 1)


def _blocks(body: str) -> list[tuple[str, str]]:
    """Plain text with light markdown: '## ' sub-heading, '- ' or '* ' bullet, '1. ' numbered, blank line = paragraph."""
    out, para = [], []

    def flush():
        if para:
            out.append(("p", " ".join(para)))
            para.clear()
    for raw in (body or "").replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            flush()
        elif re.match(r"^\[diagram:\s*[^\]]+\]$", line, re.I):
            flush()
            out.append(("d", re.match(r"^\[diagram:\s*([^\]]+)\]$", line, re.I).group(1).strip()))
        elif line.startswith("#"):
            flush()
            out.append(("h", line.lstrip("#").strip()))
        elif re.match(r"^[-*•]\s+", line):
            flush()
            out.append(("b", re.sub(r"^[-*•]\s+", "", line)))
        elif re.match(r"^\d+[.)]\s+", line):
            flush()
            out.append(("n", line))
        else:
            para.append(line)
    flush()
    return out


def _certificate_text(d: dict) -> str:
    names = ", ".join(f"{n} ({r})" for n, r in d["members"]) or "the team"
    guide = f", under the guidance of {d['guide']}" if d["guide"] else ""
    return (f"This is to certify that the {d['doc_title'].lower()} entitled “{d['title']}” is a bonafide "
            f"record of the work carried out by {names} as part of {d['event']}"
            f"{' at ' + d['college'] if d['college'] else ''}{guide}.")


def export_pdf(s: Session, c: Ctx, team_id: str, kind: str, n: int | None = None) -> tuple[bytes, str]:
    t = _team(s, c, team_id)
    d = _export_data(s, c, t, kind, n)
    pdf = Pdf(f"{d['title']} — {d['doc_title']}")
    W, H = A4
    M = 72
    ink, grey = (0.1, 0.12, 0.16), (0.42, 0.45, 0.5)

    # title page
    pdf.page()
    pdf.rect(M - 18, M - 18, W - 2 * M + 36, H - 2 * M + 36, stroke=(0.75, 0.78, 0.85), lw=1.2)
    y = H - 160
    if d["college"]:
        y = pdf.paragraph(M, y, d["college"].upper(), 13, W - 2 * M, "F2", align="center") - 30
    y = pdf.paragraph(M, y, d["doc_title"].upper(), 12, W - 2 * M, "F1", align="center", color=grey) - 12
    y = pdf.paragraph(M, y, d["title"], 22, W - 2 * M, "F2", leading=28, align="center") - 40
    pdf.text(W / 2, y, "Submitted by", 11, "F3", "center", grey)
    y -= 22
    for name, roll in d["members"]:
        pdf.text(W / 2, y, f"{name}  ({roll})", 12, "F1", "center", ink)
        y -= 18
    if d["guide"]:
        y -= 24
        pdf.text(W / 2, y, "Under the guidance of", 11, "F3", "center", grey)
        pdf.text(W / 2, y - 20, d["guide"], 12, "F2", "center", ink)
        y -= 20
    pdf.text(W / 2, M + 30, f"{d['event']} · Team {d['team']} · {d['date']}", 10, "F1", "center", grey)

    # certificate page
    pdf.page()
    pdf.text(W / 2, H - 140, "CERTIFICATE", 20, "F2", "center", ink)
    pdf.line(W / 2 - 60, H - 150, W / 2 + 60, H - 150, (0.85, 0.6, 0.1), 1.5)
    y = pdf.paragraph(M, H - 200, _certificate_text(d), 12, W - 2 * M, leading=21)
    y -= 110
    pdf.line(M, y, M + 170, y)
    pdf.line(W - M - 170, y, W - M, y)
    pdf.text(M, y - 16, "Project Guide", 11, "F2")
    if d["guide"]:
        pdf.text(M, y - 31, d["guide"], 10, "F1", color=grey)
    pdf.text(W - M - 170, y - 16, "Head of the Department", 11, "F2")
    pdf.text(M, M + 10, "Date:", 11)
    pdf.text(W - M - 170, M + 10, "Seal:", 11)

    # contents page: filled in after the body, when page numbers are known
    pdf.page()
    contents_ops = pdf.cur
    first_body_page = len(pdf.pages) + 1
    starts = []

    def new_page():
        pdf.page()
        return H - M

    y = new_page()
    for i, sec in enumerate(d["sections"], 1):
        if y < M + 120:
            y = new_page()
        elif y < H - M:
            y -= 18
        starts.append((i, sec["title"], len(pdf.pages)))
        pdf.text(M, y - 16, f"{i}. {sec['title']}", 16, "F2", color=ink)
        y -= 40
        for kind_, text in _blocks(sec["body"]):
            if kind_ == "d":
                img = d["diagrams"].get(text.lower())
                if not img:
                    continue
                pw, ph = _png_size(img[1])
                box_w = W - 2 * M
                h = min(320, box_w * ph / pw)
                if y - h - 24 < M + 10:
                    y = new_page()
                pdf.image_fit(pdf.add_image(img[1]), M, y - h, box_w, h)
                y -= h + 14
                pdf.text(W / 2, y, img[0], 9.5, "F3", "center", grey)
                y -= 18
                continue
            size, font, indent, lead = 11, "F1", 0, 16
            if kind_ == "h":
                size, font, lead = 12.5, "F2", 18
                y -= 6
            elif kind_ in ("b", "n"):
                indent = 16
            lines = wrap(text, size, W - 2 * M - indent, font)
            for j, line in enumerate(lines):
                if y < M + 10:
                    y = new_page()
                if kind_ == "b" and j == 0:
                    pdf.text(M + 4, y, "•", size, "F1")
                pdf.text(M + indent, y, line, size, font, color=ink)
                y -= lead
            y -= 6

    # page numbers on body pages, then the contents
    for pno in range(first_body_page, len(pdf.pages) + 1):
        pdf.cur = pdf.pages[pno - 1][2]
        pdf.text(W / 2, M / 2, str(pno - first_body_page + 1), 9, "F1", "center", grey)
    pdf.cur = contents_ops
    pdf.text(M, H - M - 16, "CONTENTS", 18, "F2", color=ink)
    cy = H - M - 60
    for i, title, pno in starts:
        label = f"{i}.  {title}"
        pdf.text(M, cy, label, 12)
        pdf.text(W - M, cy, str(pno - first_body_page + 1), 12, "F1", "right")
        pdf.line(M + text_width(label, 12) + 8, cy + 3, W - M - 24, cy + 3, (0.8, 0.8, 0.8), 0.5)
        cy -= 24
    name = f"{t.code}-{kind}-v{d['version']}.pdf"
    return pdf.output(), name


# ---- .docx (WordprocessingML written directly; no extra dependency)
_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" ' \
     'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def _run(text: str, bold=False, italic=False, size=None, color=None) -> str:
    rpr = ""
    if bold or italic or size or color:
        rpr = "<w:rPr>" + ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "") + \
              (f'<w:color w:val="{color}"/>' if color else "") + \
              (f'<w:sz w:val="{int(size * 2)}"/>' if size else "") + "</w:rPr>"
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _p(runs: str = "", style=None, align=None, before=None, after=None, page_break_before=False,
       num=False) -> str:
    ppr = ""
    if style or align or before is not None or after is not None or page_break_before or num:
        ppr = "<w:pPr>" + (f'<w:pStyle w:val="{style}"/>' if style else "") + \
              ("<w:pageBreakBefore/>" if page_break_before else "") + \
              ('<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' if num else "") + \
              (f'<w:spacing w:before="{before or 0}" w:after="{after if after is not None else 120}"/>'
               if before is not None or after is not None else "") + \
              (f'<w:jc w:val="{align}"/>' if align else "") + "</w:pPr>"
    return f"<w:p>{ppr}{runs}</w:p>"


def _drawing(n: int, png: bytes) -> str:
    """An inline picture paragraph (DrawingML), scaled to the text width."""
    pw, ph = _png_size(png)
    cx = 5_760_000                     # 16 cm text width in EMU
    cy = int(cx * ph / pw)
    if cy > 8_000_000:
        cy = 8_000_000
        cx = int(cy * pw / ph)
    return ('<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
            f'<wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{n}" name="Diagram {n}"/>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="{n}" name="image{n}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="rIdImg{n}"/>'
            '<a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def export_docx(s: Session, c: Ctx, team_id: str, kind: str, n: int | None = None) -> tuple[bytes, str]:
    t = _team(s, c, team_id)
    d = _export_data(s, c, t, kind, n)
    grey = "6B7280"
    body = []
    media: list[bytes] = []
    # title page
    body.append(_p(_run(d["college"].upper(), bold=True, size=14), align="center", before=1600, after=600)
                if d["college"] else _p(before=1600))
    body.append(_p(_run(d["doc_title"].upper(), size=12, color=grey), align="center", after=240))
    body.append(_p(_run(d["title"], bold=True, size=24), align="center", after=900))
    body.append(_p(_run("Submitted by", italic=True, color=grey), align="center"))
    for name, roll in d["members"]:
        body.append(_p(_run(f"{name}  ({roll})", size=12), align="center", after=60))
    if d["guide"]:
        body.append(_p(_run("Under the guidance of", italic=True, color=grey), align="center", before=480))
        body.append(_p(_run(d["guide"], bold=True, size=12), align="center"))
    body.append(_p(_run(f"{d['event']} · Team {d['team']} · {d['date']}", size=10, color=grey),
                   align="center", before=1400))
    # certificate page
    body.append(_p(_run("CERTIFICATE", bold=True, size=20), align="center", page_break_before=True,
                   before=600, after=600))
    body.append(_p(_run(_certificate_text(d), size=12), align="both", after=1600))
    body.append(
        '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/></w:tblPr><w:tblGrid><w:gridCol w:w="4500"/>'
        '<w:gridCol w:w="4500"/></w:tblGrid><w:tr>'
        f'<w:tc><w:tcPr><w:tcW w:w="2500" w:type="pct"/></w:tcPr>{_p(_run("______________________"))}'
        f'{_p(_run("Project Guide", bold=True))}{_p(_run(d["guide"] or "", color=grey))}</w:tc>'
        f'<w:tc><w:tcPr><w:tcW w:w="2500" w:type="pct"/></w:tcPr>{_p(_run("______________________"), align="right")}'
        f'{_p(_run("Head of the Department", bold=True), align="right")}</w:tc></w:tr></w:tbl>')
    body.append(_p(_run("Date:"), before=1200))
    # contents: a real Word TOC field, pre-filled so it reads well before Word updates it
    body.append(_p(_run("CONTENTS", bold=True, size=18), page_break_before=True, after=360))
    toc_lines = [f"{i}. {x['title']}" for i, x in enumerate(d["sections"], 1)] or ["(empty)"]
    for i, line in enumerate(toc_lines):
        begin = ('<w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
                 '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'
                 '<w:r><w:fldChar w:fldCharType="separate"/></w:r>') if i == 0 else ""
        end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>' if i == len(toc_lines) - 1 else ""
        body.append(f"<w:p>{begin}{_run(line)}{end}</w:p>")
    # body
    for i, sec in enumerate(d["sections"], 1):
        body.append(_p(_run(f"{i}. {sec['title']}"), style="Heading1", page_break_before=(i == 1)))
        for kind_, text in _blocks(sec["body"]):
            if kind_ == "d":
                img = d["diagrams"].get(text.lower())
                if img:
                    media.append(img[1])
                    body.append(_drawing(len(media), img[1]))
                    body.append(_p(_run(img[0], italic=True, size=9.5, color=grey), align="center", after=200))
                continue
            if kind_ == "h":
                body.append(_p(_run(text), style="Heading2"))
            elif kind_ == "b":
                body.append(_p(_run(text), num=True, after=60))
            else:
                body.append(_p(_run(text), align="both"))
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/>'
            '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
            'w:left="1440" w:header="708" w:footer="708" w:gutter="0"/><w:titlePg/></w:sectPr>')
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_W}><w:body>'
                + "".join(body) + sect + "</w:body></w:document>")
    styles = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {_W}>'
        '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
        '<w:sz w:val="23"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="300" '
        'w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
        '<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="360" w:after="200"/>'
        '<w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/><w:color w:val="1F2937"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/>'
        '<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/>'
        '<w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>'
        '</w:styles>')
    numbering = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering {_W}>'
        '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/>'
        '<w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>'
        '</w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    footer = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {_W}><w:p><w:pPr><w:jc w:val="center"/>'
              '</w:pPr><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE '
              '</w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r>'
              '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')
    settings = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:settings {_W}>'
                '<w:updateFields w:val="true"/></w:settings>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
          '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
          '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
          '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '</Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                '<Relationship Id="rIdNum" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
                '<Relationship Id="rIdSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>'
                '<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
                + "".join(f'<Relationship Id="rIdImg{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image{i}.png"/>'
                          for i in range(1, len(media) + 1))
                + '</Relationships>')
    stamp = now().strftime("%Y-%m-%dT%H:%M:%SZ")
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{escape(d["title"])} — {escape(d["doc_title"])}</dc:title>'
            f'<dc:creator>Team {escape(d["team"])}</dc:creator>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{stamp}</dcterms:created></cp:coreProperties>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", styles)
        z.writestr("word/numbering.xml", numbering)
        z.writestr("word/settings.xml", settings)
        z.writestr("word/footer1.xml", footer)
        z.writestr("docProps/core.xml", core)
        for i, png in enumerate(media, 1):
            z.writestr(f"word/media/image{i}.png", png)
    return buf.getvalue(), f"{t.code}-{kind}-v{d['version']}.docx"
