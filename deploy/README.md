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
