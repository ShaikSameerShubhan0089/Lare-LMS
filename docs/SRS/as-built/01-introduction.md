# Part 1: Introduction and overall description

## 1.1 Purpose

This SRS states what the LARE platform shall do: every screen, every button and what happens on
every click, the rules the system enforces and the messages it shows. It is written for the
product owner, developers, testers (people and AI agents), and partner colleges who need to know
exactly how the system behaves.

## 1.2 Scope

The platform has two products that share one technical platform but never share accounts or
data:

| Product | For | Main capabilities |
|---|---|---|
| **LARE Learn** | partner colleges (under an MOU) and their students; LARE trainers and management | four-year learning roadmap, courses and lessons, assessments, assignments, coding practice and contests, aptitude, academics (lessons in English, Telugu, Hindi; doubts; flashcards; classes; calendar), exam preparation, research, patents and startups, placements (readiness, company preparation, interview practice, offers), verified skill wallet and certificates, institution analytics, NAAC/NBA evidence, user and role administration |
| **Workshops & Events** (inside Learn) | colleges and LARE | plan, approve and run workshops, bootcamps, FDPs, hackathons, NSS camps, sports meets and other activities: rosters, self-registration, attendance by QR, teams, projects, documents, reviews, judging, certificates, messages, posters, the IQAC activity file |
| **Outreach** (inside Workshops & Events) | LARE staff visiting colleges with no MOU | run workshops at those colleges as a demo, then move the college into Learn when the MOU is signed |
| **LARE Hire** | recruiters and candidates | recruitment drives: eligibility, access codes, walk-in registration, question bank and exams with anti-cheat, rounds, interviews, decisions, results and offers |

Out of scope: payments, fee collection, the colleges' own ERP and examination systems.

## 1.3 Definitions

| Term | Meaning |
|---|---|
| MOU college / partner college | a college that has signed the MOU with LARE and uses Learn |
| Outreach college | a college without an MOU where LARE runs workshops in Workshops & Events only |
| Activity / event | a workshop, bootcamp, FDP, hackathon, camp or other programme in Workshops & Events |
| Roster | the list of students enrolled in an event |
| Claim | a rostered student proving their roll number with a code sent to the roster email, which links the roster entry to their account |
| Walk-in / self-registration | a student not on the roster registering for an event through its invite link |
| Access ID | a code shared by one class (college, year, branch, section) that a student enters after sign-in to reach Learn |
| Drive Access ID | a code that lets a Hire candidate into one drive |
| Activity file | the IQAC report of an event, on the college letterhead, downloadable as PDF and Word |
| Cell | a college body that runs activities: technical club, placement cell, EDC, cultural, sports, NSS, IQAC |
| Head | the Principal or Dean of a college |
| Dev code | in local testing only, the code that would be emailed is shown on screen |

## 1.4 Product overview

### 1.4.1 Architecture

| Layer | What it is |
|---|---|
| Web app | one React single-page app serving the public website, Learn, Workshops & Events and Hire |
| API gateway | one entry point; routes by path prefix to services; checks the access token; passes the user's identity to services |
| Services | about thirty small Flask services, each owning its own data: auth, institution, learner, curriculum, content, assessment, coding, progress, certification, gamification, analytics, ai-tutor, ai-orchestration, event (Workshops & Events), notification, files, audit, organization, and for Hire: drive, candidate, questionbank, exam, submission, evaluation, interview, result, decision, evidence, competency, anticheat, recruit-ai, action |
| Data | PostgreSQL in production (one schema per service); SQLite for local testing |
| Files | the files service stores uploads and serves downloads through signed, short-lived links |
| Email and SMS | the notification service, with pluggable providers (SMTP, Brevo; a log-only provider for local testing) |
| AI | the AI orchestration service with named prompts; features fall back to a clear message when AI is unavailable |

### 1.4.2 Product separation

| ID | Requirement |
|---|---|
| FR-SYS-001 | Learn and Hire shall have separate accounts. A Learn account shall not sign in to Hire and a Hire account shall not sign in to Learn. |
| FR-SYS-002 | A token issued for one product shall be refused by the other product's APIs. |
| FR-SYS-003 | Each product shall show only its own menu. A user with both kinds of staff role switches with "Switch to Hire" / "Switch to Learn". |
| FR-SYS-004 | No Learn page shall call a Hire API and no Hire page shall call a Learn API. |

## 1.5 User classes and roles

### 1.5.1 Learn platform roles

| Role | Description | Data reach |
|---|---|---|
| super_admin | platform owner | all colleges |
| company_admin | LARE management | all colleges |
| outreach | LARE staff for colleges without an MOU | only outreach colleges, only Workshops & Events |
| trainer | LARE trainer | assigned classes and events |
| content_manager | LARE content team | content authoring |
| principal | head of a college | own college |
| dean | academic head | own college |
| college_admin | college office | own college |
| tpo | training and placement officer | own college |
| hod | head of department | own department |
| faculty | teacher | own classes; may hold a cell role |
| student | student | self |

Custom roles may be created (part 2) with a chosen set of permissions and a data scope of
Platform, College, Branch, Section or Self.

### 1.5.2 Workshops & Events roles

| Role | Where it comes from |
|---|---|
| Head | Principal or Dean of the event's college |
| IQAC | IQAC coordinator in the college staff directory |
| HOD | HOD of a department the event covers |
| Cell chairperson | cell role in the college staff directory; acts as HOD for their cell's activity types |
| Event Admin, Event coordinator, Trainer, Mentor, Judge, Industry mentor | given per event in Setup |
| Student | enrolled in the event's roster |

### 1.5.3 Hire roles

| Role | Description |
|---|---|
| recruiter | creates and runs drives |
| company_admin, super_admin | all of Hire |
| college_admin | drives for their college's students |
| Hiring manager, Interviewer, Leadership | views inside a drive console |
| candidate | a person taking part in drives |

## 1.6 Operating environment

| Item | Requirement |
|---|---|
| Browsers | current Chrome, Edge, Firefox, Safari on desktop and mobile |
| Screen | 360 px to 1920 px wide |
| Server | Linux VM with nginx in front of the gateway; services run as processes started by `redeploy.sh` |
| Languages | interface in English; academic lessons in English, Telugu and Hindi; announcements may carry Telugu text |

## 1.7 Constraints and assumptions

| ID | Item |
|---|---|
| CON-001 | Personal data is handled under India's Digital Personal Data Protection Act, 2023 (consent, guardian consent under 18, erasure on request). |
| CON-002 | Uploads larger than 25 MB never reach the server (nginx limit); individual features set lower limits. |
| CON-003 | Email delivery depends on the configured provider; without one, codes cannot be delivered in production. |
| CON-004 | AI features depend on the AI provider; every AI feature has a non-AI path or a clear "not available" message. |
| CON-005 | GitHub checks (pull request review, activity) work only for public repositories. |
| ASM-001 | Each college gives LARE accurate roster data (roll number, name, branch, year, section, email, phone). |
| ASM-002 | Students use their own phones for check-in; venues may have weak internet (offline attendance marks sync later). |
