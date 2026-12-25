# Part 6: Colleges without an MOU (Outreach)

## 6.1 Purpose

LARE staff run workshops at colleges that have not signed an MOU. These colleges use only
Workshops & Events, maintained by LARE as a demonstration. When the MOU is signed the college
and all its records move into LARE Learn.

## 6.2 Rules

| ID | Requirement |
|---|---|
| FR-OR-001 | A role **outreach** shall exist (data scope Self). company_admin and super_admin may grant it. |
| FR-OR-002 | Outreach staff (outreach, company_admin, super_admin) shall see and manage only outreach colleges in this part, and shall never see partner colleges' events, staff or activity files through the outreach role. |
| FR-OR-003 | An outreach college shall be created with its Principal; a college without a Principal shall not be saved. |
| FR-OR-004 | The outreach college's id shall be used as its college id everywhere (events, staff, students, brand), so that conversion keeps every record. |
| FR-OR-005 | Its departments are a list typed by outreach staff; event forms, rosters and the registration form use that list. |
| FR-OR-006 | Outreach staff shall act as Event Admin on events at outreach colleges, and create any activity type there without approval. |
| FR-OR-007 | Events at outreach colleges shall have every manage tab (part 5) and self-registration on by default. |
| FR-OR-008 | People whose only college is an outreach college (its Principal, Dean, HODs, coordinators and students) shall see only Workshops & Events, Event Messages, Project Idea Bank, Poster Studio (staff) and "Our college" (staff). Any other `/lms` address shall send them to `/wem`. A user whose only role is outreach shall be sent to `/outreach`. |
| FR-OR-009 | At an outreach college, staff may be given a college role of Principal or Dean in the People section. At partner colleges these heads are added in User Management only: "A partner college's Principal and Dean are added in User Management". |
| FR-OR-010 | Only a super admin shall mark the MOU as signed. Conversion shall create the Learn college with the same id and the departments as branches (stable ids), set the college to "converted", and keep events, staff, students, letterhead and reports. If creating the Learn college fails, nothing shall change. |
| FR-OR-011 | After conversion the college is edited as a partner college; outreach editing stops ("This college has signed the MOU; edit it as a partner college"). Outreach staff who are Event Admins of existing events keep that role to finish them. |

## 6.3 Colleges without MOU · SCR-OR-01 · `/outreach`

Who: outreach, company_admin, super_admin (list of all outreach colleges). The college's own
people see their college only ("Our college").

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | College cards: name, city, badge **No MOU** / **MOU signed**, events count, students count, Principal | list | open `/outreach/<id>` | | |
| 2 | **Add college** | button | shows the form | outreach staff | "Only LARE outreach staff and admins manage colleges without an MOU". |
| 3 | College name, Short name, Website, Address, City, State, Departments (comma separated, up to 40), Notes | form | | name required, unique among outreach colleges | "The college needs a name", "A college with this name is already in outreach". |
| 4 | Principal (required): Full name, Email, Phone, Designation | form | | valid name and email | "Principal: <reason>". |
| 5 | **Add college** (submit) | button | creates the college, its letterhead (name, address, website) and the Principal's account and directory entry | | college listed; audit entry. |

## 6.4 One college · SCR-OR-02 · `/outreach/<id>`

| # | Element | Type | On click / input | Rules | Result and messages |
|---|---|---|---|---|---|
| 1 | Header: name, city, status | display | | unknown id: "College not found"; another college for its own people: "Not your college" | |
| 2 | **New workshop / event** | button | `/wem?new=<id>`: create form with this college chosen | | |
| 3 | **Letterhead & posters** | button | `/wem/studio` for this college | | |
| 4 | **MOU signed** | button | asks for the MOU reference, then converts (FR-OR-010) | super admin only; not already converted | "Only a super admin marks the MOU as signed", "Already a partner college", "The college records could not be created; nothing was changed. Try again." |
| 5 | Stats: events, students, staff | display | | | |
| 6 | **Workshops & events** table: name, type, dates, stage | list | opens the event | | |
| 7 | **College details**: College name, Short name, Website, Address, City, State, Departments, Notes → **Save** | form | updates | outreach staff, status No MOU; departments used by staff are kept | "This college has signed the MOU; edit it as a partner college". |
| 8 | **People**: the college staff directory (SCR-EV-10) for this college, with **College role**: Staff member / Principal / Dean | section | adds the Dean, HODs, cell chairpersons, coordinators; head role shown as a badge | head role only at outreach colleges; non-heads cannot carry one | |

## 6.5 Students at outreach colleges

| ID | Requirement |
|---|---|
| FR-OR-020 | Students join by an uploaded roster (claim with a code) or by the registration form on the invite link (SCR-EV-02 rows 7-9), which records their phone number. |
| FR-OR-021 | The roster shows how each student joined (CSV import, Registration form, Added by staff, Request approved). |
| FR-OR-022 | Students of outreach colleges never see the Access ID gate or other Learn pages. After conversion they become ordinary students of the college. |
