# Test cases: LARE Hire (recruitment drives)

Read [README.md](README.md) first. Hire has its **own accounts**: a Learn login does not work
here and a Hire login does not work in Learn.

Prepare (as super admin in Learn, `/lms/users` → **New user**, **Product: Hire**):

| Account | Role |
|---|---|
| `qa.recruiter@...` | recruiter |
| `qa.recruiter2@...` | recruiter (a second, unrelated recruiter) |
| `qa.interviewer@...` | recruiter, used as interviewer inside one drive |

Candidates are made in the tests (register or walk-in).

Drive status: **draft** (being set up) → **open** (needs at least one round) → **closed**.
The walk-in page registers people for the drive that is open now.

## A. Recruiter: set up a drive

| ID | As | Steps | Expected |
|---|---|---|---|
| HR-001 | Recruiter | `/hire/login` → sign in. | Lands in Hire; menu **Recruiter**: Manage Drives, Drive Access IDs, Question Bank. No Learn pages. |
| HR-002 | Recruiter | `/drive/recruiter/drives` → **New drive** (company name, drive title, venue, reporting time) → **Create drive**. | Drive in draft. **Open console** opens it. |
| HR-003 | Recruiter | Console **Configure**: role title, CTC, positions, required skills, minimum CGPA 6.5, max backlogs 0, branches "CSE, ECE", passing year, max age, top % by assessment, stages; **Add role**; **Add stage**; **Save pipeline**, **Save criteria**; competency model (**Add competency**, **Save model**); PPO conversion (**Save PPO config**). | Saved after reload. |
| HR-004 | Recruiter | Try to open the drive with no rounds. | Refused: add at least one round first. |
| HR-005 | Recruiter | `/drive/recruiter/questions` → **Add question**: an MCQ and a coding question (stem, options/answer, tests). **Generate** questions with AI. **Template**. | Questions saved; AI questions appear as drafts (or a clear message without AI); **Activate** makes a draft usable. |
| HR-006 | Recruiter | Build an exam: sections, **Add ... to this section**, title, time 30 min, pass 60 % → attach to the drive → **Create exam (N questions)**. | Exam listed under the drive. |
| HR-007 | Recruiter | Console **Rounds** → **Add** an aptitude round using the exam, and an interview round → **Publish round**. | Rounds listed in order. |
| HR-008 | Recruiter | Open the drive (status open). | Status open; walk-in page now registers for it. |
| HR-009 | Recruiter | `/drive/recruiter/access-codes` → choose the drive → **Generate**; **Deactivate** → **Activate**; **Regenerate**. | Same behaviour as Learn Access IDs: inactive or old codes are refused at the gate. |
| HR-010 | Recruiter | Console → assign `qa.interviewer` to the drive (**Find**, **Assign**); later **Remove**. | Interviewer sees only this drive. |

## B. Candidate: join and take the test

| ID | As | Steps | Expected |
|---|---|---|---|
| HR-020 | new person, private window | `/hire/register` → full name, email, password → **Create account**. Consent (**I am 18 or older**, **I agree, continue**). | Signed in to Hire; menu: My Drives, Matched Opportunities. |
| HR-021 | that candidate | At `/drive/access-gate` enter the Drive Access ID from HR-009. Wrong code first. | Wrong refused; right code shows the drive in **My Drive**. |
| HR-022 | candidate | `/drive/profile`: full name, phone, branch CSE, CGPA 7.2 → **Save changes**. | Saved. Eligibility for the drive updates. |
| HR-023 | walk-in, private window | `/drive/attend` → first name, last name, email, phone, roll number → **Continue to assessment**. | A **Student ID** is shown; continues to the test. |
| HR-024 | same walk-in, later | `/drive/attend` again with the same email and phone. | Asks for the **code from your email** (local: dev code). With it, back in. Without it, nothing changes. |
| HR-025 | someone else | `/drive/attend` with that email and a different phone. | Refused: email registered with a different phone. |
| HR-026 | walk-in | Sign back in with **Student ID** and phone (+ emailed code). | Back in. |
| HR-027 | candidate | **My Drive** → **Start** → **Start test** → answer MCQs, **Run sample tests** on the coding question → **Previous**, **Next section** → **Submit exam**. | Submitted; score recorded; **Back to my drives**. The timer ends the test when time is up. |
| HR-028 | candidate | During the test switch tabs several times / paste a lot of code. | Anti-cheat events recorded for the recruiter (Evidence); the test is not lost. |
| HR-029 | candidate | Try to open the test again after submitting. | Not allowed to retake (unless the round allows). |
| HR-030 | candidate | `/drive/opportunities`. | Drives that match their skills with a match %. |
| HR-031 | candidate | Sign in at `/learn/login` with the Hire account. | Refused. |

## C. Recruiter: run the drive

| ID | As | Steps | Expected |
|---|---|---|---|
| HR-040 | Recruiter | Console **Command**. | Counts and next actions for the drive. |
| HR-041 | Recruiter | **Pipeline**. | Registered → ... → Selected with counts; ineligible count shown. |
| HR-042 | Recruiter | **Candidates**: filter applied, shortlisted, in round, selected, rejected; **This drive / All drives**; open a candidate; **Shortlist candidate**; **Advance a round**. | Status changes reflect in the pipeline. |
| HR-043 | Recruiter | **Rounds** → **Export all** and **Export cleared**. | Excel files download with the right rows. |
| HR-044 | Recruiter | **Interviews** → **Schedule** (candidate, round, date and time, meeting link). | Candidate notified; appears in the interviewer's workspace. |
| HR-045 | Interviewer | Sign in, open the drive (view Interviewer) → **Workspace** → the interview → **Save marks** → **Select** / **Reject**. | Recommendation recorded; recruiter sees it. |
| HR-046 | Recruiter | **Evidence**. | Each candidate's test answers, scores, anti-cheat events. |
| HR-047 | Recruiter | **Decisions**: **Advance**, **Hold**, **Reject**; **Backfill from marks**; **Reconcile**. | Decisions saved; backfill fills missing decisions from marks. |
| HR-048 | Recruiter | **Analytics** → **Attendees (Excel)**, **Cleared (Excel)**. | Files download. |
| HR-049 | Recruiter | Switch view to Hiring Manager, Interviewer, Leadership. | Each shows only its tabs (manager: candidates, evidence, decisions, analytics, command; leadership: analytics, command, pipeline). |
| HR-050 | Recruiter | **Results** → **Compile** → **Publish results** → **Offer** to one, **PPO offer** to another. | Candidates see results and offers. |
| HR-051 | Recruiter | Close the drive (if the console offers it; if not, report BLOCKED with a note). Then the walk-in page. | Walk-in no longer registers for it. |

## D. Isolation in Hire

| ID | As | Steps | Expected |
|---|---|---|---|
| HR-060 | Recruiter 2 | Open recruiter 1's drive by its address `/drive/recruiter/drives/<id>`. | Not allowed / not found (unless assigned). |
| HR-061 | Candidate | Open `/drive/recruiter/drives`. | Not allowed. |
| HR-062 | Candidate A | Open candidate B's result or test by changing the ID in the address. | Not allowed. |
| HR-063 | Interviewer | Open a drive they are not assigned to. | Not allowed. |
