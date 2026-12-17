# SRS: Workshop and Event Management Module (LARE LMS)

Dec 16, 2026 @LareItCloud

This module runs a college workshop, hackathon or internship end to end inside the LARE LMS: roster upload, student login, team formation, project approval, session attendance, daily progress, submission, evaluation and certificates. It replaces the Google Forms, sheets and scripts used for the AI-Powered Application Development workshop (14 to 19 December 2026).

## 1. Introduction

### 1.1 Purpose

This document specifies the Workshop and Event Management Module (WEM) of the LARE LMS. It is written for the developers, testers and product owner who will build it, and for college coordinators who will review it.

### 1.2 Scope

WEM manages one **event** (a workshop, hackathon, bootcamp or internship) from setup to certificates. It covers: the college roster, student accounts, team formation, project approval, session attendance, daily progress, project submission, evaluation, certificates, internal messaging and reports. Attendance is taken for students only, not for faculty. It reuses the LMS's login, notification, audit and analytics services. The recruitment and assessment drive module is out of scope, but WEM's student records are shared with it.

### 1.3 Problems this module solves

The December 2026 workshop (about 160 students, 40 teams) ran on Google Forms, Sheets and Apps Script. Every requirement below traces back to a problem seen there.

| # | Problem seen in December 2026 | How WEM prevents it | Requirements |
| --- | --- | --- | --- |
| P1 | Roll numbers typed with the letter O, two students with the same roll number, one student entered twice | Students choose themselves from the college roster; roll numbers are never typed | FR-ROS, FR-ONB |
| P2 | 12 of 52 teams registered twice; leaders typed teammates' details | Team created in the app; members accept from their own login; one team per student | FR-TEAM |
| P3 | Separate forms to add a member and edit a team | One team screen, editable until the lock date | FR-TEAM |
| P4 | Students not registered signed the paper attendance sheet | QR or OTP attendance that only enrolled students can mark | FR-ATT |
| P5 | Team leaders marked their own team's attendance | Trainer opens each session; students check in themselves | FR-ATT |
| P6 | 8 teams chose the same project (scam detection) | Project registry with similarity check and mentor approval | FR-PRJ |
| P7 | Charter, tracker and SRS spread across sheets and tabs | One workspace per team | FR-WS |
| P8 | Certificate names in mixed formats; no eligibility check | Certificates generated from the verified roster, with rules | FR-CERT |
| P9 | Every step announced by copying WhatsApp messages | Internal messaging in the LMS, like Slack: event channels, team channels and direct messages | FR-COM |
| P10 | Scripts timed out; access set by hand; one script bug blanked the sheets | Roles in the app; transactions; audit log; no bulk overwrite | FR-ADM, NFR |

### 1.4 Definitions

| Term | Meaning |
| --- | --- |
| Event | One workshop, hackathon, bootcamp or internship, with dates, sessions and rules |
| Roster | The college's official list of eligible students for an event (roll number, name, branch, year, section) |
| Session | One teaching or working slot in an event, for example Day 2 M-S1 |
| Team | 3 to 5 students of one event, with one Team Leader |
| Lock date | The time after which teams and projects can be changed only by an admin |
| MVP | Minimum Viable Product: the first release that can run a real event |
| DPDP Act | India's Digital Personal Data Protection Act, 2023 |

## 2. Users and roles

Roles are given per event, so a faculty member can be a mentor in one event and a judge in another. A user can hold more than one role.

| Role | Who | Can do |
| --- | --- | --- |
| Super Admin | LARE staff | Everything, across all colleges and events |
| Event Admin | LARE coordinator for the event | Create and configure the event, upload the roster, assign roles, override teams and attendance, publish results and certificates |
| HOD | Head of the department (college) | Read-only view of every event of their department: registrations, teams, attendance, projects, marks; approve the roster and the final certificate list; download reports. Cannot change marks or attendance |
| Event Coordinator (Faculty) | Faculty member the college puts in charge of the event | Day-to-day college side of the event: view all students and teams, approve "I am not listed" requests, mark or correct attendance with a reason, follow up teams with pending work, send announcements to students, view projects and submissions. Cannot change marks |
| Trainer | Person teaching the sessions | Open and close sessions, show the attendance QR, mark attendance by hand, post announcements |
| Mentor | Faculty or LARE mentor | Approve or return projects of assigned teams, comment on progress, mark charter complete |
| Judge | Evaluator on the final day | Score assigned teams with the rubric; sees only assigned teams |
| Team Leader | Student who created the team | Invite and remove members until the lock date, submit the project, update the tracker, submit the final work |
| Student | Enrolled student | Claim their roster entry, join or create a team, check in to sessions, see their attendance, take the quiz, download their certificate |

**Access rules**

- A student sees only their own team's workspace, and the public parts of the event (schedule, announcements, leaderboard when published).
- A mentor sees only assigned teams; a judge sees only assigned teams during the judging window.
- Every change by an admin to a team, attendance or marks needs a reason and is written to the audit log.

### 2.1 HOD and Event Coordinator login

HODs and Event Coordinators have their own staff login, separate from student login.

1. The Event Admin (or Super Admin) adds the HOD and faculty of a college once, with name, college email, department and designation, and marks who is HOD.
2. Each staff member gets an invite email and signs in with Google using their college email, or with email and OTP. No student-style roster claim is needed.
3. For each event, the Event Admin assigns one or more Event Coordinators. The HOD of the event's department gets access to it automatically.
4. After login, staff see a **staff dashboard** listing only the events they are assigned to.

| Dashboard | Shows |
| --- | --- |
| HOD dashboard | All department events with registered vs roster, teams formed, projects approved, attendance per session, students below the attendance minimum, submissions, results, certificate status; buttons to approve the roster and the certificate list; report downloads |
| Event Coordinator dashboard | Today's sessions and live attendance, students not yet registered or not in a team, "I am not listed" requests, teams with no project or no tracker update, pending submissions, announcement box |

## 3. Event lifecycle

An event moves through these states in order. Each state opens some actions and closes others; an Event Admin moves the event forward, or the system does it at the configured time.

1. **Draft:** admin creates the event, sessions, rules and rubric; uploads the roster; assigns trainers, mentors and judges.
2. **Registration open:** students get the invite link, sign in and claim their roster entry; teams form and members accept invites.
3. **Teams locked:** at the team lock date, teams freeze; students still without a team are listed for the admin to place.
4. **Projects open:** each team submits its project; the system flags similar projects; mentors approve or return them.
5. **In progress:** sessions run with QR attendance; teams update their charter and daily tracker; mentors comment.
6. **Submission open:** teams submit the GitHub link, demo URL, video and README before the deadline.
7. **Judging:** quiz is taken; judges score assigned teams; marks are moderated by the admin.
8. **Results published:** leaderboard and each team's marks become visible.
9. **Closed:** certificates are generated for eligible students and emailed; reports are available; the event becomes read-only.

| State | Students can | Team Leaders can | Mentors / judges can |
| --- | --- | --- | --- |
| Draft | Nothing | Nothing | View assignments |
| Registration open | Claim roster entry, create or join a team | Invite or remove members | View teams |
| Teams locked | View their team | View team | View teams |
| Projects open | View project | Submit or edit project | Approve or return projects |
| In progress | Check in, view attendance | Update charter and tracker | Comment, mark charter complete |
| Submission open | View submission | Submit final work | Comment |
| Judging | Take quiz | Nothing new | Judges score teams |
| Results published | View marks | View marks | View all marks |
| Closed | Download certificate | Download certificate | View reports |

## 4. Functional requirements

Priority: **Must** = in the MVP; **Should** = phase 2; **Could** = phase 3.

### 4.1 Event setup (FR-EVT)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-EVT-1 | Admin creates an event with name, type (workshop, hackathon, bootcamp, internship), college, branches, start and end dates, venue and description. | Must |
| FR-EVT-2 | Admin defines sessions (day, name such as M-S1, start and end time, trainer). Sessions can be copied from a template (for example 6 days x 4 sessions). | Must |
| FR-EVT-3 | Admin sets rules: team size (default 3 to 5), registration close, team lock date, project lock date, submission deadline, minimum attendance for a certificate (default 75%). | Must |
| FR-EVT-4 | Admin defines the evaluation rubric (criteria and maximum marks; default Quiz 20, Working app 30, AI quality 20, Team process 10, Demo 20). | Must |
| FR-EVT-5 | Admin can clone a past event, keeping sessions, rules and rubric but not students. | Should |
| FR-EVT-6 | Event has a public page with schedule, rules and announcements, and a single invite link. | Must |

### 4.2 Roster (FR-ROS)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-ROS-1 | Admin uploads the roster as CSV or Excel (roll number, full name as on ID card, branch, year, section, college email, phone). Email and phone are required for every student; colleges provide them, so the OTP claim works. | Must |
| FR-ROS-2 | On upload the system rejects duplicate roll numbers, normalises roll numbers (capital letters, no spaces, letter O in a digit position flagged) and shows a preview with errors before saving. | Must |
| FR-ROS-3 | The HOD approves the roster; only an approved roster can be used. | Should |
| FR-ROS-4 | Admin can add, edit or deactivate a roster entry with a reason; the change is audited. | Must |
| FR-ROS-5 | Roster entries are shared across events, so a student's identity is entered once per college. | Should |

### 4.3 Student onboarding (FR-ONB)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-ONB-1 | A student opens the invite link and signs in with Google or with email and OTP. | Must |
| FR-ONB-2 | The student claims their roster entry by entering their roll number and confirming with an OTP sent to the roster email or phone. A roster entry can be claimed by one account only. | Must |
| FR-ONB-3 | A student not found in the roster can send an "I am not listed" request with roll number and proof; the admin approves or rejects it. | Must |
| FR-ONB-4 | Students confirm the spelling of their name for the certificate; a correction request goes to the admin. | Must |
| FR-ONB-5 | Students give consent for use of their data for the event (DPDP), shown once per event. | Must |

### 4.4 Teams (FR-TEAM)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-TEAM-1 | A student without a team creates a team and becomes its Team Leader. The system gives the next team code (T-01, T-02 ...). | Must |
| FR-TEAM-2 | The leader invites members by searching the roster (name or roll number) or by sharing a join code. A member joins only after accepting from their own account. | Must |
| FR-TEAM-3 | A student can be in only one team per event; the system blocks a second invite or join. | Must |
| FR-TEAM-4 | The system shows the team size against the rules and blocks locking a team below the minimum. | Must |
| FR-TEAM-5 | Until the lock date the leader can remove members and transfer leadership; members can leave. | Must |
| FR-TEAM-6 | After the lock date only an admin can move a student, merge two teams or split a team, with a reason; attendance and marks stay with each student. | Must |
| FR-TEAM-7 | At the lock date the system lists students with no team and teams below the minimum, and can suggest placements. | Should |
| FR-TEAM-8 | Members set their roles (Team Lead, AI/Prompt Engineer, Backend and Database, Frontend and Documentation, Testing). | Must |

### 4.5 Projects (FR-PRJ)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-PRJ-1 | The leader submits the project: title, area, problem statement, target users, what the AI does, documents or data used, one AI action (tool), main features with the MVP marked. | Must |
| FR-PRJ-2 | On submit, the system shows projects of other teams in the same event that are similar (title and description similarity above a set level) and asks the team to confirm or change. | Must |
| FR-PRJ-3 | The admin can set a limit on teams per project idea (for example 2), and the system enforces it. | Should |
| FR-PRJ-4 | The assigned mentor approves the project or returns it with a comment; the team can resubmit until the project lock date. | Must |
| FR-PRJ-5 | The admin sees a project board grouped by area and similarity, with teams that have not submitted. | Must |
| FR-PRJ-6 | An AI assistant suggests different focuses when projects are too similar (for example scam detection split into SMS, job offers, UPI fraud). | Could |

### 4.6 Sessions and attendance (FR-ATT)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-ATT-1 | The trainer opens a session; the system shows a QR code that changes every 30 seconds, plus a 6-digit code. | Must |
| FR-ATT-2 | A student checks in by scanning the QR or entering the code from their own logged-in account while the session is open. Only enrolled students of that event can check in. | Must |
| FR-ATT-3 | Check-in is accepted only within the session's time window; optional location check (within a set distance of the venue). | Must |
| FR-ATT-4 | The trainer sees a live count and list of present and absent students, by team. | Must |
| FR-ATT-5 | The trainer or admin can mark a student present or absent by hand, with a reason. | Must |
| FR-ATT-6 | A student can raise a correction request for a session within 24 hours; the trainer approves or rejects it. | Should |
| FR-ATT-7 | The system works out each student's and team's attendance percentage and flags students below the certificate minimum. | Must |
| FR-ATT-8 | Attendance can be imported from CSV for a session held offline. | Should |

### 4.7 Team workspace (FR-WS)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-WS-1 | Each team has a workspace showing members, roles, project, charter, tracker, submissions and mentor comments. | Must |
| FR-WS-2 | The team charter (roles, problem, users, features, tools, expected output, GitHub link) is edited in the workspace; the mentor marks it complete. | Must |
| FR-WS-3 | A daily tracker per team: for each day, status (Not started, In progress, Done, Blocked), work done, next step and blockers. | Must |
| FR-WS-4 | The team uploads documents (SRS, design, test cases) to the workspace. | Should |
| FR-WS-5 | The workspace links the team's GitHub repository and shows the last commit date. | Could |

### 4.8 Submission (FR-SUB)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-SUB-1 | The leader submits the final work: GitHub repository URL, live demo URL, demo video URL (up to 3 minutes), README and slides. | Must |
| FR-SUB-2 | The system checks that the URLs open and the GitHub repository is public, and warns if not. | Should |
| FR-SUB-3 | Submissions close at the deadline; the admin can reopen for a team with a reason. | Must |
| FR-SUB-4 | Each submission is versioned; judges see the last version before the deadline. | Must |

### 4.9 Evaluation (FR-EVAL)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-EVAL-1 | Individual quiz for the event (multiple-choice question bank, timed, randomised order), using the LMS assessment service. | Should |
| FR-EVAL-2 | The admin assigns teams to judges; each judge scores each criterion of the rubric with a comment. | Must |
| FR-EVAL-3 | Marks from more than one judge are averaged; the admin can moderate with a reason. | Must |
| FR-EVAL-4 | Team process marks can be filled automatically from charter completion and daily tracker updates. | Should |
| FR-EVAL-5 | The leaderboard is published by the admin, not automatically. | Must |

### 4.10 Certificates (FR-CERT)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-CERT-1 | A student is eligible when attendance is at or above the minimum, their team submitted, and they are not marked absent from the demo. | Must |
| FR-CERT-2 | Certificates are PDFs from a template with name (from the confirmed roster), roll number, event, dates, college and a unique certificate ID. Certificates carry the signatures of the LARE company directors, uploaded once as images by the Super Admin and applied to every certificate. | Must |
| FR-CERT-3 | Each certificate has a QR code and public page to verify it. | Must |
| FR-CERT-4 | Separate templates for participation, winners and special mentions. | Should |
| FR-CERT-5 | Certificates are emailed and downloadable from the student's account; bulk download as ZIP for the admin. | Must |

### 4.11 Communication (FR-COM)

All communication happens inside the LMS, like Slack. There is no WhatsApp or SMS messaging; email is used only for system messages (invites, OTP, certificates).

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-COM-1 | Each event has an **#announcements** channel: only the Event Admin, Event Coordinator and trainers can post; every enrolled student and staff member is a read-only member. | Must |
| FR-COM-2 | Each event has a **#general** channel for questions, where students and staff can post. | Must |
| FR-COM-3 | Each team gets a private **team channel** with its members, assigned mentor and the Event Coordinator. | Must |
| FR-COM-4 | **Direct messages** between a student and staff (trainer, mentor, coordinator); student-to-student direct messages can be turned off per event. | Must |
| FR-COM-5 | Messages support text, links, files (up to 10 MB), @mentions (a person, @team or @all in announcements) and threaded replies. | Must |
| FR-COM-6 | Targeted announcements to a saved group, such as "teams with no project" or "students below 75% attendance"; each recipient gets it as a direct message from the event. | Must |
| FR-COM-7 | Unread counts and in-app notifications (bell icon, browser push when allowed); a read receipt on announcements shows how many have seen it. | Must |
| FR-COM-8 | Automatic reminders before deadlines, posted by the system to students or teams with the task still pending. | Should |
| FR-COM-9 | Message templates with the sender's signature; pinned messages in each channel; search across channels the user can see. | Should |
| FR-COM-10 | Admins can hide a message that breaks the rules; the hidden message stays in the audit log. | Must |

### 4.12 Reports and administration (FR-ADM)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-ADM-1 | Dashboard: registered vs roster, teams formed, projects approved, attendance by session, submissions, results. | Must |
| FR-ADM-2 | Exports to Excel and PDF: roster, teams, attendance, project list, marks, certificate list. | Must |
| FR-ADM-3 | Every create, update and delete on rosters, teams, attendance, marks and certificates is written to the audit log (who, when, what, before, after, reason). | Must |
| FR-ADM-4 | Any change of 10 or more records at once needs a confirmation that shows how many records change; bulk deletes can be undone for 7 days. | Must |
| FR-ADM-5 | The HOD and Event Coordinator get a final report PDF (attendance summary, projects, results, photos). | Should |

### 4.13 Staff accounts (FR-STF)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-STF-1 | Admin adds college staff (name, college email, phone, department, designation, HOD yes or no) one by one or by CSV upload. | Must |
| FR-STF-2 | Staff receive an invite email and sign in with Google (college email) or email OTP; a staff account is linked to one college. | Must |
| FR-STF-3 | Admin assigns Event Coordinators to an event; the HOD of the event's department gets read access automatically. | Must |
| FR-STF-4 | HOD dashboard and Event Coordinator dashboard as described in section 2.1. | Must |
| FR-STF-5 | HOD approves the roster and the final certificate list; certificates cannot be issued before the HOD approves. | Must |
| FR-STF-6 | Event Coordinator approves or rejects "I am not listed" requests and corrects attendance with a reason; every action is in the audit log. | Must |
| FR-STF-7 | Admin can deactivate a staff account (for example when faculty leave); their past actions stay in the audit log. | Must |

## 5. Business rules

Defaults are those of the December 2026 workshop; each is a setting per event.

| ID | Rule | Default |
| --- | --- | --- |
| BR-1 | A roll number is unique per college; it is the student's identity in every event. | Always |
| BR-2 | Roll numbers are stored in capitals without spaces. A letter O between digits is flagged at roster upload, never changed silently. | Always |
| BR-3 | Team size | 3 to 5 members |
| BR-4 | One student, one team per event. | Always |
| BR-5 | Team codes are given in order (T-01, T-02 ...) and never reused or renumbered, even if a team is dissolved. | Always |
| BR-6 | Teams and members can change until the team lock date; after it only an admin can, with a reason. | Lock at end of Day 1 |
| BR-7 | Projects can change until the project lock date; a returned project can be resubmitted. | Lock at end of Day 2 |
| BR-8 | Maximum teams per project idea (if set). | Not set |
| BR-9 | Attendance check-in is open from the session start to 15 minutes after it; after that the student is marked absent unless the trainer marks them present. | 15 minutes |
| BR-10 | Attendance percentage = sessions present ÷ sessions held (sessions cancelled by the admin are not counted). | Always |
| BR-11 | Certificate eligibility: attendance at or above the minimum, team submitted, and present on the demo day. | 75% |
| BR-12 | Final marks = sum of rubric criteria; judge marks averaged; quiz marks are individual, the rest are team marks. | Quiz 20, App 30, AI 20, Process 10, Demo 20 |
| BR-13 | Name on the certificate = the name the student confirmed, approved by the admin if changed from the roster. | Always |
| BR-14 | Only public or sample data may be used in projects; the project form asks the team to confirm this. | Always |

## 6. Data model

Tables in Supabase PostgreSQL. All tables have `id` (UUID primary key), `created_at`, `updated_at`; tables marked \* also have `deleted_at` for soft delete. PK = primary key, FK = foreign key.

| Table | Key columns | Relations and constraints |
| --- | --- | --- |
| colleges | name, code, city |  |
| students\* | college\_id, roll\_no, full\_name, branch, year, section, email, phone, user\_id | FK college; UNIQUE (college\_id, roll\_no); user\_id UNIQUE when set |
| users | name, email, auth\_provider | Shared with the LMS login service |
| events\* | college\_id, name, type, start\_date, end\_date, venue, state, rules (JSON: team size, lock dates, minimum attendance) | FK college |
| event\_roles | event\_id, user\_id, role (admin, hod, event\_coordinator, trainer, mentor, judge) | UNIQUE (event\_id, user\_id, role) |
| enrollments | event\_id, student\_id, status (invited, claimed, active, removed), name\_confirmed, consent\_at | UNIQUE (event\_id, student\_id) |
| sessions | event\_id, day\_no, code (M-S1 ...), starts\_at, ends\_at, trainer\_id, status (planned, open, closed, cancelled) | FK event |
| attendance | session\_id, student\_id, status (present, absent), method (qr, code, manual, import), marked\_by, marked\_at, reason | UNIQUE (session\_id, student\_id) |
| teams\* | event\_id, code, leader\_student\_id, status (forming, locked, dissolved) | UNIQUE (event\_id, code) |
| team\_members | team\_id, event\_id, student\_id, role, joined\_at, left\_at | UNIQUE (event\_id, student\_id) where left\_at is null, so one active team per student |
| team\_invites | team\_id, student\_id, status (pending, accepted, declined, cancelled), join\_code |  |
| projects | team\_id, title, area, problem, target\_users, ai\_does, data\_used, ai\_tool, features, status (draft, submitted, approved, returned), mentor\_id, mentor\_comment | One current project per team; earlier versions in project\_versions |
| project\_versions | project\_id, version\_no, snapshot (JSON) |  |
| charters | team\_id, roles, expected\_output, github\_url, status (incomplete, complete) |  |
| tracker\_entries | team\_id, day\_no, status, work\_done, next\_step, blockers, updated\_by | UNIQUE (team\_id, day\_no) |
| submissions | team\_id, version\_no, github\_url, demo\_url, video\_url, readme\_url, slides\_url, submitted\_at |  |
| rubric\_criteria | event\_id, name, max\_marks, scope (team, individual), sort\_order |  |
| judge\_assignments | event\_id, judge\_user\_id, team\_id |  |
| scores | criterion\_id, team\_id, student\_id (for individual), judge\_user\_id, marks, comment | marks between 0 and max\_marks |
| certificates | event\_id, student\_id, type (participation, winner, special), certificate\_no, pdf\_url, issued\_at, revoked\_at | UNIQUE certificate\_no |
| announcements | Replaced by the messaging tables listed below this table |  |
| audit\_log | actor\_user\_id, entity, entity\_id, action, before (JSON), after (JSON), reason, at | Insert only; never updated or deleted |

Staff accounts use one more table, **college\_staff**: user\_id, college\_id, full\_name, college\_email, phone, department, designation, is\_hod, status (invited, active, deactivated); UNIQUE (college\_id, college\_email). An HOD's access to department events comes from `is_hod` and `department`; Event Coordinators get an `event_roles` row per event.

Internal messaging uses four tables: **channels** (event\_id, team\_id, type: announcements, general, team, direct; name), **channel\_members** (channel\_id, user\_id, can\_post, last\_read\_at; UNIQUE (channel\_id, user\_id)), **messages** (channel\_id, sender\_user\_id, body, parent\_message\_id for threads, attachments JSON, hidden\_at, created\_at) and **message\_reads** (message\_id, user\_id, read\_at) for announcement read receipts.

The unique constraints on `students (college_id, roll_no)`, `enrollments`, `attendance` and `team_members` enforce in the database the rules that caused most of the December 2026 problems.

## 7. Services and API

WEM follows the LARE LMS architecture: React + Vite + Tailwind frontend, Python Flask microservices, Supabase PostgreSQL, JWT authentication, deployed without Docker. It adds one service and reuses the shared ones.

| Service | New or reused | Responsibility in WEM |
| --- | --- | --- |
| Auth service | Reused | Google and OTP sign-in, JWT tokens, roles per event |
| Event service | **New** | Events, roster, enrollments, sessions, teams, projects, charters, tracker, submissions |
| Attendance service | **New** (part of Event service in the MVP) | Rotating QR codes, check-in, manual marks, percentages |
| Assessment service | Reused | Event quiz |
| Evaluation service | Reused (result service) | Rubric scores, moderation, leaderboard |
| Certificate service | **New** | PDF generation from templates, verification page |
| Notification service | Reused | In-app notifications and system emails (invites, OTP, certificates); no WhatsApp or SMS |
| Audit service | Reused | Audit log |
| Analytics service | Reused | Dashboards and exports |

### 7.1 Main endpoints

All endpoints are under `/api/v1`, need a JWT, and check the caller's role in the event.

| Method | Path | Purpose | Role |
| --- | --- | --- | --- |
| POST | /events | Create an event | Admin |
| PATCH | /events/{id} | Update details, rules or state | Admin |
| POST | /events/{id}/sessions | Create sessions (single or from template) | Admin |
| POST | /events/{id}/roster/preview | Upload CSV or Excel; returns rows with errors, saves nothing | Admin |
| POST | /events/{id}/roster/commit | Save a previewed roster | Admin |
| POST | /events/{id}/enroll/claim | Claim a roster entry by roll number and OTP | Student |
| POST | /events/{id}/teams | Create a team (caller becomes leader) | Student |
| POST | /teams/{id}/invites | Invite a student or get a join code | Team Leader |
| POST | /invites/{id}/accept | Accept an invite | Student |
| DELETE | /teams/{id}/members/{studentId} | Remove a member or leave | Team Leader, student, admin |
| POST | /teams/{id}/move | Move, merge or split (with reason) | Admin |
| PUT | /teams/{id}/project | Submit or update the project; returns similar projects | Team Leader |
| POST | /projects/{id}/review | Approve or return with comment | Mentor |
| POST | /sessions/{id}/open | Open a session; returns QR token stream | Trainer |
| POST | /sessions/{id}/checkin | Check in with QR token or code | Student |
| PUT | /sessions/{id}/attendance/{studentId} | Mark by hand with reason | Trainer, admin |
| PUT | /teams/{id}/charter | Update the charter | Team Leader |
| PUT | /teams/{id}/tracker/{day} | Update the day's tracker | Team members |
| POST | /teams/{id}/submissions | Submit final work | Team Leader |
| POST | /teams/{id}/scores | Score rubric criteria | Judge |
| POST | /events/{id}/results/publish | Publish leaderboard | Admin |
| POST | /events/{id}/certificates/generate | Generate certificates for eligible students | Admin |
| GET | /certificates/{no}/verify | Public verification page | Public |
| POST | /events/{id}/announcements | Post to the event's #announcements channel, or to a saved group | Admin, trainer |
| GET | /events/{id}/reports/{type} | Export roster, teams, attendance, projects, marks, certificates | Admin, HOD, Event Coordinator |

Errors return a JSON body with `code` and `message`; for example `409 TEAM_FULL`, `409 ALREADY_IN_TEAM`, `409 ROLL_ALREADY_CLAIMED`, `410 SESSION_CLOSED`, `403 NOT_TEAM_LEADER`.

**Staff endpoints**

| Method | Path | Purpose | Role |
| --- | --- | --- | --- |
| POST | /colleges/{id}/staff | Add staff one by one or by CSV; sends invites | Admin |
| PATCH | /staff/{id} | Update or deactivate a staff account | Admin |
| POST | /events/{id}/coordinators | Assign Event Coordinators | Admin |
| GET | /staff/me/events | Events the signed-in staff member can see | HOD, Event Coordinator |
| GET | /events/{id}/dashboard/hod | HOD dashboard data | HOD |
| GET | /events/{id}/dashboard/coordinator | Event Coordinator dashboard data | Event Coordinator |
| POST | /events/{id}/roster/approve | Approve the roster | HOD |
| POST | /events/{id}/certificates/approve | Approve the certificate list | HOD |
| POST | /enrollment-requests/{id}/decision | Approve or reject an "I am not listed" request | Event Coordinator, admin |

**Messaging endpoints** (with a WebSocket connection for live messages and unread counts)

| Method | Path | Purpose | Role |
| --- | --- | --- | --- |
| GET | /me/channels | Channels the user belongs to, with unread counts | All signed-in users |
| GET | /channels/{id}/messages | Messages, newest first, with paging | Channel members |
| POST | /channels/{id}/messages | Post a message or a threaded reply | Members who can post |
| POST | /dm | Start a direct message | Allowed by event settings |
| POST | /messages/{id}/read | Mark as read | Channel members |
| POST | /messages/{id}/hide | Hide a message with a reason | Admin, Event Coordinator |

## 8. Non-functional requirements

| ID | Area | Requirement |
| --- | --- | --- |
| NFR-1 | Performance | 300 students checking in to one session within 2 minutes; each check-in answered in under 1 second (95th percentile). |
| NFR-2 | Performance | Pages load in under 2 seconds on a 4G phone; roster upload of 1,000 rows previews in under 10 seconds. |
| NFR-3 | Scale | One college: up to 20 events a year, 1,000 students per event, 200 teams per event. |
| NFR-4 | Availability | 99.5% during event days (8 AM to 8 PM); planned maintenance only outside event days. |
| NFR-5 | Reliability | Every write that changes several records (team move, merge, roster commit, certificate generation) runs in one database transaction: all or nothing. |
| NFR-6 | Reliability | No action can clear a whole roster, team list or attendance sheet; bulk changes need confirmation (FR-ADM-4). Daily database backups kept 30 days. |
| NFR-7 | Fallback | If the internet fails in the hall, the trainer marks attendance by hand on the trainer screen offline, and it syncs when back online; CSV import as a last resort. |
| NFR-8 | Security | JWT access tokens expire in 1 hour; role checked on every request; Supabase row-level security so a student can read only their own team's rows. |
| NFR-9 | Security | QR tokens are signed and expire in 30 seconds; a check-in from a second device for the same student in the same session is flagged. |
| NFR-10 | Security | Rate limits on OTP (5 per hour per student) and check-in endpoints; all traffic over HTTPS. |
| NFR-11 | Privacy (DPDP Act 2023) | Collect only what an event needs; record consent per event; phone numbers and emails visible only to admins and the student; students can download their data; data deleted or anonymised 3 years after an event unless the college asks to keep it. |
| NFR-12 | Privacy | Certificate verification page shows only name, event, dates and certificate number. |
| NFR-13 | Usability | Mobile first: students do everything from a phone. English interface; Telugu option for announcements. |
| NFR-14 | Usability | Accessibility to WCAG 2.1 AA (contrast, keyboard use, screen reader labels). |
| NFR-15 | Auditability | Audit log entries cannot be edited or deleted, and are kept 5 years. |
| NFR-16 | Maintainability | API documented in OpenAPI; at least 70% unit test coverage on the Event and Attendance services. |
| NFR-17 | Deployment | No Docker: services run as separate Python processes behind a reverse proxy, as in the rest of the LMS. |

## 9. Release plan and acceptance criteria

Build in three phases. The MVP is enough to run the next workshop without Google Forms; run it alongside a paper attendance backup the first time.

| Phase | Includes | Done when |
| --- | --- | --- |
| MVP | All **Must** requirements: event setup, roster, onboarding, HOD and Event Coordinator logins, teams, projects with similarity check, QR attendance, workspace with charter and tracker, submission, judge scoring, certificates signed by the directors, internal messaging (channels, team channels, direct messages, announcements), dashboards, exports, audit log | One real event runs end to end in the LMS |
| Phase 2 | All **Should** requirements: roster approval flow, event cloning, deadline reminders, message templates and search, attendance corrections and import, quiz, automatic process marks, final report | Two events run with no manual spreadsheet work |
| Phase 3 | All **Could** requirements: AI project suggestions, GitHub activity | Agreed with the product owner |

### 9.1 Acceptance criteria for the MVP

Each test is run on a staging copy with a roster of 200 students.

- [ ] Uploading a roster with a duplicate roll number or a letter O in a roll number shows the row as an error and saves nothing until fixed.
- [ ] A student not in the roster cannot claim an entry; a roster entry already claimed cannot be claimed by a second account.
- [ ] A student in one team cannot accept an invite to another team or create a second team.
- [ ] A team below 3 members cannot be locked; a sixth member cannot join a team of 5.
- [ ] After the team lock date a Team Leader cannot add or remove members; an admin can, and the change appears in the audit log with a reason.
- [ ] Submitting a project with the same title as another team shows that team's project before saving.
- [ ] A student who is not enrolled cannot check in; a QR code older than 30 seconds is rejected; check-in after the window is rejected.
- [ ] 300 simulated check-ins in 2 minutes all succeed in under 1 second each.
- [ ] Moving a student to another team keeps all their attendance marks.
- [ ] Certificates are generated only for students who meet the rules, with the confirmed name, and each verifies on its public page.
- [ ] A bulk action that would change 10 or more records asks for confirmation and can be undone.
- [ ] Exports of roster, teams, attendance and marks match the screens.

### 9.2 Decisions

- **Roster:** colleges give the roster with each student's email and phone, so the OTP claim works.
- **Messaging:** only internal messaging inside the LMS, like Slack. No WhatsApp or SMS.
- **Faculty attendance:** not tracked. Attendance is for students only.
- **Certificate signatures:** the LARE company directors sign all certificates.
