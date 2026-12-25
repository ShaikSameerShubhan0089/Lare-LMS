# Part 7: LARE Hire

## 7.1 Rules

| ID | Requirement |
|---|---|
| FR-HR-001 | Hire accounts are separate from Learn (FR-SYS-001). Candidates register at `/hire/register`, by walk-in at `/drive/attend`, or are created by staff. |
| FR-HR-002 | A drive moves **draft → open → closed**. It opens only with at least one round: "Add at least one round before opening"; it must keep at least one round: "A drive must keep at least one round." |
| FR-HR-003 | Walk-in registration registers for the drive that is open now: "No drive is open for registration right now." |
| FR-HR-004 | A candidate reaches a drive with its Drive Access ID, or by registration to it. A test of another drive is refused: "This assessment is not part of your drive." |
| FR-HR-005 | Recruiters see only drives they own or are assigned to; interviewers only drives they are assigned to. |
| FR-HR-006 | An exam may be taken once: "You have already taken this exam. It cannot be reopened." It runs only inside its window: "Exam window not open yet", "Exam window has closed". |
| FR-HR-007 | Anti-cheat events (tab switches, paste, focus loss, camera if enabled) are recorded as evidence for the recruiter; they do not end the test by themselves. |

## 7.2 Candidate screens

### My Drive · SCR-HR-01 · `/drive`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Registered drives: company, title, venue, reporting time, rounds, status | | | |
| 2 | **Start** | opens `/drive/test/<examId>` | exam window open | |

### Matched Opportunities · SCR-HR-02 · `/drive/opportunities`

Drives matched to the candidate's skill twin (from their drive test results) with a match % and
skill gaps; **My Drives**. Own data only: "You can only view your own opportunities."

### Test · SCR-HR-03 · `/drive/test/<examId>`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Instructions, **Start test** | starts a timed session | window open; not taken before | "Exam window not open yet", "Exam window has closed", "You have already taken this exam. It cannot be reopened." |
| 2 | Sections; MCQ (single, multiple); coding with language select and editor | answer | | |
| 3 | **Run sample tests** | runs the code on samples | | output per test. |
| 4 | **Previous**, **Next section** | moves between sections | | |
| 5 | Timer | auto-submits at zero | | "Exam expired". |
| 6 | **Submit exam** | submits (confirm) | session active | "Exam is not active (submitted or expired)". |
| 7 | **Back to my drives** | | | |

### Walk-in registration · SCR-HR-04 · `/drive/attend` (public)

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | First name, Last name, Email, Phone number, Roll number | form | email not a staff account; phone not used by another candidate | "This email can't be used for drive registration.", "This phone number is already registered." |
| 2 | **Continue to assessment** | registers for the open drive and issues a **Student ID** | a drive is open | "No drive is open for registration right now." |
| 3 | Returning (same email): Phone + **Code from your email** | | phone must match the one on file; then the emailed code; 15-minute lock after too many wrong codes | "This email is already registered with a different phone number. Use the phone number you registered with.", "That code is wrong or has expired…", "Too many code attempts. Wait 15 minutes and try again." |
| 4 | Sign back in: Student ID + Phone (+ emailed code) | | | |
| 5 | Success screen: Student ID, **Continue to assessment** | stores the session | | |
| 6 | Links: privacy notice `/hire/privacy`, sign in `/login` | | | |

### Profile · SCR-HR-05 · `/drive/profile`

Full name, Email (read only), Phone, Branch, CGPA → **Save changes**. Used for eligibility.

## 7.3 Recruiter screens

Who: recruiter, company_admin, super_admin, college_admin.

### Manage Drives · SCR-HR-10 · `/drive/recruiter/drives`

| # | Element | On click / input | Rules | Result |
|---|---|---|---|---|
| 1 | Drives list (company, title, status, counts) | **Open console** | own or assigned | |
| 2 | **New drive**: Company name, Drive title, Venue, Reporting time → **Create drive** / **Cancel** | creates in draft | | |

### Drive console · SCR-HR-11 · `/drive/recruiter/drives/<id>`

View select: **Recruiter** (tabs command, pipeline, candidates, interviews, rounds, evidence,
decisions, analytics, configure), **Hiring Manager** (candidates, evidence, decisions,
analytics, command), **Interviewer** (workspace, candidates, interviews), **Leadership**
(analytics, command, pipeline).

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Command** | overview, alerts and next actions; links "Open full candidate intelligence →" | | |
| 2 | **Pipeline** | stages Registered → … → Selected with counts and health; ineligible count | | |
| 3 | **Candidates**: status **all / applied / shortlisted / in_round / selected / rejected**, scope **This drive / All drives**, candidate detail | | | |
| 4 | **Shortlist candidate**, **Advance a round** | moves a candidate | | |
| 5 | **Interviews**: **Schedule** (Candidate, Round, Date & time, Meeting link; modes tech, human, hr, in person) | | | candidate notified. |
| 6 | Interview: marks → **Save marks**, **Select / Reject** | | only the allocated interviewer rates and decides; once | "Only the allocated interviewer may rate", "Decision already recorded". |
| 7 | **Rounds**: **Add** a round (aptitude, technical, verbal, coding, sql, gd, interview, hr, custom) with exam, cut-off; **Publish round**, **Delete round** | | at least one round kept | "A drive must keep at least one round." |
| 8 | **Export all**, **Export cleared** | Excel | | |
| 9 | **Evidence** | answers, scores, anti-cheat events per candidate | | |
| 10 | **Decisions**: **Advance**, **Hold**, **Reject**; **Backfill from marks**; **Reconcile** | | | |
| 11 | **Analytics**: charts; **Attendees (Excel)**, **Cleared (Excel)** | | | |
| 12 | **Configure**: Role title, CTC, Positions, Required skills, **Add role**; eligibility Minimum CGPA, Max backlogs, Allowed branches, Passing year, Max age, top % by assessment score → **Save criteria**; Selection stages, **Add stage** → **Save pipeline**; Conversion min internship score → **Save PPO config**; competencies **Add competency** → **Save model** | | | "Saved ✓". |
| 13 | Recruiters: **Find** a user, **Assign**, **Remove** | | | |
| 14 | Registration form fields | | required fields when registering | "Missing required fields: …". |
| 15 | Labs and seats | allocate seats | at least one lab; enough seats | "At least one lab with capacity is required", "Not enough seats: N candidates, M seats". |
| 16 | **Results**: **Compile**, **Publish results**, **Offer**, **PPO offer** | | compiled before publish; offers final once accepted | "No compiled results to publish", "Offer already finalized". |
| 17 | Joining status per selected candidate | | known status | "Unknown joining status". |

### Question Bank · SCR-HR-12 · `/drive/recruiter/questions`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Add question**: type **MCQ** or **Coding**, Question stem, options and answer key or tests, topic, difficulty | saves a draft | | |
| 2 | Workflow: review, **Activate** | | allowed transitions; an active question's key cannot change (new version) | "Cannot … a question in '…' state", "Cannot change key of an active question; create a new version". |
| 3 | **Generate** (AI) | drafts questions for review | | |
| 4 | **Template**, import (CSV or JSON) | | | "Unsupported import format (use csv or json…)". |
| 5 | Exam builder: sections, **Add … to this section**, Exam title, Time (min), Pass %, Attach to drive → **Create exam (N questions)** / **Cancel** | | | |

### Drive Access IDs · SCR-HR-13 · `/drive/recruiter/access-codes`

Drive, Label (optional) → **Generate**; per code **Deactivate / Activate**, **Regenerate**;
expired or inactive codes are refused at the gate ("Invalid or inactive access code", "This
access code has expired").
