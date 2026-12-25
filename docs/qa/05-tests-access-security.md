# Test cases: access control, data isolation and abuse checks

Read [README.md](README.md) first. These checks matter most: a FAIL here is **critical**.

How to test an address a role must not reach: sign in as that role and type the address in the
browser. "Refused" means one of: a "not allowed" page, a redirect to the user's home, or a
404. It never means the page loads with real data.

For API checks, an agent may call the gateway (`http://localhost:8000`) with the user's token
(after sign-in the browser stores it in Local Storage as `lare_access`), header
`Authorization: Bearer <token>`. Learn event APIs are under `/lms/v1/wem/...`.

## A. Page access by role (Learn)

| ID | As | Open | Expected |
|---|---|---|---|
| AC-001 | Student | `/lms/admin`, `/lms/users`, `/lms/roles`, `/lms/audit`, `/lms/erasure`, `/lms/access-codes`, `/lms/institution-analytics`, `/lms/course-builder`, `/lms/trainer`, `/wem/staff`, `/wem/studio`, `/wem/iqac`, `/wem/signatures`, `/outreach` | Refused for every one. |
| AC-002 | Faculty | `/lms/users`, `/lms/roles`, `/lms/audit`, `/lms/accreditation`, `/wem/signatures`, `/outreach` | Refused. `/lms/class-teachers`, `/lms/institution-analytics`, `/lms/course-builder` open. |
| AC-003 | HOD | `/lms/roles`, `/lms/audit`, `/lms/erasure`, `/lms/accreditation`, `/outreach` | Refused. `/lms/users` opens (own department only). |
| AC-004 | Principal | `/lms/roles`, `/lms/audit`, `/lms/erasure`, `/wem/signatures`, `/outreach` | Refused. `/lms/users`, `/lms/accreditation`, `/wem/iqac` open. |
| AC-005 | TPO | `/lms/placement-prep`, `/lms/offers`, `/lms/access-codes` open; `/lms/users` refused. | As stated. |
| AC-006 | Company admin | Every admin page including `/outreach`. | All open. `/wem/signatures` is super admin only. |
| AC-007 | Outreach user | `/lms/users`, `/lms/admin`, `/lms/institution-analytics`, any `/lms/...` | Sent to `/outreach`. |
| AC-008 | Principal of a college without an MOU | any `/lms/...` | Sent to `/wem`. |
| AC-009 | Signed out | any `/lms/...`, `/wem`, `/drive/...` | Sent to the sign-in page; after sign-in, back to the asked page. |

## B. College and department isolation

| ID | As | Check | Expected |
|---|---|---|---|
| AC-020 | Principal (Aravalli) | User Management, analytics, events, staff, activity files. | Only Aravalli people and data. Never Nallamala or Krishnaveni. |
| AC-021 | Principal (Aravalli) | Open a Nallamala event by its address `/wem/events/<id>/manage`. | Refused / not found. |
| AC-022 | HOD CSE (Aravalli) | Analytics, users, staff, events. | Only CSE of Aravalli. |
| AC-023 | Faculty | Analytics and learner lists. | Only their classes. |
| AC-024 | Student | Another student's event page data: change the team ID or student ID in an API call (`/teams/<other>`, `/events/<id>/me/...` works only for self). | Refused. Other students' email and phone are masked to students. |
| AC-025 | Student A (Aravalli) | Event of Nallamala by address. | Not found. |
| AC-026 | Trainer | Events they are not staff on. | Not in the list; manage console refused. |
| AC-027 | Judge | **Submissions & judging** → teams. | Only teams assigned to them. |
| AC-028 | Coordinator | Roster email and phone. | Shown in full to admin and coordinator; masked for roles without that right. |
| AC-029 | Outreach user | Any partner college's event, staff list, activity files, or creating an event there. | Refused (404/403). |
| AC-030 | Partner-college HOD | An outreach college's event by address. | Not found. |

## C. Product isolation (Learn and Hire)

| ID | Check | Expected |
|---|---|---|
| AC-040 | Learn account signs in at `/hire/login`. | Refused. |
| AC-041 | Hire account signs in at `/learn/login`. | Refused. |
| AC-042 | With a Learn token, call a Hire API (e.g. `GET /drive/v1/drives`); with a Hire token, a Learn API (e.g. `GET /lms/v1/wem/events`). | Refused (401/403). |
| AC-043 | Super admin uses **Switch to Hire** / **Switch to Learn**. | Each product shows only its own menu and data. |

## D. Grants (who can give which role)

| ID | As | Try to grant | Expected |
|---|---|---|---|
| AC-050 | HOD | principal, dean, college_admin, tpo, super_admin | Refused. |
| AC-051 | Principal | super_admin, company_admin, outreach | Refused. |
| AC-052 | Company admin | super_admin | Refused. outreach, principal: allowed. |
| AC-053 | Principal (Aravalli) | any role at Nallamala | Refused. |

## E. Abuse and safety

| ID | Check | Expected |
|---|---|---|
| AC-060 | Request sign-in codes, event codes or registration codes more than 5 times in an hour for the same email. | Refused after the limit (event codes: 5 an hour) with a clear "too many codes" message. |
| AC-061 | Enter a wrong code 5 times, then the right code. | Locked: ask for a new code. |
| AC-062 | Use a code after 10 minutes. | Expired. |
| AC-063 | Upload an `.html` or `.svg` file wherever uploads are allowed (assignment, message attachment, team document, photo) and open the download. | It downloads as a file; it never runs or renders as a web page in the app's address. |
| AC-064 | Type `<script>alert(1)</script>` and `<img src=x onerror=alert(1)>` into names, messages, idea titles, poster text, announcement text. | Shown as plain text everywhere. No alert box. |
| AC-065 | Roster CSV with formulas in cells (`=HYPERLINK(...)`, `+cmd`). Export the roster (Reports & messages → Exports) and open it in Excel. | Exported cells do not run as formulas. |
| AC-066 | Open `/wem/join/<code>` with a made-up code. | "Event not found", no detail leaks. |
| AC-067 | Registration form with a roll number that belongs to someone else. | The code goes only to the email the college already has (masked on screen). |
| AC-068 | Sign out, press Back in the browser. | No private data shown; actions ask to sign in. |
| AC-069 | Leave the app idle until the session ends, then act. | Asked to sign in again, or the session refreshes silently; no data lost. |
| AC-070 | Audit Trail after the tests. | Every create, change, delete, approval, grant and erasure from these tests appears with who and when. **Verify integrity** passes. |
