# Part 8: Non-functional requirements

## 8.1 Security

| ID | Requirement |
|---|---|
| NFR-SEC-001 | All traffic shall use HTTPS in production. |
| NFR-SEC-002 | Passwords shall be stored only as salted hashes; length 8 to 128 characters. |
| NFR-SEC-003 | Access tokens shall be signed (JWT), valid 30 minutes, carrying user id, roles, permissions, data scope, college, branch and class ids, and product. Refresh tokens valid 7 days, rotated on use, reuse ends the session. |
| NFR-SEC-004 | The gateway shall verify every token; services shall enforce permissions and data scope on every call, never trusting the web app's menu. |
| NFR-SEC-005 | Service-to-service calls shall use short-lived internal tokens (60 seconds) and internal routes shall not be reachable from outside. |
| NFR-SEC-006 | Five wrong passwords lock the account for 15 minutes. Emailed codes are 6 digits, valid 10 minutes, at most 5 wrong attempts, and rate limited per person (event codes: 5 an hour). |
| NFR-SEC-007 | Uploads shall be checked by type and size; dangerous types are blocked; the declared type is checked against the bytes for typed uploads. Downloads of uploaded HTML or SVG shall never render as a web page on the app's domain (sent as attachments). |
| NFR-SEC-008 | All user text shall be shown as text (escaped); no stored script can run. |
| NFR-SEC-009 | Spreadsheet exports shall neutralise cell text that a spreadsheet would run as a formula. |
| NFR-SEC-010 | A user shall see only data within their reach (platform, college, branch, section, self). Personal contact details of students are shown in full only to staff entitled to them and masked to others. |
| NFR-SEC-011 | Learn and Hire shall stay isolated (FR-SYS-001..004). |
| NFR-SEC-012 | Secrets (database URL, keys, SMTP) live in the server environment file, never in the code or the web app. |

## 8.2 Privacy (DPDP Act 2023)

| ID | Requirement |
|---|---|
| NFR-PRV-001 | Students and candidates shall consent to the current privacy notice before use; under 18 a parent or guardian consents. |
| NFR-PRV-002 | A person may withdraw consent and request erasure from Settings; LARE approves, refuses with a reason, or retries; erasure removes personal data across services and keeps anonymous records. |
| NFR-PRV-003 | Workshops & Events data has a retention period per event (years, set in Setup) and a "keep data past the retention period" flag; data past the period shall be removed unless the flag is set. |
| NFR-PRV-004 | Public pages (verify, showcase) show only what the person agreed to publish (e.g. team names only when the team agrees). |

## 8.3 Performance and capacity

These are targets. They have not been measured yet; load tests are needed to confirm them.

| ID | Requirement |
|---|---|
| NFR-PRF-001 | Ordinary page data shall load within 2 seconds on a college network for lists up to 500 rows. |
| NFR-PRF-002 | Live check-in for a session of 500 students shall accept check-ins within the window without errors; the QR refreshes every few seconds. |
| NFR-PRF-003 | Roster upload shall handle 5,000 rows (5 MB) and save in one transaction. |
| NFR-PRF-004 | Certificate generation shall be one transaction and safe to repeat. |
| NFR-PRF-005 | Activity file PDF and Word shall build within 20 seconds for an event with 50 photos. |

## 8.4 Reliability

| ID | Requirement |
|---|---|
| NFR-REL-001 | A multi-step change (roster save, certificate generation, MOU conversion) shall complete fully or change nothing. |
| NFR-REL-002 | Attendance marked offline shall be kept on the device and synced later ("Sync N offline marks"). |
| NFR-REL-003 | When an optional dependency (AI, GitHub, email) is down, the feature shall say so and the rest of the page shall work. |
| NFR-REL-004 | Bulk changes in an event can be undone for 7 days. |
| NFR-REL-005 | Database changes shall be applied automatically and safely at start-up (missing tables and columns are added); seed data for roles is applied on start-up. |

## 8.5 Files

| Feature | Limit |
|---|---|
| Any upload | 25 MB (server limit) |
| Roster file | CSV or Excel, 5 MB |
| Message attachment | 10 MB |
| Team document | 20 MB |
| UML diagram picture | PNG, 1.5 MB |
| Signature image | PNG or JPEG, size limit shown |
| Letterhead and poster images | must be usable in PDFs (JPEG recommended) |
| Poster | at most 120 items |

## 8.6 AI

| ID | Requirement |
|---|---|
| NFR-AI-001 | AI is used for study plans, micro-lessons, tutor, doubt answers, flashcards, writing and LinkedIn feedback, interview scoring, code viva and review, idea refinement, poster design, question generation and GD scoring. |
| NFR-AI-002 | Prompts are named and versioned in the AI orchestration service; every call is logged. |
| NFR-AI-003 | AI output that affects marks (viva, GD score) is advisory; staff decide. |
| NFR-AI-004 | When AI is unavailable the user sees "The AI is busy right now — please try again in a moment." or a feature-specific message, and non-AI paths still work. |

## 8.7 Notifications

| ID | Requirement |
|---|---|
| NFR-NOT-001 | Email by SMTP or Brevo; SMS and WhatsApp by Twilio when configured; in local testing a log-only provider and dev codes on screen. |
| NFR-NOT-002 | In-app notifications with an unread count; event alerts and announcements. |
| NFR-NOT-003 | In production (DEBUG off) codes are never shown on screen. |

## 8.8 Usability and accessibility

NFR-USE-003 is a target; no accessibility audit has been done yet.

| ID | Requirement |
|---|---|
| NFR-USE-001 | Plain, short wording; every error says what to do next. |
| NFR-USE-002 | Responsive from 360 px; no sideways page scroll; phone-first screens for check-in, trainer tools and registration. |
| NFR-USE-003 | Keyboard reachable controls, visible focus, labels on every input, alt text on images, colour contrast WCAG 2.1 AA. |
| NFR-USE-004 | Light and dark themes. |
| NFR-USE-005 | Academic lessons in English, Telugu and Hindi; announcements may carry Telugu. |

## 8.9 Audit

See FR-AUD-001..003. The audit log is append only and hash-chained.

## 8.10 Deployment and operations

| ID | Requirement |
|---|---|
| NFR-OPS-001 | Deploy by `git pull` and `DEPS=1 ./redeploy.sh` on the server; services restart and database changes apply automatically. |
| NFR-OPS-002 | Health checks per service; logs per service. |
| NFR-OPS-003 | Local testing runs every service against SQLite in `backend/.data` and never touches the production database. |
| NFR-OPS-004 | The server's SSH access is limited by an Azure network rule to known IP addresses. |
