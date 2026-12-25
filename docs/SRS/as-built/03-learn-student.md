# Part 3: LARE Learn, student screens

Who for every screen in this part: **student** (signed in, consented, past the Access ID gate),
unless stated. A student sees only their own data; any API call for another learner's data is
refused ("You can only view your own …").

## 3.1 Dashboard · SCR-STU-01 · `/lms`

| # | Element | Type | On click / input | Rules | Result |
|---|---|---|---|---|---|
| 1 | Greeting, level, XP, streak | display | | from gamification | |
| 2 | Progress tiles (modules done, assessments, coding solved, attendance) | display | | numbers never blank or "NaN"; zero shown as 0 | |
| 3 | **Continue learning / Start learning** | button | opens My Learning at the next lesson | label "Start" when nothing is started | |
| 4 | **Go to My Learning** | button | opens `/lms/learning` | | |

## 3.2 My Roadmap · SCR-STU-02 · `/lms/roadmap`

| # | Element | Type | On click / input | Rules | Result |
|---|---|---|---|---|---|
| 1 | Years 1-4 with modules and skills | display | select a year or module | follows the curriculum published for the student's class (cohort) | progress per module. |

## 3.3 My Learning · SCR-STU-03 · `/lms/learning`; Lesson · SCR-STU-04 · `/lms/lesson/<id>`

| # | Element | Type | On click / input | Rules | Result |
|---|---|---|---|---|---|
| 1 | Module and lesson list | list | | lessons of the student's curriculum and branch | |
| 2 | **Start** | button | opens the lesson | | progress recorded when opened and completed. |
| 3 | Lesson blocks: text, code, callout, check | display, quiz | answer a check | | right or wrong shown; completion recorded. |
| 4 | **Back** | button | returns | | |

## 3.4 Assessments · SCR-STU-05 · `/lms/assessments`

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Assessment list (title, area, pass %, time, attempts left) | list | | only assessments set for the student | |
| 2 | **Start assessment** | button | shows the intro then the questions, starts the timer | attempts remaining | "No attempts remaining". |
| 3 | Questions (single, multiple choice, short answer, code) | inputs | answer | | |
| 4 | **Submit assessment** | button | submits all answers | once per attempt; auto-submit at time out | "Attempt already submitted"; Result screen with score, pass or fail, per-question feedback. |
| 5 | **Retake** | button | starts a new attempt | attempts remaining | |
| 6 | **Back** | button | to the list | | |

## 3.5 Assignments · SCR-STU-06 · `/lms/assignments`

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | **To do (n)** / **All (n)** | filter | | | |
| 2 | Assignment card | button | opens it: instructions, due date, max marks, rubric | | |
| 3 | Answer / notes | text | | | |
| 4 | Link (GitHub, Drive, deployed app) | url | | web address | |
| 5 | **Attach file / Replace file** | file | uploads through the files service | allowed types and size (part 8) | "Blocked file type", "File exceeds size limit". |
| 6 | **Submit / Resubmit** | button | submits | at least one of answer, link, file; before the due date unless late work is accepted (then marked late); not after grading | "Write an answer, add a link or attach a file", "The deadline has passed", "This assignment is closed", "This submission is already graded". |
| 7 | Grade and feedback | display | | after the teacher grades or returns for rework | |
| 8 | **Back / All assignments** | button | | | |

## 3.6 Exam Prep · SCR-STU-07 · `/lms/exam-prep`

| # | Element | Type | On click / input | Rules | Result |
|---|---|---|---|---|---|
| 1 | **This year / All semesters** | toggle | | | |
| 2 | Subject list, **All subjects** | filter | | from syllabi of the student's university, regulation and programme | |
| 3 | **All questions / Important / Previous papers** | tabs | | | questions by unit with marks; linked lessons open `/lms/lesson/<id>`. |

## 3.7 Coding Practice · SCR-STU-08 · `/lms/practice`

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Tabs **All problems / Sheets & company sets / My ratings** | tabs | | | |
| 2 | Problem list with filters (difficulty, topic, solved) | list | open a problem | | |
| 3 | Code editor, language select | editor | | language must be allowed for the problem | "Language not allowed for this problem". |
| 4 | **Run samples** | button | runs against sample tests | code required | per-test pass or fail, output; "No code to run". |
| 5 | **Submit** | button | runs all hidden tests | | verdict, solved count and rating update. |
| 6 | **Show hint** (levels 1-3) | button | reveals the next hint | in order; practice only, never in contests | "Take the earlier hint first", "Hints are not available for contest problems". |
| 7 | **Read the editorial** | button | | after at least one attempt | "Submit an attempt first to unlock the editorial", "No editorial for this problem yet". |
| 8 | **Start viva** → explanation → **Submit explanation** / **Try explaining again** | buttons | AI checks the student explains their own code | after a submission | "Submit your solution before the viva", "Write your explanation first"; feedback shown. |
| 9 | **Back to bank**, **My Skill Map** | buttons | | | |
| 10 | My ratings: platform handle (LeetCode, Codeforces…) | form | links external ratings | handle format per platform; refresh at most every 30 minutes | "That does not look like a … handle", "Ratings were updated in the last 30 minutes". |

## 3.8 Contests · SCR-STU-09 · `/lms/contests`

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Tabs **Contests** (**Live now / Coming up / Past contests**), **Ratings** | tabs | | | |
| 2 | **Join contest** | button | joins | contest running | "The contest is not running", "This contest has ended". |
| 3 | Problem, editor, **Submit** | editor, button | judged | joined first; at most 60 submissions; problem belongs to the contest | "Join the contest first", "You have used all 60 submissions", "Write some code first", "The judge is busy; try again in a moment". |
| 4 | Leaderboard | display | | | |
| 5 | **Back / All contests** | buttons | | | |

## 3.9 Inter-college League · SCR-STU-10 · `/lms/league`

Tabs **College table**, **Students**, **Rounds** (contests in the league, linked to `/lms/contests?c=<id>`). Read only for students.

## 3.10 Adaptive Drill · SCR-STU-11 · `/lms/drill`

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Topic buttons, **Mixed set** | buttons | start a drill | | |
| 2 | Question, options, **Next** / **See results** | quiz | | difficulty adapts to answers | "Drill already finished", "Unexpected question" if out of step. |
| 3 | **Drill again**, **Keep Sharp**, **Skill Map** | buttons | | | |

## 3.11 Aptitude Ladder · SCR-STU-12 · `/lms/aptitude`

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Sections (quantitative, logical, verbal…), **All topics** | buttons | | | |
| 2 | Level 1, 2, 3: **Start / Practise** | button | starts a level drill | level N needs level N-1 cleared | "Clear level N first", "Level must be 1, 2 or 3". |
| 3 | **Next**, **See result**, **Choose level** | buttons | | | pass or fail; next level unlocks. |

## 3.12 Aptitude Practice · SCR-STU-13 · `/lms/aptitude-practice`

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **National / My college** | scope of leaderboards | | |
| 2 | **Speed trainer**: topic, questions, difficulty, **Start** | timed set | difficulty easy, medium, hard | "Difficulty must be easy, medium or hard", "No questions are available for this yet". |
| 3 | **Company mocks**: **Take mock / Try again** | company-pattern test | | "Unknown test pattern". |
| 4 | **Weekly test**: **Take this week's test** | one per week, time limited | | "You have already taken this week's test", "Your time for this week's test is over". |
| 5 | **Error log**: **Retry up to 10**, **Retry topic** | re-asks wrong questions | | "Your error log is clear". |
| 6 | **Concepts**: videos | staff add videos (https) | staff only | "Only trainers and staff can add videos", "Give a full https:// link". |
| 7 | **Writing**: task, text, **Get feedback** | AI feedback on writing | enough text; 20 a hour | "Write a little more before asking for feedback", "You have sent 20 pieces this hour; try again later". |
| 8 | **Leaderboard** | ranks | | |
| 9 | **Previous / Next / Back** | question navigation | | |

## 3.13 Academics · SCR-STU-14 · `/lms/academics`

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Core subjects**: topic, language **English / తెలుగు / हिन्दी** | shows the lesson in that language | | |
| 2 | Topic quiz, **Check answers**, **Try again**, **Next: <topic>** | grades the quiz | every question answered | "Answer every question". |
| 3 | **Doubt forum**: **Ask a doubt** (Subject, one line, Details) | posts a doubt | subject required | "Choose a subject"; the AI tutor may answer once per language. |
| 4 | Answer, vote (▲), **Accept** | answers, votes, marks the accepted answer | no voting for own post; only asker or faculty accept | "You cannot vote for your own post", "Only the asker or faculty can accept an answer". |
| 5 | **Notes & flashcards**: paste text, **Make flashcards** | AI builds notes and a deck | at least 40 words; at most 100 decks | "Paste at least 40 words…", "You have 100 decks. Delete some first.". |
| 6 | Deck review **Knew it / Didn't know**, **All decks** | spaced review | | |
| 7 | **Classes**: **Join**, **Recording**, **Leave** | joins a live class (link or built-in room) | join from 10 minutes before start | "The class has not started yet. Join from 10 minutes before the start.", "The class has ended and no recording is attached yet.". |
| 8 | **Calendar**: **Add an entry / a reminder** (title, type, date, time, to date, **Only for me**) | adds a personal or college entry | dates YYYY-MM-DD, end after start, range up to 400 days | "The end date is before the start date". |

## 3.14 Practice Worlds · SCR-STU-15 · `/lms/worlds`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | World cards | open a world (scenario practice) | | |
| 2 | Step, answer, **Continue** / **See results** | answer each step once | | "Step already answered", "Run already completed". |
| 3 | **Exit**, **Back to worlds**, **Skill Map** | | | |

## 3.15 My Skill Map · SCR-STU-16 · `/lms/skill-map`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Skill strengths chart | | from assessments, coding, drills | |
| 2 | **Get my plan** / **Refresh plan** | AI study plan | | "The AI is busy right now — please try again in a moment." |
| 3 | **Email me my plan** | emails the plan | | "Sent". |
| 4 | **Coding Practice**, **Start coding practice**, **Take an assessment** | open those pages | | |

## 3.16 Career Readiness · SCR-STU-17 · `/lms/careers`

Target career roles with required skills and the student's gap. **Practice**, **Plan**, links to Skill Map, Coding Practice, Assessments. Unknown role: "Career role not found".

## 3.17 Resume Builder · SCR-STU-18 · `/lms/resume`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Headline, Summary, Phone, Location, Extra skills, Achievements | type | links must be web addresses | "Links must be web addresses". |
| 2 | Education, experience rows: **Add** / remove | | row limits per section | |
| 3 | **Add project** / remove project | | | "Project not found". |
| 4 | **Save** | saves | | |
| 5 | **Print / PDF** | print layout (template "modern") | | |

## 3.18 Placement Readiness · SCR-STU-19 · `/lms/readiness`; Company Prep · SCR-STU-20 · `/lms/company-prep`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | Readiness score per company pack | opens the pack | packs of the student's college | |
| 2 | Pack: Selection process, Aptitude pattern, Past questions, Interview experiences from seniors | display | only approved experiences | |
| 3 | Share experience: Year, Role, Result, Tips, rounds → **Submit for review** | sends to the TPO | limited per company per student | "You have already shared experiences for this company". |
| 4 | **Mock interview for <company>** | opens Interview Prep with the pack | | |
| 5 | **My readiness**, **All companies** | navigation | | |

## 3.19 Interview Prep · SCR-STU-21 · `/lms/interview-prep`

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Mock interview**: Interview type (technical, HR, managerial), Answer by (typing or speaking), Role, Company | | at most 8 mock interviews a day | "You can start 8 mock interviews a day. Try again tomorrow." |
| 2 | **Start interview** | first question | | |
| 3 | **Read aloud** | speaks the question | browser speech | |
| 4 | **Start speaking / Continue speaking / Stop** | records speech to text | microphone permission | "We could not hear enough. Speak for longer, or check your microphone." |
| 5 | **Camera self-view / Hide camera** | shows the camera to the student only; nothing is uploaded | camera permission | |
| 6 | **Submit answer**, **Skip** | next question | answer the current question | "Answer the current question", "All questions are answered". |
| 7 | **End interview** | scores the interview | | score and feedback per answer; **Practise again**. |
| 8 | **Communication lab**: passage or topic, speak, **Get my score**, **Reset** | | daily limit | "That's enough practice for today. Come back tomorrow." |
| 9 | **Group discussion**: list, **Join / Full**, **Leave**, **Open room**, **Send my points** | joins a GD scheduled by the TPO | join and leave before start; points only during the GD | "This GD is full", "Joining closes when the GD starts", "Your speech can be sent only during the GD". |

## 3.20 Research Studio · SCR-STU-22 · `/lms/research`

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **Literature search**: Topic or keywords, From year, **Search**, **Previous / Next** | searches scholarly sources | 3+ characters; rate limited | "Type at least 3 characters to search", "Search limit reached. Try again in a while." |
| 2 | Save to library | adds a paper | at most 500 | "Your library is full (500 papers). Remove some first." |
| 3 | **My library**: **Key points**, copy **IEEE**, **APA**, **Open** | AI summary of the abstract, citations | abstract needed | "This paper has no abstract to summarise. Add your own notes instead." |
| 4 | **My papers**: **New paper** (Working title, Template, Research area) → **Create paper** → **Open** | paper editor by sections, authors, references | at most 10 papers, 6 student authors | "You can have at most 10 papers". |
| 5 | Submit for guide review | | abstract 50+ words, no empty section, 1+ reference | "Write an abstract of at least 50 words before submitting", "Some sections are still empty: …", "Add at least one reference"; locked while with the guide: "The paper is with the guide. Edit it after they review it." |
| 6 | Send to a journal or conference; track status; DOI | | approved first; one active venue | "Get the paper approved by a guide before sending it to a venue", "Add the DOI or the link to the published paper". |
| 7 | **Journals & conferences** | list of venues of the college | | |

## 3.21 Patents & Startups · SCR-STU-23 · `/lms/innovation`

| # | Element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **New idea**: Title, Track (patent or startup), From project or paper, Problem, Customers and revenue model | **Create** | at most 5 ideas per track; title required | "You can have at most 5 ideas on this track", "Give the idea a title". |
| 2 | **Open**, tabs **Idea / Milestones / Team** | | | |
| 3 | Prior-art links: **Add** / remove, **Search** | | http(s) links | "Prior-art links must start with http:// or https://". |
| 4 | **Save**, **Save answers** | | team only; not while with the cell | "It is with the cell; it can be edited again if changes are requested". |
| 5 | Team: add teammate by roll number / remove | | owner only; at most 5 | "No student with that roll number in your college", "At most 5 people per idea". |
| 6 | Submit to the cell | | problem, solution and novelty filled | "Fill in the problem, the solution and what is new first". |
| 7 | Milestones: milestone, date, application / reg. no, note | | after the cell accepts; date not in future; number required | "Milestones are recorded after the cell accepts the idea", "The date cannot be in the future". |

## 3.22 Offers & Workplace · SCR-STU-24 · `/lms/offers`

| # | Tab / element | On click / input | Rules | Result and messages |
|---|---|---|---|---|
| 1 | **My offers**: **Record an offer** (Company, Role, Type, Stipend per month ₹, CTC lakhs a year, Location, Offer letter link https, Offer date, Joining date) → **Save offer** / **Cancel** | | required fields; CTC for full-time; at most 20 | "Company is required", "Give the CTC in lakhs a year", "The offer letter link must start with https://", "You can record at most 20 offers". |
| 2 | **Accept / Decline / Mark joined** | status change | valid transitions; only one joined | "An offer that is … cannot become …", "You have already marked another offer as joined". |
| 3 | **Offer letter** | opens the link | | |
| 4 | Verified badge | set by the placement cell | verified offers cannot be edited or deleted by the student | "A verified offer's details can only be changed by the placement cell". |
| 5 | Workplace tasks | onboarding tasks per offer | up to 30, https links | |
| 6 | **Soft skills**: module, quiz, **Try again**, **← All modules** | | every question answered | "Answer every question". |
| 7 | **LinkedIn review**: Headline, About → **Review my profile** | AI review | text required | "Paste your headline or About section". |

## 3.23 Smaller student pages

| Screen | Address | Elements and behaviour |
|---|---|---|
| SCR-STU-25 Keep Sharp | `/lms/keep-sharp` | due review items; **Got it** (pushes the next review later), **Rusty** (sooner), **Practise**, **My Skill Map**. |
| SCR-STU-26 Peer Mesh | `/lms/mesh` | peers strong in a topic; **Ask** (cannot ask yourself: "You can't request yourself"); incoming **Accept / Decline** (mentor only, once: "Already responded"); **Mark done**. |
| SCR-STU-27 Achievements | `/lms/achievements` | XP, level, badges by category. |
| SCR-STU-28 Micro-Lessons | `/lms/lessons` | topic input, generate (topic required: "A topic is required"), **Regenerate**; AI busy message when unavailable. |
| SCR-STU-29 AI Tutor | `/lms/tutor` | chat; history per session; other users' sessions refused ("Not your session"). |
| SCR-STU-30 Certificates | `/lms/certificates` | list; **Download PDF**, **Print**, **Public verify** (opens `/verify/<id>`), **Verify**. |
| SCR-STU-31 My Wallet | `/lms/wallet` | **Issue my wallet** (verifiable credential of proven skills), **Copy** link, **Open** (public `/verify/wallet/<id>`), **Download PDF**, **Download JSON**, **Refresh**, **Revoke** (public page then shows revoked). "Issue your wallet first" before export. |
| SCR-STU-32 Notifications | `/lms/notifications` | list newest first; **Read** marks one read; the bell shows the unread count. |
| SCR-STU-33 My Profile | `/lms/profile` | summary; buttons to Skill Map, Career Readiness, Achievements, My Wallet, Certificates. |

## 3.24 Public verification pages

| Screen | Address | Behaviour |
|---|---|---|
| SCR-PUB-01 Certificate verify | `/verify/<id>` | shows holder, course, date, status (valid or revoked); **Print**. Unknown: "Certificate not found". |
| SCR-PUB-02 Wallet verify | `/verify/wallet/<id>` | proven strengths, viva-verified coding; revoked wallets say so. |
