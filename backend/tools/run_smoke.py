"""Run every service's tests/smoke.py, each against a fresh SQLite database.

    cd backend
    python tools/run_smoke.py                 # all services
    python tools/run_smoke.py auth drive      # just these

The gateway smoke is an integration test through the whole platform: it runs
only when DATABASE_URL points at PostgreSQL (as in CI), loading every service
in-process via the monolith. Exit code 1 if anything fails; each service's
output is written to .run/smoke/<service>.log.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "services"
LOGS = ROOT / ".run" / "smoke"


def _env(extra: dict) -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in ("DATABASE_URL", "DB_SCHEMA", "REDIS_URL")}
    env.update({"APP_ENV": "development", "EVENT_BUS_BACKEND": "memory",
                "PYTHONIOENCODING": "utf-8"})
    env.update(extra)
    return env


def _run(cmd: list[str], cwd: Path, env: dict, log) -> int:
    log.write(f"\n$ {' '.join(cmd)}\n".encode())
    log.flush()
    return subprocess.run(cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                          timeout=600).returncode


def run_service(name: str, tmp: Path) -> bool:
    svc = SERVICES / name
    db = tmp / f"{name}.sqlite3"
    env = _env({"DATABASE_URL": f"sqlite:///{db.as_posix()}", "DB_SCHEMA": "",
                "SERVICE_NAME": name,
                "PYTHONPATH": os.pathsep.join([str(ROOT / "libs"), str(svc)])})
    with open(LOGS / f"{name}.log", "wb") as log:
        steps = [[sys.executable, "manage.py", "init-db"]]
        if name == "auth":
            steps.append([sys.executable, "manage.py", "seed"])
        steps.append([sys.executable, "tests/smoke.py"])
        if (svc / "tests" / "flows.py").exists():
            steps.append([sys.executable, "tests/flows.py"])
        return all(_run(cmd, svc, env, log) == 0 for cmd in steps)


def run_gateway() -> bool | None:
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith("postgresql"):
        return None
    env = _env({"DATABASE_URL": url, "SMOKE_MONOLITH": "1",
                "PYTHONPATH": os.pathsep.join([str(ROOT / "libs"), str(ROOT)])})
    with open(LOGS / "gateway.log", "wb") as log:
        steps = [[sys.executable, "-m", "monolith", "init-db"],
                 [sys.executable, "-m", "monolith", "seed"],
                 [sys.executable, "services/gateway/tests/smoke.py"]]
        return all(_run(cmd, ROOT, env, log) == 0 for cmd in steps)


def main(argv: list[str]) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    names = argv or sorted(p.parent.parent.name for p in SERVICES.glob("*/tests/smoke.py"))
    failed: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            if name == "gateway":
                ok = run_gateway()
                if ok is None:
                    print(f"  skip  {name} (needs a PostgreSQL DATABASE_URL)")
                    continue
            else:
                ok = run_service(name, Path(tmp))
            print(f"  {'ok  ' if ok else 'FAIL'}  {name}", flush=True)
            if not ok:
                failed.append(name)
    if failed:
        print(f"\n{len(failed)} failed: {', '.join(failed)} (logs in {LOGS})")
        for name in failed:
            tail = (LOGS / f"{name}.log").read_text(encoding="utf-8", errors="replace")[-3000:]
            print(f"\n----- {name} (last lines) -----\n{tail}")
        return 1
    print("\nall smoke tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
