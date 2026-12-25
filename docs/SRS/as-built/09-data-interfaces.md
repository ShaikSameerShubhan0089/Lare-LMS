# Part 9: Data and interfaces

## 9.1 Data ownership

Each service owns its tables (one database schema per service in production). No service reads
another service's tables; they call each other's APIs.

| Service | Main tables |
|---|---|
| auth | users, roles, permissions, user_roles, teaching_assignments, refresh_tokens, verification_tokens, consents, erasure_requests |
| institution | colleges, branches, academic_years, semesters, cohorts (classes), schedule_slots, assignments, access_codes, access_sessions |
| learner | learners, enrollments, skills, projects, resumes, company_packs, interview_experiences, mock_interviews, comm_attempts, gd_sessions, gd_participants, research_library, research_papers (+ versions, comments), research_venues, research_publications, career_offers, soft_skill_progress, innovation_cases, acad_core_progress, acad_doubts (+ answers, votes), acad_study_decks, acad_classes, acad_class_joins, acad_calendar, acad_alerts |
| curriculum | curricula, year_tracks, modules, lessons, objectives, outcome_checks, cohort_curriculum, syllabi, syllabus_units, exam_questions, exam_prep_marks |
| content | content_items, gates, consumption |
| assessment | assessments, assessment_items, attempts, answers, review_items, drill_sessions, practice_worlds, world_runs, generated_lessons, teach_sessions, wallet_credentials, career_roles, study_plans, assignments, assignment_submissions, aptitude_progress, aptitude_runs, aptitude_tests, aptitude_errors, aptitude_topic_videos, writing_attempts, contests, contest_entries, contest_submissions, leagues, user_ratings, rating_changes, plagiarism_flags |
| coding | problems, coding_sessions, coding_submissions, coding_vivas, editorials, hint_uses, coding_sheets, external_profiles |
| progress | attendance, module_progress, scorecard, score_events, year_status |
| certification | templates, certificates, revocations |
| gamification | xp_ledger, levels, badges, learner_badges, streaks |
| event (Workshops & Events) | events, event_roles, students, college_staff, outreach_colleges, enrollments (with source: import, staff, request, form), claim_otps, walkin_otps, enrollment_requests, name_corrections, sessions, attendance, attendance_corrections, teams, team_members, team_invites, projects, project_versions, charters, tracker_entries, team_docs, comments, submissions, submission_reopens, rubric_criteria, judge_assignments, scores, moderations, quiz_attempts, test_attempts, certificates, cert_assets, event_photos, event_dossiers, channels, channel_members, messages, message_reads, message_templates, college brand, posters, sprints, tasks, diagrams, reviews, showcase entries, bulk operations, audit |
| Hire services | drive: drives, drive_roles, eligibility_rules, rounds, registrations, round_scores, seat_allocations, application_forms, form_submissions, ppo_config, drive_access_codes, drive_access_sessions, drive_recruiters · candidate: candidates, education, skills, projects, applications · questionbank: questions, blueprints · exam: exams, exam_sessions, exam_answers · submission: answers, answer_latest, time_spent, final_submissions · evaluation: answer_keys, evaluations, ranks · interview: interviews, ratings · result: results, offers · decision: decisions, decision_evidence · evidence: evidence, evidence_conflicts · competency: competencies, evaluation_models, model_weights · anticheat: proctor_sessions, events · recruit_ai: insights, calibration · action: actions |
| shared | files, notifications (+ templates, preferences), audit_logs, activity_logs, organizations, analytics facts and dashboard layouts, ai_calls, tutor sessions and messages |

### 9.1.1 Key identifiers

| Item | Rule |
|---|---|
| College id | the same id across institution, event, learner and auth (user_roles.college_id). An outreach college's id becomes its Learn college id on conversion. |
| Branch id | institution branch id; for an outreach college, a stable id built from the college id and the department name, kept on conversion. |
| Roll number | unique per college; normalised (upper case, spaces removed); letter O where a digit is expected is refused. |
| Student (event) | one per college and roll number, shared by all events of the college; linked to a user account when claimed. |
| Certificate number | event prefix + sequence; verifiable at `/wem/verify/<no>`. |

## 9.2 API structure

All APIs go through the gateway. Responses have the shape
`{"data": …, "errors": [{"code", "message", "details"}], "meta": {}}`. Errors use HTTP 400
(validation), 401 (not signed in), 403 (not allowed), 404 (not found or not visible), 409
(conflict with the current state), 429 (rate limited).

| Prefix | Service |
|---|---|
| `/auth/` | auth |
| `/lms/v1/wem` | event (Workshops & Events, outreach) |
| `/lms/v1/colleges`, `/branches`, `/cohorts`, `/access`, `/schedule` | institution |
| `/lms/v1/learners`, `/students`, `/roster`, `/academics`, `/accreditation`, `/innovation`, `/jobs`, `/placement`, `/research` | learner |
| `/lms/v1/curricula`, `/years`, `/modules`, `/lessons`, `/objectives`, `/syllabi`, `/exam-prep` | curriculum |
| `/lms/v1/content` | content |
| `/lms/v1/assessments`, `/attempts`, `/answers`, `/assignments`, `/assignment-submissions`, `/my/assignments`, `/aptitude`, `/careers`, `/contests`, `/leagues`, `/drill`, `/mesh`, `/micro-lessons`, `/reviews`, `/wallet`, `/worlds` | assessment |
| `/lms/v1/practice` | coding |
| `/lms/v1/progress`, `/attendance`, `/scorecard` | progress |
| `/lms/v1/certificates`, `/cert-templates`, `/verify/` | certification |
| `/lms/v1/gamification` | gamification |
| `/ai/v1/tutor` | ai tutor; `/ai/` AI orchestration |
| `/analytics/`, `/audit/`, `/files/`, `/notify/`, `/org/` | shared services |
| `/drive/v1/drives`, `/access`, `/opportunities` | drive |
| `/drive/v1/candidate(s)`, `/attend` | candidate |
| `/drive/v1/questions`, `/blueprints` | questionbank |
| `/drive/v1/exams`, `/exam-sessions` | exam |
| `/drive/v1/submissions`, `/evaluations`, `/interviews`, `/results`, `/offers`, `/decisions`, `/evidence`, `/competency`, `/proctor`, `/insights`, `/calibration`, `/actions`, `/coding` | the matching Hire services |
| `/verify/offer/`, `/verify/wallet` | public offer and wallet verification |

Public (no token) event routes are under `/lms/v1/wem/public/…` (event by invite code, claim
start and verify, walk-in start and verify, showcase, certificate verify).

## 9.3 External interfaces

| Interface | Use | Behaviour when unavailable |
|---|---|---|
| Email (SMTP or Brevo) | codes, password reset, notifications | codes cannot be delivered; production must have it configured |
| SMS / WhatsApp (Twilio) | optional alerts | skipped |
| Google identity | Learn sign-in with Google | button hidden |
| AI provider | AI features (8.6) | clear message; non-AI paths work |
| GitHub public API | repository activity, pull request review | "GitHub could not be reached; try again later" |
| Scholarly search sources | Research Studio literature search | search limit or error message |
| External coding profiles | rating import from coding sites | refresh limited to every 30 minutes |
| Browser camera, microphone, location | interview practice, communication lab, check-in radius | the feature asks for permission and explains when refused |
