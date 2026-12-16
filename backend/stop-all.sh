#!/usr/bin/env bash
# Stop what run-all.sh started.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ -f "$ROOT/.run/pids" ]] || { echo "nothing running"; exit 0; }
while read -r name pid; do
  [[ -n "${pid:-}" ]] && kill "$pid" 2>/dev/null && echo "  stopped $name ($pid)" || true
done < "$ROOT/.run/pids"
: > "$ROOT/.run/pids"
