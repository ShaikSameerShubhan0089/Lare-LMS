# LARE backend

Python 3.11+ / Flask. The code is split into services (`services/<name>/`),
each with its own models, routes and PostgreSQL schema, but they **run as one
process**: `monolith/` loads every service plus the gateway into a single WSGI
app. Only the code runner (`services/coding`) runs separately, because it
executes untrusted code.

```
backend/
  libs/lare_common/     shared library: config, DB, auth, event bus, AI client, schema sync
  services/<name>/      one domain each: app/ (models, routes, service), manage.py, tests/smoke.py
  services.txt          service registry: name, dir, port
  monolith/             loads all services into one app (python -m monolith serve|init-db|seed)
  deploy/               gunicorn settings for production
  migrations/           one-off hand-written SQL only (see its README)
  tools/                run_smoke.py, migrate_files_to_s3.py
  requirements.txt      every Python dependency (one virtualenv)
```

Services never read each other's tables. They talk through `ServiceClient`
(an in-process call inside the monolith, HTTP to the code runner) and through
the event bus (Redis streams; in-memory in tests).

## Run locally

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt -e libs
.\run-all.ps1          # app on :8000, code runner on :8016 (SQLite by default)
.\stop-all.ps1
```

Linux/macOS: `./run-all.sh` / `./stop-all.sh`. Options: `-DatabaseUrl` (Postgres),
`-RedisUrl` (Redis event bus); see the script headers. Logs are in `.run/`.
The frontend dev server (`cd frontend && npm run dev`) proxies `/api` to :8000.

First run: `python -m monolith seed` (from `backend/`, `PYTHONPATH=libs;.`)
creates roles and a dev super admin (`admin@lareitcloudsolutions.com` /
`ChangeMe#123` — development only; production requires `SEED_ADMIN_PASSWORD`).

Demo data: `.\seed-demo.ps1` (and `clean`).

## Tests

```bash
cd backend
python tools/run_smoke.py                  # every service, each on a fresh SQLite DB
python tools/run_smoke.py auth drive       # just these
DATABASE_URL=postgresql+psycopg://... python tools/run_smoke.py   # also the gateway end-to-end
```

CI runs the same on every push (`.github/workflows/ci.yml`).

## Database

- One PostgreSQL database; each service owns a schema named after it (`auth`
  uses `lare_auth`). SQLite for local development.
- `init-db` (run automatically on every start) creates tables, **adds new
  model columns** to existing tables using the model's `default=`, and creates
  new indexes. So a new column is: add it to the model with a default, deploy.
- Renames, type changes, drops and data fixes: a hand-written, idempotent SQL
  file in `migrations/`.

## Configuration

All settings are environment variables (`lare_common/config.py`, plus a
service's `app/config.py`); the production template with every relevant
setting is `deploy/.env.production.example` at the repo root. In production
(`APP_ENV=production`) the app refuses to start with placeholder or reused
secrets, `DEBUG` on, or `CORS_ORIGINS=*`.

## Deploying

See `deploy/README.md` at the repo root.
