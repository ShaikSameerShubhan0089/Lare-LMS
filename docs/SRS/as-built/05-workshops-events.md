# Part 5: Workshops & Events

## 5.1 Concepts and rules

### 5.1.1 Activity types

Workshop, Bootcamp, SDP (skill development), CRT (campus recruitment training), FDP (faculty
development), Internship, Seminar, Guest lecture / expert talk, Career guidance / competitive
exams, Entrepreneurship / IPR / research talk, Alumni interaction, Conference, Industrial / field
visit, Hackathon, Technical event / symposium, Cultural programme / fest, Sports and games, NSS
activity / special camp, NCC activity / camp, Outreach / social service, National / international
day. Each cell may create only the types that belong to it.

### 5.1.2 Who creates an activity

| ID | Requirement |
|---|---|
| FR-EV-001 | super_admin, company_admin and outreach staff (at outreach colleges) shall create any type at any allowed college, with no approval; created as "LARE". |
| FR-EV-002 | The Principal or Dean shall create any type at their own college with no approval; created as "College". |
| FR-EV-003 | A HOD shall create activities only for their own department(s), which then need approval. Departments outside their own are refused: "An HOD creates activities for their own department only". If no branch is given, their departments are used. |
| FR-EV-004 | A cell chairperson shall create only their cell's types, which need approval. Other types: "Your cell cannot create this type of activity". |
| FR-EV-005 | Anyone else: "Only the Principal, Dean, an HOD or a cell chairperson creates activities". Another college: "You can create activities only for your own college". |
| FR-EV-006 | The create form shall offer only the colleges and types the user may use (from `/me/creatable`). |

### 5.1.3 Approval

| ID | Requirement |
|---|---|
| FR-EV-010 | An activity that needs approval shall show "waiting for approval" and shall not leave Draft: "The Principal has to approve this activity before it starts". |
| FR-EV-011 | The Principal, Dean or college admin shall **Approve** or **Send back** (with a reason). Others: "Only the Principal, Dean or college admin approve activities". |
| FR-EV-012 | A sent-back activity may be edited and resubmitted; only sent-back activities can be resubmitted ("Only an activity that was sent back can be resubmitted"). |

### 5.1.4 Event lifecycle

```
Draft → Registration open → Teams locked → Projects open → In progress
      → Submissions open → Judging → Results published → Closed
```

| ID | Requirement |
|---|---|
| FR-EV-020 | The stage shall move forward one step at a time from Setup. |
| FR-EV-021 | Moving back shall be one step only and needs a reason: "An event can move back only one step at a time", "A reason is required for this change". |
| FR-EV-022 | Registration open needs the roster approved when the event requires roster approval: "The HOD must approve the roster first". |
| FR-EV-023 | Results published only after Judging: "Publish results after judging"; and every team must have marks for every criterion: "Some teams have criteria with no marks". |
| FR-EV-024 | Only a Draft event can be deleted: "Only a Draft event can be deleted; close it instead". |
| FR-EV-025 | A Closed event is read only; messages refuse new posts ("The event is closed and read-only"); the invite link refuses joins ("Registration is not open for this event"). |

### 5.1.5 Event roles and tabs

| Tab | admin | event_coordinator | hod / cell_chair | trainer | mentor | judge | industry_mentor | head (Principal, Dean) | iqac |
|---|---|---|---|---|---|---|---|---|---|
| Dashboard | ✓ | ✓ | ✓ | | | | | ✓ | ✓ |
| Setup | ✓ | ✓ | ✓ | | | | | | |
| Roster | ✓ | ✓ | ✓ | ✓ | ✓ | | | | |
| Teams & projects | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | | |
| Guide allocation | ✓ | ✓ | ✓ | | | | | | |
| Project reviews | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | | |
| Showcase | ✓ | ✓ | ✓ | | | | | | |
| Program planner | ✓ | ✓ | ✓ | | | | | | |
| Trainer tools | ✓ | ✓ | | ✓ | | | | | |
| Attendance | ✓ | ✓ | ✓ | ✓ | | | | | |
| Submissions & judging | ✓ | ✓ | ✓ | | ✓ | ✓ | | | |
| Certificates | ✓ | ✓ | ✓ | | | | | | |
| Reports & messages | ✓ | ✓ | ✓ | | | | | | |
| Impact report | ✓ | ✓ | ✓ | | | | | ✓ | ✓ |
| Activity file (IQAC) | ✓ | ✓ | ✓ | ✓ | | | | ✓ | ✓ |

| ID | Requirement |
|---|---|
| FR-EV-030 | The console shall show only the tabs of the viewer's roles, and the server shall refuse the same actions for other roles ("You do not have the role needed for this action"). |
| FR-EV-031 | An event shall always keep at least one Event Admin: "An event needs at least one Event Admin". |

## 5.2 Workshops & events list · SCR-EV-01 · `/wem`

Who: every Learn user. Students see events they are enrolled in; staff see events of their reach.

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Event cards (name, college, type, dates, stage, approval state) | list | | | |
| 2 | **Open** | button | event page `/wem/events/<id>` | | |
| 3 | **Manage** | button | console `/wem/events/<id>/manage` | staff of the event | |
| 4 | **New activity** | button | shows the create form | users who may create (FR-EV-001..005) | |
| 5 | College | select | | creatable colleges; outreach colleges marked "(no MOU)" for platform admins | |
| 6 | Event name | text | | required | |
| 7 | Type | select | | types allowed for the user at that college | |
| 8 | Department, Branches | select / text | | HOD: own department only | "An HOD creates activities for their own department only". |
| 9 | Start date, End date | date | | end not before start | "end_date is before start_date". |
| 10 | Venue, Certificate number prefix, Description | text | | | |
| 11 | **Create activity** | button | creates the event in Draft | | appears in the list; goes to its console. |
| 12 | **Approvals & IQAC files** | button | `/wem/iqac` | head, IQAC | |
| 13 | **College staff / Department staff** | button | `/wem/staff` | principal, dean, college_admin, hod, platform admin | |
| 14 | **Signatures** | button | `/wem/signatures` | super admin | |
| 15 | `?new=<collegeId>` in the address | | opens the create form with that college chosen | | used by the outreach college page. |

## 5.3 Invite link · SCR-EV-02 · `/wem/join/<code>`

Who: anyone, signed in or not. Purpose: join an event.

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Event summary (name, college, dates, venue) | display | | unknown code: "Invite link not valid" | |
| 2 | Roll number + **Send code** | text, button | sends a 6-digit code to the email the roster holds for that roll | roll on the roster, not removed, active; registration open; roster approved if required; at most 5 codes an hour per student | screen shows the masked email ("la***@college.in"); "This roll number is not on the event roster", "Registration is not open for this event", "The roster is waiting for HOD approval", "Too many codes requested; try again in an hour". |
| 3 | Code + **Verify and join** | text, button | checks the code; links the roster entry to the student's account; signs in when signed out | code valid 10 minutes; 5 wrong attempts lock | "Wrong code", "The code has expired; request a new one", "Too many wrong codes; request a new one"; success: event page. |
| 4 | **Back** | button | back to roll number | | |
| 5 | **I am not listed** (self-registration off) | link | request form | | |
| 6 | Request form: Roll number, Full name (as on ID card), Branch, Year, Section, College email, Phone, Note + **Send request** | form | creates an "I am not listed" request | signed in; valid email; roll without letter O; one pending request | "Your request to be added (<roll>) is pending."; "You already have a pending request". |
| 7 | **Register for this event** (self-registration on) | link | registration form | event setting `walkin` on; state not Draft or Closed | |
| 8 | Registration form: Roll number, Full name (as on ID card), Department (from the college's departments), Year (1-6), Section, Email, Mobile number + **Send code** | form | sends a code to the given email | valid email; 10-digit mobile; roll without letter O; if the roll is already on the roster the code goes to the roster email instead; a roll registered with another email is refused; at most 5 codes an hour | "Enter a 10-digit mobile number", "Invalid email", "Letter O where a digit is expected in the roll number", "This roll number is registered with another email; ask the organisers", "This event takes only students on its roster". |
| 9 | Code + **Verify and join** | form | creates the student with phone and an enrollment ("Joined by: Registration form"), signs in | code checks as row 3; removed students refused | "The organisers removed you from this event". |
| 10 | **Sign in**, **Create account** | links | `/learn/login?next=…`, `/learn/register?next=…` | | returns to the invite page after. |

| ID | Requirement |
|---|---|
| FR-EV-040 | A roster entry shall be linked only to a student's own account. A staff session in the same browser shall be ignored on invite pages, so the student gets their own account. |
| FR-EV-041 | If a roll number is linked to an account that is not the account of its roster email, signing in with the code sent to the roster email shall move it to that account and record it in the audit log. |
| FR-EV-042 | A returning student shall sign in by the invite link and code, by "Sign in with a code instead" on the login page, or by email and password after setting one with Forgot password. |

## 5.4 Event page (participant) · SCR-EV-03 · `/wem/events/<id>`

Who: enrolled students and event staff.

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Overview**: Today, Key dates | | | |
| 2 | Data-use consent: **I agree** | records consent for the event | required before teams | "Please accept the data-use consent first". |
| 3 | Name check: Name as on your college ID card, **No, ask for a change** | sends a name correction | name 2+ characters | "Name is too short"; pending until the coordinator decides. |
| 4 | **Check in** | opens `/wem/checkin?s=<session>` | | |
| 5 | **Team**: **Create team** (Team name optional) | creates a team, the student is leader | not already in a team; teams not locked | "You are already in a team for this event", "Teams are locked; only an admin can change them now". |
| 6 | **Join with a team code** + **Join** | joins | code exists; team not full or locked | "No team with that join code", "The team already has N members", "The team is locked". |
| 7 | **Invites for you**: **Accept / Decline** | | invite open | "This invite is no longer open". |
| 8 | **Add members**: search a classmate, **Invite** | leader invites | classmate joined the event and not in a team | "That student has not joined this event yet", "<name> is already in a team". |
| 9 | **Pending invites**: cancel | | | |
| 10 | **Rename** (leader), set member role, transfer leader, leave, **Lock** (leader) | | leader only; transfer before leaving; lock needs min size | "Only the Team Leader can rename the team", "Transfer leadership before leaving the team", "A team needs at least N members (has n)". |
| 11 | **Project & workspace** | see 5.4.1 | | |
| 12 | **Sprint board** | see 5.4.2 | | |
| 13 | **Documents** | see 5.4.3 | | |
| 14 | **Reviews & showcase** | see 5.4.4 | | |
| 15 | **Schedule**: sessions, materials, polls (vote), session feedback | | vote once; rate a session once, after it starts, only if present | "You have already answered this poll", "You can rate a session once it has started", "Only students marked present can rate this session". |
| 16 | **Attendance**: my sessions with status, **Ask for correction** (reason) | | within 24 hours; one request per session | "Corrections can be requested within 24 hours", "You already asked for a correction for this session". |
| 17 | **Pre/post tests**: start, answer, submit | | pre before post; once each; open only when set | "Take the pre-test before the post-test", "You have already taken the pre-test". |
| 18 | **Quiz** | | once; open only when set | "You have already taken the quiz", "The quiz is not open". |
| 19 | **Results**: **My marks**, **Leaderboard** | | after results are published | "Results are not published yet". |
| 20 | **Certificate**: **PDF**, **Verify page** | downloads | own certificate | "Not your certificate". |
| 21 | **Messages**, **Open the manage console** / **Manage** (staff) | | | |

### 5.4.1 Project & workspace

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Add project idea / Edit**: Title, Area, Problem, Who will use it, Features (**Feature** add; mark MVP), Tools, What the AI does, Data used, AI tool or model, Expected output | | projects open; at least one MVP feature; confirm public or sample data only; limit of teams per idea | "Projects are locked for this event", "Mark at least one feature as part of the MVP", "Confirm that only public or sample data is used", "N team(s) already chose this idea (limit L). Choose another focus." |
| 2 | **Submit for review** | | similar projects of other teams flagged | "Other teams have similar projects. Confirm or change yours." |
| 3 | **Ours is different, submit anyway** | submits despite similarity | | |
| 4 | Mentor: **Approve / Return** (comment) | | mentor of the team; comment to return | "Only the team's mentor reviews this project", "Say what to change when returning a project". |
| 5 | **Team charter** + **Save charter**; mentor marks complete | | | "The charter is not filled in yet". |
| 6 | **Daily tracker**: day, Work done, Next step, Blockers + **Save day N** | | team members; day within event days | "Day must be between 1 and N". |
| 7 | **Final submission**: GitHub repository, Demo, Video, README, Slides links | | submissions open; GitHub URL format | "Give the GitHub repository URL, like https://github.com/user/repo". |
| 8 | Documents: upload files | | team members; 20 MB | "Documents must be 20 MB or smaller". |
| 9 | Comments | team and mentor | | |

### 5.4.2 Sprint board

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Sprint**: Sprint name, Goal, Starts, Ends → save; **Start sprint**, **Finish sprint**, **Reopen** | | leader or mentor; end on or after start; one active sprint | "Finish the active sprint before starting another". |
| 2 | Columns **To do / In progress / In review / Done**; **Add** task, move, edit, delete | | owner in the team; at most 500 tasks; delete by creator, leader or mentor | "A team board holds at most 500 tasks". |
| 3 | **My GitHub username**, **Change my GitHub username**, refresh GitHub activity | shows commits | public repository | |

### 5.4.3 Documents (SRS, design, report)

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Document type list, **All documents** | | | |
| 2 | Section editor, **Guidance**, **Save changes / Saved** | | team only; workspace open; not while with the guide; length limit | "This document is with the guide. Wait for the review to edit it again.", "The document is too long". |
| 3 | **Submit for review** | | every section filled | "Fill in every section before submitting". |
| 4 | Guide: **Approve**, **Ask for changes** (note or comments) | | team's guide; a submitted version | "Say what to change: add a note or comments". |
| 5 | **Comment** (open count), **Add comment**, resolve | | team and guide | |
| 6 | Versions: **vN PDF** | | | |
| 7 | **Word**, **PDF** | export | | |
| 8 | Diagrams inserted with a line `[diagram: Title]` | | | |

### 5.4.4 Reviews & showcase

| # | Sub-tab | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Review marks** | marks from review stages | after publish | |
| 2 | **Deployment check**: demo link, **Check now** | checks the live link | http(s); one check a minute | "Wait a minute between checks". |
| 3 | **Code review**: Pull request number, or File name and Code, **Review** | AI code review | repository saved and public | "Save the team's GitHub repository link first", "Pull request not found (the repository must be public)", "Paste a pull request number or some code". |
| 4 | **UML diagrams**: **New diagram** (type, title, Mermaid source) → **Save** | | team and guides; at most 20; unique title; no square brackets; PNG under 1.5 MB | "A team can have at most 20 diagrams", "Another diagram already has this title". |
| 5 | **Showcase**: Summary, Tags, Demo link (https), Video link (https), **Show team members' names publicly** → **Submit to showcase / Update and resubmit** | | project approved; https links | "The project must be approved first", "Links must start with https://". |

## 5.5 Manage console · SCR-EV-04 · `/wem/events/<id>/manage`

Header: event name, college, dates, "you are <roles>", stage badge, **Invite link** (copies
`<site>/wem/join/<code>`), **Messages**. Approval bar when waiting: **Approve**, **Send back**
(head), or resubmit (creator).

### 5.5.1 Dashboard

Counts (enrolled, joined, teams, projects), attendance by session, students below the minimum
attendance, today's sessions, coordinator panel (shown only when it loads for the viewer).

### 5.5.2 Setup

| # | Section / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Event stage**: **Move to <next>**, **Back to <previous>** (reason) | changes state | FR-EV-020..025 | as listed. |
| 2 | **Details and rules**: Name, Start date, End date, Venue, Branches, Quiz assessment ID, Pre-test assessment ID, Post-test assessment ID, Description | | | |
| 3 | Team size minimum and maximum, Minimum attendance %, Check-in window (minutes), Similar-project threshold (0-1), Max teams per idea, Data retention (years), **Keep data past the retention period**, Venue latitude, longitude, Check-in radius (m) | | numbers in range; min ≤ max; attendance 0-100 | "<rule> must be a number", "<rule> is out of range", "Minimum team size is above the maximum", "Minimum attendance must be 0–100". |
| 4 | Key dates: Registration closes, Team lock, Project lock, Submissions open, Submission deadline | | | |
| 5 | Students not on the roster may register themselves with the invite link (walk-in) | checkbox | on by default at outreach colleges | |
| 6 | **Save** | saves details and rules | | |
| 7 | **Sessions**: from a template (Days, slots with Code, Starts, Ends, **Slot**) or one by one (**Add**) | creates sessions | end after start; confirm when many | "Slot X ends before it starts", "This creates N sessions. Confirm to continue." |
| 8 | Session edit, cancel, delete | | a session with attendance can only be cancelled | "This session has attendance; cancel it instead". |
| 9 | **Marking rubric (total N)**: criteria with name, max marks, per team or per student, **Criterion** add | replaces the rubric | Event Admin only; the total shown is the sum of max marks; fixed once any mark exists | "Marks are already entered; the rubric is fixed". |
| 10 | **Event staff**: College staff, Role → add; remove | gives event roles | staff active; at least one admin | "<name> is deactivated", "An event needs at least one Event Admin". |
| 11 | **Run this event again**: New name, New start date → create copy | clones setup, sessions, rubric, staff; no students | own college | "Copy the activity within your own college"; opens the new event. |

### 5.5.3 Roster

| # | Section / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Upload roster**: Choose file (CSV or Excel) | | columns roll number, full name, branch, year, section, email, phone (common header names accepted); 5 MB | "Upload a CSV or Excel file", "File could not be read", "File is larger than 5 MB", "The file has no student rows", "Missing columns: …". |
| 2 | **Preview** | validates every row | email valid; phone 10+ digits; roll without letter O; changes to existing students listed | table: Line, Roll, Name, Branch, Email, Phone, Status (new, update, same), Problems. |
| 3 | **Save N rows** | saves in one transaction | only when no row has errors; event not closed | "N row(s) have errors; nothing was saved", "The event is closed". |
| 4 | **Roster approval**: **Approve roster** | HOD approves | HOD; roster not empty | "Only the HOD approves the roster", "There is no roster to approve". |
| 5 | **"I am not listed" requests (n pending)**: Roll, Name, Branch, Email, Note, Status, **Approve / Reject** | adds or refuses | admin or coordinator; once; roll fixed first | "This request was already decided", "Fix the roll number (letter O) before approving". |
| 6 | **Name corrections (n pending)**: Roll, Current, Requested, **Approve / Reject** | | | |
| 7 | **Students (n)**: search roll or name, status filter **All / Not joined / Joined / Removed** | | | |
| 8 | Table: Roll, Name (inactive badge), Branch, Email, Phone, **Joined by** (CSV import, Registration form, Added by staff, Request approved), Status, Team, Attendance % | | email and phone in full to admin and coordinator, masked to others | |
| 9 | **Add student**: Roll number, Full name, Branch, Year, Section, Email, Phone, Reason → **Save** | | roll unique in the event | "This roll number is already on the roster". |
| 10 | **Edit** → fields + reason → **Save** | | reason required | |
| 11 | **Remove** (reason) | | not in a team | "Move the student out of their team first". |
| 12 | Select rows → **Deactivate / Activate** (reason) | bulk change | confirm; undo within 7 days | "This will change N students. Confirm to continue." |

### 5.5.4 Teams & projects

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Teams (n)**: code, name, leader, members, mentor, project status | | | |
| 2 | **Lock**, unlock, change leader, set mentor, move member, merge, split | admin actions | mentor must hold the Mentor role; sizes respected | "Give that person the Mentor role first", "Together the teams would exceed N members", "Choose some (not all) members of the team to split off". |
| 3 | **Unplaced students (n)**: **Place in <team>** (suggestion) | | student claimed their roster entry | "The student has not claimed their roster entry". |
| 4 | **Projects · n submitted** | list | | |
| 5 | Team detail sub-tabs **Workspace / Sprint board / Documents** | read and guide | | |

### 5.5.5 Guide allocation

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Teams with faculty guide and industry mentor | | admin, coordinator, HOD see; admin or coordinator change | "Only the event admin or coordinator can allocate guides". |
| 2 | Pick a guide / mentor per team | | person holds that event role | "That person is not a faculty guide in this event". |
| 3 | Auto allocate | spreads teams over guides | | |

### 5.5.6 Project reviews

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Review stages: Title, Weight %, Date, rubric criteria; default set | | unique criterion names; at least one; rubric fixed once marked | "Each criterion needs a unique name", "Marks have been entered; the rubric can no longer change". |
| 2 | Per team marks per criterion, Remarks for the team → **Save mark** | | team's guides and the review panel; each mark within max | "Give a mark for <criterion>", "<criterion> is out of N". |

### 5.5.7 Showcase

Queue of showcase entries: approve (publishes to `/showcase`), return. Admin, coordinator or HOD
only: "Only the event admin, coordinator or HOD can review showcase entries".

### 5.5.8 Program planner

| # | Section / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Batches**: names separated by commas, **Save names**, **Save and split students**, **Move students / Hide students** | | at most 20 batches | "At most 20 batches". |
| 2 | **Sessions**: assign batch, trainer, room | | batch exists; trainer holds the role; no clashes before publish | "Add the batch before assigning sessions to it", "That person is not a trainer of this event", "Fix the trainer and room clashes first". |
| 3 | Publish schedule | | sessions exist | "Add sessions before publishing the schedule". |
| 4 | **Material**: link + **Share** | | http(s); 30 per session | "Give a full link that starts with http:// or https://", "A session can have at most 30 materials". |
| 5 | **Quick polls**: question, options, correct option → **Start poll**; close | | 2+ options | "A poll needs at least two options". |
| 6 | **Feedback**, **Trainers**, **Score bands** | | staff only | |

### 5.5.9 Trainer tools

Trainer's own sessions; **Open** one: **QR attendance**, share material, run a poll, read
feedback. Works at phone width. Only the session's trainer or the event admin: "Only this
session's trainer or the event admin can do this".

### 5.5.10 Attendance

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Sessions**: code, time, present count, **View** | | | |
| 2 | Open / close check-in; **QR screen** | opens `/wem/sessions/<sid>/screen` | | |
| 3 | Per student **P** / **A** | marks | student enrolled | "The student is not enrolled in this event". |
| 4 | Bulk mark, import (CSV roll_no, status) | | columns required; rolls on the roster | "Need columns roll_no and status", "N roll number(s) are not on the roster". |
| 5 | **Sync N offline marks** | sends marks saved offline | | |
| 6 | **Correction requests**: **Approve / Reject** | | once | "Already decided". |

**Check-in · SCR-EV-05 · `/wem/checkin`** (student): scan the QR or **Enter the 6-digit code
instead**, **Check in**. Rules: event In progress; session not cancelled; QR not expired; code
right; within the check-in window; location within the radius when set. Messages: "This QR code
has expired; scan the current one", "Wrong or expired code", "Allow location access to check in",
"You are N m from the venue", "The event is not running".

**QR screen · SCR-EV-06 · `/wem/sessions/<sid>/screen`** (staff): full-screen QR that refreshes
every few seconds plus the 6-digit code; **Open check-in now**, **Back**, **Close**.

### 5.5.11 Submissions & judging

| # | Section / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Submissions**: team, links, time; **Reopen** | lets a team resubmit | | |
| 2 | **Judge assignments**: judge per team → **Save** | | judge holds the Judge role; team in the event | "Give that person the Judge role first". |
| 3 | **My teams to judge (n)**: marks per criterion → **Save marks** | | assigned judge; during Judging; within max; per-student criteria need a student; quiz marks automatic | "You are not assigned to judge this team", "Scoring is open only during judging", "<criterion>: at most N marks", "Quiz marks come from the quiz". |
| 4 | Moderation, process marks | | rubric has a process criterion when used | "The rubric has no 'process' criterion". |
| 5 | **Results**: ranks; publish | | FR-EV-023 | |

### 5.5.12 Certificates

| # | Section / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Eligibility · n eligible** | who qualifies (attendance minimum, completion) | | "No student is eligible yet". |
| 2 | **Certificate list (n)** + **Approve list** | HOD approves the list | HOD | "Only the HOD approves the certificate list". |
| 3 | **Generate certificates** | issues numbered PDFs in one transaction; repeat is safe | results published; list approved and unchanged | "Publish the results first", "The HOD must approve the certificate list first", "The list changed after the HOD approved it; ask for approval again". |
| 4 | **Issued (n)**: **PDF**, **Revoke** (reason) | | | verify page shows revoked: "This certificate was revoked". |
| 5 | **Awards**: **Winner / Special**, team or student, **Award**, **Save awards** | award certificates | | |

**Certificate signatures · SCR-EV-07 · `/wem/signatures`** (super admin): Name, Title, Order,
Signature image (PNG or JPEG, size limit) → **Add signature**; remove. "Upload a PNG or JPEG
image", "Image is larger than N KB".

**Verify · SCR-EV-08 · `/wem/verify`, `/wem/verify/<no>`** (public): number → **Check** →
valid with holder and event, revoked, or "No certificate with this number".

### 5.5.13 Reports & messages

| # | Section / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Pre/post test improvement** | per student gain | staff | |
| 2 | **Exports**: **CSV** for Roster, Teams, Attendance, Projects, Marks, Certificates | downloads | | "Unknown report". |
| 3 | **Announcement**: Send to (group), Message, Telugu (optional) → send | posts to the announcements channel and notifies | known group | "Unknown group". |
| 4 | **Message templates**: Name, Text; add, edit, delete | | | |
| 5 | **Photos for the final report**: upload, day, caption, remove | | day required | "Pick the day this photo belongs to". |
| 6 | **Bulk changes (undo within 7 days)**: list, **Undo** | | once; 7 days | "This change was already undone", "Bulk changes can be undone for 7 days only". |
| 7 | **Audit log**: entity filter | last 300 entries | | |

### 5.5.14 Impact report

Attendance, pre/post test gain, projects, feedback and score bands. Staff and heads: "Only event
staff can see the impact report".

### 5.5.15 Activity file (IQAC)

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Template by activity type: Basic details, objectives, resource persons, participants, day-wise report, outcomes, feedback, photos, signatures | edit parts | staff of the event; trainers edit only the day-wise report | "Trainers can edit only the day-wise report", "The file is too long". |
| 2 | Photos with captions (from this event only); posters sent from the studio | | | each caption prints under its own photo. |
| 3 | Letterhead header and footer from the college brand | | | |
| 4 | Download **PDF** / **Word** | builds the file | coordinators, HOD, cell chair, Principal, IQAC | "Only the coordinators, HOD, cell chairperson, Principal and IQAC download the activity file". |
| 5 | **Mark verified / Withdraw verification** | | IQAC coordinator or Principal | "Only the IQAC coordinator or the Principal verify activity files". |

## 5.6 Other Workshops & Events screens

### Approvals & IQAC files · SCR-EV-09 · `/wem/iqac`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Tab **Approvals**: activities waiting (college head only) | | | |
| 2 | **Approve**; **Send back…** → What should they change? → **Send back** / **Cancel** | | reason for send back | "This activity is not waiting for approval". |
| 3 | Tab **Activity files**: From, To, Show (all, verified, not verified) | register of activity files | IQAC, Principal, Dean | "Only the IQAC coordinator, Principal or Dean see the activity register". |
| 4 | Row: open event, verify | | | |

### College staff · SCR-EV-10 · `/wem/staff`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | College select (platform admins), staff list | | | |
| 2 | Add: Full name, College email, Phone, Department, Designation, **Head of department**, **IQAC coordinator**, cells | creates the directory entry and the sign-in account (role hod or faculty) | principal, dean, college_admin; HOD for own department only; department from the college's list; HOD needs a department | "Only the Principal, Dean, college admin or an HOD manage the college staff", "Unknown department 'X'. Use one of: …", "An HOD needs a department". |
| 3 | CSV import: full_name, college_email, phone, department, designation, is_hod, is_iqac, cells (e.g. "nss;sports") | | rows valid | "No staff rows", "Unknown cell: …". |
| 4 | Edit cells → **Save** / **Cancel**; deactivate | | | |
| 5 | College role (outreach colleges only): Staff member / Principal / Dean | | see part 6 | |

### Event Messages · SCR-EV-11 · `/wem/messages`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Event select, channel list (announcements, general, team, direct) with unread counts | | members only | "You are not a member of this channel". |
| 2 | Message box, attach files, **Send** | posts | announcements: staff only; @all only in announcements; files 10 MB; event not closed | "You cannot post in this channel", "@all is only for announcements", "Files must be 10 MB or smaller", "The event is closed and read-only". |
| 3 | Reply in thread | | parent in the channel | |
| 4 | **+ Direct message** | opens a DM | both in the event; not yourself; student-to-student only if allowed | "You cannot message yourself", "Student-to-student messages are turned off for this event". |
| 5 | Pin, hide (staff) | | | "You cannot pin messages here". |
| 6 | Search | | 2+ characters | "Type at least 2 characters". |
| 7 | **Load older** | pages back | | |

### Project Idea Bank · SCR-EV-12 · `/wem/ideas`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Filters: domain, difficulty, source, search | | | |
| 2 | **Add a problem statement**: Title, Problem statement, Domain, Difficulty, Source, From (company or body), Tags, **Visible to all colleges** (platform admins) → **Add idea** / **Cancel** | | staff; 1-2 sentences at least | "Only staff can add ideas", "Describe your idea in a sentence or two". |
| 3 | **Turn into a plan** | AI refines an idea into a project plan | | |
| 4 | Adopt for my team | fills the team's project | | |

### Poster Studio · SCR-EV-13 · `/wem/studio`; Editor · SCR-EV-14 · `/wem/studio/posters/<id>`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Tab **Posters**: **New poster** → Activity, Size, Describe the poster, Style hint → AI design → **Use this design / Open in editor**; **Clear the canvas / Create blank poster** | | LARE and this college's staff | "The design studio is for LARE and this college's staff". |
| 2 | Poster card: open, copy | | | |
| 3 | Tab **Photo library**: upload, remove | | uploader or Principal removes | "Only the person who uploaded it, or the Principal, removes a picture". |
| 4 | Tab **Letterhead & logo**: College name, Line under the name, Accreditation, Address, Phone · email · website, logo, letterhead image, **Use the letterhead image on letters and circulars** → **Save letterhead** | | Principal, Dean or college admin; colours like #0b1f4d; images usable in PDFs | "The Principal, Dean or college admin set the letterhead", "This image can't be used in PDFs. Save it as a JPEG and upload again." |
| 5 | Editor: select item, text, Font, Size, Link or text (QR), **Replace photo**, **Change background photo**, Fill the box / Show whole | | at most 120 items | "A poster holds at most 120 items". |
| 6 | **Redesign** | AI redesign | | |
| 7 | **Save / Saved** | | maker or Principal edits; others make a copy | "Only the person who made it, or the Principal, edits this poster. Make a copy to change it." |
| 8 | **Download**: PNG, JPEG, PDF | | | |
| 9 | **To activity file**: Activity | adds the poster to that event's activity file | activity of this college | "That activity is not of this college". |

### Showcase · SCR-EV-15 · `/showcase` (public)

Approved student projects with summary, tags, links and (if agreed) member names; filter by
tag, **clear**.
