-- One-off: drop indexes that the old hand-written delta files created on top
-- of the identical ones the models already define (e.g. ix_review_items_due
-- duplicated ix_review_items_due_at). Each duplicate made every insert/update
-- on those tables pay twice. Safe to run more than once; touches nothing else.
--
--   psql "$DATABASE_URL" -f backend/migrations/drop_duplicate_indexes.sql
DO $$
DECLARE r record;
BEGIN
  FOR r IN
    SELECT schemaname, indexname FROM pg_indexes
    WHERE indexname IN (
      'ix_coding_vivas_candidate', 'ix_coding_vivas_problem', 'ix_coding_vivas_session',
      'ix_drill_learner', 'ix_drill_sessions_learner',
      'ix_generated_lessons_learner', 'ix_lessons_learner',
      'ix_review_items_due', 'ix_review_items_learner',
      'ix_teach_learner', 'ix_teach_teacher',
      'ix_teach_sessions_learner', 'ix_teach_sessions_teacher',
      'ix_world_runs_learner', 'ix_world_runs_world')
  LOOP
    EXECUTE format('DROP INDEX IF EXISTS %I.%I', r.schemaname, r.indexname);
    RAISE NOTICE 'dropped %.%', r.schemaname, r.indexname;
  END LOOP;
END $$;
