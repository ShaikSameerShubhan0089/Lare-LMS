"""Load the gateway and every service into ONE process.

Each service keeps its own code, Flask app, config, database schema and event
consumer group exactly as before; what changes is that they share one process,
one connection pool and one port. The Gateway and ``ServiceClient`` reach a
loaded service in-process (``lare_common.inproc``) instead of over HTTP.

Services listed in ``MONOLITH_EXCLUDE`` (default: ``coding``) are NOT loaded;
they keep running as their own process and are reached over HTTP as before. The
code runner stays separate on purpose: it executes untrusted code and must not
share a process (or environment) with the rest of the platform.

How the per-service isolation is kept inside one interpreter:
  * every service's package is named ``app``; each is imported under a unique
    name (``lare_svc_<dir>``) from its own directory;
  * every service declares models on ``lare_common.db.Base``; the loader swaps
    in a fresh declarative base before importing each service, so same-named
    tables in different services (answers, projects, skills, templates) never
    collide;
  * configs read SERVICE_NAME / DB_SCHEMA / DATABASE_URL from the environment
    when their class is defined; the loader sets those per service around the
    import + build, the same values run-all.sh / entrypoint.sh used to set.
"""
from __future__ import annotations

import contextlib
import importlib.util
import logging
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

BACKEND = Path(__file__).resolve().parents[1]
SERVICES_DIR = BACKEND / "services"
REGISTRY = BACKEND / "services.txt"

# Postgres/Supabase reserve these schema names; mirrors run-all.sh's schema_for.
_RESERVED = {"auth", "storage", "realtime", "graphql", "vault", "cron", "net", "extensions"}

log = logging.getLogger("lare-monolith")


def schema_for(name: str) -> str:
    n = name.replace("-", "_")
    return f"lare_{n}" if n in _RESERVED else n


def read_registry() -> list[tuple[str, str, int]]:
    rows = []
    for line in REGISTRY.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, d, port = line.split()[:3]
        rows.append((name, d, int(port)))
    return rows


def _internal_key_by_port() -> dict[int, str]:
    """Map a service's registry port to its internal key (SERVICE_URLS keys,
    which are also the Gateway's upstream keys)."""
    from lare_common.internal import SERVICE_URLS
    return {urlparse(url).port: key for key, url in SERVICE_URLS.items()}


def excluded() -> set[str]:
    return {s.strip() for s in os.getenv("MONOLITH_EXCLUDE", "coding").split(",") if s.strip()}


def _import_service_package(dir_name: str):
    """Import services/<dir>/app as ``lare_svc_<dir>``, on its own model base.

    The base is remembered on the package, so a second call (e.g. init-db then
    serve in one process) reuses it instead of handing the service an empty one."""
    import lare_common.db as lcdb

    pkg_name = f"lare_svc_{dir_name}"
    if pkg_name in sys.modules:
        lcdb.Base = sys.modules[pkg_name].__lare_base__
        return sys.modules[pkg_name]
    lcdb.Base = lcdb.new_base()
    pkg_dir = SERVICES_DIR / dir_name / "app"
    spec = importlib.util.spec_from_file_location(
        pkg_name, pkg_dir / "__init__.py", submodule_search_locations=[str(pkg_dir)])
    module = importlib.util.module_from_spec(spec)
    module.__lare_base__ = lcdb.Base
    sys.modules[pkg_name] = module
    spec.loader.exec_module(module)
    return module


class _ServiceEnv:
    """Set the per-service environment (and BaseConfig defaults) for the
    duration of one service's import + build, then restore."""

    KEYS = ("SERVICE_NAME", "DB_SCHEMA", "DATABASE_URL")

    def __init__(self, name: str, dir_name: str, base_url: str):
        from lare_common.config import BaseConfig
        self.cfg_cls = BaseConfig
        self.values = {"SERVICE_NAME": name}
        if base_url.startswith("sqlite"):
            # SQLite has no schemas: one file per service, as run-all.sh does.
            data = BACKEND / ".data"
            data.mkdir(exist_ok=True)
            self.values["DATABASE_URL"] = f"sqlite:///{(data / (dir_name + '.sqlite3')).as_posix()}"
            self.values["DB_SCHEMA"] = ""
        else:
            self.values["DATABASE_URL"] = base_url
            self.values["DB_SCHEMA"] = schema_for(name)

    def __enter__(self):
        self.saved_env = {k: os.environ.get(k) for k in self.KEYS}
        self.saved_cls = {k: getattr(self.cfg_cls, k) for k in self.KEYS}
        os.environ.update(self.values)
        for k, v in self.values.items():
            if k == "DB_SCHEMA" and not v:
                v = None  # BaseConfig convention: no schema (SQLite)
            setattr(self.cfg_cls, k, v)
        return self

    def __exit__(self, *exc):
        for k, v in self.saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for k, v in self.saved_cls.items():
            setattr(self.cfg_cls, k, v)
        return False


def load_service(name: str, dir_name: str, base_url: str):
    """Import one service under a unique package name and build its app."""
    with _ServiceEnv(name, dir_name, base_url):
        pkg = _import_service_package(dir_name)  # sets this service's model base
        factory = importlib.import_module(f"{pkg.__name__}.factory")
        return factory.build_app(), pkg


def load_all():
    """Load every service except the excluded ones, register them for
    in-process calls, and return the Gateway app (the process's WSGI entry)."""
    from lare_common import inproc

    # One log format for the whole process (each service's create_app calls
    # basicConfig, which is a no-op once the root logger is configured).
    logging.basicConfig(
        level=logging.DEBUG if os.getenv("DEBUG", "").lower() in ("1", "true") else logging.INFO,
        format='{"ts":"%(asctime)s","svc":"lare-app","logger":"%(name)s",'
               '"level":"%(levelname)s","msg":"%(message)s"}')
    os.environ.setdefault("DB_SHARED_POOL", "1")
    base_url = os.getenv("DATABASE_URL", "sqlite:///service.sqlite3")
    key_by_port = _internal_key_by_port()
    skip = excluded()
    gateway_app = None
    for name, dir_name, port in read_registry():
        if dir_name in skip:
            log.info("not loading %s (runs as its own process)", name)
            continue
        app, _ = load_service(name, dir_name, base_url)
        if name == "gateway":
            gateway_app = app
            continue
        key = key_by_port.get(port)
        if key is None:
            raise RuntimeError(f"service {name} (:{port}) has no internal key in SERVICE_URLS")
        inproc.register(key, app)
    if gateway_app is None:
        raise RuntimeError("gateway is not in services.txt")
    log.info("monolith loaded %d services in-process: %s",
             len(inproc.registered()), ", ".join(inproc.registered()))
    return gateway_app


@contextlib.contextmanager
def _migration_lock(url: str):
    """Serialise init-db across servers. Several app servers starting together
    would otherwise race on CREATE TABLE / seed inserts; with this, one does
    the work and the others wait, then find nothing left to do. No-op on SQLite."""
    if not url.startswith("postgresql"):
        yield
        return
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import NullPool
    eng = create_engine(url, poolclass=NullPool)
    with eng.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(7212026)"))  # arbitrary fixed key
        try:
            yield
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(7212026)"))
    eng.dispose()


def init_db() -> None:
    """Create every loaded service's schema + tables (idempotent), like each
    service's ``manage.py init-db``, then seed auth's roles and permissions."""
    # Schema changes and the advisory lock need a real session: behind a
    # transaction-mode pooler (RDS Proxy / PgBouncer) point
    # MIGRATION_DATABASE_URL at the database itself.
    direct = os.getenv("MIGRATION_DATABASE_URL")
    if direct:
        os.environ["DATABASE_URL"] = direct
    base_url = os.getenv("DATABASE_URL", "sqlite:///service.sqlite3")
    with _migration_lock(base_url):
        _init_db_locked()


def _init_db_locked() -> None:
    from lare_common.db import Database

    os.environ.setdefault("DB_SHARED_POOL", "1")
    base_url = os.getenv("DATABASE_URL", "sqlite:///service.sqlite3")
    skip = excluded() | {"gateway"}
    for name, dir_name, _port in read_registry():
        if dir_name in skip:
            continue
        with _ServiceEnv(name, dir_name, base_url) as env:
            pkg = _import_service_package(dir_name)
            importlib.import_module(f"{pkg.__name__}.models")
            db = Database(env.values["DATABASE_URL"], schema=env.values["DB_SCHEMA"] or None)
            added = db.create_all()
            if added:
                print(f"[init-db] {name}: added columns {', '.join(added)}")
            if dir_name == "evidence":  # append-only trigger, as evidence's init-db
                harden = importlib.import_module(f"{pkg.__name__}.harden")
                harden.install_immutability(db)
            if dir_name == "auth":
                # Roles + permission catalog. Safe on every start: it only adds
                # what a release introduces and never undoes an admin's edits.
                seed = importlib.import_module(f"{pkg.__name__}.seed")
                cfg = importlib.import_module(f"{pkg.__name__}.config").AuthConfig()
                seed.seed(db, cfg)
            print(f"[init-db] {name}: schema {env.values['DB_SCHEMA'] or '(sqlite file)'} ready")
