#!/usr/bin/env bash
# Install the two LARE systemd units and remove the old per-service setup.
#
#   lare-app     gateway + every service except the code runner, ONE process
#                (gunicorn), port 8000. nginx proxies /api here.
#   lare-coding  the sandboxed code runner, its own process, port 8016,
#                reached only by lare-app.
#
# Run once with sudo (re-running is safe):
#   sudo ./deploy/install-systemd.sh                       # one box: both
#   sudo LARE_ROLES=app    ./deploy/install-systemd.sh     # app server only
#   sudo LARE_ROLES=coding ./deploy/install-systemd.sh     # code-runner server only
#
# Split roles are for scaling out (deploy/README.md, "Scaling"): app servers
# then reach the runners through CODING_URL (an internal load balancer) set in
# backend/.env, and runners listen on the network but accept only requests
# signed with the internal service token.
#
# Afterwards, deploy with ./redeploy.sh. Logs: /var/log/lare/app.log, coding.log
set -euo pipefail

# --- EDIT THESE to match your box ---------------------------------------------
REPO="/home/ubuntu/larelms/Lare-LMS"
VENV="$REPO/backend/venv"
RUN_USER="ubuntu"
# ------------------------------------------------------------------------------
LARE_ROLES="${LARE_ROLES:-app coding}"
has_role() { [[ " $LARE_ROLES " == *" $1 "* ]]; }
has_role app || has_role coding || { echo "LARE_ROLES must contain app and/or coding"; exit 1; }

BACKEND="$REPO/backend"
ENV_FILE="$BACKEND/.env"
[[ -f "$ENV_FILE" ]] || { echo "missing $ENV_FILE (copy deploy/.env.production.example)"; exit 1; }
# Files the code runner must never be able to read (it only needs the PUBLIC key).
PRIV_KEY_FILE=$(grep -E '^JWT_PRIVATE_KEY_FILE=' "$ENV_FILE" | tail -1 | cut -d= -f2- | tr -d '\r"' || true)
HIDE_FROM_RUNNER="-${ENV_FILE} -/etc/lare/lare.env${PRIV_KEY_FILE:+ -$PRIV_KEY_FILE}"
[[ -x "$VENV/bin/gunicorn" ]] || { echo "gunicorn not in $VENV (run: $VENV/bin/pip install -r $BACKEND/requirements.txt)"; exit 1; }
if has_role coding; then
  command -v bwrap >/dev/null || { echo "bubblewrap missing (sudo apt install bubblewrap): the code runner refuses to start without a sandbox"; exit 1; }
fi
if has_role app && ! has_role coding && ! grep -qE '^CODING_URL=' "$ENV_FILE"; then
  echo "app-only server: set CODING_URL in $ENV_FILE (the runners' internal load balancer)"; exit 1
fi
# One box: the app reaches the local runner. Split: CODING_URL from .env wins
# (systemd lets EnvironmentFile override Environment=).
if has_role coding; then LOCAL_CODING="Environment=CODING_URL=http://127.0.0.1:8016"; else LOCAL_CODING=""; fi
if has_role app; then
  RUNNER_NET=""   # same box: runner stays on 127.0.0.1
else
  RUNNER_NET=$'Environment=BIND_HOST=0.0.0.0\nEnvironment=REQUIRE_INTERNAL_TOKEN=1'
fi

# ---- 1. retire the old layout (one process per service) ----------------------
old_units=$(systemctl list-unit-files 'lare-*.service' --no-legend 2>/dev/null \
            | awk '{print $1}' | grep -vE '^lare-(app|coding)\.service$' || true)
if [[ -n "$old_units" ]]; then
  echo "==> removing old per-service units"
  # shellcheck disable=SC2086
  systemctl disable --now $old_units 2>/dev/null || true
  for u in $old_units; do rm -f "/etc/systemd/system/$u"; done
fi
rm -f /etc/systemd/system/lare.target /etc/systemd/system/lare@.service
pkill -f "manage.py serve" 2>/dev/null || true   # anything started by the old run-all.sh

# ---- logs: files for the CloudWatch agent (deploy/cloudwatch/), rotated daily --
install -d -o "$RUN_USER" -m 750 /var/log/lare
cat > /etc/logrotate.d/lare <<'ROT'
/var/log/lare/*.log {
    daily
    rotate 14
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
ROT

# ---- 2. lare-app ---------------------------------------------------------------
if has_role app; then
cat > /etc/systemd/system/lare-app.service <<UNIT
[Unit]
Description=LARE app (gateway + services), :8000
After=network-online.target redis-server.service lare-coding.service
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${BACKEND}
EnvironmentFile=${ENV_FILE}
Environment=APP_ENV=production
Environment=PYTHONPATH=${BACKEND}/libs:${BACKEND}
${LOCAL_CODING}
# Create any missing schema/tables first (idempotent; never drops anything).
ExecStartPre=${VENV}/bin/python -m monolith init-db
ExecStart=${VENV}/bin/gunicorn -c deploy/gunicorn.monolith.py monolith.wsgi:application
StandardOutput=append:/var/log/lare/app.log
StandardError=append:/var/log/lare/app.log
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
UNIT
else
  systemctl disable --now lare-app.service 2>/dev/null || true
  rm -f /etc/systemd/system/lare-app.service
fi

# ---- 3. lare-coding (untrusted code: tighter sandboxing) -------------------------
if has_role coding; then
cat > /etc/systemd/system/lare-coding.service <<UNIT
[Unit]
Description=LARE code runner (sandboxed), :8016
After=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${BACKEND}/services/coding
EnvironmentFile=${ENV_FILE}
# Only Auth needs the signing key; never give it to the code runner.
UnsetEnvironment=JWT_PRIVATE_KEY JWT_PRIVATE_KEY_FILE
Environment=APP_ENV=production
Environment=EXEC_MODE=sandbox
Environment=SERVICE_NAME=coding
Environment=DB_SCHEMA=coding
Environment=PORT=8016
Environment=PYTHONPATH=${BACKEND}/libs
# Threads waiting for a free execution slot (EXEC_MAX_CONCURRENCY) hold a
# request each, so keep plenty.
Environment=WEB_THREADS=64
$(printf '%b' "$RUNNER_NET")
ExecStartPre=${VENV}/bin/python manage.py init-db
ExecStart=${VENV}/bin/python manage.py serve
StandardOutput=append:/var/log/lare/coding.log
StandardError=append:/var/log/lare/coding.log
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=read-only
# Submitted code runs as this same user: hide every secret on disk from the
# runner (systemd reads EnvironmentFile before applying this).
InaccessiblePaths=${HIDE_FROM_RUNNER}
# Bound what runaway submissions can take from the box.
MemoryMax=2G
TasksMax=512

[Install]
WantedBy=multi-user.target
UNIT

else
  systemctl disable --now lare-coding.service 2>/dev/null || true
  rm -f /etc/systemd/system/lare-coding.service
fi

systemctl daemon-reload
units=""
has_role coding && units="$units lare-coding.service"
has_role app && units="$units lare-app.service"
# shellcheck disable=SC2086
systemctl enable --now $units
echo ""
echo "Installed:$units  (roles: $LARE_ROLES)"
echo "  status : systemctl status$units"
echo "  logs   : tail -f /var/log/lare/app.log   (shipped to CloudWatch, see deploy/cloudwatch/)"
