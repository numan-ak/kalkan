"""Append-only audit log (FR-20, FR-21).

Every ``tools/call`` is written here, whatever its outcome. The class has no update or delete
method on purpose. In production the database user will also lack UPDATE and DELETE rights on
the table, so a bug or an attacker inside the application cannot rewrite history (STRIDE: T, R).

SQLite is used during development (no server to install, runs on the 8 GB laptop); the same
schema moves to PostgreSQL with Docker Compose.
"""

import json
import sqlite3
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_logs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT    NOT NULL,
    request_id   TEXT,
    agent        TEXT    NOT NULL,
    on_behalf_of TEXT,
    tool         TEXT,
    params       TEXT    NOT NULL,
    decision     TEXT    NOT NULL,
    outcome      TEXT    NOT NULL,
    error_code   INTEGER,
    latency_ms   REAL    NOT NULL,
    detector     TEXT
)
"""

#: columns added after the first schema; existing development databases get them on open
_ADDED_COLUMNS = {"detector": "TEXT"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@dataclass
class AuditRecord:
    agent: str  # JWT `sub` once authentication is in place
    on_behalf_of: str | None  # JWT `act.sub`
    tool: str | None
    params: dict
    decision: str  # allow | deny
    outcome: str  # ok | tool_error | upstream_error | invalid_params | unknown_tool | ...
    latency_ms: float
    request_id: str | None = None
    error_code: int | None = None
    detector: str | None = None  # clean:0/3, flagged:1/3, unavailable:0/3; None = not screened
    ts: str = field(default_factory=_now)


class AuditLog:
    def __init__(self, path: str = ":memory:"):
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(_SCHEMA)
        present = {row[1] for row in self._db.execute("PRAGMA table_info(audit_logs)")}
        for name, kind in _ADDED_COLUMNS.items():
            if name not in present:  # additive migration only: no row is ever rewritten
                self._db.execute(f"ALTER TABLE audit_logs ADD COLUMN {name} {kind}")
        self._db.commit()

    def append(self, record: AuditRecord) -> int:
        row = asdict(record)
        row["params"] = json.dumps(row["params"], ensure_ascii=False, default=str)
        columns = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        with self._lock:
            cursor = self._db.execute(
                f"INSERT INTO audit_logs ({columns}) VALUES ({marks})", tuple(row.values())
            )
            self._db.commit()
            return cursor.lastrowid

    def recent(self, limit: int = 50) -> list[dict]:
        """Newest records first. Read-only; used by tests now and by the dashboard later."""
        with self._lock:
            cursor = self._db.execute(
                "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
            )
            names = [c[0] for c in cursor.description]
            rows = [dict(zip(names, r, strict=True)) for r in cursor.fetchall()]
        for row in rows:
            row["params"] = json.loads(row["params"])
        return rows

    def count(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]

    def close(self) -> None:
        self._db.close()
