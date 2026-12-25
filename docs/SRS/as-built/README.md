# LARE platform: Software Requirements Specification (SRS)

| | |
|---|---|
| Product | LARE platform: LARE Learn (LMS, with Workshops & Events and Outreach) and LARE Hire (recruitment drives) |
| Owner | Lare Consulting and Technologies Pvt Ltd |
| Version | 1.0 |
| Status | Describes the system as built on `main` (December 2026) |
| Companion documents | [docs/qa/](../../qa/README.md) (application guide and test cases); the original design SRS in [docs/SRS/](../00-SRS-Master.md) (July 2026, per service) and `SRS Workshop and Event Management Module (LARE LMS).md` (original WEM requirements). Where they differ, this as-built SRS describes how the system actually behaves. |

## Contents

| Part | File | Covers |
|---|---|---|
| 1 | [01-introduction.md](01-introduction.md) | Purpose, scope, definitions, product overview, architecture, user classes and roles, environment, constraints |
| 2 | [02-accounts-access.md](02-accounts-access.md) | Sign-in, registration, codes, password reset, consent, Access IDs, sessions, settings, erasure, user management, roles and permissions, audit |
| 3 | [03-learn-student.md](03-learn-student.md) | Every student screen of LARE Learn |
| 4 | [04-learn-staff.md](04-learn-staff.md) | Every staff and admin screen of LARE Learn |
| 5 | [05-workshops-events.md](05-workshops-events.md) | Workshops & Events: activity creation and approval, the event lifecycle, every participant and organiser screen and tab |
| 6 | [06-outreach.md](06-outreach.md) | Colleges without an MOU: outreach staff, college pages, self-registration, MOU conversion |
| 7 | [07-hire.md](07-hire.md) | LARE Hire: drives, question bank, candidates, walk-in, tests, rounds, interviews, results, offers |
| 8 | [08-nonfunctional.md](08-nonfunctional.md) | Security, privacy, performance, reliability, files, AI, notifications, usability, accessibility, audit, retention, deployment |
| 9 | [09-data-interfaces.md](09-data-interfaces.md) | Main data entities, API structure, external interfaces |

## How requirements are written

- Every requirement has an ID: `FR-<AREA>-<number>` for functional and `NFR-<AREA>-<number>` for
  non-functional. "Shall" marks a requirement; "may" marks an option.
- Every screen is specified as a table of its elements. For each element: what it is, what
  happens on click or input, the rules and validations, and the result, including the exact
  message the user sees when a rule is broken.
- Messages in quotes are the system's own text.
- "Staff" means any non-student role. "Platform admin" means super_admin or company_admin.
- Addresses are paths on the web app, e.g. `/lms/users`. API paths start with `/lms/v1`,
  `/drive/v1`, `/auth/v1` and so on (see part 9).

## Screen specification format

Each screen starts with:

| Field | Meaning |
|---|---|
| Screen ID | `SCR-<AREA>-<number>` |
| Address | the page path |
| Who | roles that may open it; everyone else is refused |
| Purpose | one line |

then the element table:

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|

## Common behaviour of every screen

These apply everywhere and are not repeated per screen.

| ID | Requirement |
|---|---|
| FR-UI-001 | A page shall show a loading state while data loads, an error box with the server's message when a call fails, and an empty state with a short explanation when there is no data. |
| FR-UI-002 | A button that starts a server action shall be disabled while the action runs and show a working label (for example "Saving…"). |
| FR-UI-003 | After a successful action the screen shall update without a full page reload and show a short confirmation where useful. |
| FR-UI-004 | Validation errors from the server shall be shown next to the action, in plain language, using the server's message. |
| FR-UI-005 | Actions that change many records or cannot be undone shall ask for confirmation first; actions on other people's records that the rules mark as sensitive shall ask for a reason, which is stored in the audit log. |
| FR-UI-006 | A user who opens a page their roles do not allow shall be sent to their home page; data the server refuses shall never be shown. |
| FR-UI-007 | A signed-out user who opens a protected page shall be sent to sign in and, after sign-in, returned to that page (same site only). |
| FR-UI-008 | Every page shall work at widths from 360 px (phone) to 1920 px without the whole page scrolling sideways; wide tables scroll inside their own box. |
| FR-UI-009 | The sidebar shall float beside the page, collapse to icons (choice remembered on the device) and open as a drawer on phones. |
| FR-UI-010 | A light and a dark theme shall be available from the top bar; the choice is remembered on the device. |
