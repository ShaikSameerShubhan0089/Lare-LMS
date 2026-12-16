#!/usr/bin/env bash
# One-shot redeploy for the AWS box: pull, restart the two backend units
# (lare-coding, lare-app), publish the SPA into the nginx web root.
#
#   cd ~/larelms/Lare-LMS
#   ./redeploy.sh
#
# First time on a box: sudo ./deploy/install-systemd.sh (see deploy/README.md).
#
# Flags (env vars):
#   WEB_ROOT=/var/www/lare   nginx `root` for the SPA (default shown)
#   NO_PULL=1                skip `git pull` (already pulled)
#   DEPS=1                   pip install + npm ci (only when deps changed)
#   DIST=path.tar.gz         publish a prebuilt SPA (e.g. the `frontend-dist`
#                            artifact from CI) instead of building on this box
#   BACKEND_ONLY=1           restart the backend only, skip the frontend
#   FRONTEND_ONLY=1          publish the SPA only, don't touch the backend
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEB_ROOT="${WEB_ROOT:-/var/www/lare}"
VENV="$ROOT/backend/venv"

cd "$ROOT"
if [[ "${NO_PULL:-0}" != "1" ]]; then
  echo "==> git pull"
  git pull --ff-only
fi

# --------------------------- backend ---------------------------------------
if [[ "${FRONTEND_ONLY:-0}" != "1" ]]; then
  if [[ "${DEPS:-0}" == "1" ]]; then
    echo "==> pip install"
    "$VENV/bin/pip" install -q -r backend/requirements.txt
    "$VENV/bin/pip" install -q -e backend/libs
  fi
  if ! systemctl list-unit-files lare-app.service --no-legend | grep -q lare-app; then
    echo "lare-app is not installed: run  sudo ./deploy/install-systemd.sh  once" >&2
    exit 1
  fi
  echo "==> restart backend (lare-coding, lare-app)"
  sudo systemctl restart lare-coding lare-app
fi

# --------------------------- frontend --------------------------------------
if [[ "${BACKEND_ONLY:-0}" != "1" ]]; then
  if [[ -n "${DIST:-}" ]]; then
    echo "==> publish prebuilt SPA from $DIST"
    tmp="$(mktemp -d)"
    tar -xzf "$DIST" -C "$tmp"
    sudo rsync -a --delete "$tmp/" "$WEB_ROOT/"
    rm -rf "$tmp"
  else
    cd "$ROOT/frontend"
    if [[ "${DEPS:-0}" == "1" || ! -d node_modules ]]; then
      echo "==> npm ci"
      npm ci
    fi
    echo "==> build SPA"
    # Cap node's heap so a small box is less likely to OOM mid-build. Building
    # in CI and passing DIST=... avoids building here at all.
    export NODE_OPTIONS="${NODE_OPTIONS:---max-old-space-size=1024}"
    npm run build
    sudo rsync -a --delete "$ROOT/frontend/dist/" "$WEB_ROOT/"
  fi
  sudo systemctl reload nginx
fi

# --------------------------- verify ----------------------------------------
echo ""
echo "==> redeploy complete"
if [[ "${FRONTEND_ONLY:-0}" != "1" ]]; then
  for i in $(seq 1 30); do   # init-db + loading services takes a few seconds
    curl -fs http://127.0.0.1:8000/health >/dev/null 2>&1 && break
    sleep 1
  done
  echo "    app    : $(curl -s http://127.0.0.1:8000/health 2>/dev/null || echo 'HEALTH CHECK FAILED - tail -n 50 /var/log/lare/app.log')"
  echo "    coding : $(curl -s http://127.0.0.1:8016/health 2>/dev/null || echo 'HEALTH CHECK FAILED - tail -n 50 /var/log/lare/coding.log')"
fi
if [[ "${BACKEND_ONLY:-0}" != "1" ]]; then
  echo "    SPA    : $(grep -o 'assets/index-[^\"]*\.js' "$WEB_ROOT/index.html" 2>/dev/null || echo '??')"
fi
echo "    Now hard-refresh the browser (Ctrl+Shift+R)."
