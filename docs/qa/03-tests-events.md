# Test cases: Workshops & Events (WEM) and colleges without an MOU

Read [README.md](README.md) first. Use a separate private window per user.
Rules the system enforces (test them, they are not optional):

- Who may create an activity: super admin, company admin and outreach staff (any type, no
  approval); Principal or Dean (their college, no approval); a HOD (their own department only,
  needs the Principal's approval); a cell chairperson (only their cell's activity types, needs
  approval). Anyone else is refused.
- An activity waiting for approval cannot leave **Draft**.
- Stages move forward in order and back **one step at a time with a reason**.
- Results can be published only after Judging. Certificates are generated only after results are
  published and after the certificate list is approved.

## A. Creating and approving activities

| ID | As | Steps | Expected |
|---|---|---|---|
| EV-001 | Principal (Aravalli) | `/wem` → **New activity**: type Workshop, name "QA Workshop 1", dates, venue → **Create activity**. | Created, approval not needed, state Draft. Appears in the list. |
| EV-002 | HOD CSE (Aravalli) | **New activity** with branch CSE → create. | Created, "waiting for approval". |
| EV-003 | HOD CSE | Try branch ECE. | Refused: own department only. |
| EV-004 | HOD CSE | Open EV-002 → Setup → **Move to Registration open**. | Refused: the Principal has to approve first. |
| EV-005 | Principal | `/wem/iqac` **Approvals** → EV-002 → **Send back...** with "add the venue" → as HOD read the reason, edit, resubmit → as Principal **Approve**. | Send back shows the reason to the HOD; after approve the HOD can move the stage. Also possible from the event's approval bar. |
| EV-006 | Faculty CSE · Technical club chairperson | **New activity**: a technical type (e.g. Hackathon). Then try a Sports type. | Technical type allowed (needs approval). Sports refused: not their cell. |
| EV-007 | Physical Director (sports cell) | Create "Sports and games". | Allowed, needs approval. |
| EV-008 | Faculty CSE (no cell, not HOD) | **New activity**. | Not offered or refused with a clear message. |
| EV-009 | Student | `/wem`. | No **New activity** button. Sees only events they are on. |
| EV-010 | Principal (Aravalli) | Try to create for Nallamala (edit the request or URL). | Refused: own college only. |
| EV-011 | Super admin | **New activity** for any college, any type. | Allowed, no approval. |
| EV-012 | any creator | Leave the name empty or end date before start date. | Refused with a clear field message. |

## B. Full event, start to finish (do in order)

Use event "QA Bootcamp" created by the Principal of Aravalli (or super admin), branches CSE and AIDS.

| ID | As | Steps | Expected |
|---|---|---|---|
| EV-020 | Principal | Manage → **Setup**: description, team size 2-4, minimum attendance 75 %, check-in window 15 min, venue location and radius (optional) → **Save**. | Saved after reload. |
| EV-021 | Principal | **Setup → Sessions**: 2 days, 2 slots each (codes, start, end) → **Save** / **Add**. | Sessions listed in order; overlapping or end-before-start refused. |
| EV-022 | Event Admin | **Setup → Marking rubric**: 3 criteria with max marks 40, 30, 30 → save. As coordinator try to change it. After a judge enters a mark (EV-072), try to change it again. | Saved; total shows 100. Coordinator refused. After marks exist: "Marks are already entered; the rubric is fixed". |
| EV-023 | Principal | **Setup → Event staff**: add a LARE trainer as Trainer, a faculty as Event coordinator, another faculty as Mentor, another as Judge. | Each person now sees the event with their tabs only (see 7.2 of the guide). |
| EV-024 | Coordinator | **Roster → Upload roster** with a CSV of 10 students (roll number, full name, branch, year, section, email, phone) → **Preview** → **Save 10 rows**. | Preview lists rows; Save adds them; Students list shows each with email, phone, **Joined by: CSV import**, status "not joined". |
| EV-025 | Coordinator | Upload a CSV with one bad row (missing phone, letter O in the roll number, bad email). | Preview marks the bad rows with the reason; **Save** is not offered until all rows are valid; nothing is saved. |
| EV-026 | Coordinator | Upload a file missing the phone column. | Refused: "Missing columns: phone". |
| EV-027 | Coordinator | **Add student** by hand with a reason. **Edit** a student. **Remove** one with a reason. Select 2 → **Deactivate** → **Activate**. | Each works; "Joined by: Added by staff"; removed student cannot join; changes in the Audit log (Reports tab). |
| EV-028 | Principal | **Setup → Move to Registration open**. | State changes; the invite link works. |
| EV-029 | Coordinator | Header **Invite link**. | Copies `<BASE_URL>/wem/join/<code>`. |
| EV-030 | a rostered student (private window, not signed in) | Open the invite link → roll number → **Send code** → dev code → **Verify and join**. | Signed in, lands on the event page; roster status "joined"; consent and name confirmation shown. |
| EV-031 | same student | On the event page confirm name **I agree** / or **No, ask for a change** → new name. | Name confirmed; or a name correction request appears in Roster → **Name corrections** for the coordinator to **Approve / Reject**. |
| EV-032 | a person not on the roster | Invite link → **I am not listed** → fill roll, name, branch, year, section, college email, phone, note → **Send request**. | "Your request to be added (<roll>) is pending." |
| EV-033 | Coordinator | **Roster → "I am not listed" requests** → **Approve** the one from EV-032. | Student added, "Joined by: Request approved"; they can now join with a code. **Reject** on another removes it from pending. |
| EV-034 | Coordinator | **Setup**: tick "Students not on the roster may register themselves with the invite link (walk-in)" → **Save**. | The invite page now shows **Register for this event**. |
| EV-035 | new student, private window | Invite link → **Register for this event** → roll, full name, department, year, section, email, mobile (10 digits) → **Send code** → dev code → **Verify and join**. | Joined and signed in; appears in the roster with phone and **Joined by: Registration form**. |
| EV-036 | new student | Registration with a 7-digit mobile, or a bad email, or a roll with letter O. | Each refused with a clear message. |
| EV-037 | another person | Register with a roll number already on the roster but a **different** email. | Refused: the roll number is registered with another email. No code goes to the new email. |
| EV-038 | student from EV-035, next day | Private window → invite link → roll number → **Send code** → code → **Verify and join**. | Signed back in, sees the event. Also works: `/learn/login` → **Sign in with a code instead** with their email; or **Forgot password** to set a password, then email + password. |
| EV-039 | Super admin in a normal window | While signed in as super admin, open the invite link in the **same** window and register a new student. Then, in a private window, sign that student back in with the invite link. | The roll number is linked to the student's own account (not the admin's); the student signs back in with no "already claimed by another account" error. |
| EV-040 | Student (joined) | Open the event page; go through every tab: Overview, Team, Project & workspace, Sprint board, Documents, Reviews & showcase, Schedule, Attendance, Pre/post tests, Quiz, Results, Certificate. | Each opens; tabs not yet in use say so clearly (e.g. "results not published yet"). |
| EV-041 | Student A | Event page **Team** → **Create team** (name optional) → **Add members** (search a classmate) → **Invite**. Student B: **Invites for you** → **Accept**. Student C: **Join with a team code**. | Team of 3; leader A; sizes outside 2-4 refused. **Decline** and cancel invite work. **Rename** works for the leader. |
| EV-042 | Coordinator | **Teams & projects**: **Unplaced students** → **Place in <team>**; change a leader; assign a mentor; **Lock** a team. | Placed students move; locked team cannot change members. |
| EV-043 | Principal | **Setup → Move to Teams locked**, then **Projects open**. | State moves. Trying to jump straight to Judging is not offered. |
| EV-044 | Student leader | **Project & workspace** → **Add project idea** (title, area, problem, users, features, tools, expected output) → **Submit for review**. Try a near copy of another team's idea. | Submitted. Similar idea is flagged; **Ours is different, submit anyway** allowed. |
| EV-045 | Mentor or coordinator | Team's workspace → **Approve** / **Return** the project. | Team sees the decision. |
| EV-046 | Student | `/wem/ideas` → **Turn into a plan**; adopt an idea for the team. Staff: **Add a problem statement** → **Add idea**. | Plan generated (or clear message without AI); adopted idea fills the project. |
| EV-047 | Team | **Team charter** → **Save charter**; **Daily tracker** → work done, next step, blockers → **Save day**. | Saved; mentor can see. |
| EV-048 | Team | **Sprint board**: **Sprint** (name, goal, dates) → add tasks → drag To do → In progress → Done → **Start sprint** → **Finish sprint** → **Reopen**. Set **My GitHub username**, refresh GitHub activity. | Board updates for all team members. |
| EV-049 | Team | **Documents**: write the SRS/report, **Save changes**, **Submit for review**, download **Word** and **PDF**; open an old **Version**. Mentor: **Comment**, **Ask for changes**, **Approve**. | Versions kept; comments resolve; downloads open. |
| EV-050 | Team | **Reviews & showcase**: **Deployment check** (link) **Check now**; **Code review** (PR number or code) **Review**; **UML diagrams** **New diagram** **Save**; **Showcase** fill summary, tags, demo and video links → **Submit to showcase**. | Each check returns a result; showcase entry pending review. |
| EV-051 | Coordinator | **Showcase** tab → approve the team's entry. Open `/showcase` in a private window. | Project visible publicly; member names only if the team agreed. |
| EV-052 | Coordinator | **Guide allocation**: auto allocate, then change one manually. | Each team has a guide. |
| EV-053 | Judge/mentor | **Project reviews**: add a review stage (title, weight %, date) → marks per criterion per team → **Save mark** with remarks. | Marks saved; remarks hidden from students until published. |
| EV-054 | Coordinator | **Program planner**: **Batches** "A, B" → **Save names** → **Save and split students** → **Move students**; add material → **Share**; **Start poll**. | Students split; students see material and can vote in **Schedule**. |
| EV-060 | Principal | **Move to In progress**. Trainer: **Trainer tools** → a session → **QR attendance** (or Attendance tab → **QR screen**) → **Open check-in now**. | Full-screen QR; the code refreshes. |
| EV-061 | Student (phone width) | `/wem/checkin` scan the QR, or **Enter the 6-digit code instead** → **Check in**. | "Checked in"; attendance shows present. Outside the window or wrong code: refused. If a venue radius is set and location is far: refused. |
| EV-062 | Trainer | **Attendance** → a session → **P** / **A** for students; bulk; import; **Sync offline marks**. | Percentages update on Dashboard. |
| EV-063 | Student | Event page **Attendance** → **Ask for correction** with a reason. Coordinator: **Correction requests** → **Approve**. | Attendance corrected. |
| EV-064 | Student | **Pre/post tests** and **Quiz** (if IDs set in Setup) → start → submit. Coordinator: Reports → **Pre/post test improvement**. | Scores and improvement shown. |
| EV-065 | Student | **Schedule**: session feedback; poll vote. | Saved; trainer sees feedback. |
| EV-070 | Principal | **Move to Submissions open**. Team: **Final submission** (GitHub, demo, video, README, slides links). | Submitted; Submissions tab lists it. |
| EV-071 | Coordinator | **Submissions & judging** → **Reopen** a team's submission. | Team can edit and resubmit. |
| EV-072 | Principal | **Move to Judging**. Coordinator: **Judge assignments** → **Save**. Judge: **My teams to judge** → marks → **Save marks**. | Only assigned teams shown to the judge; marks saved. |
| EV-073 | Principal | Try **Results published** before Judging (from an earlier state). | Refused: publish results after judging. |
| EV-074 | Coordinator | Moderate, process marks, publish results; **Move to Results published**. | Students see **Results** and the **Leaderboard**. |
| EV-075 | Coordinator | **Certificates** → **Generate certificates** before the list is approved. | Refused: the HOD must approve the certificate list first. |
| EV-076 | HOD / admin | **Approve list**. Then **Generate certificates**. **Awards**: **Winner** and **Special** → **Award** → **Save awards**. | Issued list with numbers; eligibility follows minimum attendance; winners get award certificates. |
| EV-077 | Student | Event page **Certificate** → **PDF**; **Verify page**. Private window: `/wem/verify` → number → **Check**. | PDF has the name, event, number, signatures; verify says valid. |
| EV-078 | Coordinator | **Revoke** a certificate with a reason. Check `/wem/verify/<no>`. | Shows revoked. |
| EV-079 | Coordinator | **Reports & messages**: **Exports** → CSV for Roster, Teams, Attendance, Projects, Marks, Certificates. | Each downloads and opens; roster export has phone numbers. |
| EV-080 | Coordinator | **Announcement** to a group (with Telugu) → send. **Message templates** add one. | Students get it in **Event Messages** and notifications. |
| EV-081 | Coordinator | **Bulk changes** → undo one bulk action (within 7 days). | Change reversed; audit records the undo. |
| EV-082 | Coordinator | **Photos for the final report**: upload 3 photos with captions; remove one. | Photos listed with captions. |
| EV-083 | Principal | **Impact report**. **Dashboard**. | Load without "role needed". Numbers match attendance and tests. |
| EV-084 | Coordinator | **Activity file (IQAC)** → check the sections (basic details, objectives, day-wise report, outcomes, photos with captions under each, signatures, letterhead) → download **PDF** and **Word**. | Reads like a college report; both files open; photos are this event's only. |
| EV-085 | IQAC coordinator (Faculty EEE · IQAC) | `/wem/iqac` **Activity files** → the event → **Mark verified**; then **Withdraw verification**. | Status changes in the register. |
| EV-086 | Principal | **Move to Closed**. Then the invite link. | Closed; the invite link no longer lets students join. Students who set a password can still sign in and download certificates. |
| EV-087 | Principal | **Back to <previous stage>** without a reason; then with a reason; try moving back two steps. | Without reason refused; with reason allowed one step only. |
| EV-088 | Principal | **Run this event again**: new name and start date → clone. | New Draft event with the same setup, no students. |

## C. Messages, staff, studio

| ID | As | Steps | Expected |
|---|---|---|---|
| EV-100 | Student | `/wem/messages` → the event → general → **Send** a message with a file; **+ Direct message** to the coordinator. | Delivered; unread counts on the other side. |
| EV-101 | Coordinator | Pin a message; hide a student's message. | Pinned on top; hidden for others. |
| EV-102 | Student | Try to post in **announcements**. | Not allowed. |
| EV-103 | Principal | `/wem/staff` → add a staff member (name, college email, phone, department, designation, **IQAC coordinator**) → save. | Account created; they can sign in and see IQAC pages. |
| EV-104 | Principal | CSV import of staff with cells (e.g. "nss;sports"). | Imported; cells shown; NSS and sports types now allowed for them. |
| EV-105 | HOD CSE | `/wem/staff`. | Can manage only their department's staff. |
| EV-106 | Faculty | `/wem/staff`. | Not allowed. |
| EV-107 | Principal | `/wem/studio` → **Letterhead & logo**: fill → **Save letterhead**. | Used on the activity file and posters. |
| EV-108 | Principal | **Posters** → **New poster** → activity, size, describe → AI design → **Use this design** → editor: change text, **Replace photo**, **Save**, **Download** PNG, JPEG, PDF, **To activity file**. Also **Create blank poster**. | Poster saved; downloads open; it appears in the activity file. Without AI: clear message, blank poster still works. |
| EV-109 | Principal | **Photo library**: upload, use in a poster. | Photo usable. |
| EV-110 | Super admin | `/wem/signatures` → **Add signature** (name, title, order, image). | Appears on new certificates. |
| EV-111 | Student | `/wem/studio`. | Not allowed. |

## D. Colleges without an MOU (outreach)

Prepare: as company admin create user `qa.outreach@...` with role **outreach** (LN-106).

| ID | As | Steps | Expected |
|---|---|---|---|
| OR-001 | Outreach user | Sign in at `/learn/login`, open `/lms`. | Sent to `/outreach`. Menu: Workshops & Events, Event Messages, Project Idea Bank, Poster Studio, **Outreach → Colleges without MOU**. |
| OR-002 | Outreach user | **Add college** without a Principal. | Refused: the Principal is required. |
| OR-003 | Outreach user | **Add college**: "QA Rural College", short name, city, state, departments "CSE, ECE, MECH", Principal full name and email (new) → save. | College listed as **No MOU**. Opening it shows stats, details, People with the Principal. |
| OR-004 | Outreach user | Add the same college name again. | Refused: duplicate. |
| OR-005 | Outreach user | College page → **People**: add a Dean (College role **Dean**), a HOD for CSE, a faculty coordinator with the NSS cell. | Each gets an account; head role shown as a badge. |
| OR-006 | Principal (Aravalli, a partner college) | Try to add staff with College role Principal/Dean at Aravalli. | Refused: a partner college's Principal and Dean are added in User Management. |
| OR-007 | Outreach user | **College details** → edit → **Save**. Remove a department that staff use. | Saved; a department in use is kept. |
| OR-008 | Outreach user | **New workshop / event** → the form opens with this college → create "QA Outreach Workshop". | Created with no approval; college name correct; self-registration on. |
| OR-009 | Outreach user | Open the event → Manage. | All 15 tabs present (Dashboard ... Activity file). |
| OR-010 | Outreach user | **Letterhead & posters**. | Poster Studio opens with this college. |
| OR-011 | Outreach user | Run the event like section B: roster CSV, registration form, sessions, attendance, certificates, activity file. | Everything works as for a partner college. Departments in forms come from the college's list. |
| OR-012 | The college's Principal (set a password through Forgot password) | Sign in, open `/lms`. | Sent to `/wem`. Menu: Workshops & Events, Event Messages, Project Idea Bank, Poster Studio, **Our college**. Sees the event; Dashboard, Impact report, Activity file tabs open. Any other `/lms/...` address sends them back to `/wem`. |
| OR-013 | The college's HOD CSE | `/wem` **New activity** for CSE. | Allowed (needs approval if the college works that way); only CSE. |
| OR-014 | Student registered by the form at this college | Sign in, open `/lms`. | Sent to `/wem`; sees only their events. |
| OR-015 | Outreach user | Open an Aravalli (partner) event by its address; try to create an event at Aravalli; open Aravalli staff. | 404 / refused for all three. |
| OR-016 | Principal (Aravalli) | `/outreach`. | Not allowed. Cannot see QA Rural College's events. |
| OR-017 | Outreach user | **MOU signed** button. | Not shown (super admin only). Calling the convert API directly is refused. |
| OR-018 | Super admin | College page → **MOU signed** → MOU reference → confirm. | Status **MOU signed**. The college appears in `/lms/admin` with departments CSE, ECE, MECH. Its events, staff, students, reports are unchanged. |
| OR-019 | The college's Principal after conversion | Sign in. | Now gets the normal Learn staff menu for their college. |
| OR-020 | Outreach user after conversion | Open the college and its event. | College is read-only for outreach; the event they created is still theirs to finish. |
