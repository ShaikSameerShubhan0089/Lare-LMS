# Schema changes

**Tables, columns and indexes are automatic.** Every `init-db` (run by systemd
before each start of `lare-app` and `lare-coding`) creates missing tables, adds
model columns missing from existing tables (using the model's default for
existing rows), and creates missing indexes. See `libs/lare_common/schema_sync.py`.
So adding a column is: add it to the model with a `default=`, deploy.

**This folder is only for one-off changes that cannot be inferred from the
models** — data backfills, renames, type changes, dropping columns or
constraints. Write them idempotent, run them by hand once per environment:

    psql "postgresql://user:pass@host:5432/db" -f backend/migrations/<file>.sql

(psql needs the plain `postgresql://` form of `DATABASE_URL`, without `+psycopg`.)

| File | What it does |
| --- | --- |
| `separate_accounts.sql` | Splits LMS and Hire accounts (product column, per-product uniqueness). |
| `drop_duplicate_indexes.sql` | Drops indexes the old delta files duplicated. Run once on any DB that had them applied. |
