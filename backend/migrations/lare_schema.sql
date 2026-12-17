-- LARE platform: full database schema (all 32 services: tables, constraints,
-- indexes, and the two append-only triggers). PostgreSQL 15+ (Supabase).
--
-- Safe to run more than once: every statement skips what already exists.
-- It creates structure only. Afterwards seed roles, permissions and the super
-- admin with:   python -m monolith seed   (reads backend/.env)
--
-- Run it in the Supabase SQL editor, or:
--   psql "postgresql://...pooler.supabase.com:5432/postgres" -f migrations/lare_schema.sql
--
-- Generated from the SQLAlchemy models: run `python -m monolith init-db` and
-- `services/coding/manage.py init-db` on an empty Postgres, then pg_dump
-- --schema-only. Regenerate it when models change.

BEGIN;

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

CREATE SCHEMA IF NOT EXISTS action;

CREATE SCHEMA IF NOT EXISTS ai_orchestration;

CREATE SCHEMA IF NOT EXISTS ai_tutor;

CREATE SCHEMA IF NOT EXISTS analytics;

CREATE SCHEMA IF NOT EXISTS anticheat;

CREATE SCHEMA IF NOT EXISTS assessment;

CREATE SCHEMA IF NOT EXISTS audit;

CREATE SCHEMA IF NOT EXISTS candidate;

CREATE SCHEMA IF NOT EXISTS certification;

CREATE SCHEMA IF NOT EXISTS coding;

CREATE SCHEMA IF NOT EXISTS competency;

CREATE SCHEMA IF NOT EXISTS content;

CREATE SCHEMA IF NOT EXISTS curriculum;

CREATE SCHEMA IF NOT EXISTS decision;

CREATE SCHEMA IF NOT EXISTS drive;

CREATE SCHEMA IF NOT EXISTS evaluation;

CREATE SCHEMA IF NOT EXISTS event;

CREATE SCHEMA IF NOT EXISTS evidence;

CREATE SCHEMA IF NOT EXISTS exam;

CREATE SCHEMA IF NOT EXISTS files;

CREATE SCHEMA IF NOT EXISTS gamification;

CREATE SCHEMA IF NOT EXISTS institution;

CREATE SCHEMA IF NOT EXISTS interview;

CREATE SCHEMA IF NOT EXISTS lare_auth;

CREATE SCHEMA IF NOT EXISTS learner;

CREATE SCHEMA IF NOT EXISTS notification;

CREATE SCHEMA IF NOT EXISTS organization;

CREATE SCHEMA IF NOT EXISTS progress;

CREATE SCHEMA IF NOT EXISTS questionbank;

CREATE SCHEMA IF NOT EXISTS recruit_ai;

CREATE SCHEMA IF NOT EXISTS result;

CREATE SCHEMA IF NOT EXISTS submission;

CREATE OR REPLACE FUNCTION event.audit_log_readonly() RETURNS trigger
    LANGUAGE plpgsql
    AS $$ BEGIN RAISE EXCEPTION 'audit_log is insert-only'; END; $$;

CREATE OR REPLACE FUNCTION evidence.evidence_immutable() RETURNS trigger
    LANGUAGE plpgsql
    AS $$ BEGIN RAISE EXCEPTION 'evidence ledger is append-only (% blocked)', TG_OP; END; $$;

SET default_tablespace = '';

SET default_table_access_method = heap;

CREATE TABLE IF NOT EXISTS action.actions (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    dedupe_key character varying(160) NOT NULL,
    kind character varying(40) NOT NULL,
    priority character varying(12) NOT NULL,
    title character varying(255) NOT NULL,
    detail text,
    target_ref character varying(64),
    impact_note character varying(255),
    status character varying(12) NOT NULL,
    resolved_by character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_orchestration.ai_calls (
    id character varying(36) NOT NULL,
    prompt_key character varying(64) NOT NULL,
    purpose character varying(64) NOT NULL,
    actor_id character varying(64) NOT NULL,
    model character varying(64) NOT NULL,
    mode character varying(16) NOT NULL,
    input_tokens integer NOT NULL,
    output_tokens integer NOT NULL,
    latency_ms integer NOT NULL,
    status character varying(16) NOT NULL,
    preview text NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_tutor.tutor_messages (
    id character varying(36) NOT NULL,
    session_id character varying(36) NOT NULL,
    role character varying(16) NOT NULL,
    content text NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_tutor.tutor_sessions (
    id character varying(36) NOT NULL,
    learner_id character varying(64) NOT NULL,
    title character varying(160) NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.dashboard_layouts (
    user_id character varying(64) NOT NULL,
    widgets json NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.facts (
    id character varying NOT NULL,
    kind character varying(16) NOT NULL,
    college_id character varying(64),
    cohort_id character varying(64),
    learner_id character varying(64),
    drive_id character varying(64),
    metric character varying(32) NOT NULL,
    value double precision NOT NULL,
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS anticheat.events (
    id character varying NOT NULL,
    proctor_session_id character varying(64) NOT NULL,
    type character varying(32) NOT NULL,
    weight integer NOT NULL,
    ip character varying(64),
    browser character varying(128),
    device character varying(128),
    meta json NOT NULL,
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS anticheat.proctor_sessions (
    id character varying NOT NULL,
    exam_session_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    drive_id character varying(64),
    fingerprint character varying(128),
    ip character varying(64),
    browser character varying(128),
    violation_score integer NOT NULL,
    status character varying(16) NOT NULL,
    started_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.answers (
    id character varying NOT NULL,
    attempt_id character varying NOT NULL,
    item_id character varying(64) NOT NULL,
    response json NOT NULL,
    auto_score double precision,
    final_score double precision,
    needs_grade boolean NOT NULL,
    grader_user_id character varying(64),
    max_score double precision NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.assessment_items (
    id character varying NOT NULL,
    assessment_id character varying NOT NULL,
    item_type character varying(16) NOT NULL,
    prompt character varying(1024) NOT NULL,
    options json NOT NULL,
    correct json NOT NULL,
    weight double precision NOT NULL,
    rubric_hint character varying(1024),
    "order" integer NOT NULL,
    difficulty character varying(8) NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.assessments (
    id character varying NOT NULL,
    title character varying(255) NOT NULL,
    year_no integer NOT NULL,
    type character varying(32) NOT NULL,
    time_limit_min integer NOT NULL,
    attempts_allowed integer NOT NULL,
    passing_pct integer NOT NULL,
    negative_marking double precision NOT NULL,
    dimension character varying(16) NOT NULL,
    objectives json NOT NULL,
    proctored boolean NOT NULL,
    shuffle boolean NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.attempts (
    id character varying NOT NULL,
    assessment_id character varying(64) NOT NULL,
    learner_id character varying(64) NOT NULL,
    status character varying(16) NOT NULL,
    score double precision NOT NULL,
    max_score double precision NOT NULL,
    percentage double precision NOT NULL,
    passed boolean NOT NULL,
    started_at timestamp with time zone NOT NULL,
    submitted_at timestamp with time zone
);

CREATE TABLE IF NOT EXISTS assessment.career_roles (
    id character varying NOT NULL,
    title character varying(128) NOT NULL,
    description character varying(512),
    required_skills json NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.drill_sessions (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    topic character varying(128),
    level integer NOT NULL,
    served json NOT NULL,
    pending_item_id character varying(64),
    pending_q json NOT NULL,
    pending_since timestamp with time zone,
    correct_count integer NOT NULL,
    total_count integer NOT NULL,
    fast_count integer NOT NULL,
    target integer NOT NULL,
    status character varying(12) NOT NULL,
    started_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.generated_lessons (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    topic character varying(128) NOT NULL,
    lesson json NOT NULL,
    generated boolean NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.practice_worlds (
    id character varying NOT NULL,
    title character varying(160) NOT NULL,
    role character varying(80) NOT NULL,
    skill character varying(80) NOT NULL,
    difficulty character varying(8) NOT NULL,
    summary character varying(512),
    steps json NOT NULL,
    pass_pct integer NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.review_items (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    skill character varying(128) NOT NULL,
    source character varying(16) NOT NULL,
    interval_days double precision NOT NULL,
    ease double precision NOT NULL,
    review_count integer NOT NULL,
    last_mastery double precision NOT NULL,
    last_reviewed_at timestamp with time zone NOT NULL,
    due_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.study_plans (
    learner_id character varying(64) NOT NULL,
    plan json NOT NULL,
    weakest character varying(128) NOT NULL,
    profile_sig character varying(512) NOT NULL,
    completed_days json NOT NULL,
    generated_at timestamp with time zone NOT NULL,
    last_nudged_at timestamp with time zone,
    nudge_count integer NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.teach_sessions (
    id character varying NOT NULL,
    topic character varying(128) NOT NULL,
    teacher_id character varying(64) NOT NULL,
    learner_id character varying(64) NOT NULL,
    requested_by character varying(64) NOT NULL,
    status character varying(12) NOT NULL,
    note character varying(512),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.wallet_credentials (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    verify_id character varying(64) NOT NULL,
    subject_name character varying(255) NOT NULL,
    payload json NOT NULL,
    signature character varying NOT NULL,
    revoked boolean NOT NULL,
    issued_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment.world_runs (
    id character varying NOT NULL,
    world_id character varying(64) NOT NULL,
    learner_id character varying(64) NOT NULL,
    step_index integer NOT NULL,
    answers json NOT NULL,
    correct_count integer NOT NULL,
    score double precision NOT NULL,
    status character varying(12) NOT NULL,
    started_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS audit.activity_logs (
    id character varying NOT NULL,
    user_id character varying(64),
    session_id character varying(64),
    event character varying(64) NOT NULL,
    context json NOT NULL,
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS audit.audit_logs (
    id character varying NOT NULL,
    partition_key character varying(64) NOT NULL,
    seq integer NOT NULL,
    ts timestamp with time zone NOT NULL,
    actor_type character varying(16) NOT NULL,
    actor_id character varying(64),
    action character varying(64) NOT NULL,
    entity_type character varying(32),
    entity_id character varying(64),
    meta json NOT NULL,
    ip character varying(64),
    device character varying(128),
    correlation_id character varying(64),
    prev_hash character varying(64),
    hash character varying(64) NOT NULL
);

CREATE TABLE IF NOT EXISTS candidate.applications (
    id character varying NOT NULL,
    candidate_id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    drive_role_id character varying(64),
    status character varying(24) NOT NULL,
    eligibility_snapshot json NOT NULL,
    applied_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS candidate.candidates (
    id character varying NOT NULL,
    user_id character varying(64) NOT NULL,
    learner_id character varying(64),
    college_id character varying(64),
    full_name character varying(255),
    first_name character varying(120),
    last_name character varying(120),
    roll_number character varying(64),
    student_id character varying(32),
    email character varying(255),
    phone character varying(32),
    branch character varying(64),
    cgpa double precision,
    photo_file_id character varying(64),
    resume_file_id character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS candidate.education (
    id character varying NOT NULL,
    candidate_id character varying NOT NULL,
    degree character varying(128) NOT NULL,
    institution character varying(255),
    year integer,
    score character varying(32)
);

CREATE TABLE IF NOT EXISTS candidate.projects (
    id character varying NOT NULL,
    candidate_id character varying NOT NULL,
    title character varying(255) NOT NULL,
    description character varying(1024),
    repo_url character varying(512)
);

CREATE TABLE IF NOT EXISTS candidate.skills (
    id character varying NOT NULL,
    candidate_id character varying NOT NULL,
    skill character varying(64) NOT NULL,
    level character varying(32)
);

CREATE TABLE IF NOT EXISTS certification.certificates (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    year_no integer NOT NULL,
    template_id character varying(64),
    cert_no character varying(64) NOT NULL,
    cert_name character varying(255) NOT NULL,
    verify_id character varying(64) NOT NULL,
    file_id character varying(64),
    status character varying(16) NOT NULL,
    ppo_tag boolean NOT NULL,
    holder_name character varying(255),
    issued_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS certification.revocations (
    id character varying NOT NULL,
    certificate_id character varying NOT NULL,
    reason character varying(512),
    revoked_by character varying(64),
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS certification.templates (
    id character varying NOT NULL,
    year_no integer NOT NULL,
    name character varying(255) NOT NULL,
    signatories character varying(512),
    version integer NOT NULL
);

CREATE TABLE IF NOT EXISTS coding.coding_sessions (
    id character varying NOT NULL,
    problem_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    exam_session_id character varying(64),
    kind character varying(16) NOT NULL,
    language character varying(16) NOT NULL,
    draft_code character varying NOT NULL,
    status character varying(16) NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS coding.coding_submissions (
    id character varying NOT NULL,
    coding_session_id character varying(64) NOT NULL,
    code character varying NOT NULL,
    score double precision NOT NULL,
    cases_passed integer NOT NULL,
    total_cases integer NOT NULL,
    detail json NOT NULL,
    submitted_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS coding.coding_vivas (
    id character varying NOT NULL,
    coding_session_id character varying(64) NOT NULL,
    problem_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    question character varying(1024) NOT NULL,
    answer character varying(4096) NOT NULL,
    score double precision NOT NULL,
    passed boolean NOT NULL,
    verdict character varying(1024) NOT NULL,
    ai_generated boolean NOT NULL,
    status character varying(16) NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS coding.problems (
    id character varying NOT NULL,
    title character varying(255) NOT NULL,
    statement character varying(4096) NOT NULL,
    languages json NOT NULL,
    time_limit_sec integer NOT NULL,
    memory_limit_mb integer NOT NULL,
    sample_cases json NOT NULL,
    hidden_cases json NOT NULL,
    max_score double precision NOT NULL,
    skill character varying(64) NOT NULL,
    difficulty character varying(16) NOT NULL,
    practice boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS competency.competencies (
    id character varying NOT NULL,
    key character varying(64) NOT NULL,
    name character varying(128) NOT NULL,
    description text,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS competency.evaluation_models (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS competency.model_weights (
    id character varying NOT NULL,
    model_id character varying NOT NULL,
    competency_key character varying(64) NOT NULL,
    name character varying(128) NOT NULL,
    weight double precision NOT NULL,
    band_good double precision NOT NULL,
    band_warn double precision NOT NULL
);

CREATE TABLE IF NOT EXISTS content.consumption (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    content_item_id character varying(64) NOT NULL,
    status character varying(16) NOT NULL,
    position_sec integer NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS content.content_items (
    id character varying NOT NULL,
    lesson_id character varying(64) NOT NULL,
    title character varying(255) NOT NULL,
    type character varying(16) NOT NULL,
    file_id character varying(64),
    url character varying(512),
    duration_sec integer NOT NULL,
    difficulty character varying(16) NOT NULL,
    "order" integer NOT NULL,
    objectives json NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS content.gates (
    id character varying NOT NULL,
    content_item_id character varying NOT NULL,
    rule_type character varying(32) NOT NULL,
    rule_config json NOT NULL
);

CREATE TABLE IF NOT EXISTS curriculum.cohort_curriculum (
    id character varying NOT NULL,
    cohort_id character varying(64) NOT NULL,
    curriculum_id character varying NOT NULL,
    effective_from date
);

CREATE TABLE IF NOT EXISTS curriculum.curricula (
    id character varying NOT NULL,
    name character varying(255) NOT NULL,
    version integer NOT NULL,
    status character varying(16) NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS curriculum.item_objective_map (
    id character varying NOT NULL,
    objective_id character varying NOT NULL,
    item_type character varying(16) NOT NULL,
    item_id character varying(64) NOT NULL
);

CREATE TABLE IF NOT EXISTS curriculum.lessons (
    id character varying NOT NULL,
    module_id character varying NOT NULL,
    title character varying(255) NOT NULL,
    "order" integer NOT NULL,
    content_ref character varying(128),
    content json NOT NULL
);

CREATE TABLE IF NOT EXISTS curriculum.modules (
    id character varying NOT NULL,
    year_track_id character varying NOT NULL,
    title character varying(255) NOT NULL,
    "order" integer NOT NULL,
    branch_scope character varying(32) NOT NULL
);

CREATE TABLE IF NOT EXISTS curriculum.objectives (
    id character varying NOT NULL,
    lesson_id character varying NOT NULL,
    statement character varying(512) NOT NULL,
    skill_tag character varying(64)
);

CREATE TABLE IF NOT EXISTS curriculum.outcome_checks (
    id character varying NOT NULL,
    year_track_id character varying NOT NULL,
    statement character varying(512) NOT NULL,
    criteria character varying(512)
);

CREATE TABLE IF NOT EXISTS curriculum.year_tracks (
    id character varying NOT NULL,
    curriculum_id character varying NOT NULL,
    year_no integer NOT NULL,
    theme character varying(255),
    goal character varying(512)
);

CREATE TABLE IF NOT EXISTS decision.decision_evidence (
    id character varying NOT NULL,
    decision_id character varying NOT NULL,
    evidence_id character varying(64) NOT NULL
);

CREATE TABLE IF NOT EXISTS decision.decisions (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    round_key character varying(64),
    verdict character varying(12) NOT NULL,
    decided_by character varying(64),
    evidence_coverage_pct double precision,
    panel_agreement character varying(12) NOT NULL,
    missing_competencies json NOT NULL,
    confidence double precision,
    note text,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.application_forms (
    drive_id character varying NOT NULL,
    fields json NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.drive_access_codes (
    id character varying NOT NULL,
    code character varying(40) NOT NULL,
    drive_id character varying NOT NULL,
    label character varying(255),
    status character varying(16) NOT NULL,
    expires_at timestamp with time zone,
    used_count integer NOT NULL,
    created_by character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.drive_access_sessions (
    id character varying NOT NULL,
    user_id character varying(64) NOT NULL,
    drive_id character varying(64) NOT NULL,
    code_id character varying(64),
    expires_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.drive_roles (
    id character varying NOT NULL,
    drive_id character varying NOT NULL,
    title character varying(255) NOT NULL,
    ctc character varying(64),
    positions integer NOT NULL,
    description character varying(1024),
    skills json NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.drives (
    id character varying NOT NULL,
    company_id character varying(64) NOT NULL,
    company_name character varying(255) NOT NULL,
    title character varying(255) NOT NULL,
    status character varying(24) NOT NULL,
    reporting_time character varying(64),
    venue character varying(255),
    contact_email character varying(255),
    schedule json NOT NULL,
    created_by character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.eligibility_rules (
    id character varying NOT NULL,
    drive_id character varying NOT NULL,
    rule json NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.form_submissions (
    id character varying NOT NULL,
    drive_id character varying NOT NULL,
    candidate_id character varying(64) NOT NULL,
    answers json NOT NULL,
    submitted_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.ppo_config (
    drive_id character varying NOT NULL,
    eligibility json NOT NULL,
    stages json NOT NULL,
    conversion_criteria json NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.registrations (
    id character varying NOT NULL,
    drive_id character varying NOT NULL,
    candidate_id character varying(64) NOT NULL,
    status character varying(24) NOT NULL,
    current_round integer NOT NULL,
    eligible character varying(8) NOT NULL,
    joining_status character varying(24)
);

CREATE TABLE IF NOT EXISTS drive.round_scores (
    id character varying NOT NULL,
    drive_id character varying NOT NULL,
    round_order integer NOT NULL,
    candidate_id character varying(64) NOT NULL,
    marks double precision NOT NULL,
    max_marks double precision NOT NULL,
    remarks character varying(500),
    cleared boolean NOT NULL,
    referred boolean NOT NULL,
    entered_by character varying(64),
    coding_attempted integer,
    coding_correct integer,
    coding_total integer,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS drive.rounds (
    id character varying NOT NULL,
    drive_id character varying NOT NULL,
    "order" integer NOT NULL,
    type character varying(24) NOT NULL,
    label character varying(120),
    optional boolean NOT NULL,
    config json NOT NULL,
    service_ref character varying(64)
);

CREATE TABLE IF NOT EXISTS drive.seat_allocations (
    id character varying NOT NULL,
    drive_id character varying NOT NULL,
    candidate_id character varying(64) NOT NULL,
    lab character varying(64) NOT NULL,
    system_no integer NOT NULL,
    seat_no character varying(16) NOT NULL
);

CREATE TABLE IF NOT EXISTS evaluation.answer_keys (
    exam_id character varying(64) NOT NULL,
    items json NOT NULL,
    passing_pct integer NOT NULL,
    negative_marking double precision NOT NULL
);

CREATE TABLE IF NOT EXISTS evaluation.evaluations (
    id character varying NOT NULL,
    exam_id character varying(64) NOT NULL,
    session_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    total double precision NOT NULL,
    max_score double precision NOT NULL,
    percentage double precision NOT NULL,
    accuracy double precision NOT NULL,
    passed boolean NOT NULL,
    version integer NOT NULL,
    needs_review boolean NOT NULL,
    question_scores json NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS evaluation.ranks (
    id character varying NOT NULL,
    exam_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    rank integer NOT NULL,
    percentage double precision NOT NULL,
    tie_break character varying(128)
);

CREATE TABLE IF NOT EXISTS event.alerts (
    user_id character varying(64) NOT NULL,
    event_id character varying(36),
    kind character varying(24) NOT NULL,
    title character varying(255) NOT NULL,
    body text,
    link character varying(255),
    read_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.attendance (
    session_id character varying(36) NOT NULL,
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    status character varying(8) NOT NULL,
    method character varying(8) NOT NULL,
    marked_by character varying(64),
    marked_at timestamp with time zone NOT NULL,
    reason character varying(512),
    device_id character varying(64),
    flagged boolean NOT NULL,
    flag_reason character varying(255),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.attendance_corrections (
    session_id character varying(36) NOT NULL,
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    reason character varying(512) NOT NULL,
    status character varying(16) NOT NULL,
    decided_by character varying(64),
    decision_reason character varying(512),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.audit_log (
    id character varying(36) NOT NULL,
    event_id character varying(36),
    actor_user_id character varying(64) NOT NULL,
    entity character varying(32) NOT NULL,
    entity_id character varying(64),
    action character varying(48) NOT NULL,
    before json,
    after json,
    reason character varying(512),
    at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.bulk_ops (
    event_id character varying(36),
    kind character varying(48) NOT NULL,
    count integer NOT NULL,
    undo json NOT NULL,
    created_by character varying(64) NOT NULL,
    reason character varying(512),
    undone_at timestamp with time zone,
    undone_by character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.cert_assets (
    kind character varying(16) NOT NULL,
    name character varying(255) NOT NULL,
    title character varying(255),
    mime character varying(32) NOT NULL,
    width integer NOT NULL,
    height integer NOT NULL,
    data bytea NOT NULL,
    sort_order integer NOT NULL,
    active boolean NOT NULL,
    uploaded_by character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.certificates (
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    type character varying(16) NOT NULL,
    title character varying(255),
    certificate_no character varying(48) NOT NULL,
    name_on_cert character varying(255) NOT NULL,
    roll_no character varying(32) NOT NULL,
    issued_at timestamp with time zone NOT NULL,
    emailed_at timestamp with time zone,
    revoked_at timestamp with time zone,
    revoke_reason character varying(512),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.channel_members (
    channel_id character varying(36) NOT NULL,
    user_id character varying(64) NOT NULL,
    display_name character varying(255),
    can_post boolean NOT NULL,
    last_read_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.channels (
    event_id character varying(36) NOT NULL,
    team_id character varying(36),
    type character varying(16) NOT NULL,
    name character varying(128) NOT NULL,
    dm_key character varying(200),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.charters (
    team_id character varying(36) NOT NULL,
    roles json NOT NULL,
    problem text,
    users text,
    features text,
    tools text,
    expected_output text,
    github_url character varying(512),
    status character varying(16) NOT NULL,
    completed_by character varying(64),
    completed_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.claim_otps (
    student_id character varying(36) NOT NULL,
    event_id character varying(36) NOT NULL,
    code_hash character varying(128) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    attempts integer NOT NULL,
    used_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.college_staff (
    user_id character varying(64),
    college_id character varying(64) NOT NULL,
    full_name character varying(255) NOT NULL,
    college_email character varying(255) NOT NULL,
    phone character varying(32),
    department character varying(64),
    designation character varying(128),
    is_hod boolean NOT NULL,
    status character varying(16) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.comments (
    team_id character varying(36) NOT NULL,
    user_id character varying(64) NOT NULL,
    author_name character varying(255),
    target character varying(16) NOT NULL,
    body text NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.enrollment_requests (
    event_id character varying(36) NOT NULL,
    user_id character varying(64) NOT NULL,
    roll_no character varying(32) NOT NULL,
    full_name character varying(255) NOT NULL,
    branch character varying(64),
    year integer,
    section character varying(16),
    email character varying(255) NOT NULL,
    phone character varying(32) NOT NULL,
    proof_file_id character varying(64),
    note text,
    status character varying(16) NOT NULL,
    decided_by character varying(64),
    decided_at timestamp with time zone,
    reason character varying(512),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.enrollments (
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    status character varying(16) NOT NULL,
    name_confirmed boolean NOT NULL,
    consent_at timestamp with time zone,
    claimed_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.event_photos (
    event_id character varying(36) NOT NULL,
    caption character varying(255),
    mime character varying(32) NOT NULL,
    width integer NOT NULL,
    height integer NOT NULL,
    data bytea NOT NULL,
    uploaded_by character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.event_roles (
    event_id character varying(36) NOT NULL,
    user_id character varying(64) NOT NULL,
    role character varying(24) NOT NULL,
    display_name character varying(255),
    email character varying(255),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.events (
    college_id character varying(64) NOT NULL,
    college_name character varying(255),
    name character varying(255) NOT NULL,
    type character varying(16) NOT NULL,
    branches json NOT NULL,
    start_date character varying(10) NOT NULL,
    end_date character varying(10) NOT NULL,
    venue character varying(255),
    description text,
    state character varying(24) NOT NULL,
    rules json NOT NULL,
    settings json NOT NULL,
    invite_code character varying(16) NOT NULL,
    code_prefix character varying(16) NOT NULL,
    quiz_assessment_id character varying(64),
    roster_approved_at timestamp with time zone,
    roster_approved_by character varying(64),
    certs_approved_at timestamp with time zone,
    certs_approved_by character varying(64),
    certs_approved_list json,
    results_published_at timestamp with time zone,
    awards json NOT NULL,
    cloned_from character varying(36),
    created_by character varying(64),
    keep_data boolean NOT NULL,
    anonymised_at timestamp with time zone,
    deleted_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.judge_assignments (
    event_id character varying(36) NOT NULL,
    judge_user_id character varying(64) NOT NULL,
    team_id character varying(36) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.message_reads (
    message_id character varying(36) NOT NULL,
    user_id character varying(64) NOT NULL,
    read_at timestamp with time zone NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.message_templates (
    event_id character varying(36),
    name character varying(128) NOT NULL,
    body text NOT NULL,
    created_by character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.messages (
    channel_id character varying(36) NOT NULL,
    sender_user_id character varying(64) NOT NULL,
    sender_name character varying(255),
    body text NOT NULL,
    body_te text,
    parent_message_id character varying(36),
    attachments json NOT NULL,
    mentions json NOT NULL,
    is_system boolean NOT NULL,
    hidden_at timestamp with time zone,
    hidden_by character varying(64),
    hide_reason character varying(512),
    pinned_at timestamp with time zone,
    pinned_by character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.moderations (
    event_id character varying(36) NOT NULL,
    criterion_id character varying(36) NOT NULL,
    team_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    marks double precision NOT NULL,
    reason character varying(512) NOT NULL,
    by_user character varying(64) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.name_corrections (
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    current_name character varying(255) NOT NULL,
    requested_name character varying(255) NOT NULL,
    status character varying(16) NOT NULL,
    decided_by character varying(64),
    reason character varying(512),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.project_versions (
    project_id character varying(36) NOT NULL,
    version_no integer NOT NULL,
    snapshot json NOT NULL,
    by_user character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.projects (
    team_id character varying(36) NOT NULL,
    event_id character varying(36) NOT NULL,
    title character varying(255) NOT NULL,
    area character varying(128),
    problem text,
    target_users text,
    ai_does text,
    data_used text,
    ai_tool character varying(255),
    features json NOT NULL,
    public_data_confirmed boolean NOT NULL,
    status character varying(16) NOT NULL,
    mentor_id character varying(64),
    mentor_comment text,
    version_no integer NOT NULL,
    similar_ack json NOT NULL,
    submitted_at timestamp with time zone,
    reviewed_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.quiz_attempts (
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    attempt_id character varying(64) NOT NULL,
    percentage double precision,
    submitted_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.reminders_sent (
    key character varying(200) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.rubric_criteria (
    event_id character varying(36) NOT NULL,
    key character varying(24),
    name character varying(128) NOT NULL,
    max_marks double precision NOT NULL,
    scope character varying(12) NOT NULL,
    sort_order integer NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.scores (
    event_id character varying(36) NOT NULL,
    criterion_id character varying(36) NOT NULL,
    team_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    judge_user_id character varying(64) NOT NULL,
    marks double precision NOT NULL,
    comment text,
    source character varying(12) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.sessions (
    event_id character varying(36) NOT NULL,
    day_no integer NOT NULL,
    code character varying(32) NOT NULL,
    name character varying(255),
    starts_at timestamp with time zone NOT NULL,
    ends_at timestamp with time zone NOT NULL,
    trainer_id character varying(64),
    status character varying(16) NOT NULL,
    is_demo boolean NOT NULL,
    secret character varying(64) NOT NULL,
    opened_at timestamp with time zone,
    closed_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.students (
    college_id character varying(64) NOT NULL,
    roll_no character varying(32) NOT NULL,
    full_name character varying(255) NOT NULL,
    branch character varying(64),
    year integer,
    section character varying(16),
    email character varying(255) NOT NULL,
    phone character varying(32) NOT NULL,
    user_id character varying(64),
    confirmed_name character varying(255),
    active boolean NOT NULL,
    deleted_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.submission_reopens (
    team_id character varying(36) NOT NULL,
    until timestamp with time zone NOT NULL,
    reason character varying(512) NOT NULL,
    by_user character varying(64) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.submissions (
    team_id character varying(36) NOT NULL,
    event_id character varying(36) NOT NULL,
    version_no integer NOT NULL,
    github_url character varying(512) NOT NULL,
    demo_url character varying(512),
    video_url character varying(512),
    readme_url character varying(512),
    slides_url character varying(512),
    submitted_by character varying(64),
    submitted_at timestamp with time zone NOT NULL,
    checks json NOT NULL,
    late boolean NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.team_docs (
    team_id character varying(36) NOT NULL,
    kind character varying(24) NOT NULL,
    title character varying(255) NOT NULL,
    file_id character varying(64) NOT NULL,
    owner_user_id character varying(64) NOT NULL,
    size integer,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.team_invites (
    team_id character varying(36) NOT NULL,
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    status character varying(16) NOT NULL,
    invited_by character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.team_members (
    team_id character varying(36) NOT NULL,
    event_id character varying(36) NOT NULL,
    student_id character varying(36) NOT NULL,
    role character varying(48),
    joined_at timestamp with time zone NOT NULL,
    left_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.teams (
    event_id character varying(36) NOT NULL,
    seq integer NOT NULL,
    code character varying(16) NOT NULL,
    name character varying(128),
    leader_student_id character varying(36),
    status character varying(16) NOT NULL,
    mentor_user_id character varying(64),
    join_code character varying(12) NOT NULL,
    deleted_at timestamp with time zone,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.tracker_entries (
    team_id character varying(36) NOT NULL,
    day_no integer NOT NULL,
    status character varying(16) NOT NULL,
    work_done text,
    next_step text,
    blockers text,
    updated_by character varying(64),
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS event.user_prefs (
    user_id character varying(64) NOT NULL,
    display_name character varying(255),
    signature text,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence.evidence (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    competency_key character varying(64) NOT NULL,
    source_type character varying(24) NOT NULL,
    source_ref character varying(128),
    signal double precision NOT NULL,
    confidence character varying(8) NOT NULL,
    rationale text,
    round_key character varying(64),
    actor_id character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence.evidence_conflicts (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    competency_key character varying(64) NOT NULL,
    evidence_a character varying(64) NOT NULL,
    evidence_b character varying(64) NOT NULL,
    delta double precision NOT NULL,
    status character varying(12) NOT NULL,
    detected_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS exam.exam_answers (
    id character varying NOT NULL,
    session_id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    response json NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS exam.exam_sessions (
    id character varying NOT NULL,
    exam_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    status character varying(16) NOT NULL,
    started_at timestamp with time zone NOT NULL,
    submitted_at timestamp with time zone,
    section_state json NOT NULL,
    auto_submitted boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS exam.exams (
    id character varying NOT NULL,
    drive_id character varying(64),
    round_id character varying(64),
    title character varying(255) NOT NULL,
    total_time_min integer NOT NULL,
    negative_marking double precision NOT NULL,
    nav_rule character varying(8) NOT NULL,
    sections json NOT NULL,
    shuffle boolean,
    window_start timestamp with time zone,
    window_end timestamp with time zone
);
ALTER TABLE exam.exams ADD COLUMN IF NOT EXISTS shuffle boolean;

CREATE TABLE IF NOT EXISTS files.files (
    id character varying NOT NULL,
    owner_user_id character varying(64) NOT NULL,
    purpose character varying(32) NOT NULL,
    bucket character varying(64) NOT NULL,
    object_key character varying(128) NOT NULL,
    filename character varying(255),
    mime character varying(128) NOT NULL,
    size integer NOT NULL,
    status character varying(16) NOT NULL,
    scan_result character varying(32),
    entity_type character varying(32),
    entity_id character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS gamification.badges (
    id character varying NOT NULL,
    code character varying(64) NOT NULL,
    name character varying(128) NOT NULL,
    description character varying(255),
    icon character varying(64)
);

CREATE TABLE IF NOT EXISTS gamification.learner_badges (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    badge_code character varying(64) NOT NULL,
    earned_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS gamification.levels (
    learner_id character varying(64) NOT NULL,
    total_xp integer NOT NULL,
    level integer NOT NULL,
    display_name character varying(120),
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS gamification.streaks (
    learner_id character varying(64) NOT NULL,
    current integer NOT NULL,
    longest integer NOT NULL,
    last_active_day date,
    freezes integer NOT NULL
);

CREATE TABLE IF NOT EXISTS gamification.xp_ledger (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    action character varying(64) NOT NULL,
    points integer NOT NULL,
    source_event_id character varying(96),
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS institution.academic_years (
    id character varying NOT NULL,
    college_id character varying NOT NULL,
    year_no integer NOT NULL,
    start date,
    "end" date
);

CREATE TABLE IF NOT EXISTS institution.access_codes (
    id character varying NOT NULL,
    tenant_id character varying(64) NOT NULL,
    code character varying(40) NOT NULL,
    cohort_id character varying NOT NULL,
    college_id character varying(64) NOT NULL,
    branch_id character varying(64),
    year_no integer NOT NULL,
    section character varying(16),
    label character varying(255),
    status character varying(16) NOT NULL,
    expires_at timestamp with time zone,
    used_count integer NOT NULL,
    created_by character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS institution.access_sessions (
    id character varying NOT NULL,
    user_id character varying(64) NOT NULL,
    cohort_id character varying(64) NOT NULL,
    code_id character varying(64),
    expires_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS institution.assignments (
    id character varying NOT NULL,
    college_id character varying NOT NULL,
    user_id character varying(64) NOT NULL,
    role character varying(32) NOT NULL,
    scope character varying(64)
);

CREATE TABLE IF NOT EXISTS institution.branches (
    id character varying NOT NULL,
    college_id character varying NOT NULL,
    name character varying(128) NOT NULL,
    code character varying(32) NOT NULL,
    category character varying(16) NOT NULL
);

CREATE TABLE IF NOT EXISTS institution.cohorts (
    id character varying NOT NULL,
    college_id character varying NOT NULL,
    branch_id character varying NOT NULL,
    academic_year_id character varying,
    section character varying(16),
    year_no integer NOT NULL,
    size integer NOT NULL
);

CREATE TABLE IF NOT EXISTS institution.colleges (
    id character varying NOT NULL,
    tenant_id character varying(64) NOT NULL,
    name character varying(255) NOT NULL,
    address character varying(512),
    timezone character varying(64) NOT NULL,
    mou_ref character varying(128),
    status character varying(32) NOT NULL,
    coordinator_user_id character varying(64),
    passing_threshold integer NOT NULL,
    min_cohort_size integer NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS institution.schedule_slots (
    id character varying NOT NULL,
    semester_id character varying NOT NULL,
    branch_id character varying NOT NULL,
    week_no integer NOT NULL,
    module_ref character varying(128),
    start date,
    "end" date,
    trainer_user_id character varying(64)
);

CREATE TABLE IF NOT EXISTS institution.semesters (
    id character varying NOT NULL,
    academic_year_id character varying NOT NULL,
    type character varying(8) NOT NULL,
    start date,
    "end" date
);

CREATE TABLE IF NOT EXISTS interview.interviews (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    round_id character varying(64),
    candidate_id character varying(64) NOT NULL,
    stage character varying(24) NOT NULL,
    mode character varying(16) NOT NULL,
    link character varying(512),
    slot character varying(64),
    interviewer_id character varying(64),
    status character varying(16) NOT NULL,
    decision character varying(16),
    decision_reason character varying(512),
    avg_rating double precision,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS interview.ratings (
    id character varying NOT NULL,
    interview_id character varying NOT NULL,
    interviewer_id character varying(64) NOT NULL,
    competency character varying(32) NOT NULL,
    score double precision NOT NULL,
    remark character varying(512)
);

CREATE TABLE IF NOT EXISTS lare_auth.permissions (
    id character varying NOT NULL,
    code character varying(128) NOT NULL,
    description character varying(255),
    domain character varying(64)
);

CREATE TABLE IF NOT EXISTS lare_auth.refresh_tokens (
    id character varying NOT NULL,
    user_id character varying NOT NULL,
    family_id character varying NOT NULL,
    token_hash character varying(128) NOT NULL,
    device character varying(255),
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS lare_auth.role_permissions (
    role_id character varying NOT NULL,
    permission_id character varying NOT NULL
);

CREATE TABLE IF NOT EXISTS lare_auth.roles (
    id character varying NOT NULL,
    name character varying(64) NOT NULL,
    description character varying(255),
    scope_level character varying(16) NOT NULL,
    is_system boolean NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS lare_auth.user_roles (
    id character varying NOT NULL,
    user_id character varying NOT NULL,
    role_id character varying NOT NULL,
    college_id character varying(64),
    branch_id character varying(64),
    cohort_id character varying(64)
);

CREATE TABLE IF NOT EXISTS lare_auth.users (
    id character varying NOT NULL,
    email character varying(255) NOT NULL,
    product character varying(16) NOT NULL,
    password_hash character varying(255) NOT NULL,
    full_name character varying(255),
    status character varying(32) NOT NULL,
    email_verified boolean NOT NULL,
    mfa_enabled boolean NOT NULL,
    tenant_id character varying(64) NOT NULL,
    failed_attempts integer NOT NULL,
    locked_until timestamp with time zone,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS lare_auth.verification_tokens (
    id character varying NOT NULL,
    user_id character varying NOT NULL,
    purpose character varying(24) NOT NULL,
    token_hash character varying(128) NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    consumed_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS learner.enrollments (
    id character varying NOT NULL,
    learner_id character varying NOT NULL,
    academic_year_id character varying(64),
    year_no integer NOT NULL,
    status character varying(16) NOT NULL,
    started_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS learner.imports (
    id character varying NOT NULL,
    college_id character varying(64) NOT NULL,
    status character varying(16) NOT NULL,
    summary json NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS learner.learners (
    id character varying NOT NULL,
    user_id character varying(64),
    college_id character varying(64) NOT NULL,
    cohort_id character varying(64),
    branch_id character varying(64),
    roll_no character varying(64) NOT NULL,
    full_name character varying(255),
    email character varying(255),
    cgpa double precision,
    photo_file_id character varying(64),
    status character varying(16) NOT NULL,
    verified boolean NOT NULL,
    year_no integer NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS learner.projects (
    id character varying NOT NULL,
    learner_id character varying NOT NULL,
    title character varying(255) NOT NULL,
    description character varying(1024),
    repo_url character varying(512)
);

CREATE TABLE IF NOT EXISTS learner.skills (
    id character varying NOT NULL,
    learner_id character varying NOT NULL,
    skill character varying(64) NOT NULL,
    level character varying(32),
    source character varying(64)
);

CREATE TABLE IF NOT EXISTS learner.stream_selection (
    learner_id character varying NOT NULL,
    stream character varying(32) NOT NULL,
    rationale character varying(512),
    mentor_user_id character varying(64),
    decided_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS notification.notifications (
    id character varying NOT NULL,
    user_id character varying(64) NOT NULL,
    template_key character varying(64) NOT NULL,
    channel character varying(16) NOT NULL,
    payload json NOT NULL,
    subject character varying(255),
    body character varying(4096) NOT NULL,
    status character varying(16) NOT NULL,
    dedupe_key character varying(128),
    read_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    sent_at timestamp with time zone
);

CREATE TABLE IF NOT EXISTS notification.preferences (
    id character varying NOT NULL,
    user_id character varying(64) NOT NULL,
    channel character varying(16) NOT NULL,
    enabled boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS notification.templates (
    id character varying NOT NULL,
    key character varying(64) NOT NULL,
    channel character varying(16) NOT NULL,
    locale character varying(8) NOT NULL,
    subject character varying(255),
    body character varying(4096) NOT NULL,
    version integer NOT NULL,
    active boolean NOT NULL,
    critical boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS organization.organizations (
    id character varying(36) NOT NULL,
    tenant_id character varying(64) NOT NULL,
    name character varying(200) NOT NULL,
    slug character varying(80) NOT NULL,
    custom_domain character varying(200),
    timezone character varying(48) NOT NULL,
    branding json NOT NULL,
    smtp_config json NOT NULL,
    security_policy json NOT NULL,
    feature_overrides json NOT NULL,
    created_at timestamp with time zone NOT NULL,
    deleted_at timestamp with time zone,
    archived boolean NOT NULL,
    pii_erased boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS progress.attendance (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    schedule_slot_id character varying(64) NOT NULL,
    status character varying(8) NOT NULL,
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS progress.module_progress (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    module_id character varying(64) NOT NULL,
    completion_pct double precision NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS progress.score_events (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    year_no integer NOT NULL,
    dimension character varying(16) NOT NULL,
    value double precision NOT NULL,
    source character varying(64),
    ref_id character varying(64),
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS progress.scorecard (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    year_no integer NOT NULL,
    communication double precision NOT NULL,
    coding double precision NOT NULL,
    aptitude double precision NOT NULL,
    project double precision NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS progress.year_status (
    id character varying NOT NULL,
    learner_id character varying(64) NOT NULL,
    year_no integer NOT NULL,
    criteria_met boolean NOT NULL,
    attendance_pct double precision NOT NULL,
    avg_score double precision NOT NULL,
    computed_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS questionbank.blueprints (
    id character varying NOT NULL,
    name character varying(255) NOT NULL,
    spec json NOT NULL
);

CREATE TABLE IF NOT EXISTS questionbank.questions (
    id character varying NOT NULL,
    type character varying(16) NOT NULL,
    category character varying(16) NOT NULL,
    difficulty character varying(8) NOT NULL,
    tags json NOT NULL,
    stem character varying(2048) NOT NULL,
    options json NOT NULL,
    answer_key json NOT NULL,
    explanation character varying(1024),
    weight double precision NOT NULL,
    version integer NOT NULL,
    status character varying(16) NOT NULL,
    author_id character varying(64),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS recruit_ai.calibration (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    interviewer_id character varying(64) NOT NULL,
    competency_key character varying(64) NOT NULL,
    mean_delta double precision NOT NULL,
    sample_n integer NOT NULL,
    computed_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS recruit_ai.insights (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    severity character varying(12) NOT NULL,
    title character varying(255) NOT NULL,
    observation text,
    reason text,
    impact text,
    recommended_action json NOT NULL,
    related_refs json NOT NULL,
    mode character varying(12) NOT NULL,
    model character varying(40) NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS result.offers (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    role_id character varying(64),
    type character varying(8) NOT NULL,
    company_name character varying(255),
    role_title character varying(255),
    ctc character varying(64),
    letter_file_id character varying(64),
    verify_id character varying(64) NOT NULL,
    status character varying(16) NOT NULL,
    issued_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS result.results (
    id character varying NOT NULL,
    drive_id character varying(64) NOT NULL,
    candidate_id character varying(64) NOT NULL,
    final_score double precision NOT NULL,
    rank integer,
    outcome character varying(16) NOT NULL,
    status character varying(12) NOT NULL,
    published_at timestamp with time zone
);

CREATE TABLE IF NOT EXISTS submission.answer_latest (
    id character varying NOT NULL,
    session_id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    response json NOT NULL,
    client_seq integer NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS submission.answers (
    id character varying NOT NULL,
    session_id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    response json NOT NULL,
    source character varying(16) NOT NULL,
    client_seq integer NOT NULL,
    ts timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS submission.final_submissions (
    id character varying NOT NULL,
    session_id character varying(64) NOT NULL,
    snapshot json NOT NULL,
    answer_count integer NOT NULL,
    submitted_at timestamp with time zone NOT NULL,
    finalized boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS submission.time_spent (
    id character varying NOT NULL,
    session_id character varying(64) NOT NULL,
    question_id character varying(64) NOT NULL,
    seconds integer NOT NULL
);

DO $$ BEGIN
  ALTER TABLE ONLY action.actions
      ADD CONSTRAINT actions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY action.actions
      ADD CONSTRAINT uq_action_dedupe UNIQUE (drive_id, dedupe_key);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY ai_orchestration.ai_calls
      ADD CONSTRAINT ai_calls_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY ai_tutor.tutor_messages
      ADD CONSTRAINT tutor_messages_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY ai_tutor.tutor_sessions
      ADD CONSTRAINT tutor_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY analytics.dashboard_layouts
      ADD CONSTRAINT dashboard_layouts_pkey PRIMARY KEY (user_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY analytics.facts
      ADD CONSTRAINT facts_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY anticheat.events
      ADD CONSTRAINT events_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY anticheat.proctor_sessions
      ADD CONSTRAINT proctor_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.answers
      ADD CONSTRAINT answers_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.assessment_items
      ADD CONSTRAINT assessment_items_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.assessments
      ADD CONSTRAINT assessments_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.attempts
      ADD CONSTRAINT attempts_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.career_roles
      ADD CONSTRAINT career_roles_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.drill_sessions
      ADD CONSTRAINT drill_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.generated_lessons
      ADD CONSTRAINT generated_lessons_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.practice_worlds
      ADD CONSTRAINT practice_worlds_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.review_items
      ADD CONSTRAINT review_items_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.study_plans
      ADD CONSTRAINT study_plans_pkey PRIMARY KEY (learner_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.teach_sessions
      ADD CONSTRAINT teach_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.generated_lessons
      ADD CONSTRAINT uq_lesson_learner_topic UNIQUE (learner_id, topic);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.review_items
      ADD CONSTRAINT uq_review_learner_skill UNIQUE (learner_id, skill);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.wallet_credentials
      ADD CONSTRAINT wallet_credentials_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.world_runs
      ADD CONSTRAINT world_runs_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY audit.activity_logs
      ADD CONSTRAINT activity_logs_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY audit.audit_logs
      ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY audit.audit_logs
      ADD CONSTRAINT uq_audit_seq UNIQUE (partition_key, seq);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.applications
      ADD CONSTRAINT applications_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.candidates
      ADD CONSTRAINT candidates_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.education
      ADD CONSTRAINT education_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.projects
      ADD CONSTRAINT projects_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.skills
      ADD CONSTRAINT skills_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.applications
      ADD CONSTRAINT uq_application UNIQUE (candidate_id, drive_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY certification.certificates
      ADD CONSTRAINT certificates_cert_no_key UNIQUE (cert_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY certification.certificates
      ADD CONSTRAINT certificates_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY certification.revocations
      ADD CONSTRAINT revocations_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY certification.templates
      ADD CONSTRAINT templates_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY certification.certificates
      ADD CONSTRAINT uq_cert UNIQUE (learner_id, year_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY certification.templates
      ADD CONSTRAINT uq_template_year UNIQUE (year_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY coding.coding_sessions
      ADD CONSTRAINT coding_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY coding.coding_submissions
      ADD CONSTRAINT coding_submissions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY coding.coding_vivas
      ADD CONSTRAINT coding_vivas_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY coding.problems
      ADD CONSTRAINT problems_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY competency.competencies
      ADD CONSTRAINT competencies_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY competency.evaluation_models
      ADD CONSTRAINT evaluation_models_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY competency.model_weights
      ADD CONSTRAINT model_weights_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY content.consumption
      ADD CONSTRAINT consumption_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY content.content_items
      ADD CONSTRAINT content_items_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY content.gates
      ADD CONSTRAINT gates_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY content.consumption
      ADD CONSTRAINT uq_consumption UNIQUE (learner_id, content_item_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.cohort_curriculum
      ADD CONSTRAINT cohort_curriculum_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.curricula
      ADD CONSTRAINT curricula_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.item_objective_map
      ADD CONSTRAINT item_objective_map_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.lessons
      ADD CONSTRAINT lessons_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.modules
      ADD CONSTRAINT modules_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.objectives
      ADD CONSTRAINT objectives_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.outcome_checks
      ADD CONSTRAINT outcome_checks_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.year_tracks
      ADD CONSTRAINT uq_year UNIQUE (curriculum_id, year_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.year_tracks
      ADD CONSTRAINT year_tracks_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY decision.decision_evidence
      ADD CONSTRAINT decision_evidence_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY decision.decisions
      ADD CONSTRAINT decisions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.application_forms
      ADD CONSTRAINT application_forms_pkey PRIMARY KEY (drive_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.drive_access_codes
      ADD CONSTRAINT drive_access_codes_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.drive_access_sessions
      ADD CONSTRAINT drive_access_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.drive_roles
      ADD CONSTRAINT drive_roles_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.drives
      ADD CONSTRAINT drives_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.eligibility_rules
      ADD CONSTRAINT eligibility_rules_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.form_submissions
      ADD CONSTRAINT form_submissions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.ppo_config
      ADD CONSTRAINT ppo_config_pkey PRIMARY KEY (drive_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.registrations
      ADD CONSTRAINT registrations_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.round_scores
      ADD CONSTRAINT round_scores_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.rounds
      ADD CONSTRAINT rounds_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.seat_allocations
      ADD CONSTRAINT seat_allocations_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.form_submissions
      ADD CONSTRAINT uq_form_sub UNIQUE (drive_id, candidate_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.registrations
      ADD CONSTRAINT uq_registration UNIQUE (drive_id, candidate_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.round_scores
      ADD CONSTRAINT uq_round_score UNIQUE (drive_id, round_order, candidate_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.seat_allocations
      ADD CONSTRAINT uq_seat UNIQUE (drive_id, candidate_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY evaluation.answer_keys
      ADD CONSTRAINT answer_keys_pkey PRIMARY KEY (exam_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY evaluation.evaluations
      ADD CONSTRAINT evaluations_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY evaluation.ranks
      ADD CONSTRAINT ranks_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY evaluation.evaluations
      ADD CONSTRAINT uq_eval_session UNIQUE (session_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY evaluation.ranks
      ADD CONSTRAINT uq_rank UNIQUE (exam_id, candidate_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.alerts
      ADD CONSTRAINT alerts_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.attendance_corrections
      ADD CONSTRAINT attendance_corrections_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.attendance
      ADD CONSTRAINT attendance_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.audit_log
      ADD CONSTRAINT audit_log_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.bulk_ops
      ADD CONSTRAINT bulk_ops_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.cert_assets
      ADD CONSTRAINT cert_assets_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.certificates
      ADD CONSTRAINT certificates_certificate_no_key UNIQUE (certificate_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.certificates
      ADD CONSTRAINT certificates_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.channel_members
      ADD CONSTRAINT channel_members_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.channels
      ADD CONSTRAINT channels_dm_key_key UNIQUE (dm_key);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.channels
      ADD CONSTRAINT channels_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.charters
      ADD CONSTRAINT charters_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.charters
      ADD CONSTRAINT charters_team_id_key UNIQUE (team_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.claim_otps
      ADD CONSTRAINT claim_otps_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.college_staff
      ADD CONSTRAINT college_staff_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.comments
      ADD CONSTRAINT comments_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.enrollment_requests
      ADD CONSTRAINT enrollment_requests_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.enrollments
      ADD CONSTRAINT enrollments_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.event_photos
      ADD CONSTRAINT event_photos_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.event_roles
      ADD CONSTRAINT event_roles_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.events
      ADD CONSTRAINT events_invite_code_key UNIQUE (invite_code);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.events
      ADD CONSTRAINT events_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.judge_assignments
      ADD CONSTRAINT judge_assignments_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.message_reads
      ADD CONSTRAINT message_reads_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.message_templates
      ADD CONSTRAINT message_templates_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.messages
      ADD CONSTRAINT messages_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.moderations
      ADD CONSTRAINT moderations_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.name_corrections
      ADD CONSTRAINT name_corrections_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.project_versions
      ADD CONSTRAINT project_versions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.projects
      ADD CONSTRAINT projects_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.projects
      ADD CONSTRAINT projects_team_id_key UNIQUE (team_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.quiz_attempts
      ADD CONSTRAINT quiz_attempts_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.reminders_sent
      ADD CONSTRAINT reminders_sent_key_key UNIQUE (key);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.reminders_sent
      ADD CONSTRAINT reminders_sent_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.rubric_criteria
      ADD CONSTRAINT rubric_criteria_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.scores
      ADD CONSTRAINT scores_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.sessions
      ADD CONSTRAINT sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.students
      ADD CONSTRAINT students_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.submission_reopens
      ADD CONSTRAINT submission_reopens_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.submissions
      ADD CONSTRAINT submissions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.team_docs
      ADD CONSTRAINT team_docs_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.team_invites
      ADD CONSTRAINT team_invites_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.team_members
      ADD CONSTRAINT team_members_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.teams
      ADD CONSTRAINT teams_join_code_key UNIQUE (join_code);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.teams
      ADD CONSTRAINT teams_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.tracker_entries
      ADD CONSTRAINT tracker_entries_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.attendance
      ADD CONSTRAINT uq_attendance UNIQUE (session_id, student_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.certificates
      ADD CONSTRAINT uq_cert_student_type UNIQUE (event_id, student_id, type);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.channel_members
      ADD CONSTRAINT uq_channel_member UNIQUE (channel_id, user_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.enrollments
      ADD CONSTRAINT uq_enrollment UNIQUE (event_id, student_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.event_roles
      ADD CONSTRAINT uq_event_role UNIQUE (event_id, user_id, role);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.judge_assignments
      ADD CONSTRAINT uq_judge_team UNIQUE (event_id, judge_user_id, team_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.message_reads
      ADD CONSTRAINT uq_message_read UNIQUE (message_id, user_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.moderations
      ADD CONSTRAINT uq_moderation UNIQUE (criterion_id, team_id, student_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.quiz_attempts
      ADD CONSTRAINT uq_quiz_attempt UNIQUE (event_id, student_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.scores
      ADD CONSTRAINT uq_score UNIQUE (criterion_id, team_id, student_id, judge_user_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.college_staff
      ADD CONSTRAINT uq_staff_email UNIQUE (college_id, college_email);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.students
      ADD CONSTRAINT uq_student_roll UNIQUE (college_id, roll_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.submissions
      ADD CONSTRAINT uq_submission_version UNIQUE (team_id, version_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.teams
      ADD CONSTRAINT uq_team_code UNIQUE (event_id, code);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.teams
      ADD CONSTRAINT uq_team_seq UNIQUE (event_id, seq);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.tracker_entries
      ADD CONSTRAINT uq_tracker_day UNIQUE (team_id, day_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.user_prefs
      ADD CONSTRAINT user_prefs_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.user_prefs
      ADD CONSTRAINT user_prefs_user_id_key UNIQUE (user_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY evidence.evidence_conflicts
      ADD CONSTRAINT evidence_conflicts_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY evidence.evidence
      ADD CONSTRAINT evidence_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY exam.exam_answers
      ADD CONSTRAINT exam_answers_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY exam.exam_sessions
      ADD CONSTRAINT exam_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY exam.exams
      ADD CONSTRAINT exams_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY exam.exam_answers
      ADD CONSTRAINT uq_answer UNIQUE (session_id, question_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY exam.exam_sessions
      ADD CONSTRAINT uq_session UNIQUE (exam_id, candidate_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY files.files
      ADD CONSTRAINT files_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.badges
      ADD CONSTRAINT badges_code_key UNIQUE (code);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.badges
      ADD CONSTRAINT badges_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.learner_badges
      ADD CONSTRAINT learner_badges_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.levels
      ADD CONSTRAINT levels_pkey PRIMARY KEY (learner_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.streaks
      ADD CONSTRAINT streaks_pkey PRIMARY KEY (learner_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.learner_badges
      ADD CONSTRAINT uq_learner_badge UNIQUE (learner_id, badge_code);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.xp_ledger
      ADD CONSTRAINT uq_xp_event UNIQUE (learner_id, source_event_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY gamification.xp_ledger
      ADD CONSTRAINT xp_ledger_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.academic_years
      ADD CONSTRAINT academic_years_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.access_codes
      ADD CONSTRAINT access_codes_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.access_sessions
      ADD CONSTRAINT access_sessions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.assignments
      ADD CONSTRAINT assignments_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.branches
      ADD CONSTRAINT branches_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.cohorts
      ADD CONSTRAINT cohorts_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.colleges
      ADD CONSTRAINT colleges_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.schedule_slots
      ADD CONSTRAINT schedule_slots_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.semesters
      ADD CONSTRAINT semesters_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.branches
      ADD CONSTRAINT uq_branch_code UNIQUE (college_id, code);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY interview.interviews
      ADD CONSTRAINT interviews_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY interview.ratings
      ADD CONSTRAINT ratings_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.permissions
      ADD CONSTRAINT permissions_code_key UNIQUE (code);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.permissions
      ADD CONSTRAINT permissions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.refresh_tokens
      ADD CONSTRAINT refresh_tokens_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.role_permissions
      ADD CONSTRAINT role_permissions_pkey PRIMARY KEY (role_id, permission_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.roles
      ADD CONSTRAINT roles_name_key UNIQUE (name);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.roles
      ADD CONSTRAINT roles_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.user_roles
      ADD CONSTRAINT uq_user_role_college UNIQUE (user_id, role_id, college_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.users
      ADD CONSTRAINT uq_users_email_product UNIQUE (email, product);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.user_roles
      ADD CONSTRAINT user_roles_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.users
      ADD CONSTRAINT users_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.verification_tokens
      ADD CONSTRAINT verification_tokens_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.enrollments
      ADD CONSTRAINT enrollments_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.imports
      ADD CONSTRAINT imports_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.learners
      ADD CONSTRAINT learners_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.projects
      ADD CONSTRAINT projects_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.skills
      ADD CONSTRAINT skills_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.stream_selection
      ADD CONSTRAINT stream_selection_pkey PRIMARY KEY (learner_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.learners
      ADD CONSTRAINT uq_learner_roll UNIQUE (college_id, roll_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY notification.notifications
      ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY notification.preferences
      ADD CONSTRAINT preferences_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY notification.templates
      ADD CONSTRAINT templates_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY notification.preferences
      ADD CONSTRAINT uq_preference UNIQUE (user_id, channel);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY notification.templates
      ADD CONSTRAINT uq_template UNIQUE (key, channel, locale);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY organization.organizations
      ADD CONSTRAINT organizations_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.attendance
      ADD CONSTRAINT attendance_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.module_progress
      ADD CONSTRAINT module_progress_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.score_events
      ADD CONSTRAINT score_events_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.scorecard
      ADD CONSTRAINT scorecard_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.module_progress
      ADD CONSTRAINT uq_module_progress UNIQUE (learner_id, module_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.scorecard
      ADD CONSTRAINT uq_scorecard UNIQUE (learner_id, year_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.year_status
      ADD CONSTRAINT uq_year_status UNIQUE (learner_id, year_no);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY progress.year_status
      ADD CONSTRAINT year_status_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY questionbank.blueprints
      ADD CONSTRAINT blueprints_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY questionbank.questions
      ADD CONSTRAINT questions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY recruit_ai.calibration
      ADD CONSTRAINT calibration_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY recruit_ai.insights
      ADD CONSTRAINT insights_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY result.offers
      ADD CONSTRAINT offers_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY result.results
      ADD CONSTRAINT results_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY result.results
      ADD CONSTRAINT uq_result UNIQUE (drive_id, candidate_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY submission.answer_latest
      ADD CONSTRAINT answer_latest_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY submission.answers
      ADD CONSTRAINT answers_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY submission.final_submissions
      ADD CONSTRAINT final_submissions_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY submission.time_spent
      ADD CONSTRAINT time_spent_pkey PRIMARY KEY (id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY submission.final_submissions
      ADD CONSTRAINT uq_final UNIQUE (session_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY submission.answer_latest
      ADD CONSTRAINT uq_latest UNIQUE (session_id, question_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY submission.time_spent
      ADD CONSTRAINT uq_time UNIQUE (session_id, question_id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

CREATE INDEX IF NOT EXISTS ix_actions_drive_id ON action.actions USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_ai_calls_prompt_key ON ai_orchestration.ai_calls USING btree (prompt_key);

CREATE INDEX IF NOT EXISTS ix_tutor_messages_session_id ON ai_tutor.tutor_messages USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_tutor_sessions_learner_id ON ai_tutor.tutor_sessions USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_facts_college_id ON analytics.facts USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_facts_drive_id ON analytics.facts USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_facts_kind ON analytics.facts USING btree (kind);

CREATE INDEX IF NOT EXISTS ix_facts_learner_id ON analytics.facts USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_facts_metric ON analytics.facts USING btree (metric);

CREATE INDEX IF NOT EXISTS ix_events_proctor_session_id ON anticheat.events USING btree (proctor_session_id);

CREATE INDEX IF NOT EXISTS ix_events_type ON anticheat.events USING btree (type);

CREATE INDEX IF NOT EXISTS ix_proctor_sessions_candidate_id ON anticheat.proctor_sessions USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_proctor_sessions_drive_id ON anticheat.proctor_sessions USING btree (drive_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_proctor_sessions_exam_session_id ON anticheat.proctor_sessions USING btree (exam_session_id);

CREATE INDEX IF NOT EXISTS ix_answers_attempt_id ON assessment.answers USING btree (attempt_id);

CREATE INDEX IF NOT EXISTS ix_assessment_items_assessment_id ON assessment.assessment_items USING btree (assessment_id);

CREATE INDEX IF NOT EXISTS ix_attempts_assessment_id ON assessment.attempts USING btree (assessment_id);

CREATE INDEX IF NOT EXISTS ix_attempts_learner_id ON assessment.attempts USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_drill_sessions_learner_id ON assessment.drill_sessions USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_generated_lessons_learner_id ON assessment.generated_lessons USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_review_items_due_at ON assessment.review_items USING btree (due_at);

CREATE INDEX IF NOT EXISTS ix_review_items_learner_id ON assessment.review_items USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_teach_sessions_learner_id ON assessment.teach_sessions USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_teach_sessions_teacher_id ON assessment.teach_sessions USING btree (teacher_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_wallet_credentials_learner_id ON assessment.wallet_credentials USING btree (learner_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_wallet_credentials_verify_id ON assessment.wallet_credentials USING btree (verify_id);

CREATE INDEX IF NOT EXISTS ix_world_runs_learner_id ON assessment.world_runs USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_world_runs_world_id ON assessment.world_runs USING btree (world_id);

CREATE INDEX IF NOT EXISTS ix_activity_logs_session_id ON audit.activity_logs USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_activity_logs_user_id ON audit.activity_logs USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit.audit_logs USING btree (action);

CREATE INDEX IF NOT EXISTS ix_audit_logs_correlation_id ON audit.audit_logs USING btree (correlation_id);

CREATE INDEX IF NOT EXISTS ix_audit_logs_entity_id ON audit.audit_logs USING btree (entity_id);

CREATE INDEX IF NOT EXISTS ix_audit_logs_entity_type ON audit.audit_logs USING btree (entity_type);

CREATE INDEX IF NOT EXISTS ix_audit_logs_partition_key ON audit.audit_logs USING btree (partition_key);

CREATE INDEX IF NOT EXISTS ix_applications_candidate_id ON candidate.applications USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_applications_drive_id ON candidate.applications USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_candidates_learner_id ON candidate.candidates USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_candidates_roll_number ON candidate.candidates USING btree (roll_number);

CREATE UNIQUE INDEX IF NOT EXISTS ix_candidates_student_id ON candidate.candidates USING btree (student_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_candidates_user_id ON candidate.candidates USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_education_candidate_id ON candidate.education USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_projects_candidate_id ON candidate.projects USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_skills_candidate_id ON candidate.skills USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_certificates_learner_id ON certification.certificates USING btree (learner_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_certificates_verify_id ON certification.certificates USING btree (verify_id);

CREATE INDEX IF NOT EXISTS ix_coding_sessions_candidate_id ON coding.coding_sessions USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_coding_sessions_kind ON coding.coding_sessions USING btree (kind);

CREATE INDEX IF NOT EXISTS ix_coding_sessions_problem_id ON coding.coding_sessions USING btree (problem_id);

CREATE INDEX IF NOT EXISTS ix_coding_submissions_coding_session_id ON coding.coding_submissions USING btree (coding_session_id);

CREATE INDEX IF NOT EXISTS ix_coding_vivas_candidate_id ON coding.coding_vivas USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_coding_vivas_coding_session_id ON coding.coding_vivas USING btree (coding_session_id);

CREATE INDEX IF NOT EXISTS ix_coding_vivas_problem_id ON coding.coding_vivas USING btree (problem_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_competencies_key ON competency.competencies USING btree (key);

CREATE INDEX IF NOT EXISTS ix_evaluation_models_drive_id ON competency.evaluation_models USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_model_weights_model_id ON competency.model_weights USING btree (model_id);

CREATE INDEX IF NOT EXISTS ix_consumption_content_item_id ON content.consumption USING btree (content_item_id);

CREATE INDEX IF NOT EXISTS ix_consumption_learner_id ON content.consumption USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_content_items_lesson_id ON content.content_items USING btree (lesson_id);

CREATE INDEX IF NOT EXISTS ix_gates_content_item_id ON content.gates USING btree (content_item_id);

CREATE INDEX IF NOT EXISTS ix_cohort_curriculum_cohort_id ON curriculum.cohort_curriculum USING btree (cohort_id);

CREATE INDEX IF NOT EXISTS ix_item_objective_map_objective_id ON curriculum.item_objective_map USING btree (objective_id);

CREATE INDEX IF NOT EXISTS ix_lessons_module_id ON curriculum.lessons USING btree (module_id);

CREATE INDEX IF NOT EXISTS ix_modules_year_track_id ON curriculum.modules USING btree (year_track_id);

CREATE INDEX IF NOT EXISTS ix_objectives_lesson_id ON curriculum.objectives USING btree (lesson_id);

CREATE INDEX IF NOT EXISTS ix_outcome_checks_year_track_id ON curriculum.outcome_checks USING btree (year_track_id);

CREATE INDEX IF NOT EXISTS ix_year_tracks_curriculum_id ON curriculum.year_tracks USING btree (curriculum_id);

CREATE INDEX IF NOT EXISTS ix_decision_evidence_decision_id ON decision.decision_evidence USING btree (decision_id);

CREATE INDEX IF NOT EXISTS ix_decisions_candidate_id ON decision.decisions USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_decisions_drive_id ON decision.decisions USING btree (drive_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_drive_access_codes_code ON drive.drive_access_codes USING btree (code);

CREATE INDEX IF NOT EXISTS ix_drive_access_codes_drive_id ON drive.drive_access_codes USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_drive_access_sessions_drive_id ON drive.drive_access_sessions USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_drive_access_sessions_user_id ON drive.drive_access_sessions USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_drive_roles_drive_id ON drive.drive_roles USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_eligibility_rules_drive_id ON drive.eligibility_rules USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_form_submissions_candidate_id ON drive.form_submissions USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_form_submissions_drive_id ON drive.form_submissions USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_registrations_candidate_id ON drive.registrations USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_registrations_drive_id ON drive.registrations USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_round_scores_candidate_id ON drive.round_scores USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_round_scores_drive_id ON drive.round_scores USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_round_scores_round_order ON drive.round_scores USING btree (round_order);

CREATE INDEX IF NOT EXISTS ix_rounds_drive_id ON drive.rounds USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_seat_allocations_candidate_id ON drive.seat_allocations USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_seat_allocations_drive_id ON drive.seat_allocations USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_evaluations_candidate_id ON evaluation.evaluations USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_evaluations_exam_id ON evaluation.evaluations USING btree (exam_id);

CREATE INDEX IF NOT EXISTS ix_evaluations_session_id ON evaluation.evaluations USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_ranks_exam_id ON evaluation.ranks USING btree (exam_id);

CREATE INDEX IF NOT EXISTS ix_alerts_user_id ON event.alerts USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_attendance_corrections_event_id ON event.attendance_corrections USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_attendance_corrections_session_id ON event.attendance_corrections USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_attendance_event_id ON event.attendance USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_attendance_session_id ON event.attendance USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_attendance_student_id ON event.attendance USING btree (student_id);

CREATE INDEX IF NOT EXISTS ix_audit_event_at ON event.audit_log USING btree (event_id, at);

CREATE INDEX IF NOT EXISTS ix_bulk_ops_event_id ON event.bulk_ops USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_certificates_event_id ON event.certificates USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_certificates_student_id ON event.certificates USING btree (student_id);

CREATE INDEX IF NOT EXISTS ix_channel_members_channel_id ON event.channel_members USING btree (channel_id);

CREATE INDEX IF NOT EXISTS ix_channel_members_user_id ON event.channel_members USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_channels_event_id ON event.channels USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_channels_team_id ON event.channels USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_claim_otps_student_id ON event.claim_otps USING btree (student_id);

CREATE INDEX IF NOT EXISTS ix_college_staff_college_id ON event.college_staff USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_college_staff_user_id ON event.college_staff USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_comments_team_id ON event.comments USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_enrollment_requests_event_id ON event.enrollment_requests USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_enrollments_event_id ON event.enrollments USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_enrollments_student_id ON event.enrollments USING btree (student_id);

CREATE INDEX IF NOT EXISTS ix_event_photos_event_id ON event.event_photos USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_event_roles_event_id ON event.event_roles USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_event_roles_user_id ON event.event_roles USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_events_college_id ON event.events USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_judge_assignments_event_id ON event.judge_assignments USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_judge_assignments_judge_user_id ON event.judge_assignments USING btree (judge_user_id);

CREATE INDEX IF NOT EXISTS ix_judge_assignments_team_id ON event.judge_assignments USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_message_reads_message_id ON event.message_reads USING btree (message_id);

CREATE INDEX IF NOT EXISTS ix_message_templates_event_id ON event.message_templates USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_messages_channel_created ON event.messages USING btree (channel_id, created_at);

CREATE INDEX IF NOT EXISTS ix_messages_parent_message_id ON event.messages USING btree (parent_message_id);

CREATE INDEX IF NOT EXISTS ix_moderations_event_id ON event.moderations USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_name_corrections_event_id ON event.name_corrections USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_name_corrections_student_id ON event.name_corrections USING btree (student_id);

CREATE INDEX IF NOT EXISTS ix_project_versions_project_id ON event.project_versions USING btree (project_id);

CREATE INDEX IF NOT EXISTS ix_projects_event_id ON event.projects USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_quiz_attempts_event_id ON event.quiz_attempts USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_rubric_criteria_event_id ON event.rubric_criteria USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_scores_event_id ON event.scores USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_scores_team_id ON event.scores USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_sessions_event_id ON event.sessions USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_students_college_id ON event.students USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_submission_reopens_team_id ON event.submission_reopens USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_submissions_event_id ON event.submissions USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_submissions_team_id ON event.submissions USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_team_docs_team_id ON event.team_docs USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_team_invites_event_id ON event.team_invites USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_team_invites_student_id ON event.team_invites USING btree (student_id);

CREATE INDEX IF NOT EXISTS ix_team_invites_team_id ON event.team_invites USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_team_members_event_id ON event.team_members USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_team_members_student_id ON event.team_members USING btree (student_id);

CREATE INDEX IF NOT EXISTS ix_team_members_team_id ON event.team_members USING btree (team_id);

CREATE INDEX IF NOT EXISTS ix_teams_event_id ON event.teams USING btree (event_id);

CREATE INDEX IF NOT EXISTS ix_teams_mentor_user_id ON event.teams USING btree (mentor_user_id);

CREATE INDEX IF NOT EXISTS ix_tracker_entries_team_id ON event.tracker_entries USING btree (team_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_one_team_per_student ON event.team_members USING btree (event_id, student_id) WHERE (left_at IS NULL);

CREATE UNIQUE INDEX IF NOT EXISTS uq_student_user ON event.students USING btree (user_id) WHERE (user_id IS NOT NULL);

CREATE INDEX IF NOT EXISTS ix_evidence_candidate_id ON evidence.evidence USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_evidence_competency_key ON evidence.evidence USING btree (competency_key);

CREATE INDEX IF NOT EXISTS ix_evidence_conflicts_candidate_id ON evidence.evidence_conflicts USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_evidence_conflicts_drive_id ON evidence.evidence_conflicts USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_evidence_drive_cand_comp ON evidence.evidence USING btree (drive_id, candidate_id, competency_key);

CREATE INDEX IF NOT EXISTS ix_evidence_drive_id ON evidence.evidence USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_exam_answers_session_id ON exam.exam_answers USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_exam_sessions_candidate_id ON exam.exam_sessions USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_exam_sessions_exam_id ON exam.exam_sessions USING btree (exam_id);

CREATE INDEX IF NOT EXISTS ix_exams_drive_id ON exam.exams USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_files_owner_user_id ON files.files USING btree (owner_user_id);

CREATE INDEX IF NOT EXISTS ix_files_purpose ON files.files USING btree (purpose);

CREATE INDEX IF NOT EXISTS ix_learner_badges_learner_id ON gamification.learner_badges USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_xp_ledger_learner_id ON gamification.xp_ledger USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_academic_years_college_id ON institution.academic_years USING btree (college_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_access_codes_code ON institution.access_codes USING btree (code);

CREATE INDEX IF NOT EXISTS ix_access_codes_cohort_id ON institution.access_codes USING btree (cohort_id);

CREATE INDEX IF NOT EXISTS ix_access_codes_college_id ON institution.access_codes USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_access_codes_tenant_id ON institution.access_codes USING btree (tenant_id);

CREATE INDEX IF NOT EXISTS ix_access_sessions_cohort_id ON institution.access_sessions USING btree (cohort_id);

CREATE INDEX IF NOT EXISTS ix_access_sessions_user_id ON institution.access_sessions USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_assignments_college_id ON institution.assignments USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_branches_college_id ON institution.branches USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_cohorts_college_id ON institution.cohorts USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_colleges_tenant_id ON institution.colleges USING btree (tenant_id);

CREATE INDEX IF NOT EXISTS ix_schedule_slots_semester_id ON institution.schedule_slots USING btree (semester_id);

CREATE INDEX IF NOT EXISTS ix_semesters_academic_year_id ON institution.semesters USING btree (academic_year_id);

CREATE INDEX IF NOT EXISTS ix_interviews_candidate_id ON interview.interviews USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_interviews_drive_id ON interview.interviews USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_ratings_interview_id ON interview.ratings USING btree (interview_id);

CREATE INDEX IF NOT EXISTS ix_refresh_tokens_family_id ON lare_auth.refresh_tokens USING btree (family_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_refresh_tokens_token_hash ON lare_auth.refresh_tokens USING btree (token_hash);

CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user_id ON lare_auth.refresh_tokens USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_users_email ON lare_auth.users USING btree (email);

CREATE INDEX IF NOT EXISTS ix_users_product ON lare_auth.users USING btree (product);

CREATE INDEX IF NOT EXISTS ix_users_tenant_id ON lare_auth.users USING btree (tenant_id);

CREATE INDEX IF NOT EXISTS ix_verification_tokens_purpose ON lare_auth.verification_tokens USING btree (purpose);

CREATE INDEX IF NOT EXISTS ix_verification_tokens_token_hash ON lare_auth.verification_tokens USING btree (token_hash);

CREATE INDEX IF NOT EXISTS ix_verification_tokens_user_id ON lare_auth.verification_tokens USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_enrollments_learner_id ON learner.enrollments USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_imports_college_id ON learner.imports USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_learners_college_id ON learner.learners USING btree (college_id);

CREATE INDEX IF NOT EXISTS ix_learners_email ON learner.learners USING btree (email);

CREATE INDEX IF NOT EXISTS ix_learners_user_id ON learner.learners USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_projects_learner_id ON learner.projects USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_skills_learner_id ON learner.skills USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_notifications_channel ON notification.notifications USING btree (channel);

CREATE INDEX IF NOT EXISTS ix_notifications_dedupe_key ON notification.notifications USING btree (dedupe_key);

CREATE INDEX IF NOT EXISTS ix_notifications_user_id ON notification.notifications USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_preferences_user_id ON notification.preferences USING btree (user_id);

CREATE INDEX IF NOT EXISTS ix_templates_key ON notification.templates USING btree (key);

CREATE UNIQUE INDEX IF NOT EXISTS ix_organizations_custom_domain ON organization.organizations USING btree (custom_domain);

CREATE UNIQUE INDEX IF NOT EXISTS ix_organizations_slug ON organization.organizations USING btree (slug);

CREATE UNIQUE INDEX IF NOT EXISTS ix_organizations_tenant_id ON organization.organizations USING btree (tenant_id);

CREATE INDEX IF NOT EXISTS ix_attendance_learner_id ON progress.attendance USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_module_progress_learner_id ON progress.module_progress USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_score_events_learner_id ON progress.score_events USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_scorecard_learner_id ON progress.scorecard USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_year_status_learner_id ON progress.year_status USING btree (learner_id);

CREATE INDEX IF NOT EXISTS ix_questions_category ON questionbank.questions USING btree (category);

CREATE INDEX IF NOT EXISTS ix_questions_difficulty ON questionbank.questions USING btree (difficulty);

CREATE INDEX IF NOT EXISTS ix_questions_type ON questionbank.questions USING btree (type);

CREATE INDEX IF NOT EXISTS ix_calibration_drive_id ON recruit_ai.calibration USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_insights_drive_id ON recruit_ai.insights USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_offers_candidate_id ON result.offers USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_offers_drive_id ON result.offers USING btree (drive_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_offers_verify_id ON result.offers USING btree (verify_id);

CREATE INDEX IF NOT EXISTS ix_results_candidate_id ON result.results USING btree (candidate_id);

CREATE INDEX IF NOT EXISTS ix_results_drive_id ON result.results USING btree (drive_id);

CREATE INDEX IF NOT EXISTS ix_answer_latest_session_id ON submission.answer_latest USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_answers_question_id ON submission.answers USING btree (question_id);

CREATE INDEX IF NOT EXISTS ix_answers_session_id ON submission.answers USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_final_submissions_session_id ON submission.final_submissions USING btree (session_id);

CREATE INDEX IF NOT EXISTS ix_time_spent_session_id ON submission.time_spent USING btree (session_id);

CREATE OR REPLACE TRIGGER audit_log_no_change BEFORE DELETE OR UPDATE ON event.audit_log FOR EACH ROW EXECUTE FUNCTION event.audit_log_readonly();

CREATE OR REPLACE TRIGGER evidence_no_mutate BEFORE DELETE OR UPDATE ON evidence.evidence FOR EACH ROW EXECUTE FUNCTION evidence.evidence_immutable();

DO $$ BEGIN
  ALTER TABLE ONLY ai_tutor.tutor_messages
      ADD CONSTRAINT tutor_messages_session_id_fkey FOREIGN KEY (session_id) REFERENCES ai_tutor.tutor_sessions(id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.answers
      ADD CONSTRAINT answers_attempt_id_fkey FOREIGN KEY (attempt_id) REFERENCES assessment.attempts(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY assessment.assessment_items
      ADD CONSTRAINT assessment_items_assessment_id_fkey FOREIGN KEY (assessment_id) REFERENCES assessment.assessments(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.applications
      ADD CONSTRAINT applications_candidate_id_fkey FOREIGN KEY (candidate_id) REFERENCES candidate.candidates(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.education
      ADD CONSTRAINT education_candidate_id_fkey FOREIGN KEY (candidate_id) REFERENCES candidate.candidates(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.projects
      ADD CONSTRAINT projects_candidate_id_fkey FOREIGN KEY (candidate_id) REFERENCES candidate.candidates(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY candidate.skills
      ADD CONSTRAINT skills_candidate_id_fkey FOREIGN KEY (candidate_id) REFERENCES candidate.candidates(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY certification.revocations
      ADD CONSTRAINT revocations_certificate_id_fkey FOREIGN KEY (certificate_id) REFERENCES certification.certificates(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY competency.model_weights
      ADD CONSTRAINT model_weights_model_id_fkey FOREIGN KEY (model_id) REFERENCES competency.evaluation_models(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY content.gates
      ADD CONSTRAINT gates_content_item_id_fkey FOREIGN KEY (content_item_id) REFERENCES content.content_items(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.cohort_curriculum
      ADD CONSTRAINT cohort_curriculum_curriculum_id_fkey FOREIGN KEY (curriculum_id) REFERENCES curriculum.curricula(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.item_objective_map
      ADD CONSTRAINT item_objective_map_objective_id_fkey FOREIGN KEY (objective_id) REFERENCES curriculum.objectives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.lessons
      ADD CONSTRAINT lessons_module_id_fkey FOREIGN KEY (module_id) REFERENCES curriculum.modules(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.modules
      ADD CONSTRAINT modules_year_track_id_fkey FOREIGN KEY (year_track_id) REFERENCES curriculum.year_tracks(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.objectives
      ADD CONSTRAINT objectives_lesson_id_fkey FOREIGN KEY (lesson_id) REFERENCES curriculum.lessons(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.outcome_checks
      ADD CONSTRAINT outcome_checks_year_track_id_fkey FOREIGN KEY (year_track_id) REFERENCES curriculum.year_tracks(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY curriculum.year_tracks
      ADD CONSTRAINT year_tracks_curriculum_id_fkey FOREIGN KEY (curriculum_id) REFERENCES curriculum.curricula(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY decision.decision_evidence
      ADD CONSTRAINT decision_evidence_decision_id_fkey FOREIGN KEY (decision_id) REFERENCES decision.decisions(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.application_forms
      ADD CONSTRAINT application_forms_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.drive_access_codes
      ADD CONSTRAINT drive_access_codes_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.drive_roles
      ADD CONSTRAINT drive_roles_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.eligibility_rules
      ADD CONSTRAINT eligibility_rules_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.form_submissions
      ADD CONSTRAINT form_submissions_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.ppo_config
      ADD CONSTRAINT ppo_config_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.registrations
      ADD CONSTRAINT registrations_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.round_scores
      ADD CONSTRAINT round_scores_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.rounds
      ADD CONSTRAINT rounds_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY drive.seat_allocations
      ADD CONSTRAINT seat_allocations_drive_id_fkey FOREIGN KEY (drive_id) REFERENCES drive.drives(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.attendance
      ADD CONSTRAINT attendance_session_id_fkey FOREIGN KEY (session_id) REFERENCES event.sessions(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.channel_members
      ADD CONSTRAINT channel_members_channel_id_fkey FOREIGN KEY (channel_id) REFERENCES event.channels(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.charters
      ADD CONSTRAINT charters_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.comments
      ADD CONSTRAINT comments_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.enrollments
      ADD CONSTRAINT enrollments_event_id_fkey FOREIGN KEY (event_id) REFERENCES event.events(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.enrollments
      ADD CONSTRAINT enrollments_student_id_fkey FOREIGN KEY (student_id) REFERENCES event.students(id);
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.event_roles
      ADD CONSTRAINT event_roles_event_id_fkey FOREIGN KEY (event_id) REFERENCES event.events(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.message_reads
      ADD CONSTRAINT message_reads_message_id_fkey FOREIGN KEY (message_id) REFERENCES event.messages(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.messages
      ADD CONSTRAINT messages_channel_id_fkey FOREIGN KEY (channel_id) REFERENCES event.channels(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.project_versions
      ADD CONSTRAINT project_versions_project_id_fkey FOREIGN KEY (project_id) REFERENCES event.projects(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.projects
      ADD CONSTRAINT projects_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.rubric_criteria
      ADD CONSTRAINT rubric_criteria_event_id_fkey FOREIGN KEY (event_id) REFERENCES event.events(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.scores
      ADD CONSTRAINT scores_criterion_id_fkey FOREIGN KEY (criterion_id) REFERENCES event.rubric_criteria(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.sessions
      ADD CONSTRAINT sessions_event_id_fkey FOREIGN KEY (event_id) REFERENCES event.events(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.submissions
      ADD CONSTRAINT submissions_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.team_docs
      ADD CONSTRAINT team_docs_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.team_invites
      ADD CONSTRAINT team_invites_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.team_members
      ADD CONSTRAINT team_members_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.teams
      ADD CONSTRAINT teams_event_id_fkey FOREIGN KEY (event_id) REFERENCES event.events(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY event.tracker_entries
      ADD CONSTRAINT tracker_entries_team_id_fkey FOREIGN KEY (team_id) REFERENCES event.teams(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.academic_years
      ADD CONSTRAINT academic_years_college_id_fkey FOREIGN KEY (college_id) REFERENCES institution.colleges(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.access_codes
      ADD CONSTRAINT access_codes_cohort_id_fkey FOREIGN KEY (cohort_id) REFERENCES institution.cohorts(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.assignments
      ADD CONSTRAINT assignments_college_id_fkey FOREIGN KEY (college_id) REFERENCES institution.colleges(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.branches
      ADD CONSTRAINT branches_college_id_fkey FOREIGN KEY (college_id) REFERENCES institution.colleges(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.cohorts
      ADD CONSTRAINT cohorts_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES institution.branches(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.cohorts
      ADD CONSTRAINT cohorts_college_id_fkey FOREIGN KEY (college_id) REFERENCES institution.colleges(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.schedule_slots
      ADD CONSTRAINT schedule_slots_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES institution.branches(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.schedule_slots
      ADD CONSTRAINT schedule_slots_semester_id_fkey FOREIGN KEY (semester_id) REFERENCES institution.semesters(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY institution.semesters
      ADD CONSTRAINT semesters_academic_year_id_fkey FOREIGN KEY (academic_year_id) REFERENCES institution.academic_years(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY interview.ratings
      ADD CONSTRAINT ratings_interview_id_fkey FOREIGN KEY (interview_id) REFERENCES interview.interviews(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.refresh_tokens
      ADD CONSTRAINT refresh_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES lare_auth.users(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.role_permissions
      ADD CONSTRAINT role_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES lare_auth.permissions(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.role_permissions
      ADD CONSTRAINT role_permissions_role_id_fkey FOREIGN KEY (role_id) REFERENCES lare_auth.roles(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.user_roles
      ADD CONSTRAINT user_roles_role_id_fkey FOREIGN KEY (role_id) REFERENCES lare_auth.roles(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.user_roles
      ADD CONSTRAINT user_roles_user_id_fkey FOREIGN KEY (user_id) REFERENCES lare_auth.users(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY lare_auth.verification_tokens
      ADD CONSTRAINT verification_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES lare_auth.users(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.enrollments
      ADD CONSTRAINT enrollments_learner_id_fkey FOREIGN KEY (learner_id) REFERENCES learner.learners(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.projects
      ADD CONSTRAINT projects_learner_id_fkey FOREIGN KEY (learner_id) REFERENCES learner.learners(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.skills
      ADD CONSTRAINT skills_learner_id_fkey FOREIGN KEY (learner_id) REFERENCES learner.learners(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

DO $$ BEGIN
  ALTER TABLE ONLY learner.stream_selection
      ADD CONSTRAINT stream_selection_learner_id_fkey FOREIGN KEY (learner_id) REFERENCES learner.learners(id) ON DELETE CASCADE;
EXCEPTION WHEN duplicate_object OR duplicate_table OR invalid_table_definition THEN NULL;
END $$;

COMMIT;
