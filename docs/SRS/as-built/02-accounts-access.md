# Part 2: Accounts, access and administration

## 2.1 Sign in

**SCR-AUTH-01** · Address `/learn/login` (Learn), `/hire/login` (Hire), `/login` (same as Learn) · Who: anyone · Purpose: sign in.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Email | text | type | required | |
| 2 | Password | password | type | required | |
| 3 | **Sign in** | button | sends email, password and product | a Learn account only signs in at Learn, a Hire account only at Hire | success: tokens stored, go to the `next` page if given (same site only), else home: students `/lms` (Learn) or `/drive` (Hire), staff their first allowed page, outreach-only users `/outreach` or `/wem`. Wrong details: "Invalid credentials". After 5 wrong passwords: "Account temporarily locked" for 15 minutes. Disabled account: "Account is not active". Erased account: "This account was erased". |
| 4 | Google button | button (Learn only, when configured) | Google sign-in, then sends the Google token | email must be confirmed by Google; not for Hire; not for accounts with two-step sign-in | success as above; "Google sign-in failed", "Google did not confirm this email", "Google sign-in is for LARE Learn", "This account uses two-step sign-in; use your password". |
| 5 | **Sign in with a code instead** | link | switches to the code form | | |
| 6 | Email (code form) + **Email me a code** | text + button | sends a 6-digit code to the email | rate limited | "Code sent"; local testing shows the dev code. |
| 7 | 6-digit code + **Sign in** | text + button | verifies the code | 5 wrong attempts lock code sign-in | success as row 3; wrong code refused; "Too many code attempts. Wait 15 minutes and try again." |
| 8 | **Use password instead** | link | back to the password form | | |
| 9 | Create account / Forgot password | links | open `/learn/register` or `/hire/register`, `/forgot-password` | | |

| ID | Requirement |
|---|---|
| FR-AUTH-001 | Sign-in shall issue an access token valid 30 minutes and a refresh token valid 7 days. The web app shall refresh silently before expiry. |
| FR-AUTH-002 | Refresh tokens rotate on every use; reuse of an old refresh token shall end the session ("Refresh token reuse detected"). |
| FR-AUTH-003 | After 5 failed password attempts the account shall lock for 15 minutes. |
| FR-AUTH-004 | Sign out shall revoke the refresh token and clear the stored tokens. |

## 2.2 Create account

**SCR-AUTH-02** · `/learn/register`, `/hire/register` · Who: anyone · Purpose: self sign-up as a student (Learn) or candidate (Hire).

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Full name | text | | required | |
| 2 | Email | email | | required, valid, not already registered in that product | "Email already registered"; Hire: "This email already has a LARE Hire account." |
| 3 | Password | password | | 8 to 128 characters | |
| 4 | **Create account** | button | creates the account with the student (or candidate) role, signs in | | goes to the consent screen. |

## 2.3 Forgot password

**SCR-AUTH-03** · `/forgot-password` · Who: anyone.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Email + **Send reset link** | text + button | emails a one-time reset token | the reply is the same whether or not the email exists | local testing shows the token. |
| 2 | Reset token, New password + **Set new password** | text + button | sets the password | token single use, expires; password 8 to 128 | "Invalid or used token", "Token expired"; success: sign in with the new password. |

## 2.4 Privacy consent

**SCR-AUTH-04** · shown after sign-in to students and candidates who have not consented to the current notice · Purpose: DPDP consent.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Notice summary + link to the full notice | text, link | link opens `/privacy` or `/hire/privacy` in a new tab | | |
| 2 | Your age: **I am 18 or older** / **I am under 18** | radio | | required | "Say whether you are 18 or older". |
| 3 | Parent / guardian name, Relation, Their phone or email | text (under 18 only) | | required under 18 | "Under 18: your parent or guardian must consent…". |
| 4 | Agreement tick box(es) | checkbox | | student's box required; under 18 the guardian's box too | "Tick the box to agree to the privacy notice", "Your parent or guardian must tick their consent box". |
| 5 | **I agree, continue** | button | records consent with the notice version | notice must be the current one | "The privacy notice has changed. Please read the current one." on a stale page; success: continue to the product. |
| 6 | **I do not agree, sign out** | link | signs out | | nothing is recorded. |

| ID | Requirement |
|---|---|
| FR-AUTH-010 | Consent shall be asked again whenever the notice version changes. |
| FR-AUTH-011 | Product APIs shall refuse a student or candidate without current consent ("Accept the privacy notice first"). |

## 2.5 Access ID gates

**SCR-AUTH-05** · `/lms/access-gate` · Who: signed-in Learn students · Purpose: enter the class Access ID every session.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Access ID | text | | required; must be an active, unexpired code of the student's own class | "Invalid or inactive access code", "This access code has expired". |
| 2 | **Enter** | button | checks the code ("Verifying…") | | success: enters `/lms`. |
| 3 | Sign out | link | | | |

**SCR-AUTH-06** · `/drive/access-gate` · Who: Hire candidates · same as above with the **Drive Access ID** and the **Enter drive** button; success opens that one drive.

| ID | Requirement |
|---|---|
| FR-AUTH-020 | Staff roles shall never see the Access ID gate. |
| FR-AUTH-021 | People whose only college is an outreach college shall never reach the gate; they stay in Workshops & Events. |

## 2.6 Settings

**SCR-AUTH-07** · `/lms/settings`, `/drive/settings` · Who: any signed-in user.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Email verification + **Verify now** | button | sends a verification code | | "Sent"; verified mark after the code. |
| 2 | Consent record + **Withdraw** | button | withdraws consent (confirm) | | "There is no consent to withdraw" if none; after withdrawal the product asks for consent again. |
| 3 | **Request erasure** | button | asks LARE to erase personal data (confirm) | students and candidates only; one open request | "Staff accounts are closed through your college or LARE, not here.", "You already have an erasure request waiting". |
| 4 | **Cancel request** | button | cancels the waiting erasure request | | "No erasure request is waiting". |

## 2.7 User Management

**SCR-ADM-01** · `/lms/users` · Who: super_admin, company_admin, principal, dean, college_admin, hod · Purpose: create users and grant roles.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Search, college filter | inputs | filter the list | the list shows only users within the viewer's reach | |
| 2 | **New user** | button | opens the form | | |
| 3 | Email, Full name, Temporary password, Product (Learn / Hire), Role, College, Branch, Section | form | | email unique per product; password 8+; role must be grantable (rows below) | "Email already registered", "Choose a role for the new account". |
| 4 | **Create user** | button | creates the account and the first role | | user listed; they sign in with the temporary password. |
| 5 | **Cancel** | button | closes the form | | |
| 6 | A user row | row | opens the user | viewer cannot manage a user with more access than their own | "You cannot manage a user with more access than you". |
| 7 | **Assign** → Role, College, Branch, Section → **Assign role** | form | grants a role | see FR-ADM-001..006 | "Only a super admin can grant that role", "Your role cannot create that role", "You cannot grant a role with permissions you do not hold", "You cannot grant a role with wider reach than your own", "You can only grant roles within your own college", "You can only grant roles within your own branch", "college_id is required". |
| 8 | Remove role | button | revokes one role (confirm) | same reach rules | |
| 9 | Disable / Enable | button | sets status active or disabled | cannot disable yourself | "You cannot suspend your own account", "Status must be active or disabled". |

| ID | Requirement |
|---|---|
| FR-ADM-001 | Only a super admin grants super_admin and company_admin. |
| FR-ADM-002 | company_admin grants principal, dean, college_admin, hod, tpo, faculty, trainer, recruiter, student, outreach. |
| FR-ADM-003 | principal grants dean, college_admin, hod, tpo, faculty, student, in their own college. |
| FR-ADM-004 | dean grants hod, faculty, student; college_admin grants tpo, faculty, trainer, student; hod grants faculty, student in their own branch; tpo grants student. |
| FR-ADM-005 | No one shall grant a role whose permissions or data scope exceed their own. |
| FR-ADM-006 | Every grant, revoke and status change shall be written to the audit trail. |

## 2.8 Class Teachers

**SCR-ADM-02** · `/lms/class-teachers` · Who: User Management roles plus faculty and tpo (read only for faculty and tpo).

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Class list (year, branch, section) | list | select a class | | |
| 2 | Teacher + **Set in-charge / Change in-charge** | select + button | sets the class in-charge | staffers: company_admin, principal, dean, college_admin (any class of the college), hod (classes of their department); teacher must be faculty or HOD of the college | "You can only staff classes of your own college", "Only faculty or an HOD of this college can be assigned to its classes". |
| 3 | Teacher, Subject + **Add** | select, text, button | adds a subject teacher | subject required | "Give the subject they teach". |
| 4 | Remove teacher | button | removes the assignment | | "Assignment not found". |

## 2.9 Roles & Permissions

**SCR-ADM-03** · `/lms/roles` · Who: super_admin, company_admin.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Role list | list | select a role: shows its permissions and scope | | |
| 2 | **New role** | button | empty role form | | |
| 3 | Role name, Description, Data scope (Platform, College, Branch / department, Section / class, Self only), permission tick boxes | form | | name 2-64, unique; scope valid; permissions known; cannot exceed the editor's own | "Role name is required", "A role with that name already exists", "Invalid scope level", "Unknown permission(s): …", "A role cannot carry permissions you do not hold", "A role cannot reach wider than your own scope". |
| 4 | **Clone** / **Clone to customise** | button | copies the selected role into a new custom role | | |
| 5 | **Create role / Save changes** | button | saves | built-in roles: scope cannot change, cannot be deactivated | "Cannot change a system role's scope", "System roles cannot be deactivated". |
| 6 | **Delete** | button | deletes a custom role (confirm) | built-in roles cannot be deleted; no user may still hold it | "Built-in roles cannot be deleted", "N user(s) still hold this role; reassign them first". |
| 7 | **Cancel** | button | discards changes | | |

## 2.10 Audit Trail

**SCR-ADM-04** · `/lms/audit` · Who: super_admin, company_admin.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Action, Actor (user id), Entity type, actor type | filters | | | |
| 2 | **Apply** | button | loads matching entries, newest first | | each entry: time, actor, action, entity, before and after, reason. |
| 3 | **Refresh** | button | reloads | | |
| 4 | **Verify integrity** | button | checks the hash chain of the audit log | | "intact" or the first broken entry. |

| ID | Requirement |
|---|---|
| FR-AUD-001 | Every create, change, delete, approval, grant, erasure, sign-in failure and bulk change across services shall produce an audit entry with actor, time, entity, before and after values and reason where one was asked. |
| FR-AUD-002 | Audit entries shall be chained by hash so that a changed or removed entry is detected by **Verify integrity**. |
| FR-AUD-003 | Workshops & Events keeps its own per-event audit log as well (Reports & messages tab). |

## 2.11 Erasure Requests

**SCR-ADM-05** · `/lms/erasure` · Who: super_admin, company_admin.

| # | Element | Type | On click / input | Rules and validation | Result and messages |
|---|---|---|---|---|---|
| 1 | Tabs **Waiting / Unfinished / Erased / Refused** | tabs | filter | | |
| 2 | **Approve and erase** | button | erases the person's personal data across services (confirm) | request must be waiting | name becomes "Removed", email anonymised, phone and other personal fields cleared; records kept for statistics; "This request is already <status>" if decided. |
| 3 | **Refuse** | button | refuses with a reason | reason required, the person is told | "Give the reason for refusing (the person is told)". |
| 4 | **Retry** | button | retries services that failed | Unfinished only | moves to Erased when all services finish. |
| 5 | **Refresh** | button | reloads | | |
