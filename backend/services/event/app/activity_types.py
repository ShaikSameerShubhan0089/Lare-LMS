"""Activity types and the IQAC file each one needs.

Colleges run many kinds of activity: training (workshops, CRT, FDP), talks,
industrial visits, technical and cultural fests, sports, NSS / NCC and other
outreach, awareness programmes and commemorative days. NAAC and NBA ask for a
different set of evidence for each, so every type below lists the parts of its
file in the order the IQAC files them, and the NAAC metrics / NBA criteria the
file is evidence for.

The metric numbers follow the NAAC SSR manual for affiliated / autonomous
colleges and the NBA Tier-II UG engineering SAR. Numbering differs a little
between manuals and cycles, so the college can edit the "criteria" line of
each file before printing it.

Part kinds (rendered by dossier.py):
  letter       typed letter, or the signed scan; variant: permission | request | invite | thanks
  circular     typed circular / notice, or the signed scan
  image        uploaded pages only (poster, brochure, consent forms, clippings, scans)
  ceremony     details + agenda + report + photos (inauguration, closing, programme)
  days         day-wise report from the event's sessions + photos (Day 1 to Day N)
  report       fixed fields + a written report + photos
  table        rows typed by staff (results, judges, faculty, schedule, expenditure)
  participants participant list with attendance (from the roster)
  summary      participation, feedback, pre/post test and outcomes (from records)
  signatures   signature block
  narrative    the event report in the college's own format: introduction, objectives,
               inaugural session, resource person, highlights, interaction, photo
               gallery, links, outcomes, impact, vote of thanks, conclusion

Photo "section" = the part key (days use "day"), so keys stay within 16 chars.
"""
from __future__ import annotations

# ---------------------------------------------------------------- part builders
def letter(key, title, variant, required=True, hint=None):
    return {"key": key, "kind": "letter", "title": title, "variant": variant, "required": required,
            "hint": hint or "Upload the signed letter, or fill it in and it is typed into the file."}


def circular(title="Circular", required=True):
    return {"key": "circular", "kind": "circular", "title": title, "required": required,
            "hint": "Upload the signed circular, or fill it in below."}


def image(key, title, hint, required=True, full=True):
    return {"key": key, "kind": "image", "title": title, "hint": hint, "required": required, "full": full}


def ceremony(key, title, required=True, agenda="inauguration"):
    return {"key": key, "kind": "ceremony", "title": title, "required": required, "agenda": agenda}


def report(key, title, fields, label="Report", required=True, photos=True, hint=None):
    return {"key": key, "kind": "report", "title": title, "fields": fields, "label": label,
            "required": required, "photos": photos, "hint": hint}


def table(key, title, columns, required=True, prefill=None, hint=None, total=None):
    return {"key": key, "kind": "table", "title": title, "columns": columns, "required": required,
            "prefill": prefill, "hint": hint, "total": total}


DAYS = {"key": "days", "kind": "days", "title": "Day-wise report", "required": True}
PARTICIPANTS = {"key": "participants", "kind": "participants", "title": "Participant list with attendance", "required": True}
SUMMARY = {"key": "summary", "kind": "summary", "title": "Participation, feedback and outcomes", "required": False}
SIGNATURES = {"key": "signatures", "kind": "signatures", "title": "Signatures", "required": False}

# The event report every college writes first, before the annexures. Each
# section is drafted from the event's records; staff rewrite it in their words.
# Wrap words in **double stars** to print them bold.
NARRATIVE_SECTIONS = [
    ("introduction", "Introduction", "text"),
    ("objectives", "Objectives of the programme", "list"),
    ("inaugural", "Inaugural session", "text"),
    ("resource_person", "Resource person", "text"),
    ("highlights", "Session highlights", "text"),
    ("interaction", "Student interaction", "text"),
    ("links", "Links (one per line)", "links"),
    ("outcomes", "Learning outcomes", "bullets"),
    ("impact", "Impact of the programme", "text"),
    ("vote_of_thanks", "Vote of thanks", "text"),
    ("conclusion", "Conclusion", "text"),
]
NARRATIVE = {"key": "narrative", "kind": "narrative", "title": "Event report", "required": True,
             "sections": NARRATIVE_SECTIONS,
             "hint": "Check each section of the report and add photos for the gallery."}

PERMISSION = letter("permission", "Permission from the management", "permission")
POSTER = image("poster", "Poster", "The poster goes on a full page of its own.")
BROCHURE = image("poster", "Poster / brochure", "Upload the poster or brochure.")
EXPENSES = table("expenses", "Expenditure statement", [("item", "Item"), ("amount", "Amount (Rs)")],
                 required=False, total="amount", hint="Optional. Attach the bills under Supporting documents.")
BILLS = image("bills", "Bills and receipts", "Optional. Scans of bills and receipts.", required=False, full=True)

RESOURCE = report("resource", "Resource person", [
    ("name", "Name", "text"), ("designation", "Designation", "text"), ("organisation", "Organisation", "text"),
    ("expertise", "Area of expertise", "text"), ("email_or_link", "Profile link", "text")],
    label="Profile of the resource person", photos=True,
    hint="A short profile. Add the speaker's photo if you have one.")
TALK = report("talk", "Report of the session", [
    ("date", "Date", "date"), ("time", "Time", "text"), ("venue", "Venue", "text"),
    ("mode", "Mode (offline / online)", "text"), ("audience", "Target audience", "text"),
    ("count", "Number of participants", "number")],
    label="What was covered, interaction, outcomes", photos=True)
THANKS_RP = letter("thanks", "Letter of thanks to the resource person", "thanks", required=False)
INVITE_RP = letter("invite", "Invitation to the resource person", "invite")

RESULTS = table("results", "Results and winners", [
    ("event", "Event"), ("position", "Position / prize"), ("name", "Name"), ("roll_no", "Roll no / college"),
    ("branch", "Branch / year")], prefill="winners")
JUDGES = table("judges", "Judges", [("name", "Name"), ("designation", "Designation"),
                                     ("organisation", "Organisation"), ("event", "Event judged")], required=False)
SCHEDULE = table("schedule", "Schedule of events", [("event", "Event"), ("date", "Date"), ("time", "Time"),
                                                    ("venue", "Venue"), ("coordinator", "Coordinator")],
                 prefill="sessions")
FEST_REPORT = report("fest", "Report of the event", [
    ("events_count", "Number of events / competitions", "number"),
    ("registrations", "Registrations", "number"), ("internal", "Students of the college", "number"),
    ("external", "Students from other colleges", "number"), ("colleges", "Colleges that took part", "text")],
    label="Report of the events held", photos=True)


# ---------------------------------------------------------------- the types
TRAINING = [PERMISSION, circular(), POSTER, ceremony("inauguration", "Inauguration"), DAYS,
            ceremony("closing", "Closing (valedictory) ceremony", agenda="closing"), SUMMARY, PARTICIPANTS, SIGNATURES]
TALK_PARTS = [PERMISSION, INVITE_RP, circular(), POSTER, RESOURCE, TALK, SUMMARY, PARTICIPANTS, THANKS_RP, SIGNATURES]
FEST = [PERMISSION, circular(), BROCHURE, SCHEDULE, ceremony("inauguration", "Inauguration"), FEST_REPORT, JUDGES,
        RESULTS, ceremony("closing", "Prize distribution and valedictory", agenda="prizes"), SUMMARY, PARTICIPANTS,
        EXPENSES, BILLS, SIGNATURES]
OUTREACH_PLACE = report("place", "Place, partners and beneficiaries", [
    ("place", "Place / village / institution", "text"), ("agency", "Collaborating agency (govt / NGO)", "text"),
    ("unit", "NSS / NCC unit or club", "text"), ("volunteers", "Number of volunteers", "number"),
    ("beneficiaries", "Number of beneficiaries", "number"), ("activity", "Nature of activity", "text")],
    label="About the place and the people it served", photos=False)

TYPES: dict[str, dict] = {
    # ---- training and academic programmes
    "workshop": {"label": "Workshop", "group": "Training and academic", "noun": "workshop", "parts": TRAINING,
                 "naac": ["1.3.2 Value-added courses (30+ hours)", "5.1.3 Capacity building and skills enhancement"],
                 "nba": ["2.2 Teaching-learning: activities beyond the syllabus", "4.6 Professional activities"]},
    "bootcamp": {"label": "Bootcamp", "group": "Training and academic", "noun": "bootcamp", "parts": TRAINING,
                 "naac": ["1.3.2 Value-added courses (30+ hours)", "5.1.3 Capacity building and skills enhancement"],
                 "nba": ["2.2 Teaching-learning: activities beyond the syllabus", "4.6 Professional activities"]},
    "sdp": {"label": "SDP (skill development)", "group": "Training and academic", "noun": "skill development programme",
            "parts": TRAINING, "naac": ["1.3.2 Value-added courses", "5.1.3 Capacity building and skills enhancement"],
            "nba": ["2.2 Teaching-learning: activities beyond the syllabus"]},
    "crt": {"label": "CRT (campus recruitment training)", "group": "Training and academic",
            "noun": "campus recruitment training", "parts": TRAINING,
            "naac": ["5.1.3 Capacity building (soft skills)", "5.1.4 Guidance for competitive exams and career counselling"],
            "nba": ["4.5 Placement and higher studies: training and career guidance"]},
    "fdp": {"label": "FDP (faculty development)", "group": "Training and academic",
            "noun": "faculty development programme", "parts": TRAINING,
            "naac": ["6.3.3 Professional development programmes organised for staff", "6.3.4 Teachers attending FDPs"],
            "nba": ["5.7 Faculty as participants / resource persons in FDPs and STTPs"]},
    "internship": {"label": "Internship", "group": "Training and academic", "noun": "internship", "parts": TRAINING,
                   "naac": ["1.3.4 Students undertaking field projects / internships"],
                   "nba": ["2.2.5 Industry internship / summer training"]},
    "seminar": {"label": "Seminar", "group": "Talks and lectures", "noun": "seminar", "parts": TALK_PARTS,
                "naac": ["1.3 Curricular enrichment beyond the syllabus", "2.3.1 Experiential and participative learning"],
                "nba": ["2.2 Teaching-learning: activities beyond the syllabus", "4.6 Professional activities"]},
    "guest_lecture": {"label": "Guest lecture / expert talk", "group": "Talks and lectures", "noun": "guest lecture",
                      "parts": TALK_PARTS,
                      "naac": ["1.3 Curricular enrichment beyond the syllabus", "2.3.1 Experiential and participative learning"],
                      "nba": ["2.2.4 Industry interaction: expert lectures", "4.6 Professional activities"]},
    "career_guidance": {"label": "Career guidance / competitive exams", "group": "Talks and lectures",
                        "noun": "career guidance programme", "parts": TALK_PARTS,
                        "naac": ["5.1.4 Guidance for competitive exams and career counselling"],
                        "nba": ["4.5 Placement and higher studies: career guidance"]},
    "entrepreneurship": {"label": "Entrepreneurship / IPR / research talk", "group": "Talks and lectures",
                         "noun": "programme", "parts": TALK_PARTS,
                         "naac": ["3.2.2 Workshops / seminars on research methodology, IPR and entrepreneurship"],
                         "nba": ["9 Student support: entrepreneurship initiatives"]},
    "alumni": {"label": "Alumni interaction", "group": "Talks and lectures", "noun": "alumni interaction",
               "parts": [PERMISSION, INVITE_RP, circular(), POSTER,
                         report("resource", "Alumni speakers", [("name", "Name"), ("batch", "Batch / branch", "text"),
                                                                ("organisation", "Present organisation", "text"),
                                                                ("designation", "Designation", "text")],
                                label="About the alumni", photos=True), TALK, SUMMARY, PARTICIPANTS, THANKS_RP, SIGNATURES],
               "naac": ["5.4.1 Alumni engagement and contribution"],
               "nba": ["9 Student support: alumni interaction"]},
    "conference": {"label": "Conference", "group": "Talks and lectures", "noun": "conference",
                   "parts": [PERMISSION, circular("Call for papers / circular"), BROCHURE,
                             ceremony("inauguration", "Inauguration"), DAYS,
                             table("papers", "Papers presented", [("title", "Title"), ("authors", "Authors"),
                                                                  ("institution", "Institution"), ("track", "Track / session")]),
                             ceremony("closing", "Valedictory", agenda="closing"),
                             image("proceed", "Proceedings / ISBN page", "Optional. Cover and ISBN page of the proceedings.",
                                   required=False), SUMMARY, PARTICIPANTS, EXPENSES, SIGNATURES],
                   "naac": ["3.2.2 Seminars / conferences organised", "3.3 Research publications (proceedings)"],
                   "nba": ["4.6 Professional activities: events organised", "5.8 Faculty research"]},
    # ---- visits
    "industrial_visit": {"label": "Industrial / field visit", "group": "Visits", "noun": "industrial visit",
                         "parts": [
                             PERMISSION,
                             letter("request", "Request letter to the industry", "request"),
                             image("accept", "Permission from the industry", "The industry's acceptance letter or e-mail."),
                             circular(),
                             image("consent", "Parents' consent and student undertakings",
                                   "Scans of the signed consent forms (several pages can be added).", full=True),
                             table("faculty", "Faculty accompanying", [("name", "Name"), ("designation", "Designation"),
                                                                       ("department", "Department")], prefill="staff"),
                             report("visit", "Visit report", [
                                 ("company", "Industry / organisation", "text"), ("location", "Location", "text"),
                                 ("date", "Date of visit", "date"), ("departure", "Departure time", "text"),
                                 ("return_time", "Return time", "text"), ("transport", "Mode of transport", "text"),
                                 ("contact", "Contact person at the industry", "text"),
                                 ("units", "Departments / units seen", "text"), ("count", "Students who went", "number")],
                                 label="What the students saw and learned", photos=True,
                                 hint="Add group photos at the industry (geo-tagged if your IQAC asks for it)."),
                             PARTICIPANTS, SUMMARY,
                             letter("thanks", "Letter of thanks to the industry", "thanks"),
                             image("ack", "Acknowledgement from the industry", "Optional. Certificate or letter from the industry.",
                                   required=False),
                             EXPENSES, BILLS, SIGNATURES],
                         "naac": ["1.3.4 Field projects / internships", "2.3.1 Experiential learning",
                                  "3.5 Collaboration and linkages: field trips"],
                         "nba": ["2.2.5 Industrial training / tours for students", "2.2.4 Industry interaction"]},
    # ---- fests and competitions
    "hackathon": {"label": "Hackathon", "group": "Technical and cultural", "noun": "hackathon", "parts": FEST,
                  "naac": ["5.3.1 Awards for outstanding performance", "1.3.4 Student projects"],
                  "nba": ["4.6 Professional activities: engineering events organised"], "level": True},
    "technical": {"label": "Technical event / symposium", "group": "Technical and cultural", "noun": "technical event",
                  "parts": FEST,
                  "naac": ["5.3.1 Awards for outstanding performance", "5.3.3 Events and competitions organised"],
                  "nba": ["4.6 Professional activities: professional societies and engineering events"], "level": True},
    "non_technical": {"label": "Non-technical event (quiz, debate, games)", "group": "Technical and cultural",
                      "noun": "event", "parts": FEST,
                      "naac": ["5.3.3 Cultural programmes and competitions organised", "5.3.1 Awards"],
                      "nba": ["9 Student support: co-curricular and extra-curricular activities"], "level": True},
    "cultural": {"label": "Cultural programme / fest", "group": "Technical and cultural", "noun": "cultural programme",
                 "parts": FEST, "naac": ["5.3.3 Cultural programmes organised / participated", "5.3.1 Awards"],
                 "nba": ["9 Student support: co-curricular and extra-curricular activities"], "level": True},
    "sports": {"label": "Sports and games", "group": "Technical and cultural", "noun": "sports meet",
               "parts": [PERMISSION, circular(), image("poster", "Poster", "Optional.", required=False),
                         table("fixtures", "Fixtures and schedule", [("game", "Game / event"), ("category", "Category"),
                                                                     ("date", "Date"), ("venue", "Venue"),
                                                                     ("teams", "Teams / players")], prefill="sessions"),
                         table("teams", "Teams", [("team", "Team / house"), ("captain", "Captain"),
                                                  ("members", "Members")], required=False),
                         ceremony("inauguration", "Opening ceremony (march past, oath)", agenda="sports"),
                         report("matches", "Report of the games", [
                             ("games", "Number of games / events", "number"), ("players", "Players", "number"),
                             ("referees", "Referees / officials", "text")], label="How the games went", photos=True),
                         RESULTS, ceremony("closing", "Prize distribution", agenda="prizes"),
                         PARTICIPANTS, EXPENSES, BILLS, SIGNATURES],
               "naac": ["5.3.1 Awards and medals in sports", "5.3.3 Sports programmes organised / participated"],
               "nba": ["9 Student support: sports and games"], "level": True},
    # ---- outreach
    "nss": {"label": "NSS activity / special camp", "group": "Extension and outreach", "noun": "NSS programme",
            "parts": [PERMISSION, circular(), image("poster", "Poster", "Optional.", required=False), OUTREACH_PLACE,
                      ceremony("inauguration", "Inauguration of the camp", required=False), DAYS,
                      ceremony("closing", "Valedictory", required=False, agenda="closing"),
                      table("beneficiaries", "Beneficiaries", [("group", "Group / household"), ("count", "Number"),
                                                               ("service", "Service given")], required=False),
                      image("clippings", "Newspaper clippings", "Optional. Scans of news coverage.", required=False),
                      image("appreciation", "Appreciation letters", "Optional. Letters or certificates from the agency.",
                            required=False), PARTICIPANTS, SUMMARY, SIGNATURES],
            "naac": ["3.3 Extension activities in the neighbourhood community (NSS / NCC)",
                     "3.3 Students participating in extension activities"],
            "nba": ["9 Student support: NSS / NCC and social activities"]},
    "ncc": {"label": "NCC activity / camp", "group": "Extension and outreach", "noun": "NCC programme",
            "parts": [PERMISSION, circular(), OUTREACH_PLACE,
                      ceremony("inauguration", "Inauguration", required=False), DAYS,
                      ceremony("closing", "Closing", required=False, agenda="closing"),
                      image("clippings", "Newspaper clippings", "Optional.", required=False),
                      PARTICIPANTS, SUMMARY, SIGNATURES],
            "naac": ["3.3 Extension activities (NSS / NCC)", "3.3 Students participating in extension activities"],
            "nba": ["9 Student support: NSS / NCC"]},
    "extension": {"label": "Outreach / social service (blood donation, plantation, Swachh Bharat)",
                  "group": "Extension and outreach", "noun": "outreach programme",
                  "parts": [PERMISSION, circular(), image("poster", "Poster", "Optional.", required=False), OUTREACH_PLACE,
                            DAYS, table("beneficiaries", "Beneficiaries", [("group", "Group / household"),
                                                                           ("count", "Number"), ("service", "Service given")],
                                        required=False),
                            image("clippings", "Newspaper clippings", "Optional.", required=False),
                            image("appreciation", "Appreciation letters", "Optional.", required=False),
                            PARTICIPANTS, SUMMARY, SIGNATURES],
                  "naac": ["3.3 Extension and outreach programmes", "3.3 Students participating in extension activities"],
                  "nba": ["9 Student support: social activities"]},
    "awareness": {"label": "Awareness programme (gender, environment, health, legal)", "group": "Extension and outreach",
                  "noun": "awareness programme", "parts": TALK_PARTS,
                  "naac": ["7.1.1 Gender equity programmes", "7.1 Environment, human values and constitutional obligations"],
                  "nba": ["9 Student support: awareness programmes"]},
    "celebration": {"label": "National / international day", "group": "Extension and outreach",
                    "noun": "celebration",
                    "parts": [letter("permission", "Permission from the management", "permission", required=False),
                              circular(), image("poster", "Poster", "Optional.", required=False),
                              ceremony("programme", "Programme", agenda="celebration"),
                              {**PARTICIPANTS, "required": False}, SIGNATURES],
                    "naac": ["7.1 Commemorative days, events and festivals celebrated"],
                    "nba": ["9 Student support: co-curricular activities"]},
}

# Every file opens with the event report; the other parts follow as annexures.
for _t in TYPES.values():
    _t["parts"] = [NARRATIVE] + [p for p in _t["parts"] if p["kind"] != "narrative"]

GROUPS = ["Training and academic", "Talks and lectures", "Visits", "Technical and cultural", "Extension and outreach"]
AGENDAS = {
    "inauguration": [("Invocation", ""), ("Welcome address", "Programme coordinator"),
                     ("Lighting of the lamp", "Chief guest and dignitaries"), ("Address by the Principal", "Principal"),
                     ("Address by the Head of the Department", "HOD"), ("About the programme", "Resource person"),
                     ("Vote of thanks", "Student coordinator")],
    "closing": [("Welcome address", "Programme coordinator"), ("Programme report", "Programme coordinator"),
                ("Participants share their experience", "Students"), ("Address by the chief guest", "Chief guest"),
                ("Distribution of certificates", "Principal and HOD"), ("Vote of thanks", "Student coordinator"),
                ("National anthem", "All")],
    "prizes": [("Welcome address", "Coordinator"), ("Report of the event", "Coordinator"),
               ("Address by the chief guest", "Chief guest"), ("Prize distribution", "Chief guest and Principal"),
               ("Vote of thanks", "Student coordinator"), ("National anthem", "All")],
    "sports": [("March past", "All teams"), ("Hoisting of the flag", "Chief guest"), ("Lighting of the torch", "Sports captain"),
               ("Sports oath", "Sports captain"), ("Declaring the meet open", "Chief guest"),
               ("Address by the Physical Director", "Physical Director")],
    "celebration": [("Invocation", ""), ("Welcome address", "Coordinator"), ("Significance of the day", "Speaker"),
                    ("Cultural programme / pledge", "Students"), ("Vote of thanks", "Student coordinator"),
                    ("National anthem", "All")],
}
DETAIL_FIELDS = ["department", "organised_by", "level", "academic_year", "coordinator", "coordinator_designation",
                 "objectives", "outcomes", "criteria", "template"]
LEVELS = ["Intra-college", "Inter-college", "University", "State", "National", "International"]
RESERVED = {"day"}


def get(type_key: str | None) -> dict:
    t = TYPES.get(type_key or "") or TYPES["workshop"]
    return {**t, "type": type_key if type_key in TYPES else "workshop"}


def public(type_key: str | None) -> dict:
    """The template as the client renders it."""
    t = get(type_key)
    parts = []
    for p in t["parts"]:
        q = {k: v for k, v in p.items() if k not in ("prefill",)}
        if p["kind"] == "report":
            q["fields"] = [{"key": f[0], "label": f[1], "type": f[2] if len(f) > 2 else "text"} for f in p["fields"]]
        if p["kind"] == "table":
            q["columns"] = [{"key": c[0], "label": c[1]} for c in p["columns"]]
        if p["kind"] == "narrative":
            q["sections"] = [{"key": x[0], "label": x[1], "type": x[2]} for x in p["sections"]]
        parts.append(q)
    return {"type": t["type"], "label": t["label"], "group": t["group"], "noun": t["noun"], "naac": t["naac"],
            "nba": t["nba"], "level": bool(t.get("level")), "parts": parts}


def catalogue() -> list[dict]:
    return [{"type": k, "label": v["label"], "group": v["group"]} for k, v in TYPES.items()]


def photo_sections(type_key: str | None) -> set[str]:
    return {p["key"] for p in get(type_key)["parts"]} | {"day"}


# Every key fits the photo section column, and none clashes with the day key.
for _t in TYPES.values():
    for _p in _t["parts"]:
        assert len(_p["key"]) <= 16 and _p["key"] not in RESERVED, _p["key"]


# ---------------------------------------------------------------- cells
# A college's cells and clubs, and the activity types each one's chairperson
# may create. An HOD creates any type for their department; the Principal,
# Dean and college admin create any type for the college.
CELLS: dict[str, tuple[str, tuple[str, ...]]] = {
    "nss": ("NSS unit", ("nss", "extension", "awareness", "celebration")),
    "ncc": ("NCC unit", ("ncc", "extension", "celebration")),
    "sports": ("Sports / physical education", ("sports", "celebration")),
    "cultural": ("Cultural committee", ("cultural", "non_technical", "celebration")),
    "technical": ("Technical clubs and professional chapters (IEEE, CSI, ISTE)",
                  ("technical", "hackathon", "non_technical", "workshop", "seminar", "guest_lecture")),
    "placement": ("Training and placement cell", ("crt", "career_guidance", "industrial_visit", "internship",
                                                   "guest_lecture", "alumni", "workshop")),
    "edc": ("Entrepreneurship / IIC / IPR cell", ("entrepreneurship", "workshop", "seminar", "guest_lecture",
                                                  "hackathon")),
    "research": ("Research and development cell", ("conference", "seminar", "workshop", "fdp", "entrepreneurship")),
    "women": ("Women empowerment cell", ("awareness", "celebration", "guest_lecture")),
    "alumni": ("Alumni association", ("alumni", "guest_lecture")),
    "iqac": ("IQAC (FDPs and quality programmes)", ("fdp", "workshop", "seminar", "awareness")),
    "eco": ("Eco club / green campus", ("extension", "awareness", "celebration")),
}


def cell_types(cells) -> set[str]:
    out: set[str] = set()
    for c in cells or []:
        out |= set(CELLS.get(c, ("", ()))[1])
    return out


def cells_catalogue() -> list[dict]:
    return [{"key": k, "label": v[0], "types": list(v[1])} for k, v in CELLS.items()]
