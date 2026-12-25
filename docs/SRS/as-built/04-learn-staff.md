# Part 4: LARE Learn, staff and admin screens

Data reach applies to every screen: platform admins see all colleges; principal, dean,
college_admin, tpo their college; hod their department; faculty their classes; trainer their
assigned classes. Calls outside reach are refused ("Outside your college scope",
"Outside your scope").

User Management, Class Teachers, Roles & Permissions, Audit Trail and Erasure Requests are in
part 2.

## 4.1 Institution · SCR-STF-01 · `/lms/admin`

Who: super_admin, company_admin, college_admin, trainer.

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Colleges list | list | select a college | | |
| 2 | Name, Code, City + **Create college** | form | creates a college | platform admins; id and name required; unique | "id and name are required", "This college already exists". |
| 3 | Branches (departments) | list, add | adds a branch | code unique in the college | "Branch code already exists". |
| 4 | Learners tab | list | filter by year, branch, section | | |
| 5 | **Verify** | button | marks a learner verified | | |
| 6 | **Import …** | file | imports learners (CSV/Excel) with preview | roll number unique per college | "Roll number already exists in this college". |
| 7 | Timetable slots | form | | no overlap per branch and week | "Slot already exists for this branch/week". |

## 4.2 Access IDs · SCR-STF-02 · `/lms/access-codes`

Who: super_admin, company_admin, college_admin, tpo, trainer.

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | College, Class / Cohort, Label (optional) | form | | | |
| 2 | **Generate** | button | makes a unique code for that class | | code listed; "Could not generate a unique code" on rare clash. |
| 3 | **Deactivate / Activate** | button | toggles the code | | deactivated codes are refused at the gate. |
| 4 | **Regenerate** | button | replaces the code | | the old code stops working at once. |
| 5 | Copy | button | copies the code | | |

## 4.3 Institution Analytics · SCR-STF-03 · `/lms/institution-analytics`; Placement Readiness · SCR-STF-04 · `/lms/placement`

Who: super_admin, company_admin, college_admin, principal, dean, hod, tpo, faculty, trainer.
Charts and tables of learning, assessment, coding, attendance and readiness, clipped to the
viewer's reach. Filters by college, branch, year, section within reach. Rankings of colleges for
platform admins only.

## 4.4 Placement Prep · SCR-STF-05 · `/lms/placement-prep`

Who: super_admin, company_admin, college_admin, tpo, trainer, faculty, hod.

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Readiness board**: Company, Year, Search, filters **All / Ready to send / Needs training / Not eligible**, **Search**, **CSV** | lists students by readiness for a pack | own college | CSV downloads. |
| 2 | **Company packs**: **New company pack** | form: Company name, Package, Roles (comma separated), Minimum CGPA, Branches (codes, blank = all), Coding level, About the company, Coding round notes, round list (**Add** / remove), question lists by type (Technical, HR, Managerial, Aptitude, Coding, Group discussion) | | |
| 3 | **Save pack**, **Close**, edit, delete | | own college's packs | "Not your college's pack". |
| 4 | **Group discussions**: **Schedule GD** (Topic, Starts at, Minutes, Seats 3-15, Meeting link online or Venue offline, Brief) → **Schedule** | | future time; https link | "Pick a time in the future", "The meeting link must start with https://". |
| 5 | GD row: **Participants**, scores per participant, feedback, **Save score**, **AI score** | | moderator or college staff; AI score needs transcripts | "Only the moderator or the college's staff manage this GD", "No one has sent their speech yet". |
| 6 | **Experiences**: students' interview experiences, **Approve / Reject** | | | approved ones appear in Company Prep. |

## 4.5 Student Research · SCR-STF-06 · `/lms/research-cell`

Who: super_admin, company_admin, college_admin, principal, dean, hod, faculty, trainer, tpo.

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Review queue** → **Open** a paper | read sections, versions, comments | guide of the college; one guide per paper | "Only a guide of this college can review", "… already guides this paper". |
| 2 | Approve / Ask for changes (note) | | submitted papers only; note required to ask for changes | "Only a submitted paper can be reviewed", "Say what to change". |
| 3 | **Research output** | papers and publications of the college | | |
| 4 | **Journals & conferences** | add and edit venues | own college | "You can add venues only for your own college". |

## 4.6 Patents & Startups (staff) · SCR-STF-07 · `/lms/innovation`

Who: super_admin, company_admin, college_admin, principal, dean, hod, faculty, tpo (acting as the IPR / incubation cell).

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Ideas of the college by track and status | **Open** | own college | "Not your college". |
| 2 | **Accept**, **Ask for changes**, **Decline** | decision with note | note required for changes or decline | "Say what to change or why it was declined". |
| 3 | Verify milestones | | cell only | "Only the cell can verify milestones". |
| 4 | Disclosure form | patent track only | | "The disclosure form is for the patent track". |

## 4.7 Academics & Classes (staff) · SCR-STF-08 · `/lms/academics`

Who: super_admin, company_admin, college_admin, principal, dean, hod, faculty, trainer.

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Schedule a class**: Title, Starts, Minutes, Your name as shown, Audience, Year (optional), Meeting link (https) or **Use the built-in video room** → **Schedule** | | faculty; title and start; a room or link | "Only faculty can schedule classes", "Give a title and a start time", "Use the built-in room or give a meeting link". |
| 2 | **Attendance** of a class | list of who joined | | |
| 3 | Answer doubts; accept answers | | | |
| 4 | Calendar: college entries (Type: holiday, exam, event…) | | staff for college-wide entries | |

## 4.8 Inter-college League (staff) · SCR-STF-09 · `/lms/league`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **New league / Close**: League name, Season, Best students counted per college, About → **Save league** | | | |
| 2 | **Edit**, **Cancel**, **All leagues** | | | |
| 3 | Attach / detach a contest | | only open contests for every college; one league per contest | "Only open contests (for every college) can be part of a league", "This contest is already in another league". |

## 4.9 NAAC & NBA Evidence · SCR-STF-10 · `/lms/accreditation`

Who: super_admin, company_admin, college_admin, principal, dean.

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | College, From, To | | dates YYYY-MM-DD; end after start; at most 5 years; own college | "Choose a period of at most five years", "You can export only your own college". |
| 2 | **Show evidence** | lists evidence by NAAC / NBA criterion (events, activity files, results, placements, research, innovation) | | |
| 3 | **Download workbook** | Excel workbook, one sheet per criterion | | "Preparing…" while building. |

## 4.10 Offers & Placements (staff) · SCR-STF-11 · `/lms/offers`

Who: super_admin, company_admin, college_admin, tpo, principal, dean, hod.

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Offers**: filters (Verification, Status), list | | own college | "You can only see your own college". |
| 2 | **Verify**, **Unverify**, Revoke | sets verification | | verified offers are locked for the student. |
| 3 | Workplace tasks for a student | add tasks | placement-cell tasks cannot be removed by students | |
| 4 | **Soft skills progress** | per student | | |

## 4.11 Content authoring

### Course Builder / Content Studio · SCR-STF-12 · `/lms/course-builder`, `/lms/content-studio`

Who: super_admin, company_admin, college_admin, trainer, faculty, hod.

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Roadmap / Curriculum select, topics, **Topic** | add a topic | | |
| 2 | **Add resource** | adds a material (file, link, lesson) | own assigned branches | "You can only add materials for your assigned branches". |
| 3 | Lesson editor: **Text**, **Code**, **Callout**, **Check** blocks | add blocks | | |
| 4 | AI generate, **Append** | AI drafts or appends content | | |
| 5 | Preview toggle, **Save material** | | | |

### Curriculum Studio · SCR-STF-13 · `/lms/curriculum`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Curriculum name + **Create curriculum** | | | |
| 2 | Years, **Module** (with audience) | add modules per year | one definition per year | "Year already defined". |
| 3 | **Publish** | makes it live for mapped classes | not empty; published is read-only (new version to change) | "Cannot publish an empty curriculum", "Published curriculum is immutable; create a new version". |
| 4 | Map to a class | | published only | "Only published curricula can be mapped to a cohort". |

### Assignments studio · SCR-STF-14 · `/lms/assignment-studio`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **New assignment**: Title, Type, Subject, Instructions, Due, Max marks, College, Branch, Cohort, Year, **Accept late submissions** | | own college; due an ISO date-time | "You can set assignments only for your own college". |
| 2 | Rubric: **Add criterion**, remove | | rubric marks add up to max marks | "Rubric marks must add up to the assignment's max marks". |
| 3 | **Create** | | | visible to the chosen audience. |
| 4 | Open/close toggle | | | closed assignments refuse submissions. |
| 5 | **Submissions · n to grade** → a submission: Marks (out of max) or per-criterion scores, Feedback | | every criterion scored; within max | "Score every rubric criterion", "Marks are out of …", "Enter the marks". |
| 6 | **Save grade**, **Return for rework** | | | student sees grade or rework request. |
| 7 | **Back / All assignments** | | | |

### Contest Studio · SCR-STF-15 · `/lms/contest-studio`

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **New contest**: Title, Description, Starts, Ends, College, Problems, **Rated contest**, **Hide these problems from the practice bank until I release them** → **Create contest** | | end after start; at most 14 days; problems from the bank; own college | "The contest must end after it starts", "A contest can run for at most 14 days", "Some problems are not in the practice bank". |
| 2 | Change times | | before start only | "Times can change only before the contest starts". |
| 3 | Release problems | | after the end | "Release problems after the contest ends". |
| 4 | **Editorials**: **Write / Edit** (Approach, Complexity, Video link, Reference solution) → **Save editorial** | | http(s) video link | "Video link must start with http:// or https://". |
| 5 | **Copy check**: **Run copy check**, **Compare code / Hide code**, **Copied / Not copied** | flags similar code | decide all flags before ratings; flags fixed after ratings | "Decide the N plagiarism flag(s) first". |
| 6 | **Ratings**: apply ratings | | rated contests, after the end, once | "This contest is unrated", "Ratings were already applied". |
| 7 | **Leaderboard**, **Problems** | | | |

### Syllabus & Exam Prep · SCR-STF-16 · `/lms/syllabus-studio`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Add syllabus**: University, Regulation, Programme, Subject code, Subject name, Semester, Credits, Branch, Units → **Create** | | own college; unit numbers unique | "You can add syllabi only for your own college", "Unit numbers must be unique". |
| 2 | **Open / View**, **Back**, **All syllabi**, **Delete** | | | |
| 3 | **Add unit**; link lessons | | lessons must exist | "Some lessons do not exist". |
| 4 | Questions: Unit, Type, Marks, Exam, text → **Add … question**; delete | | unit of this syllabus | "Unit does not belong to this syllabus". |

## 4.12 Trainer Console · SCR-STF-17 · `/lms/trainer`

Who: super_admin, company_admin, college_admin, trainer.

| # | Element | On click / input | Rules | Result |
|---|---|---|---|---|
| 1 | Learners of assigned classes, **Present / Absent** | marks attendance | | |
| 2 | **Year check** | computes year completion for a learner | | |
| 3 | Career target: Role title, Description, Required skills → **Add career target** | | | appears in students' Career Readiness. |
| 4 | Assessment builder: Title, Dimension / area, Passing %, Time limit (min), Attempts allowed, Topics, **Add question** → **Create assessment** | | | appears in students' Assessments. |
| 5 | Answer grading: Answer id, Score → **Grade** | grades a manual answer | within the item weight | "Score exceeds item weight". |
