# Test cases: LARE Learn (LMS)

Read [README.md](README.md) first (setup, logins, dev codes, how to report).
"As" names the user to sign in as; pick a row with that role from `backend/.run/local_logins.csv`.
Unless a case says otherwise, use **Aravalli College of Engineering**.

## A. Sign-in, account and gates

| ID | As | Steps | Expected |
|---|---|---|---|
| LN-001 | Student CSE year 3 | Open `/learn/login`, enter email and password, **Sign in**. | Lands on the privacy consent (first time) or the Access ID gate or `/lms`. No error. |
| LN-002 | Student | Sign in with a wrong password. | "Invalid email or password" (or similar). Not signed in. After repeated failures the account is locked for a while with a clear message. |
| LN-003 | Student | **Sign in with a code instead** → enter email → **Email me a code** → enter the dev code → **Sign in**. | Signed in. A wrong code is refused. **Use password instead** returns to the password form. |
| LN-004 | new person | `/learn/register`: full name, a new email, password, **Create account**. | Account made, signed in as a student; consent screen shows. |
| LN-005 | new person | Register again with the same email. | Refused: email already in use. |
| LN-006 | Student | `/forgot-password`: email → **Send reset link** → use the dev reset token → new password → **Set new password**. Sign in with the new password. | Reset works; old password no longer works. |
| LN-007 | new student (from LN-004) | On the consent screen choose **I am 18 or older**, tick the notice, **I agree, continue**. | Consent saved, moves on. Not shown again on the next sign-in. |
| LN-008 | new student | On the consent screen choose **I do not agree, sign out**. | Signed out; cannot use the app without consent. |
| LN-009 | new student | On the consent screen choose **I am under 18**. | Parent or guardian name, relation and contact become required. |
| LN-010 | Student | After sign-in at the Access ID gate enter a wrong code. | Refused with a clear message. |
| LN-011 | College Admin | Make an Access ID for the student's college, year, branch, section (see LN-120). As the student enter it at the gate. | Student enters `/lms`. |
| LN-012 | Student | Enter an Access ID of a **different** class. | Refused. |
| LN-013 | Student | Sign out, sign in again. | The Access ID gate appears again (it is per session). |
| LN-014 | Principal | Sign in. | No Access ID gate for staff. Lands on a staff page. |
| LN-015 | any | Top bar theme switch. | Switches dark/light; remembered after reload. |
| LN-016 | any | **Collapse menu**, reload. | Menu stays folded to icons; **Expand** brings it back. |
| LN-017 | any | Width 390 px: open and close the menu with the menu button. | Menu slides in and closes; no sideways scroll on any page. |
| LN-018 | Student | `/lms/settings`: **Verify now** for email. | A code or link is sent (local: dev code); email marked verified. |
| LN-019 | Student | `/lms/settings`: **Request erasure**, then **Cancel request**. | Request appears and is cancelled. |
| LN-020 | Student | Sign in at `/hire/login` with the Learn account. | Refused: the account is not a Hire account. |

## B. Student pages

| ID | As | Steps | Expected |
|---|---|---|---|
| LN-030 | Student year 3 | `/lms` Dashboard. **Continue learning**. | Tiles show numbers (not "NaN" or blank). Button opens My Learning. |
| LN-031 | Student | `/lms/roadmap`. | Four-year plan with years and modules and progress. |
| LN-032 | Student | `/lms/learning` → **Start** on a lesson → **Back**. | Lesson opens and renders text, code and checks; Back returns. |
| LN-033 | Student | `/lms/assessments` → **Start assessment** → answer all → **Submit assessment**. | Result page with score. Attempt counted. **Retake** only if attempts remain. |
| LN-034 | Student | Start an assessment and leave mid-way, come back. | Either resumes or starts a fresh attempt; never loses a submitted attempt. |
| LN-035 | Student | `/lms/assignments` **To do** → open one → answer, link, **Attach file** (a PDF under 5 MB) → **Submit**. | Status Submitted; file listed. |
| LN-036 | Faculty CSE | `/lms/assignment-studio` → that assignment → **Submissions** → open the student → marks, feedback → **Return for rework**. As the student: **Resubmit**. As faculty: **Save grade**. | Student sees "returned" with feedback, resubmits; final grade visible to the student. |
| LN-037 | Student | Try to attach an `.exe` or a file over the limit. | Refused with a clear message. |
| LN-038 | Student | `/lms/exam-prep`: **This year / All semesters**, subject filter, **Important**, **Previous papers**. | Lists change with each filter. |
| LN-039 | Student | `/lms/practice` → a problem → **Run samples** with a wrong solution, then a right one → **Submit**. | Wrong: failing samples shown. Right: accepted; rating or solved count updates. |
| LN-040 | Student | In a solved problem **Start viva** → explain → **Submit explanation**. | Viva feedback shown; **Try explaining again** works. |
| LN-041 | Student | **Show hint**, **Read the editorial**, tabs **Sheets & company sets**, **My ratings**. | Each opens and shows content. |
| LN-042 | Student | `/lms/contests` → a live contest → **Join contest** → **Submit** a solution. | Joined; submission judged; appears on the leaderboard. Past contests open read-only. |
| LN-043 | Student | `/lms/league`. | College table, Students, Rounds tabs show data or a clear empty state. |
| LN-044 | Student | `/lms/drill` → pick a topic → answer → **Next** … **See results** → **Drill again**. | Results with score; questions adapt in difficulty. |
| LN-045 | Student | `/lms/aptitude` → a section → **Start** a level → answer → **See result** → **Choose level**. | Level passes or fails; next level unlocks after a pass. |
| LN-046 | Student | `/lms/aptitude-practice`: **Speed trainer** (**Start**), **Company mocks** (**Take mock**), **Weekly test**, **Error log** (**Retry up to 10**), **Writing** (**Get feedback**), **Leaderboard**, **National / My college**. | Each tab works; wrong answers appear in Error log; leaderboard ranks. |
| LN-047 | Student | `/lms/academics` **Core subjects**: open a lesson, switch English / Telugu / Hindi, do the quiz, **Check answers**, **Try again**, **Next**. | Language switches; quiz is graded. |
| LN-048 | Student | **Doubt forum**: **Ask a doubt** (subject, one line, details). Another student answers; the asker **Accept**s. Vote. | Doubt listed; answer accepted is marked; votes count once per person. |
| LN-049 | Student | **Notes & flashcards**: **Make flashcards** → **Knew it / Didn't know**. | Deck made; review moves on. |
| LN-050 | Student | **Classes**: **Join** a scheduled class; **Recording** for a past one. | Opens the meeting link or the built-in room; attendance recorded. |
| LN-051 | Student | **Calendar**: **Add an entry** (only for me). | Entry appears only for this student. |
| LN-052 | Student | `/lms/worlds` → a world → play to the end → **See results** → **Back to worlds**. | Score shown. **Exit** mid-way works. |
| LN-053 | Student | `/lms/skill-map` → **Get my plan** → **Refresh plan** → **Email me my plan**. | Plan appears (AI); email sent (local: logged). If AI is not configured, a clear message, not a crash. |
| LN-054 | Student | `/lms/careers`. | Target roles and gaps; buttons open Practice and Plan. |
| LN-055 | Student | `/lms/resume`: fill headline, summary, phone, skills, **Add project**, **Save**, reload, **Print / PDF**. | Saved after reload; print view looks like a résumé. |
| LN-056 | Student | `/lms/readiness` and `/lms/company-prep`: open a company pack; **Submit for review** an interview experience; **Mock interview for <company>**. | Pack shows process and questions; experience is pending review; mock opens Interview Prep with that pack. |
| LN-057 | Student | `/lms/interview-prep` **Mock interview**: choose type → **Start interview** → **Read aloud** → answer by typing → **Submit answer** → **Skip** one → **End interview**. | Score and feedback per answer; **Practise again** restarts. Camera self-view toggles (browser asks permission). |
| LN-058 | Student | **Communication lab** → speak or type → **Get my score**. **Group discussion** → **Join** → **Leave**. | Score shown; join and leave update the seat count. |
| LN-059 | Student | `/lms/research` **Literature search**: keywords → **Search** → save a paper → **My library** → **Key points**, copy **IEEE** and **APA**. **My papers** → **New paper** → **Create paper** → **Open**. | Search results with pages; saved paper in library; citations copied; paper created from a template. |
| LN-060 | Student | `/lms/innovation` → **New idea** (patent) → **Create** → **Open** → **Milestones** add one → **Save**. | Idea saved with milestones; status visible. |
| LN-061 | Student | `/lms/offers` → **Record an offer** → **Save offer** → **Accept** → **Mark joined**. | Offer listed with status joined; "unverified" until staff verify (LN-142). |
| LN-062 | Student | `/lms/offers` **Soft skills** module and **LinkedIn review** → **Review my profile**. | Module quiz graded; review feedback shown. |
| LN-063 | Student | `/lms/keep-sharp`: **Got it** and **Rusty** on items, **Practise**. | Items reschedule; Practise opens practice. |
| LN-064 | Two students | `/lms/mesh`: student A **Ask**s student B on a topic; B **Accept**s; A **Mark done**. | Request flows both ways; done after. **Decline** also works. |
| LN-065 | Student | `/lms/achievements`. | XP, level, badges consistent with activity. |
| LN-066 | Student | `/lms/lessons`: type a topic → generate → **Regenerate**. | Short lesson appears; regenerate gives a new one. |
| LN-067 | Student | `/lms/tutor`: ask a question. | Answer streams in; history kept. Clear message if AI is off. |
| LN-068 | Student | `/lms/certificates` → **Download PDF**, **Print**, **Public verify**. | PDF downloads; verify page shows valid with the student's name. |
| LN-069 | Student | `/lms/wallet` → **Issue my wallet** → **Copy** → open the link in a private window → **Download PDF**, **Download JSON** → **Revoke**. | Public page shows proven strengths; after Revoke the public page says revoked. |
| LN-070 | Student | `/lms/notifications` → **Read**. Bell count drops. | Marked read. |
| LN-071 | Student | `/lms/profile` links. | Each opens the right page. |

## C. Staff and admin pages

| ID | As | Steps | Expected |
|---|---|---|---|
| LN-100 | Super admin | `/lms/admin` → **Create college** (name, code, city). | College listed; usable in User Management and Access IDs. |
| LN-101 | College Admin | `/lms/admin` → learners → **Verify** one; **Import** learners from a file. | Verified mark; import shows rows and errors before saving. |
| LN-102 | Super admin | `/lms/users` → **New user** (email, full name, temporary password, Product Learn) → **Create user**. Open the user → **Assign** role faculty, college Aravalli, branch CSE → **Assign role**. Sign in as that user. | User signs in with the temp password; sees the faculty menu for Aravalli CSE only. |
| LN-103 | Super admin | Create a user with Product **Hire**. Try to sign in to Learn with it. | Refused at Learn; works at `/hire/login`. |
| LN-104 | HOD CSE | `/lms/users` → try to assign **principal** to someone. | Not offered or refused: a HOD can only grant roles below their own and only in their department. |
| LN-105 | Principal (Aravalli) | `/lms/users`. | Sees only Aravalli people. Can grant dean, hod, faculty, tpo at Aravalli. |
| LN-106 | Company admin | `/lms/users` → assign role **outreach** to a new user. | Allowed. (Needed in 03.) |
| LN-107 | Principal | `/lms/class-teachers` → a section → **Set in-charge** → **Add** a subject teacher. | Saved; the faculty sees that class. |
| LN-108 | Super admin | `/lms/roles` → **New role** (name, description, scope College, some permissions) → **Create role**. **Clone** a built-in role → change → **Save changes**. **Delete** the custom role. | Custom role created, assignable in User Management, deletable; built-in roles cannot be deleted. |
| LN-109 | Super admin | `/lms/audit` → filter by action → **Apply** → **Verify integrity**. | Recent changes from earlier tests appear with who and when; integrity check passes. |
| LN-110 | Super admin | `/lms/erasure` with the request from LN-019 (make a new one): **Refuse** one; for another **Approve and erase**. | Refused moves to Refused. Approved: the student's personal data is replaced (name "Removed", email anonymised); moves to Erased. **Retry** on Unfinished. |
| LN-120 | College Admin | `/lms/access-codes` → college, class → label → **Generate**. **Deactivate**, try it as a student, **Activate**, **Regenerate**. | Deactivated code is refused at the gate; regenerated code works and the old one no longer does. |
| LN-121 | Principal | `/lms/institution-analytics`. | Only Aravalli data. Charts load. |
| LN-122 | HOD CSE | `/lms/institution-analytics`. | Only CSE department data. |
| LN-123 | Faculty | `/lms/institution-analytics`. | Only their classes. |
| LN-124 | TPO | `/lms/placement`. | Readiness for their college. |
| LN-130 | TPO | `/lms/placement-prep` **Readiness board**: filters **Ready to send / Needs training / Not eligible**, **Search**, **CSV**. | Lists filter; CSV downloads. |
| LN-131 | TPO | **Company packs** → **New company pack** (name, package, roles, minimum CGPA, branches, coding level, about, notes) → **Save pack** → edit → delete. | Pack appears to students in Company Prep; edit and delete work. |
| LN-132 | TPO | **Group discussions** → **Schedule GD** (topic, start, minutes, seats 3-15, link or venue) → students join (LN-058) → **Participants** → **Save score** / **AI score**. | GD listed; scores saved and visible to students. |
| LN-133 | TPO | **Experiences** → **Approve** the student's experience from LN-056; **Reject** another. | Approved one shows in Company Prep; rejected one does not. |
| LN-134 | HOD | `/lms/research-cell` → **Review queue** → open the paper from LN-059 → review. | Student sees the review. |
| LN-135 | HOD | `/lms/innovation` → the idea from LN-060 → **Ask for changes**, then **Accept**. | Student sees each decision. |
| LN-136 | Faculty | `/lms/academics` → **Schedule a class** (with meeting link; another with the built-in video room) → later **Attendance**. Answer a doubt. Add a college calendar entry (holiday). | Students see the class and holiday; attendance lists joiners. |
| LN-137 | Trainer | `/lms/league` → **New league** → **Save league** → **Edit** → attach a contest. | League listed; contests appear in Rounds. |
| LN-138 | Principal | `/lms/accreditation` → dates → **Show evidence** → **Download workbook**. | Evidence list; Excel workbook downloads and opens. |
| LN-140 | Faculty | `/lms/assignment-studio` → **New assignment** for CSE year 3 with rubric (**Add criterion**), late allowed → **Create**. | Students of CSE year 3 (only) see it. |
| LN-141 | Trainer | `/lms/contest-studio` → **New contest** (rated, hide problems) → **Create contest**. **Editorials** → **Write** → **Save editorial**. After students submit: **Copy check** → **Run copy check** → **Compare code** → **Copied** / **Not copied**. | Contest appears to students at the start time; hidden problems not in the practice bank; copy check pairs listed; decision recorded. |
| LN-142 | TPO | `/lms/offers` (staff) → the student's offer → **Verify**; then **Unverify**; revoke. | Student sees verified / unverified. |
| LN-143 | Faculty | `/lms/syllabus-studio` → **Add syllabus** → **Create** → **Add unit** → add questions → **Delete** a question. | Students see the syllabus questions in Exam Prep. |
| LN-144 | Content author (trainer) | `/lms/course-builder` → topic → **Add resource**; lesson editor: **Text**, **Code**, **Callout**, **Check**, AI generate, **Append**, preview, **Save material**. | Lesson saved; students see it in My Learning. |
| LN-145 | Super admin | `/lms/curriculum` → **Create curriculum** → **Module** → **Publish**. | Curriculum appears in students' Roadmap. |
| LN-146 | Trainer | `/lms/trainer`: mark learners **Present / Absent**; **Year check**; **Add career target**; build an assessment (**Add question**, **Create assessment**); **Grade** an answer. | Saved; the new assessment appears to students. |
| LN-147 | Super admin | **Switch to Hire** in the menu. | Opens `/drive` (Hire); the Learn menu is gone. |
