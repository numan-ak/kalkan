"""One database for everything the gateway keeps (D-016): the audit log, alerts, approvals and the
policy versions.

Two engines behind one small interface:

* **SQLite** for development and the tests: no server to install, a file or ``:memory:``.
* **PostgreSQL** with Docker Compose and in production (``GATEWAY_DATABASE_URL=postgresql://…``).

The SQL is written once, with ``?`` placeholders and portable types; :class:`Database` turns it
into the engine's dialect. Tables that hold history (the audit log, the policy versions) get a
trigger in the database itself that refuses UPDATE and DELETE (and TRUNCATE in PostgreSQL), so no
SQL the application sends can rewrite them (FR-21; STRIDE: tampering, repudiation). The table's
owner can still drop the trigger, so with Docker Compose the tables are created by
``python -m gateway.migrate`` as the owner and the gateway connects as a role that owns nothing
(``GATEWAY_DATABASE_SCHEMA=off``; D-016).

All access goes through one lock per database: the gateway's writes are small and fast, and one
connection keeps the order of the audit log exactly the order of the calls.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
from collections.abc import Sequence
from typing import Any

log = logging.getLogger("gateway.db")

POSTGRES_PREFIXES = ("postgresql://", "postgres://")


class Database:
    def __init__(self, url: str = ":memory:", manage_schema: bool = True):
        """``manage_schema=False``: the tables were created by ``python -m gateway.migrate`` as their
        owner, and this connection's role may only read and write rows (D-016); the schema calls
        below then do nothing."""
        self.url = url
        self.dialect = "postgresql" if url.startswith(POSTGRES_PREFIXES) else "sqlite"
        self.manage_schema = manage_schema
        self._lock = threading.RLock()
        self._conn = self._connect()

    # ------------------------------------------------------------------ connection
    def _connect(self):
        if self.dialect == "postgresql":
            import psycopg  # only needed with PostgreSQL

            return psycopg.connect(self.url, autocommit=True)
        path = self.url.removeprefix("sqlite:///")
        conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)  # autocommit
        conn.execute("PRAGMA foreign_keys = ON")
        if path != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL")  # readers do not block the writer
        return conn

    def _sql(self, sql: str) -> str:
        if self.dialect == "sqlite":
            return sql
        # psycopg uses %s and needs a literal % doubled
        return sql.replace("%", "%%").replace("?", "%s")

    def _run(self, sql: str, args: Sequence[Any] = ()):
        args = [_safe(a) for a in args]
        with self._lock:
            try:
                return self._execute(sql, args)
            except Exception as exc:
                if self.dialect != "postgresql" or not _connection_lost(exc):
                    raise
                # the server restarted or the connection dropped: reconnect once and retry
                log.warning("database connection lost (%s), reconnecting", type(exc).__name__)
                self._conn = self._connect()
                return self._execute(sql, args)

    def _execute(self, sql: str, args: Sequence[Any]):
        if self.dialect == "sqlite":
            return self._conn.execute(sql, tuple(args))
        cur = self._conn.cursor()
        cur.execute(self._sql(sql), tuple(args))
        return cur

    # ------------------------------------------------------------------ queries
    def query(self, sql: str, args: Sequence[Any] = ()) -> list[dict]:
        with self._lock:
            cur = self._run(sql, args)
            names = [c[0] for c in cur.description]
            return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]

    def rows(self, sql: str, args: Sequence[Any] = ()) -> list[tuple]:
        with self._lock:
            return list(self._run(sql, args).fetchall())

    def one(self, sql: str, args: Sequence[Any] = ()) -> tuple | None:
        with self._lock:
            return self._run(sql, args).fetchone()

    def execute(self, sql: str, args: Sequence[Any] = ()) -> int:
        """Run a write; returns the number of rows changed."""
        with self._lock:
            return self._run(sql, args).rowcount

    def insert(self, table: str, row: dict, *, returning: str | None = "id") -> Any:
        columns = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        sql = f"INSERT INTO {table} ({columns}) VALUES ({marks})"
        with self._lock:
            if returning and self.dialect == "postgresql":
                return self._run(sql + f" RETURNING {returning}", list(row.values())).fetchone()[0]
            cur = self._run(sql, list(row.values()))
            return cur.lastrowid if returning else None

    # ------------------------------------------------------------------ schema
    def create(self, ddl: str) -> None:
        """Create a table from portable DDL: ``{id}`` becomes an auto-increment primary key and
        ``{real}`` a double precision float."""
        if not self.manage_schema:
            return
        if self.dialect == "postgresql":
            ddl = ddl.replace("{id}", "BIGSERIAL PRIMARY KEY").replace("{real}", "DOUBLE PRECISION")
        else:
            ddl = ddl.replace("{id}", "INTEGER PRIMARY KEY AUTOINCREMENT").replace("{real}", "REAL")
        self._script(ddl)

    def columns(self, table: str) -> set[str]:
        if self.dialect == "postgresql":
            return {r[0] for r in self.rows(
                "SELECT column_name FROM information_schema.columns WHERE table_name = ?", (table,))}
        return {r[1] for r in self.rows(f"PRAGMA table_info({table})")}

    def add_columns(self, table: str, added: dict[str, str]) -> None:
        """Additive migration only: missing columns are added, no row is rewritten."""
        if not self.manage_schema:
            return
        present = self.columns(table)
        for name, kind in added.items():
            if name not in present:
                self._script(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")

    def append_only(self, table: str) -> None:
        """Refuse UPDATE and DELETE on ``table`` in the database itself."""
        if not self.manage_schema:
            return
        if self.dialect == "postgresql":
            self._script("""
                CREATE OR REPLACE FUNCTION kalkan_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
                END $$""")
            for name, event, scope in ((f"{table}_no_change", "UPDATE OR DELETE", "ROW"),
                                       (f"{table}_no_truncate", "TRUNCATE", "STATEMENT")):
                self._script(f"DROP TRIGGER IF EXISTS {name} ON {table}")
                self._script(f"CREATE TRIGGER {name} BEFORE {event} ON {table} "
                             f"FOR EACH {scope} EXECUTE FUNCTION kalkan_append_only()")
            return
        for event in ("UPDATE", "DELETE"):
            self._script(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{event.lower()} BEFORE {event} ON {table} "
                         f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END")

    def _script(self, sql: str) -> None:
        # DDL without parameters: no placeholder translation, so a literal % stays as it is
        with self._lock:
            if self.dialect == "sqlite":
                self._conn.execute(sql)
            else:
                try:
                    self._conn.execute(sql)
                except Exception as exc:
                    if not _connection_lost(exc):
                        raise
                    self._conn = self._connect()
                    self._conn.execute(sql)

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def _safe(value: Any) -> Any:
    """PostgreSQL refuses a NUL character in text, so a value carrying one would fail the write; in
    the audit log that would let an attacker make a call that leaves no row (pentest AL-04). The
    character is written as the visible text \\x00 on both engines instead."""
    return value.replace("\x00", "\\x00") if isinstance(value, str) else value


def _connection_lost(exc: Exception) -> bool:
    try:
        import psycopg
    except ImportError:  # pragma: no cover
        return False
    return isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError))


def is_refused_change(exc: Exception) -> bool:
    """True if the database refused to change a history table (the append-only trigger)."""
    return "append-only" in str(exc)


def database_from_env() -> Database:
    """``GATEWAY_DATABASE_URL`` (PostgreSQL), else the SQLite file in ``GATEWAY_AUDIT_DB``."""
    url = os.environ.get("GATEWAY_DATABASE_URL", "").strip()
    if url:
        manage = os.environ.get("GATEWAY_DATABASE_SCHEMA", "on").lower() != "off"
        return Database(url, manage_schema=manage)
    return Database(os.environ.get("GATEWAY_AUDIT_DB", "gateway_audit.db"))
