#!/usr/bin/env bash
# Start LARE locally on Linux/macOS: two processes (production uses systemd,
# see deploy/install-systemd.sh).
#   app     gateway + all services except the code runner, :8000
#   coding  the code runner, :8016
# Logs: backend/.run/<name>.log    Stop: ./stop-all.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN="$ROOT/.run"; PY="${PYTHON:-python}"
mkdir -p "$RUN" "$ROOT/.data"
if [[ -f "$ROOT/.env" ]]; then
  set -a; source <(grep -v '^[[:space:]]*#' "$ROOT/.env" | grep '='); set +a
fi
export APP_ENV="${APP_ENV:-development}" PYTHONPATH="$ROOT/libs:$ROOT" CODING_URL="http://127.0.0.1:8016"
if [[ -n "${REDIS_URL:-}" ]]; then export EVENT_BUS_BACKEND="${EVENT_BUS_BACKEND:-auto}";
else export EVENT_BUS_BACKEND="${EVENT_BUS_BACKEND:-http}"; fi

coding_db="${DATABASE_URL:-}"; coding_schema="coding"
if [[ -z "$coding_db" || "$coding_db" == sqlite* ]]; then
  coding_db="sqlite:///$ROOT/.data/coding.sqlite3"; coding_schema=""
fi
: > "$RUN/pids"
( cd "$ROOT/services/coding"
  export SERVICE_NAME=coding PORT=8016 DATABASE_URL="$coding_db" DB_SCHEMA="$coding_schema"
  "$PY" manage.py init-db >/dev/null
  # The code runner never gets the token-signing key.
  nohup env -u JWT_PRIVATE_KEY -u JWT_PRIVATE_KEY_FILE "$PY" manage.py serve >"$RUN/coding.log" 2>&1 &
  echo "coding $!" >> "$RUN/pids" )
( cd "$ROOT"
  "$PY" -m monolith init-db >/dev/null
  nohup "$PY" -m monolith serve >"$RUN/app.log" 2>&1 &
  echo "app $!" >> "$RUN/pids" )
echo "LARE running: http://127.0.0.1:8000/health   Logs: backend/.run/   Stop: ./stop-all.sh"
