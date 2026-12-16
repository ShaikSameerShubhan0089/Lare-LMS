"""Database engine / session helpers built on SQLAlchemy 2.x.

Each service constructs one Database instance from its config and shares the
declarative Base for its models.
"""
from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Root declarative base. Services define models against this.

    When several services are loaded into one process (the monolith), the
    loader gives each service its own fresh base via ``new_base()`` before
    importing it, so same-named tables in different services never collide."""


def new_base() -> type[DeclarativeBase]:
    class _ServiceBase(DeclarativeBase):
        pass
    return _ServiceBase


# One connection pool per database URL, shared by every service in the process
# (DB_SHARED_POOL=1, the monolith). Each service still gets its own schema: it
# runs ``SET LOCAL search_path`` at the start of every transaction.
_shared_engines: dict[str, Engine] = {}
_shared_lock = threading.Lock()


def _engine_kwargs() -> dict:
    return {
        "pool_size": int(os.getenv("DB_POOL_SIZE", "2")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "3")),
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", "1800")),
        "pool_timeout": int(os.getenv("DB_POOL_TIMEOUT", "30")),
    }


def _shared_engine(url: str, echo: bool) -> Engine:
    with _shared_lock:
        eng = _shared_engines.get(url)
        if eng is None:
            eng = create_engine(url, echo=echo, future=True, pool_pre_ping=True,
                                **_engine_kwargs())
            _shared_engines[url] = eng
        return eng


class Database:
    """Per-service database handle.

    On PostgreSQL, each service isolates its tables in its own schema
    (``schema``) via ``search_path``, giving the schema-per-domain layout the
    SRS mandates without hard-coding the schema into every table definition.
    On SQLite (local dev) the schema is ignored.
    """

    def __init__(self, url: str, *, echo: bool = False, schema: str | None = None):
        self.is_sqlite = url.startswith("sqlite")
        self.schema = None if self.is_sqlite else schema
        # The model registry of the service constructing this handle (see Base).
        self.metadata = Base.metadata

        if not self.is_sqlite and os.getenv("DB_SHARED_POOL") == "1":
            self._init_shared(url, echo)
            return

        connect_args = {}
        engine_kw: dict = {"echo": echo, "future": True, "pool_pre_ping": True}
        if self.is_sqlite:
            connect_args["check_same_thread"] = False
        else:
            # Pool sizing depends on the DB endpoint:
            #  * Session pooler (Supabase port 5432) / direct: holds one server
            #    connection per client, so with ~26 services the pool MUST be
            #    small or Postgres runs out of slots. Default is tuned for this.
            #  * Transaction pooler (Supabase port 6543): multiplexes — you can
            #    safely raise DB_POOL_SIZE to match the web thread count.
            engine_kw.update(_engine_kwargs())
            if self.schema:
                # Pin search_path as a libpq STARTUP option. This is preserved
                # per-connection by the Supabase/pgbouncer session pooler, unlike
                # a mid-session `SET` which a pooler reset would wipe.
                connect_args["options"] = f"-c search_path={self.schema},public"

        self.engine = create_engine(url, connect_args=connect_args, **engine_kw)

        if self.schema:
            # Belt-and-suspenders: also set it on every pool checkout so a reset
            # connection is always re-scoped before use.
            @event.listens_for(self.engine, "checkout")
            def _set_search_path(dbapi_conn, _record, _proxy):  # noqa: ANN001
                cur = dbapi_conn.cursor()
                cur.execute(f'SET search_path TO "{self.schema}", public')
                cur.close()

        self.SessionLocal = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False, future=True
        )

    def _init_shared(self, url: str, echo: bool) -> None:
        """Use the process-wide pool, scoped to this service's schema.

        ``SET LOCAL`` lasts only for the current transaction, so a pooled
        connection never carries one service's schema into another's work; it
        is also safe behind pgbouncer in transaction mode. SQLAlchemy 2.x opens
        a transaction before every statement (autobegin), so ORM sessions and
        raw ``exec_driver_sql`` calls alike are scoped."""
        shared = _shared_engine(url, echo)
        self.engine = shared.execution_options(lare_schema=self.schema or "public")
        schema = self.schema
        if schema:
            @event.listens_for(self.engine, "begin")
            def _scope(conn):  # noqa: ANN001
                conn.exec_driver_sql(f'SET LOCAL search_path TO "{schema}", public')

        self.SessionLocal = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False, future=True
        )

    def ensure_schema(self) -> None:
        if self.schema:
            with self.engine.connect() as conn:
                conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{self.schema}"'))
                conn.commit()

    def create_all(self) -> list[str]:
        """Create missing tables, then add model columns missing from existing
        ones (see lare_common.schema_sync). Idempotent; returns columns added."""
        from .schema_sync import add_missing_columns

        self.ensure_schema()
        self.metadata.create_all(self.engine)
        return add_missing_columns(self.engine, self.metadata, self.schema)

    def drop_all(self) -> None:
        self.metadata.drop_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        s = self.SessionLocal()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()
