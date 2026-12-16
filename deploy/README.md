# LARE — production deployment (AWS)

The one supported way to run LARE in production. Everything else (Docker,
per-service units, Procfile) has been removed.

```
Students / recruiters ─ HTTPS ─> ALB (ACM cert) ─ :80 ─> EC2
                                                          │
             nginx  ── /        ─> SPA files (/var/www/lare)
                    └─ /api/    ─> lare-app    127.0.0.1:8000   gunicorn: gateway + every service
                                     └─ HTTP ─> lare-coding 127.0.0.1:8016   sandboxed code runner
                                                          │
                              RDS PostgreSQL · Redis (on the box) · S3 · SMTP/SES
```

Two processes, both systemd units installed by `install-systemd.sh`:

| Unit | What | Why separate |
| --- | --- | --- |
| `lare-app` | gateway + all services in one gunicorn (2 workers × 32 threads by default) | — |
| `lare-coding` | the code runner | runs untrusted code: tighter systemd sandbox, no access to secrets, bubblewrap per run |

## Files here

| File | Purpose |
| --- | --- |
| `install-systemd.sh` | Installs/updates the two units and log rotation; removes any old per-service units. Run once, and again after changing it. |
| `../redeploy.sh` | Every later deploy: pull, restart, publish the SPA. |
| `.env.production.example` | The only env template. Copy to `backend/.env` on the server. |
| `nginx-host.conf` | nginx site: SPA, `/api` proxy, security headers (CSP, HSTS…). |
| `../backend/deploy/gunicorn.monolith.py` | gunicorn settings for `lare-app`. |
| `cloudwatch/` | Log shipping + alarms (see its README). |

---

## 1. AWS resources

**Region** `ap-south-1` (Mumbai) for India-based users.

**RDS PostgreSQL 16** — `db.t4g.micro` is enough to start: the app opens at
most ~45 connections (`WEB_WORKERS × (DB_POOL_SIZE + DB_MAX_OVERFLOW)` plus a
few for the code runner). One database (e.g. `lms`); each service's schema is
created automatically on start. Public access **off**; security group allows
5432 **only from the EC2 security group**. Automated backups 7–30 days + PITR.

**EC2** — Ubuntu 24.04, `t3.medium` (2 vCPU / 4 GB) for normal days; resize up
for a large drive, down after. 30 GB gp3. Security group: 22 from your IP, 80
from the ALB security group only. Attach an **instance role** with:
`s3:GetObject/PutObject/DeleteObject` on the uploads bucket, and
`CloudWatchAgentServerPolicy`.

**S3** — a private bucket (e.g. `lare-lms-storage`) for resumes, photos and
proctoring images. Block all public access.

**ALB + ACM** — public cert for your domain; HTTPS:443 listener → target group →
instance :80, health check path `/healthz`. Route 53 ALIAS record → the ALB.
Add an HTTP:80 listener that redirects to 443.

**Email** — Zoho SMTP works as is; or Amazon SES (verify the domain, request
production access). Walk-in candidates now get a sign-in code by email, so
email must work before a drive.

## 2. Server packages

```bash
sudo apt-get update && sudo apt-get upgrade -y
sudo apt-get install -y python3 python3-venv git nginx redis-server bubblewrap \
     postgresql-client curl
# Language toolchains for the code runner (match what your exams allow):
sudo apt-get install -y default-jdk-headless g++ nodejs
```

**Redis** holds the event bus, so it must neither evict nor forget. In
`/etc/redis/redis.conf` set:

```
appendonly yes
maxmemory 256mb
maxmemory-policy noeviction
```

then `sudo systemctl restart redis-server`.

## 3. Code, virtualenv, secrets

```bash
cd ~/larelms && git clone <repo> Lare-LMS && cd Lare-LMS
python3 -m venv backend/venv
backend/venv/bin/pip install -r backend/requirements.txt -e backend/libs

# RS256 key pair (auth signs; everything else only verifies)
mkdir -p backend/keys && chmod 700 backend/keys
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out backend/keys/jwt_priv.pem
openssl rsa -in backend/keys/jwt_priv.pem -pubout -out backend/keys/jwt_pub.pem
chmod 600 backend/keys/*.pem

cp deploy/.env.production.example backend/.env && chmod 600 backend/.env
nano backend/.env      # DATABASE_URL, the three secrets (openssl rand -hex 32), keys, SMTP…
```

The app **refuses to start** in production if a secret is a placeholder,
shorter than 32 characters or reused, if `DEBUG` is on, if `CORS_ORIGINS` is
`*`, or if RS256 has no public key. That is deliberate: fix the env, don't
work around it.

## 4. Install the services

Edit the three variables at the top of `deploy/install-systemd.sh` (`REPO`,
`VENV`, `RUN_USER`), then:

```bash
sudo ./deploy/install-systemd.sh
# roles + the first super admin (SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD); reads backend/.env
(cd backend && PYTHONPATH=libs:. venv/bin/python -m monolith seed)
```

## 5. nginx and the SPA

```bash
sudo cp deploy/nginx-host.conf /etc/nginx/sites-available/lare
sudo nano /etc/nginx/sites-available/lare          # server_name
sudo ln -sf /etc/nginx/sites-available/lare /etc/nginx/sites-enabled/lare
sudo rm -f /etc/nginx/sites-enabled/default
sudo mkdir -p /var/www/lare && sudo nginx -t && sudo systemctl reload nginx
```

Publish the SPA with `./redeploy.sh` (next section).

## 6. Deploying changes

```bash
./redeploy.sh                          # pull, restart both units, build + publish SPA
DEPS=1 ./redeploy.sh                   # also reinstall Python/npm dependencies
BACKEND_ONLY=1 ./redeploy.sh
DIST=frontend-dist.tar.gz ./redeploy.sh   # publish a SPA built by CI (no build on the box)
```

CI (`.github/workflows/ci.yml`) runs every service's smoke test against
PostgreSQL and builds the SPA on each push; download the `frontend-dist`
artifact and pass it as `DIST` to skip the build on the server.

**Schema changes are automatic**: every start runs `init-db`, which creates
new tables, adds new model columns (with the model's default) and creates new
indexes. Only renames, type changes, drops and data fixes need a hand-written
script — see `backend/migrations/README.md`.

## 7. Check it

```bash
systemctl status lare-app lare-coding
curl -s localhost:8000/health && curl -s localhost:8016/health
curl -s https://<your-domain>/api/health
tail -f /var/log/lare/app.log
```

## 8. Monitoring and backups

Install the CloudWatch agent and alarms: `deploy/cloudwatch/README.md`. Logs
go to the `/lare/*` log groups; alarms email you on app errors, 5xx, latency,
CPU/memory/disk and RDS pressure.

Backups: RDS automated snapshots + PITR. Uploads live in S3 (enable
versioning on the bucket for accidental-delete protection). Keep a copy of
`backend/.env` and `backend/keys/` in AWS Secrets Manager — they are the only
state on the box.

## 9. Scaling for large drives (thousands of candidates at once)

One server is fine for everyday use. A recruitment drive with thousands of
candidates starting together is a different load. Before the first big
drive, **load-test staging** at the size you expect, then size production
from the numbers, not from guesses.

### Load test first

`backend/tools/drive_loadtest.py` replays the real candidate journey (Hire
login → Drive Access ID → start exam → autosave every 40 s → submit). Its
docstring has the full steps. In short, against staging:

```bash
# once: create a test drive, exam and Drive Access ID in the UI, then
LT_ADMIN_PASSWORD=… python backend/tools/drive_loadtest.py seed \
    --base https://staging.<domain> --admin-email <admin> --users 2000 --prefix lt1
python backend/tools/drive_loadtest.py run --base https://staging.<domain> \
    --exam-id <id> --code <access id> --users 2000 --prefix lt1 --ramp 300 --duration 1200
```

One load machine drives about 2000 candidates; for more, run it from several
machines with `--start 0`, `--start 2000`, … Pass mark: `exam.save` p95 under
1 s and almost no errors, while CloudWatch shows CPU under 70 % and RDS
connections under its limit. Raise the size until something breaks; that
is your real capacity.

### What the code already does for you

| Concern | Built in | Setting |
|---|---|---|
| Rate limit | signed-in users limited per user, anonymous per IP **and** per email, so a college network behind one NAT IP is not blocked as one user | `RATE_LIMIT_PER_MIN`, `PUBLIC_IP_LIMIT_PER_MIN` (ceiling per IP, default 6000) |
| Exam paper | cached in each process, not read from the DB on every save | `EXAM_PAPER_CACHE_SEC` (default 60) |
| Autosave | one upsert per answer; the browser queues saves, retries on failure and flushes before submit | — |
| Email | sent from a background pool, never inside the request | `NOTIFY_SEND_WORKERS` (default 16) |
| Workers | one gunicorn worker per vCPU | `WEB_WORKERS`, `WEB_THREADS` |
| Several app servers | schema creation and seeding take a Postgres lock, so servers starting together do not race | `MIGRATION_DATABASE_URL` (direct DB URL when the app goes through RDS Proxy) |
| Health checks | `/healthz` on nginx answers from the app, so a load balancer drops a dead server | — |

### Going from one server to many

1. **Redis → ElastiCache** (single small node is enough). Point `REDIS_URL`
   on every server at it. Rate limits, the event bus and caches must be
   shared, or each server counts on its own.
2. **App servers behind an ALB.** Build each the same way (sections 2–5),
   but install only the web app:
   `sudo LARE_ROLES=app ./deploy/install-systemd.sh`. Set `CODING_URL` in
   `backend/.env` to the code-runner load balancer (below). ALB health check:
   `GET /healthz`, target group on port 80. Sticky sessions are not needed.
3. **Code runners as their own fleet.** Run code on separate servers:
   `sudo LARE_ROLES=coding ./deploy/install-systemd.sh`. Those units listen
   on `0.0.0.0:8016` and refuse any request without the internal token
   (`REQUIRE_INTERNAL_TOKEN=1`), so give them the same `INTERNAL_JWT_SECRET` as the app servers.
   Put them behind an internal load balancer and **allow port 8016 only from
   the app servers' security group.** Raise `EXEC_MAX_CONCURRENCY` to about
   the runner's vCPU count.
4. **Database.** Move up from `db.t4g.micro` (≈ 2 vCPU / 8 GB for a few
   thousand concurrent candidates; confirm with the load test). Keep the
   total pool under the RDS connection limit:
   servers × `WEB_WORKERS` × (`DB_POOL_SIZE` + `DB_MAX_OVERFLOW`).
   If that does not fit, add RDS Proxy, point `DATABASE_URL` at the proxy and
   `MIGRATION_DATABASE_URL` at the database itself. The app sets a
   transaction-scoped `search_path`; check the proxy's "pinned connections"
   metric during the load test.
5. **Email → Amazon SES.** Mailbox providers cap a few hundred messages a
   day; a drive sends thousands (OTP, invitations, results). Move SMTP to
   SES and request production access well before the drive.
6. **Static files on CloudFront** in front of the SPA build, so servers serve
   only the API.

### Before every big drive

- Scale up 1–2 hours before the start (more app servers and runners, bigger
  RDS class if needed), scale back afterwards.
- Stagger start times by batch (e.g. every 10 minutes). Logins hash
  passwords with bcrypt on purpose; thousands in the same second is the
  single biggest spike. `BCRYPT_ROUNDS` affects only new passwords, so
  staggering is the fix, not lowering it.
- Do not deploy on drive day.

## Upgrading a server from the old layout

1. `git pull`, then `DEPS=1` once: `backend/venv/bin/pip install -r backend/requirements.txt -e backend/libs`.
2. Add the new settings to `backend/.env` (compare with `.env.production.example`):
   `ACCESS_GRANT_SECRET`, `JWT_SECRET` if it was a placeholder, `DEBUG=false`,
   `CORS_ORIGINS`, `DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=10`, `ACCESS_TOKEN_TTL_MIN=30`,
   `STORAGE_BACKEND=s3`, `AWS_REGION`, `S3_BUCKET`, `SEED_ADMIN_PASSWORD`.
   If `JWT_PRIVATE_KEY` was inline in `.env`, moving it to `backend/keys/` is
   recommended; the code runner never receives it either way.
3. **Rotate every secret that was in the old `.env`** (DB password, JWT keys,
   internal secret, AI keys, SMTP password): student code could read them
   before this release.
4. `sudo ./deploy/install-systemd.sh` — stops and removes the 27 old units.
5. Copy existing uploads to S3 once:
   `cd backend/services/files && ../../venv/bin/python ../../tools/migrate_files_to_s3.py _storage <bucket> ap-south-1`.
6. Configure Redis as in section 2, and drop the duplicate indexes the old
   delta scripts created:
   `psql "<DATABASE_URL without +psycopg>" -f backend/migrations/drop_duplicate_indexes.sql`
   (psql wants `postgresql://…`, not the `postgresql+psycopg://…` form the app uses).
7. Resize down: the box now needs roughly a quarter of the memory it did.
