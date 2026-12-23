"""NAAC and NBA evidence export (LARE Learn, Phase 4).

One workbook per college and period, with a sheet per metric that NAAC (and
the matching NBA SAR criterion) asks colleges to document. Everything comes
from records the platform already keeps, so nothing is typed twice:

- 1.3.2 Value-added courses: training events with 30+ contact hours
- 3.3 Research publications: papers the platform tracked to publication
- 5.1.3 Capacity building: CRT, SDP, workshops, seminars, bootcamps
- 5.1.4 Career guidance: mock interviews, GDs, communication lab, company prep
- 5.3 Competitions and awards: hackathon winners, coding contests, the league
- 6.3 Faculty development: FDP events
- Student projects: approved event projects and project documents

Reads of other modules (events, contests, colleges) are schema-qualified and
each runs in its own savepoint: if a module is not installed its sheet is
empty rather than the export failing. Only LMS data is used; the Hire
(placement drive) product is separate and is not read here."""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden

from . import readiness
from .models import (
    CommAttempt, CompanyPack, GdParticipant, GdSession, Learner, MockInterview, Publication, ResearchPaper,
)

log = logging.getLogger("lare-learner")

PLATFORM = ("super_admin", "company_admin")
CAPACITY = ("crt", "sdp", "workshop", "seminar", "bootcamp")
TYPE_LABEL = {"crt": "Campus recruitment training", "sdp": "Skill development programme", "fdp": "Faculty development programme",
              "workshop": "Workshop", "seminar": "Seminar", "bootcamp": "Bootcamp", "hackathon": "Hackathon",
              "internship": "Internship", "guest_lecture": "Guest lecture", "career_guidance": "Career guidance",
              "entrepreneurship": "Entrepreneurship / IPR talk", "alumni": "Alumni interaction", "conference": "Conference",
              "industrial_visit": "Industrial / field visit", "technical": "Technical event", "non_technical": "Non-technical event",
              "cultural": "Cultural programme", "sports": "Sports and games", "nss": "NSS", "ncc": "NCC",
              "extension": "Outreach / social service", "awareness": "Awareness programme", "celebration": "Commemorative day"}
# Other college activities (each also has its own IQAC activity file in the event module).
EXTENSION = ("nss", "ncc", "extension")
SPORTS_CULTURE = ("sports", "cultural", "non_technical", "technical")
VISITS = ("industrial_visit",)
TALKS = ("guest_lecture", "seminar", "alumni", "entrepreneurship", "conference", "career_guidance")
VALUES = ("awareness", "celebration")

# (key, sheet title, NAAC metric, NBA criterion)
SECTIONS = [
    ("value_added", "1.3.2 Value-added courses", "1.3.2 / 1.3.3", "Criterion 4.6 (professional activities)"),
    ("publications", "3.3 Research publications", "3.3.1 / 3.3.2", "Criterion 4.6.3 / 5.8 (publications)"),
    ("capacity", "5.1.3 Capacity building", "5.1.3", "Criterion 4.6 / 7 (skill programmes)"),
    ("career", "5.1.4 Career guidance", "5.1.4", "Criterion 4.5 (placement training)"),
    ("competitions", "5.3 Competitions and awards", "5.3.1 / 5.3.3", "Criterion 4.6.1 (participation)"),
    ("fdp", "6.3 Faculty development", "6.3.3 / 6.3.4", "Criterion 5.7 (faculty development)"),
    ("projects", "Student projects", "1.3.4 (projects)", "Criterion 3 / 4.6 (student projects)"),
    ("innovation", "3.2 Patents and start-ups", "3.2.2 / 3.4 (IPR, start-ups)", "Criterion 4.6.2 / 5.8 (innovation, IPR)"),
    ("extension", "3.3 Extension and outreach", "3.3 (NSS / NCC, outreach)", "Criterion 9 (social activities)"),
    ("sports_culture", "5.3.3 Sports and cultural", "5.3.3 (programmes organised)", "Criterion 4.6 / 9 (co- and extra-curricular)"),
    ("visits", "1.3.4 Industrial visits", "1.3.4 / 3.5 (field trips)", "Criterion 2.2.5 (industrial tours)"),
    ("talks", "1.3 Expert talks and seminars", "1.3 / 3.2.2 / 5.1.4", "Criterion 2.2.4 (expert lectures)"),
    ("values", "7.1 Values and commemorations", "7.1 (gender, values, days)", "Criterion 9 (awareness)"),
]


def _rows(s: Session, sql: str, params: dict) -> list[dict]:
    try:
        with s.begin_nested():
            return [dict(r) for r in s.execute(text(sql), params).mappings().all()]
    except Exception:  # noqa: BLE001
        log.info("accreditation read skipped (module not available)")
        return []


def _in(ids: list[str], prefix: str) -> tuple[str, dict]:
    ids = list(dict.fromkeys(i for i in ids if i))[:5000] or [""]
    return ", ".join(f":{prefix}{i}" for i in range(len(ids))), {f"{prefix}{i}": v for i, v in enumerate(ids)}


def _dt(v) -> datetime | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _day(v) -> str | None:
    d = _dt(v)
    return d.date().isoformat() if d else None


def _period(frm: str | None, to: str | None) -> tuple[str, str]:
    today = date.today()
    start_year = today.year if today.month >= 7 else today.year - 1
    a, b = frm or f"{start_year}-07-01", to or f"{start_year + 1}-06-30"
    try:
        da, db = date.fromisoformat(a), date.fromisoformat(b)
    except ValueError:
        raise BadRequest("Dates must be YYYY-MM-DD", code="bad_date") from None
    if db < da:
        raise BadRequest("The period must end after it starts", code="bad_period")
    if (db - da).days > 366 * 5:
        raise BadRequest("Choose a period of at most five years", code="bad_period")
    return a, b


def college_for(ident, wanted: str | None) -> str:
    if ident.has_role(*PLATFORM) or ident.scope_level == "platform":
        if not wanted:
            raise BadRequest("Choose a college", code="college_required")
        return wanted
    mine = list(ident.college_ids or [])
    if wanted and wanted not in mine:
        raise Forbidden("You can export only your own college", code="college_out_of_scope")
    if not (wanted or mine):
        raise Forbidden("Your account is not linked to a college", code="no_college")
    return wanted or mine[0]


# ---------------------------------------------------------------- events
def _events(s: Session, college: str, a: str, b: str) -> list[dict]:
    evs = _rows(s, "SELECT id, name, type, start_date, end_date, venue, state FROM event.events "
                   "WHERE college_id = :c AND deleted_at IS NULL AND start_date <= :b AND end_date >= :a "
                   "ORDER BY start_date", {"c": college, "a": a, "b": b})
    evs = [e for e in evs if e.get("state") != "draft"]
    if not evs:
        return []
    marks, p = _in([e["id"] for e in evs], "e")
    sessions = _rows(s, f"SELECT event_id, starts_at, ends_at, status FROM event.sessions WHERE event_id IN ({marks})", p)
    enrol = _rows(s, f"SELECT event_id, status FROM event.enrollments WHERE event_id IN ({marks})", p)
    att = _rows(s, f"SELECT event_id, student_id, status FROM event.attendance WHERE event_id IN ({marks})", p)
    certs = _rows(s, f"SELECT event_id, type, revoked_at FROM event.certificates WHERE event_id IN ({marks})", p)
    tests = _rows(s, f"SELECT event_id, kind, percentage FROM event.test_attempts WHERE event_id IN ({marks}) "
                     "AND percentage IS NOT NULL", p)
    out = []
    for e in evs:
        eid = e["id"]
        ss = [x for x in sessions if x["event_id"] == eid and x.get("status") != "cancelled"]
        hours = 0.0
        for x in ss:
            st, en = _dt(x["starts_at"]), _dt(x["ends_at"])
            if st and en and en > st:
                hours += (en - st).total_seconds() / 3600
        enrolled = sum(1 for x in enrol if x["event_id"] == eid and x["status"] in ("claimed", "active"))
        present = [x for x in att if x["event_id"] == eid and x["status"] == "present"]
        attended = len({x["student_id"] for x in present})
        pct = round(100 * len(present) / (len(ss) * enrolled), 1) if ss and enrolled else None
        n_cert = sum(1 for x in certs if x["event_id"] == eid and not x.get("revoked_at"))

        def avg(kind, eid=eid):
            v = [float(x["percentage"]) for x in tests if x["event_id"] == eid and x["kind"] == kind]
            return round(sum(v) / len(v), 1) if v else None
        pre, post = avg("pre"), avg("post")
        out.append({**e, "type_label": TYPE_LABEL.get(e["type"], e["type"]), "sessions": len(ss),
                    "hours": round(hours, 1), "enrolled": enrolled, "attended": attended, "attendance_pct": pct,
                    "certificates": n_cert, "pre": pre, "post": post,
                    "gain": round(post - pre, 1) if pre is not None and post is not None else None})
    return out


EVENT_HEAD = ["Programme", "Type", "From", "To", "Venue", "Sessions", "Contact hours", "Participants",
              "Attended", "Attendance %", "Certificates", "Pre-test avg %", "Post-test avg %", "Improvement"]


def _event_row(e: dict) -> list:
    return [e["name"], e["type_label"], e["start_date"], e["end_date"], e.get("venue"), e["sessions"], e["hours"],
            e["enrolled"], e["attended"], e["attendance_pct"], e["certificates"], e["pre"], e["post"], e["gain"]]


# ---------------------------------------------------------------- the report
def build(s: Session, ident, college_id: str | None, frm: str | None, to: str | None) -> dict:
    college = college_for(ident, college_id)
    a, b = _period(frm, to)
    name = (_rows(s, "SELECT name FROM institution.colleges WHERE id = :c", {"c": college}) or [{}])[0].get("name")
    evs = _events(s, college, a, b)

    sheets: dict[str, tuple[list[str], list[list]]] = {}
    value = [e for e in evs if e["type"] != "fdp" and e["hours"] >= 30]
    sheets["value_added"] = (EVENT_HEAD, [_event_row(e) for e in value])
    sheets["capacity"] = (EVENT_HEAD, [_event_row(e) for e in evs if e["type"] in CAPACITY])
    sheets["fdp"] = (EVENT_HEAD, [_event_row(e) for e in evs if e["type"] == "fdp"])
    for key, kinds in (("extension", EXTENSION), ("sports_culture", SPORTS_CULTURE), ("visits", VISITS),
                       ("talks", TALKS), ("values", VALUES)):
        sheets[key] = (EVENT_HEAD, [_event_row(e) for e in evs if e["type"] in kinds])

    # publications
    papers = {p.id: p for p in s.execute(select(ResearchPaper).where(ResearchPaper.college_id == college)).scalars()}
    pubs = s.execute(select(Publication).where(Publication.college_id == college)).scalars().all()
    pub_rows = []
    for x in pubs:
        if x.status != "published" or not x.published_on or not (a <= x.published_on <= b):
            continue
        p = papers.get(x.paper_id)
        pub_rows.append([p.title if p else "", ", ".join(au.get("name") or "" for au in (p.authors if p else []) or []),
                         p.guide_name if p else None, x.venue_name, x.kind.replace("_", " "), ", ".join(x.indexing or []),
                         x.issn, x.published_on, x.doi, x.url])
    pub_rows.sort(key=lambda r: r[7] or "")
    sheets["publications"] = (["Title", "Student authors", "Guide", "Journal / conference", "Type", "Indexed in",
                               "ISSN / ISBN", "Published on", "DOI", "Link"], pub_rows)
    in_progress = sum(1 for x in pubs if x.status in ("submitted", "under_review", "revision", "accepted"))

    # career guidance
    learners = s.execute(select(Learner).where(Learner.college_id == college, Learner.status == "active")).scalars().all()
    uids = [lr.user_id for lr in learners if lr.user_id]
    da, db = _dt(f"{a}T00:00:00"), _dt(f"{b}T23:59:59")

    def within(d) -> bool:
        d = _dt(d)
        return bool(d and da <= d <= db)
    mocks = [m for m in s.execute(select(MockInterview).where(MockInterview.user_id.in_(uids or [""]),
                                                               MockInterview.status == "done")).scalars()
             if within(m.finished_at or m.started_at)]
    comm = [c for c in s.execute(select(CommAttempt).where(CommAttempt.user_id.in_(uids or [""]))).scalars()
            if within(c.created_at)]
    gds = [g for g in s.execute(select(GdSession).where(GdSession.college_id == college,
                                                         GdSession.status == "done")).scalars() if within(g.starts_at)]
    gd_parts = s.execute(select(GdParticipant).where(GdParticipant.session_id.in_([g.id for g in gds] or [""]),
                                                     GdParticipant.attended.isnot(False))).scalars().all()
    packs = s.execute(select(CompanyPack).where((CompanyPack.college_id == college) | CompanyPack.college_id.is_(None),
                                                CompanyPack.status == "published")).scalars().all()
    ready = readiness.compute_many(s, learners[:5000]) if learners else {}
    n_ready = sum(1 for r in ready.values() if r["ready"])
    career = [
        ["AI mock interviews (technical, HR, managerial)", len(mocks), len({m.user_id for m in mocks}),
         f"Average score {round(sum(m.overall or 0 for m in mocks) / len(mocks), 1)}" if mocks else ""],
        ["Communication lab (spoken English)", len(comm), len({c.user_id for c in comm}),
         f"Average score {round(sum(c.overall or 0 for c in comm) / len(comm), 1)}" if comm else ""],
        ["Group discussions (moderated)", len(gds), len({x.user_id for x in gd_parts}), ""],
        ["Company preparation packs", len(packs), "", ", ".join(p.name for p in packs[:15])],
        ["Placement readiness (students at or above 60)", "", n_ready, f"of {len(ready)} active students"],
    ]
    for e in evs:
        if e["type"] == "career_guidance":
            career.append([f"Career guidance: {e['name']}", e["sessions"], e["enrolled"], e["start_date"]])
        if e["type"] == "crt":
            career.append([f"CRT: {e['name']}", e["sessions"], e["attended"],
                           f"Pre {e['pre']}% to post {e['post']}%" if e["gain"] is not None else ""])
    sheets["career"] = (["Activity", "Sessions / items", "Students covered", "Notes"], career)

    # competitions and awards
    comp: list[list] = []
    hack = [e for e in evs if e["type"] == "hackathon"]
    if hack:
        marks, p = _in([e["id"] for e in hack], "h")
        winners = _rows(s, f"SELECT event_id, name_on_cert, roll_no, title, type FROM event.certificates "
                           f"WHERE event_id IN ({marks}) AND type IN ('winner', 'special') AND revoked_at IS NULL", p)
        names = {e["id"]: e for e in hack}
        for w in winners:
            ev = names.get(w["event_id"], {})
            comp.append(["Hackathon", ev.get("name"), ev.get("start_date"), w["name_on_cert"], w["roll_no"],
                         w.get("title") or w["type"].title(), "College"])
        for e in hack:
            comp.append(["Hackathon (participation)", e["name"], e["start_date"],
                         f"{e['enrolled']} student{'s' if e['enrolled'] != 1 else ''}", "",
                         "Participation", "College"])
    contests = _rows(s, "SELECT c.id, c.title, c.starts_at, c.college_id, c.league_id FROM assessment.contests c "
                        "WHERE c.status = 'published' AND (c.college_id = :c OR c.college_id IS NULL)", {"c": college})
    contests = [c for c in contests if a <= (_day(c["starts_at"]) or "") <= b]
    if contests:
        marks, p = _in([c["id"] for c in contests], "k")
        entries = _rows(s, f"SELECT contest_id, user_id, name FROM assessment.contest_entries WHERE contest_id IN ({marks}) "
                           "AND college_id = :c", {**p, "c": college})
        leagues = {r["id"]: r for r in _rows(s, "SELECT id, name, season FROM assessment.leagues", {})}
        for c in contests:
            n = sum(1 for x in entries if x["contest_id"] == c["id"])
            if not n:
                continue
            lg = leagues.get(c.get("league_id") or "")
            level = f"Inter-college league: {lg['name']}" if lg else ("Inter-college" if not c["college_id"] else "College")
            comp.append(["Coding contest", c["title"], _day(c["starts_at"]), f"{n} student{'s' if n != 1 else ''}", "", "Participation", level])
    sheets["competitions"] = (["Category", "Event", "Date", "Student / participants", "Roll no", "Award", "Level"], comp)

    # projects
    proj: list[list] = []
    if evs:
        marks, p = _in([e["id"] for e in evs], "p")
        teams = {t["id"]: t for t in _rows(s, f"SELECT id, event_id, name FROM event.teams WHERE event_id IN ({marks}) "
                                              "AND deleted_at IS NULL", p)}
        if teams:
            tm, tp = _in(list(teams), "t")
            names = {e["id"]: e["name"] for e in evs}
            reports = _rows(s, f"SELECT team_id, kind, status FROM event.project_reports WHERE team_id IN ({tm})", tp)
            for pr in _rows(s, f"SELECT team_id, title, status FROM event.projects WHERE team_id IN ({tm})", tp):
                t = teams.get(pr["team_id"], {})
                docs = sorted({r["kind"].replace("_", " ") for r in reports
                               if r["team_id"] == pr["team_id"] and r["status"] == "approved"})
                proj.append([pr["title"], t.get("name"), names.get(t.get("event_id")), pr["status"], ", ".join(docs)])
    sheets["projects"] = (["Project", "Team", "Event", "Status", "Approved documents"], proj)

    from . import innovation
    inn = innovation.evidence_rows(s, college, a, b)
    sheets["innovation"] = (["Idea", "Track", "Milestone", "Date", "Application / registration no", "Students",
                             "Cell reviewer"], inn)

    summary = [
        ["Value-added programmes (30+ hours)", "1.3.2", len(value), sum(e["enrolled"] for e in value)],
        ["Research papers published", "3.3", len(pub_rows), len({au for r in pub_rows for au in r[1].split(", ") if au})],
        ["Papers under review at venues", "3.3", in_progress, ""],
        ["Capacity-building programmes", "5.1.3", len(sheets["capacity"][1]),
         sum(e["enrolled"] for e in evs if e["type"] in CAPACITY)],
        ["Career guidance activities", "5.1.4", len(mocks) + len(comm) + len(gds),
         len({m.user_id for m in mocks} | {c.user_id for c in comm} | {x.user_id for x in gd_parts})],
        ["Competition entries and awards", "5.3", len(comp), ""],
        ["Faculty development programmes", "6.3", len(sheets["fdp"][1]), sum(e["enrolled"] for e in evs if e["type"] == "fdp")],
        ["Student projects", "1.3.4", len(proj), ""],
        ["Extension and outreach programmes (NSS / NCC)", "3.3", len(sheets["extension"][1]),
         sum(e["enrolled"] for e in evs if e["type"] in EXTENSION)],
        ["Sports and cultural programmes organised", "5.3.3", len(sheets["sports_culture"][1]),
         sum(e["enrolled"] for e in evs if e["type"] in SPORTS_CULTURE)],
        ["Industrial / field visits", "1.3.4", len(sheets["visits"][1]), sum(e["enrolled"] for e in evs if e["type"] in VISITS)],
        ["Expert talks, seminars and conferences", "1.3 / 3.2.2", len(sheets["talks"][1]),
         sum(e["enrolled"] for e in evs if e["type"] in TALKS)],
        ["Awareness programmes and commemorative days", "7.1", len(sheets["values"][1]),
         sum(e["enrolled"] for e in evs if e["type"] in VALUES)],
        ["Patents filed, published or granted", "3.2 / 3.4", sum(1 for r in inn if r[1] == "Patent"), ""],
        ["Start-ups incubated, registered or funded", "3.2 / 3.4", sum(1 for r in inn if r[1] == "Startup"), ""],
    ]
    return {"college_id": college, "college": name or college, "from": a, "to": b,
            "summary": [{"metric": r[0], "naac": r[1], "count": r[2], "students": r[3]} for r in summary],
            "sections": [{"key": k, "title": t, "naac": n, "nba": nb, "headers": sheets[k][0],
                          "rows": sheets[k][1][:50], "total": len(sheets[k][1])} for k, t, n, nb in SECTIONS],
            "_sheets": sheets}


def workbook(s: Session, ident, college_id: str | None, frm: str | None, to: str | None) -> tuple[bytes, str]:
    from lare_common.exports import to_xlsx_book
    r = build(s, ident, college_id, frm, to)
    cover = [["College", r["college"]], ["Period", f"{r['from']} to {r['to']}"],
             ["Generated", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")],
             ["Source", "LARE Learn platform records (events, attendance, certificates, research, placement prep)"], [],
             ["Sheet", "NAAC metric", "NBA criterion", "Rows"]]
    cover += [[t, n, nb, len(r["_sheets"][k][1])] for k, t, n, nb in SECTIONS]
    cover += [[], ["Summary", "NAAC", "Count", "Students"]]
    cover += [[x["metric"], x["naac"], x["count"], x["students"]] for x in r["summary"]]
    sheets = [("Summary", ["NAAC / NBA evidence", ""], cover)]
    sheets += [(t, *r["_sheets"][k]) for k, t, _, _ in SECTIONS]
    safe = "".join(ch if ch.isalnum() else "-" for ch in (r["college"] or "college"))[:40].strip("-")
    return to_xlsx_book(sheets), f"NAAC-NBA-{safe}-{r['from']}-to-{r['to']}.xlsx"


def summary(s: Session, ident, college_id: str | None, frm: str | None, to: str | None) -> dict:
    r = build(s, ident, college_id, frm, to)
    r.pop("_sheets", None)
    return r
