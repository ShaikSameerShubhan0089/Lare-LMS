"""CLI:  python -m monolith serve | init-db | seed

  serve    run the platform on PORT (default 8000) with waitress. Production on
           Linux uses gunicorn instead (see deploy/gunicorn.monolith.py).
  init-db  create every service's schema + tables (idempotent).
  seed     seed Auth roles/permissions and the initial super admin
           (init-db does this too; kept for running it on its own).
"""
from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

load_dotenv()


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "serve":
        from lare_common.serve import serve
        from monolith.loader import load_all
        serve(load_all(), host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
    elif cmd == "init-db":
        from monolith.loader import init_db
        init_db()
    elif cmd == "seed":
        import importlib

        from lare_common.db import Database
        from monolith.loader import _ServiceEnv, _import_service_package

        base = os.getenv("DATABASE_URL", "sqlite:///service.sqlite3")
        with _ServiceEnv("auth", "auth", base) as env:
            pkg = _import_service_package("auth")
            importlib.import_module(f"{pkg.__name__}.models")
            seed = importlib.import_module(f"{pkg.__name__}.seed")
            cfg = importlib.import_module(f"{pkg.__name__}.config").AuthConfig()
            db = Database(env.values["DATABASE_URL"], schema=env.values["DB_SCHEMA"] or None)
            db.create_all()
            seed.seed(db, cfg)
    else:
        print(__doc__)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
