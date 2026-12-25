# LARE platform: QA pack for test agents

This folder tells a tester (a person or an AI agent) what the application is, what every
page and button is for, and how to test all of it end to end.

| File | What it holds |
|---|---|
| [01-application-guide.md](01-application-guide.md) | What the platform is, the roles, the menus each role sees, and every page and button with what it must do |
| [02-tests-learn.md](02-tests-learn.md) | Test cases for LARE Learn (the LMS): sign-in, student pages, staff and admin pages |
| [03-tests-events.md](03-tests-events.md) | Test cases for Workshops & Events, including colleges without an MOU (outreach) |
| [04-tests-hire.md](04-tests-hire.md) | Test cases for LARE Hire (recruitment drives) |
| [05-tests-access-security.md](05-tests-access-security.md) | Who may see and do what, data isolation between colleges and products, abuse checks |
| [results-template.csv](results-template.csv) | The format to report results in |

## 1. Before you start

**Where to test.** Only a local copy of the app that uses local SQLite data. Never the live site.
Some tests create, change and delete data (erasure, MOU conversion, revoking certificates).

| Item | Value |
|---|---|
| Web app | `BASE_URL`, normally `http://localhost:5173` (the owner gives the forwarded address if you test from another machine) |
| API gateway | `http://localhost:8000` |
| Start the app (owner) | in `backend`: `.\run-all.ps1 -DatabaseUrl "sqlite:///local"`, then in `frontend`: `npm run dev` |
| Demo data (owner) | in `backend`: `.\seed-local.ps1` (three colleges, about 4 minutes) |
| Logins | `backend/.run/local_logins.csv` (columns: college, role, name, email, password) |
| Super admin login | ask the owner; it is not in the CSV |

**Codes in local testing.** The local app does not send real email or SMS. Wherever a code is
emailed (sign-in code, registration code, password reset), the screen shows a **dev code**
instead. Use it. On the live site the dev code never appears and the code arrives by email.

**Use a private (incognito) window for each different user.** If you are signed in as an admin
in one tab and open a student link in another tab of the same window, you act as the admin.

## 2. The demo data

| College | Type | People |
|---|---|---|
| Aravalli College of Engineering | Engineering, MOU partner | Principal, Dean, College Admin, TPO, HODs and faculty for CSE, ECE, EEE, MECH, CIVIL, AIDS, cell chairpersons, Physical Director, students in years 1-4 |
| Nallamala Institute of Technology | Engineering, MOU partner | same shape as Aravalli |
| Krishnaveni Degree College | Degree college, MOU partner | Principal, Dean, College Admin, TPO, HODs and faculty for BSCCS, BCOM, BBA, MPC, students in years 1-3 |
| LARE | the company | company admin, two trainers |

Some faculty also hold a cell role, shown in the CSV "role" column, for example
"Faculty CSE · Technical club + placement cell chairperson", "Faculty EEE · IQAC coordinator",
"Faculty ECE · NSS programme officer", "Physical Director (sports cell)".

There are no Hire accounts in the demo data. Hire tests start by creating them (see 04).
There are no colleges without an MOU in the demo data. Events tests create one (see 03).

## 3. How to run a test case

Each case has an ID, the user to sign in as, the steps, and the expected result.

1. Sign in as the user named in the case (use the CSV; pick any row with that role and college).
2. Do the steps exactly.
3. Compare what you see with **Expected**. Every point of Expected must hold for a PASS.
4. Also check, on every page you visit:
   - no error box, blank page or endless spinner;
   - no "You do not have the role needed" message for a user who is meant to have access;
   - no sideways scrolling of the whole page at 1366 px wide and at 390 px wide (phone);
   - the browser console has no red errors.

## 4. How to report

Fill in [results-template.csv](results-template.csv), one row per test case:

| Column | What to write |
|---|---|
| id | the case ID, e.g. `EV-021` |
| result | `PASS`, `FAIL`, `BLOCKED` (could not run: say why) or `SKIPPED` |
| user | the email you signed in with |
| actual | for FAIL: what happened instead, in one or two sentences |
| error_text | exact error message on screen, if any |
| url | the page address when it went wrong |
| screenshot | file name of a screenshot, for FAIL and BLOCKED |
| severity | for FAIL: `critical` (data loss, wrong person sees data, cannot sign in), `major` (a feature does not work), `minor` (looks wrong, wording, layout) |

Report a problem you find outside a test case as a new row with id `NEW-1`, `NEW-2`, ...

At the end, give a short summary: how many PASS / FAIL / BLOCKED per file, and the list of
critical and major failures first.
