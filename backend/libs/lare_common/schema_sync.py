"""Additive schema upgrades, run by every ``init-db`` (``Database.create_all``).

``metadata.create_all`` creates missing tables but never touches a table that
already exists, so a column added to a model would be missing in production.
This adds each such column with the model's own default, so existing rows get
a sensible value:

  * ``server_default=...``           -> that default
  * ``default=<str|int|float|bool>`` -> that literal
  * ``default=list`` / ``dict``      -> ``'[]'`` / ``'{}'``

Missing indexes declared on the models are created too.

Anything it cannot do safely is reported, never guessed: a NOT NULL column
with no usable default is added as NULL-able, and type changes, renames and
drops are left for a hand-written SQL step (see backend/README.md).
"""
from __future__ import annotations

import json
import logging

from sqlalchemy import Boolean, MetaData, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.schema import Column

log = logging.getLogger("lare.schema")


def _literal(col: Column, value, dialect) -> str | None:
    if isinstance(value, bool) or isinstance(col.type, Boolean):
        if not isinstance(value, (bool, int)):
            return None
        if dialect.name == "sqlite":
            return "1" if value else "0"
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (list, dict)):
        value = json.dumps(value)
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return None


def _default_sql(col: Column, dialect) -> str | None:
    sd = col.server_default
    if sd is not None and hasattr(sd, "arg"):
        arg = sd.arg
        if isinstance(arg, str):  # server_default="x" means the literal 'x'
            return "'" + arg.replace("'", "''") + "'"
        return str(arg.compile(dialect=dialect))  # text("now()") etc.
    d = col.default
    if d is None:
        return None
    if getattr(d, "is_scalar", False):
        return _literal(col, d.arg, dialect)
    if getattr(d, "is_callable", False):
        try:
            value = d.arg(None)
        except Exception:
            return None
        # Only container factories (default=list / dict): a callable like
        # uuid4 or utcnow must not stamp one shared value on every old row.
        if isinstance(value, (list, dict)):
            return _literal(col, value, dialect)
    return None


def add_missing_columns(engine: Engine, metadata: MetaData, schema: str | None) -> list[str]:
    """Add model columns missing from existing tables. Returns what it added."""
    insp = inspect(engine)
    dialect = engine.dialect
    q = dialect.identifier_preparer.quote
    existing_tables = set(insp.get_table_names(schema=schema))
    added: list[str] = []
    for table in metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        have = {c["name"] for c in insp.get_columns(table.name, schema=schema)}
        missing = [c for c in table.columns if c.name not in have]
        if not missing:
            continue
        qualified = f"{q(schema)}.{q(table.name)}" if schema else q(table.name)
        with engine.begin() as conn:
            for col in missing:
                if col.primary_key:
                    log.warning("schema: %s.%s is a primary-key column missing from the DB; "
                                "add it by hand", table.name, col.name)
                    continue
                ddl = f"ALTER TABLE {qualified} ADD COLUMN {q(col.name)} " \
                      f"{col.type.compile(dialect=dialect)}"
                default = _default_sql(col, dialect)
                if default is not None:
                    ddl += f" DEFAULT {default}"
                    if not col.nullable:
                        ddl += " NOT NULL"
                elif not col.nullable:
                    log.warning("schema: %s.%s is NOT NULL with no default; added as NULL-able, "
                                "backfill it and add the constraint by hand", table.name, col.name)
                conn.execute(text(ddl))
                added.append(f"{table.name}.{col.name}")
                log.info("schema: added %s.%s", table.name, col.name)
    added += _add_missing_indexes(engine, metadata, schema, existing_tables)
    return added


def _add_missing_indexes(engine: Engine, metadata: MetaData, schema: str | None,
                         existing_tables: set[str]) -> list[str]:
    """Create model indexes (index=True / Index(...)) missing on existing tables."""
    insp = inspect(engine)
    added: list[str] = []
    for table in metadata.sorted_tables:
        if table.name not in existing_tables or not table.indexes:
            continue
        have = {ix["name"] for ix in insp.get_indexes(table.name, schema=schema)}
        have |= {uc["name"] for uc in insp.get_unique_constraints(table.name, schema=schema)}
        for index in table.indexes:
            if index.name and index.name not in have:
                with engine.begin() as conn:
                    index.create(conn)
                added.append(f"index {index.name}")
                log.info("schema: created index %s", index.name)
    return added
