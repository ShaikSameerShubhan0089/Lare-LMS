# LARE platform: application guide

## 1. What the platform is

LARE runs two separate products on one platform. They have **separate accounts** and never
share data or pages.

| Product | Address | Who uses it | What it is for |
|---|---|---|---|
| **LARE Learn** (the LMS) | `/lms`, sign in at `/learn/login` | students, college staff, LARE staff | four years of learning and placement preparation for college students: courses, assessments, coding, aptitude, research, placements, plus **Workshops & Events** |
| **LARE Hire** (Drive) | `/drive`, sign in at `/hire/login` | recruiters, candidates | recruitment drives: candidates register, take tests, go through rounds and interviews, get offers |

**Workshops & Events** (`/wem`, also called WEM) is part of Learn. Colleges and LARE plan and
run workshops, bootcamps, hackathons, FDPs, NSS camps, sports meets and other activities, with
rosters, attendance, teams, projects, judging, certificates and the IQAC activity file.

**Outreach** (`/outreach`) is the part of Workshops & Events that LARE uses at colleges that have
**not** signed an MOU yet. LARE staff run workshops there as a demo. When the MOU is signed, the
college and all its records move into the full LMS.

Public pages need no sign-in: the website (`/`, `/products`, `/programme`, `/about`,
`/leadership`), privacy notices (`/privacy`, `/hire/privacy`), certificate checks
(`/verify/...`, `/wem/verify`), the project showcase (`/showcase`), event invite links
(`/wem/join/<code>`) and the drive walk-in page (`/drive/attend`).

## 2. Roles

### Learn roles

| Role | Who | Reach |
|---|---|---|
| super_admin | LARE platform owner | everything, every college |
| company_admin | LARE management | everything, every college; grants most roles |
| outreach | LARE staff who visit colleges without an MOU | only colleges without an MOU, and only Workshops & Events |
| trainer | LARE trainer | the classes and events they are assigned to |
| content_manager | LARE content team | course and content authoring |
| principal | head of a college | their college: analytics, approvals, people, events |
| dean | academic head | as principal, for their college |
| college_admin | college office | their college: institution setup, users, access IDs |
| tpo | training and placement officer | placements, readiness, offers for their college |
| hod | head of department | their department |
| faculty | teacher | their classes; may also hold a cell role |
| student | student | their own learning and events |

**Cell roles** are held by faculty inside Workshops & Events: cell chairperson (technical club,
placement cell, EDC, cultural, sports), NSS programme officer, IQAC coordinator. A cell
chairperson acts like the HOD for their cell's activities. The IQAC coordinator verifies
activity files.

**Event roles** are given per event in the event's Setup tab: Admin, Event coordinator, Trainer,
Mentor, Judge, Industry mentor. The Principal and Dean see an event as "head"; the IQAC
coordinator as "iqac".

### Hire roles

| Role | What they do |
|---|---|
| recruiter | creates and runs drives |
| company_admin / super_admin | everything in Hire |
| college_admin | manages drives for their college's students |
| Hiring manager, interviewer, leadership | views inside one drive's console (chosen per drive) |
| candidate (student in Hire) | registers for a drive, takes its tests |

## 3. Signing in and the gates

| Screen | Address | What it does |
|---|---|---|
| Sign in | `/learn/login`, `/hire/login` | **Sign in** with email and password. The **Google** sign-in button (Learn, only when Google sign-in is configured). **Sign in with a code instead** → **Email me a code** sends a 6-digit code (local: shown as a dev code) → enter it → **Sign in**. **Use password instead** switches back. A Learn account cannot sign in to Hire and the reverse. |
| Create account | `/learn/register`, `/hire/register` | Full name, email, password, **Create account**. Creates a student (Learn) or candidate (Hire). |
| Forgot password | `/forgot-password` | **Send reset link** (local: shows the reset token), then **Set new password**. |
| Privacy consent | shown after first sign-in for students and candidates | Read the notice, tick, **I agree, continue**. Under 18: parent or guardian name, relation and contact are needed. **I do not agree, sign out** signs out. Shown again when the notice changes. |
| Access ID gate (Learn) | `/lms/access-gate` | A student enters their class **Access ID** (one code per college, year, branch and section), every session. Staff skip it. People of colleges without an MOU never reach it (they stay in Workshops & Events). |
| Drive Access ID gate (Hire) | `/drive/access-gate` | A candidate enters the **Drive Access ID** to reach one drive. |

The sidebar has, at the bottom: **Settings**, **Sign out**, **Collapse menu** (folds the menu to
icons; the choice is remembered). The top bar has the dark/light theme switch, notifications
bell and the profile avatar. On a phone the menu opens from the menu button.

## 4. What each role sees in the Learn menu

Students see the **student menu**. Staff see the **Administration** section. Everyone in Learn
sees **Workshops & Events**, **Event Messages** and **Project Idea Bank**. **Poster Studio** is
for staff only.

| Menu item | Address | Roles |
|---|---|---|
| Dashboard, My Roadmap, My Learning, Assessments, Assignments, Exam Prep, Coding Practice, Contests, Inter-college League, Adaptive Drill, Aptitude Ladder, Academics, Aptitude Practice, Practice Worlds, My Skill Map, Career Readiness, Resume Builder, Placement Readiness, Interview Prep, Company Prep, Research Studio, Patents & Startups, Offers & Workplace, Keep Sharp, Peer Mesh, Achievements, Micro-Lessons, AI Tutor, Certificates, My Wallet | `/lms/...` | student |
| Workshops & Events, Event Messages, Project Idea Bank | `/wem`, `/wem/messages`, `/wem/ideas` | everyone in Learn |
| Poster Studio | `/wem/studio` | super_admin, company_admin, principal, dean, college_admin, hod, tpo, faculty, trainer, outreach |
| Institution Analytics, Placement Readiness (analytics), Aptitude Ladder, Aptitude Practice | `/lms/institution-analytics`, `/lms/placement` | super_admin, company_admin, college_admin, principal, dean, hod, tpo, faculty, trainer |
| Placement Prep | `/lms/placement-prep` | super_admin, company_admin, college_admin, tpo, trainer, faculty, hod |
| Student Research | `/lms/research-cell` | super_admin, company_admin, college_admin, principal, dean, hod, faculty, trainer, tpo |
| Patents & Startups | `/lms/innovation` | super_admin, company_admin, college_admin, principal, dean, hod, faculty, tpo |
| Academics & Classes | `/lms/academics` | super_admin, company_admin, college_admin, principal, dean, hod, faculty, trainer |
| Inter-college League | `/lms/league` | staff: super_admin, company_admin, college_admin, trainer, faculty, hod, tpo, principal, dean |
| NAAC & NBA Evidence | `/lms/accreditation` | super_admin, company_admin, college_admin, principal, dean |
| Offers & Placements | `/lms/offers` | super_admin, company_admin, college_admin, tpo, principal, dean, hod |
| Institution | `/lms/admin` | super_admin, company_admin, college_admin, trainer |
| User Management | `/lms/users` | super_admin, company_admin, principal, dean, college_admin, hod |
| Class Teachers | `/lms/class-teachers` | the User Management roles plus faculty, tpo |
| Roles & Permissions, Audit Trail, Erasure Requests | `/lms/roles`, `/lms/audit`, `/lms/erasure` | super_admin, company_admin |
| Access IDs | `/lms/access-codes` | super_admin, company_admin, college_admin, tpo, trainer |
| Course Builder, Assignments (studio), Contest Studio, Syllabus & Exam Prep | `/lms/course-builder`, `/lms/assignment-studio`, `/lms/contest-studio`, `/lms/syllabus-studio` | super_admin, company_admin, college_admin, trainer, faculty, hod |
| Trainer Console | `/lms/trainer` | super_admin, company_admin, college_admin, trainer |
| **Outreach → Colleges without MOU** | `/outreach` | super_admin, company_admin, outreach |

**People of a college without an MOU** (its Principal, Dean, HODs, coordinators and students)
see only: Workshops & Events, Event Messages, Project Idea Bank, Poster Studio (staff only) and
**Our college** (staff only). Any other `/lms` address sends them to `/wem`. A user whose only
role is outreach is sent to `/outreach`.

## 5. Learn: student pages

| Page | Address | Buttons and what they must do |
|---|---|---|
| Dashboard | `/lms` | Progress tiles. **Continue learning / Start learning** and **Go to My Learning** open My Learning. |
| My Roadmap | `/lms/roadmap` | The four-year plan: years, modules, skills, with progress. |
| My Learning | `/lms/learning` | Enrolled modules and lessons. **Start** opens a lesson (`/lms/lesson/<id>`); **Back** returns. |
| Assessments | `/lms/assessments` | List of assessments. **Start assessment** opens the intro, then questions; **Submit assessment** grades it and shows the **Result**; **Retake** if attempts remain; **Back**. |
| Assignments | `/lms/assignments` | **To do** / **All** filters. Open one: write **Answer / notes**, add a **Link**, **Attach file** (or **Replace file**), **Submit** (or **Resubmit** after rework). Late work is marked late if allowed. |
| Exam Prep | `/lms/exam-prep` | University exam questions: **This year** / **All semesters**, subject filter, **All questions / Important / Previous papers**. |
| Coding Practice | `/lms/practice` | Tabs **All problems**, **Sheets & company sets**, **My ratings**. In a problem: **Run samples**, **Submit**, **Show hint**, **Read the editorial**, **Start viva** (explain your code), **Submit explanation**, **Try explaining again**, **Back to bank**. |
| Contests | `/lms/contests` | Tabs **Live now / Coming up / Past contests**, **Ratings**. **Join contest**, solve, **Submit**. |
| Inter-college League | `/lms/league` | League tables: **College table**, **Students**, **Rounds** (contests linked to the league). |
| Adaptive Drill | `/lms/drill` | Pick a topic or **Mixed set**; answer; **Next**, **See results**, **Drill again**. |
| Aptitude Ladder | `/lms/aptitude` | Sections and levels: **Start / Practise** a level, **Next**, **See result**, **Choose level**. |
| Aptitude Practice | `/lms/aptitude-practice` | Tabs **National**, **My college**, **Speed trainer** (**Start**), **Company mocks** (**Take mock**), **Weekly test**, **Error log** (**Retry up to 10**, **Retry topic**), **Concepts**, **Writing** (**Get feedback**), **Leaderboard**. |
| Academics | `/lms/academics` | Tabs **Core subjects** (lessons in English, Telugu, Hindi with quizzes: **Check answers**, **Try again**, **Next**), **Doubt forum** (**Ask a doubt**, vote, **Accept** an answer), **Notes & flashcards** (**Make flashcards**, **Knew it / Didn't know**), **Classes** (**Join**, **Recording**), **Calendar** (**Add an entry / a reminder**). |
| Practice Worlds | `/lms/worlds` | Scenario practice: open a world, answer, **Continue**, **See results**, **Exit**, **Back to worlds**. |
| My Skill Map | `/lms/skill-map` | Skill strengths. **Get my plan** (AI study plan), **Refresh plan**, **Email me my plan**, links to Coding Practice and Assessments. |
| Career Readiness | `/lms/careers` | Target roles and the gap; **Practice**, **Plan**. |
| Resume Builder | `/lms/resume` | Headline, summary, phone, location, skills, achievements, projects (**Add project**), **Save**, **Print / PDF**. |
| Placement Readiness | `/lms/readiness` | Readiness score per company pack; links to Company Prep. |
| Interview Prep | `/lms/interview-prep` | **Mock interview** (choose type and answer mode, **Start interview**, **Read aloud**, **Start speaking**, **Submit answer**, **Skip**, **End interview**, **Practise again**, camera self-view), **Communication lab** (**Get my score**), **Group discussion** (**Join**, **Leave**, **Open room**, **Send my points**). |
| Company Prep | `/lms/company-prep` | Company packs: selection process, aptitude pattern, past questions, seniors' experiences. Share your experience: **Submit for review**. **Mock interview for <company>**, **My readiness**. |
| Research Studio | `/lms/research` | **Literature search** (**Search**, save to library, pages), **My library** (**Key points**, copy **IEEE** / **APA** citation), **My papers** (**New paper**, **Create paper**, **Open**), **Journals & conferences**. |
| Patents & Startups | `/lms/innovation` | **New idea** (title, track: patent or startup, problem...), **Create**, **Open**; tabs **Idea**, **Milestones**, **Team**; **Save**, **Save answers**. |
| Offers & Workplace | `/lms/offers` | **My offers**: **Record an offer** (company, role, type, stipend or CTC, location, letter link, dates), **Save offer**, **Accept / Decline / Mark joined**, **Offer letter**. **Soft skills** modules (**Try again**). **LinkedIn review** (**Review my profile**). |
| Keep Sharp | `/lms/keep-sharp` | Spaced review: **Got it** / **Rusty**, **Practise**. |
| Peer Mesh | `/lms/mesh` | Peer help: **Ask** a peer on a topic, **Accept / Decline** requests, **Mark done**. |
| Achievements | `/lms/achievements` | XP, level, badges. |
| Micro-Lessons | `/lms/lessons` | Type a topic, generate a short AI lesson, **Regenerate**. |
| AI Tutor | `/lms/tutor` | Chat with the AI tutor. |
| Certificates | `/lms/certificates` | **Download PDF**, **Print**, **Public verify** (opens `/verify/<id>`), **Verify**. |
| My Wallet | `/lms/wallet` | Verified skill wallet: **Issue my wallet**, **Copy** link, **Open** (public `/verify/wallet/<id>`), **Download PDF**, **Download JSON**, **Refresh**, **Revoke**. |
| Notifications | `/lms/notifications` | List; **Read** marks one read. |
| My Profile | `/lms/profile` | Profile summary with links to Skill Map, Career Readiness, Achievements, Wallet, Certificates. |
| Settings | `/lms/settings` | Email verification (**Verify now**), consent (**Withdraw**), **Request erasure** of personal data, **Cancel request**. |

## 6. Learn: staff and admin pages

| Page | Address | Buttons and what they must do |
|---|---|---|
| Institution | `/lms/admin` | Colleges and learners. **Create college** (name, code, city), learner list, **Verify** a learner, **Import** learners. |
| User Management | `/lms/users` | **New user**: email, full name, temporary password, **Product** (Learn or Hire), **Create user**. Open a user: **Assign** a role (role, college, branch, section), **Assign role**, remove a role. A user can only grant roles below their own (a HOD cannot make a Principal). |
| Class Teachers | `/lms/class-teachers` | Per section: **Set in-charge / Change in-charge**, subject teachers (**Add**). |
| Roles & Permissions | `/lms/roles` | Built-in and custom roles with permissions and data scope (Platform, College, Branch, Section, Self). **New role**, **Clone**, **Clone to customise**, **Delete** (custom only), **Create role / Save changes**. |
| Audit Trail | `/lms/audit` | Every change with who, when, what. Filters (action, actor, entity), **Apply**, **Refresh**, **Verify integrity** (checks the tamper-proof chain). |
| Erasure Requests | `/lms/erasure` | Tabs **Waiting / Unfinished / Erased / Refused**. **Approve and erase**, **Refuse**, **Retry**, **Refresh**. |
| Access IDs | `/lms/access-codes` | Choose college and class, optional label, **Generate**. Per code: **Deactivate / Activate**, **Regenerate**. |
| Institution Analytics | `/lms/institution-analytics` | Analytics clipped to the viewer's scope (whole platform, their college, their department or class). |
| Placement Readiness (analytics) | `/lms/placement` | Readiness by college, branch and student. |
| Placement Prep | `/lms/placement-prep` | Tabs **Readiness board** (filters, **Search**, **CSV**), **Company packs** (**New company pack**, edit, delete, **Save pack**), **Group discussions** (**Schedule GD**, participants, **Save score**, **AI score**), **Experiences** (**Approve / Reject** students' interview experiences). |
| Student Research | `/lms/research-cell` | **Review queue** (open a student paper, review), **Research output**, **Journals & conferences**. |
| Patents & Startups (staff) | `/lms/innovation` | Review students' ideas: **Accept**, **Ask for changes**, **Decline**. |
| Academics & Classes (staff) | `/lms/academics` | **Schedule a class** (title, start, minutes, audience, year, meeting link or the built-in video room), **Attendance** of a class, answer doubts, calendar entries (holiday, exam) for the college. |
| Inter-college League (staff) | `/lms/league` | **New league** (name, season, best students counted per college, about), **Save league**, **Edit**, attach or detach contests. |
| NAAC & NBA Evidence | `/lms/accreditation` | Choose college and dates, **Show evidence**, **Download workbook** (Excel). |
| Offers & Placements (staff) | `/lms/offers` | All offers of the college: **Verify**, **Unverify**, revoke; **Soft skills progress**. |
| Course Builder / Content Studio | `/lms/course-builder`, `/lms/content-studio` | Roadmap and topics; **Add resource**; lesson editor with **Text / Code / Callout / Check** blocks, AI generate, **Append**, preview, **Save material**. |
| Curriculum Studio | `/lms/curriculum` | **Create curriculum**, add modules per year (**Module**), **Publish**. |
| Assignments (studio) | `/lms/assignment-studio` | **New assignment** (title, type, subject, instructions, due, max marks, audience: college, branch, cohort, year; **Accept late submissions**), rubric (**Add criterion**), **Create**. **Submissions**: open one, marks and feedback, **Save grade**, **Return for rework**. |
| Contest Studio | `/lms/contest-studio` | **New contest** (title, description, start, end, college, problems, **Rated contest**, **Hide these problems**), **Create contest**. Tabs **Editorials** (**Write / Edit**, **Save editorial**), **Ratings**, **Leaderboard**, **Copy check** (**Run copy check**, **Compare code**, **Copied / Not copied**). |
| Syllabus & Exam Prep | `/lms/syllabus-studio` | **Add syllabus** (university, regulation, programme, subject, semester, credits, branch, units), **Create**, **Add unit**, add exam questions, **Delete**. |
| Trainer Console | `/lms/trainer` | Learner attendance (**Present / Absent**), **Year check**, career targets (**Add career target**), build an assessment (**Add question**, **Create assessment**), **Grade** answers. |

## 7. Workshops & Events

### 7.1 Pages

| Page | Address | Buttons and what they must do |
|---|---|---|
| Workshops & events | `/wem` | All activities the user may see. **New activity** opens the create form: college (colleges without an MOU are marked "(no MOU)"), event name, type, department, branches, start and end date, venue, certificate number prefix, description, **Create activity**. **Open** (student view), **Manage** (staff view). Staff also get **Approvals & IQAC files**, **College staff / Department staff**, **Signatures** (super admin). |
| Event page | `/wem/events/<id>` | What a participant sees. Tabs: **Overview**, **Team**, **Project & workspace**, **Sprint board**, **Documents**, **Reviews & showcase**, **Schedule**, **Attendance**, **Pre/post tests**, **Quiz**, **Results**, **Certificate**. Staff see **Open the manage console**. |
| Manage console | `/wem/events/<id>/manage` | The organiser view, tabs in 7.2. Header: **Invite link** (copies `/wem/join/<code>`), **Messages**. If the event needs approval: **Approve** / **Send back** for the head. |
| Invite link | `/wem/join/<code>` | Public. Shows the event. Roll number, **Send code**, code, **Verify and join**. **I am not listed** opens a request form (roll, name, branch, year, section, college email, phone, note, **Send request**); organisers approve it. If the event allows self-registration: **Register for this event** opens the registration form (roll, full name, department, year, section, email, mobile number), **Send code**, code, **Verify and join**. **Sign in**, **Create account** for students who prefer an account first. |
| Check-in | `/wem/checkin` | A student scans the session QR or taps **Enter the 6-digit code instead**, then **Check in**. |
| QR screen | `/wem/sessions/<sid>/screen` | Full screen QR for the projector. **Open check-in now**, **Back**, **Close**. The code changes every few seconds. |
| Event Messages | `/wem/messages` | Channels per event (announcements, general, team), **+ Direct message**, attach files, **Send**, **Load older**, search; staff can pin and hide messages. |
| Project Idea Bank | `/wem/ideas` | Problem statements by domain and difficulty. **Add a problem statement** (title, statement, domain, difficulty, source, from, tags; **Visible to all colleges** for platform admins), **Add idea**, **Turn into a plan** (AI refine), adopt into a team. |
| Approvals & IQAC files | `/wem/iqac` | Head and IQAC. Tab **Approvals**: activities waiting, **Approve**, **Send back...** with a reason. Tab **Activity files**: register of all activity files with filters, verified or not. |
| College staff | `/wem/staff` | The college's staff directory: **add** (full name, college email, phone, department, designation, **Head of department**, **IQAC coordinator**, cells), CSV import, edit cells (**Save**). Adding staff creates their sign-in account. |
| Poster Studio | `/wem/studio` | Tabs **Posters** (**New poster**: activity, size, describe the poster, style hint, AI design, **Use this design / Open in editor**, or **Create blank poster**), **Photo library**, **Letterhead & logo** (college name, line under name, accreditation, address, contact, letterhead image, **Save letterhead**). |
| Poster editor | `/wem/studio/posters/<id>` | Edit text, fonts, photos (**Replace photo**, **Background photo**), **Redesign**, **Save**, **Download** (PNG, JPEG, PDF), **To activity file** (adds the poster to the event's activity file). |
| Certificate signatures | `/wem/signatures` | Super admin: **Add signature** (name, title, order, signature image) used on certificates. |
| Showcase | `/showcase` | Public gallery of student projects, filter by tag. |
| Verify a certificate | `/wem/verify`, `/wem/verify/<no>` | Public. Enter a certificate number, **Check**: valid, revoked or not found. |

### 7.2 Manage console tabs

Tabs appear by event role. Admin and coordinator see all. HOD and cell chair see most. Trainer
sees Roster, Teams, Reviews, Trainer tools, Attendance, Activity file. Principal, Dean and IQAC
see Dashboard, Impact report, Activity file.

| Tab | What it is for | Buttons and what they must do |
|---|---|---|
| Dashboard | Live picture of the event | Counts, attendance by session, students below the minimum attendance, today's sessions. |
| Setup | Everything about the event | **Event stage**: **Move to <next stage>** / **Back to <previous stage>** through Draft → Registration open → Teams locked → Projects open → In progress → Submissions open → Judging → Results published → Closed. **Details and rules**: name, dates, venue, branches, quiz and pre/post test IDs, team size, minimum attendance %, check-in window, similar-project threshold, max teams per idea, data retention, venue location and check-in radius, **self-registration** switch, **Save**. **Sessions**: days and slots (**Slot**), **Save**. **Marking rubric** (**Criterion**, weights must total 100). **Event staff**: pick college staff and a role, add. **Run this event again**: new name and start date, clone. |
| Roster | Who takes part | **Upload roster** (CSV or Excel: roll number, full name, branch, year, section, email, phone), **Preview** (shows every row and its problems), **Save N rows** (only when all rows are valid). **Roster approval** (**Approve roster**). **"I am not listed" requests**: **Approve / Reject**. **Name corrections**: **Approve / Reject**. **Students** list with roll, name, branch, email, phone, **Joined by** (CSV import, Registration form, Added by staff, Request approved), status, team, attendance; search; status filter; **Add student**; **Edit**; **Remove** (needs a reason); select several, then **Deactivate / Activate**. |
| Teams & projects | Teams | Team list, **Lock** a team, change leader, assign mentor, move members; **Unplaced students** with **Place in <team>** suggestions; projects summary; open a team's Workspace, Sprint board, Documents. |
| Guide allocation | Faculty guides per team | Manual pick per team, or auto allocation. |
| Project reviews | Review stages | Review milestones (title, weight %, date), marks per criterion per team, **Save mark**, remarks shown when published. |
| Showcase | Public showcase queue | Approve or return teams' showcase entries. |
| Program planner | Batches and sessions | **Batches** (names separated by commas, **Save names**, **Save and split students**, **Move students**), sessions, trainers, materials (**Share**), quick polls (**Start poll**), feedback, score bands. |
| Trainer tools | For the trainer on the day | My sessions; open one: **QR attendance**, share material, run a poll, read feedback. Works on a phone. |
| Attendance | Sessions and marks | Sessions list, **View** one, **QR screen**, mark each student **P** / **A**, bulk marks, import, **Sync offline marks**; **Correction requests** (**Approve / Reject**). |
| Submissions & judging | Final work | Submissions list, **Reopen** a team's submission; **Judge assignments** (**Save**); judges enter **marks** per criterion, **Save marks**; moderation; process marks; **Results**, publish. |
| Certificates | Certificates | **Eligibility** (who qualifies by attendance and marks), certificate list, **Generate certificates**, **Approve list**, **Issued** list with **PDF** and **Revoke**; **Awards** (**Winner** and **Special** certificates: **Award**, **Save awards**). |
| Reports & messages | Reports and messages | **Pre/post test improvement**; **Exports** as **CSV**: Roster, Teams, Attendance, Projects, Marks, Certificates; **Announcement** (send to a group, English with optional Telugu); **Message templates**; **Photos for the final report**; **Bulk changes** with **undo within 7 days**; **Audit log**. |
| Impact report | Outcomes | Attendance, test gains, projects, feedback. |
| Activity file (IQAC) | The college report | The event written up as the college's IQAC activity file: basic details, objectives, day-wise report, outcomes, photos with captions, signatures, on the college letterhead. Download as **PDF** or **Word**. IQAC: **Mark verified / Withdraw verification**. Photos: add, caption, remove. |

### 7.3 Colleges without an MOU (outreach)

| Page | Address | Buttons and what they must do |
|---|---|---|
| Colleges without MOU | `/outreach` | List of colleges, marked **No MOU** or **MOU signed**. **Add college**: college name, short name, website, address, city, state, departments (comma separated), notes, and the **Principal (required)**: full name, email, phone, designation. Saving creates the college, its letterhead and the Principal's account. |
| One college | `/outreach/<id>` | Header: **New workshop / event** (opens the create form with this college chosen), **Letterhead & posters** (Poster Studio), **MOU signed** (super admin only: asks for the MOU reference, then converts). Stats, **Workshops & events** table, **College details** (edit, **Save**), **People**: add the Dean, HODs, cell chairpersons and coordinators; a **College role** select (Staff member / Principal / Dean). |

Events at these colleges have every manage tab. Self-registration is on by default.
After **MOU signed**, the college becomes a normal Learn college with the same departments, and
its events, staff, students and reports carry over.

## 8. LARE Hire

| Page | Address | Buttons and what they must do |
|---|---|---|
| My Drive | `/drive` | Candidate: drives they are registered for; **Start** opens the test. |
| Matched Opportunities | `/drive/opportunities` | Drives that match the candidate's profile. |
| Test | `/drive/test/<examId>` | **Start test**, sections with MCQ and coding questions (**Run sample tests**), **Previous**, **Next section**, **Submit exam**, **Back to my drives**. Timer. |
| Walk-in registration | `/drive/attend` | Public. First name, last name, email, phone, roll number, then **Continue to assessment**; the candidate gets a **Student ID**. Returning (same email and phone, or Student ID and phone) also enters the **code from your email**. |
| Manage Drives | `/drive/recruiter/drives` | **New drive** (company name, drive title, venue, reporting time), **Create drive**, **Open console**. |
| Drive console | `/drive/recruiter/drives/<id>` | Views: Recruiter, Hiring Manager, Interviewer, Leadership. Tabs: **Command** (overview and next actions), **Pipeline** (Registered → ... → Selected), **Candidates** (status filters: applied, shortlisted, in round, selected, rejected; **Shortlist**, **Advance a round**), **Interviews** (**Schedule**: candidate, round, date and time, link; **Save marks**; **Select / Reject**), **Rounds** (add rounds of type aptitude, technical, verbal, coding, SQL, GD, interview, HR, custom; **Publish round**, **Delete round**, **Export all / Export cleared**), **Evidence**, **Decisions** (**Advance / Hold / Reject**, **Backfill from marks**, **Reconcile**), **Analytics** (**Attendees (Excel)**, **Cleared (Excel)**), **Configure** (roles, CTC, positions, skills, eligibility: CGPA, backlogs, branches, passing year, age, top %; stages; pipeline; PPO conversion; competency model; assign recruiters), **Results** (**Compile**, **Publish results**, **Offer**, **PPO offer**). |
| Question Bank | `/drive/recruiter/questions` | **Add question** (MCQ or coding), **Generate** with AI, **Template**, build an exam from sections (**Create exam (N questions)**: title, time, pass %, attach to drive), **Activate**. |
| Drive Access IDs | `/drive/recruiter/access-codes` | Choose a drive, optional label, **Generate**; **Deactivate / Activate**, **Regenerate**. |
| Profile | `/drive/profile` | Full name, email, phone, branch, CGPA, **Save changes**. |
| Notifications, Settings | `/drive/notifications`, `/drive/settings` | As in Learn. |
