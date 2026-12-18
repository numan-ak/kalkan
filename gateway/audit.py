"""Append-only audit log (FR-20, FR-21, FR-22).

Every ``tools/call`` is written here, whatever its outcome. Parameters are masked on the way in
(``gateway.masking``): personal data and secrets never reach the table. The class has no update or
delete method on purpose, and the database refuses both with a trigger (D-016), so no SQL the
application sends can rewrite history (STRIDE: T, R).

The table lives in the gateway's database (``gateway.db``): SQLite in development and the tests,
PostgreSQL with Docker Compose. The same SQL runs on both.
"""

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from .db import Database
from .masking import mask

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_logs (
    id           {id},
    ts           TEXT    NOT NULL,
    request_id   TEXT,
    agent        TEXT    NOT NULL,
    on_behalf_of TEXT,
    tool         TEXT,
    params       TEXT    NOT NULL,
    decision     TEXT    NOT NULL,
    outcome      TEXT    NOT NULL,
    error_code   INTEGER,
    latency_ms   {real}  NOT NULL,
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
    def __init__(self, path: "str | Database" = ":memory:"):
        """``path``: a SQLite file, ``:memory:``, a PostgreSQL URL, or an open :class:`Database`."""
        self.db = path if isinstance(path, Database) else Database(path)
        self._lock = threading.Lock()  # keeps id order equal to the order the listeners see
        self._listeners: list = []
        self.db.create(_SCHEMA)
        self.db.add_columns("audit_logs", _ADDED_COLUMNS)
        self.db.create("CREATE INDEX IF NOT EXISTS audit_logs_ts ON audit_logs (ts)")
        self.db.create("CREATE INDEX IF NOT EXISTS audit_logs_outcome ON audit_logs (outcome)")
        self.db.append_only("audit_logs")

    def add_listener(self, listener) -> None:
        """Call ``listener(row)`` after every row is written, with the row as stored (masked
        parameters, its id). The anomaly module reads the log this way (FR-15)."""
        self._listeners.append(listener)

    def append(self, record: AuditRecord) -> int:
        row = asdict(record)
        masked = mask(row["params"])
        row["params"] = json.dumps(masked, ensure_ascii=False, default=str)
        with self._lock:
            row_id = self.db.insert("audit_logs", row)
        if self._listeners:
            stored = {**row, "params": masked, "id": row_id}
            for listener in self._listeners:
                listener(stored)
        return row_id

    def recent(self, limit: int = 50) -> list[dict]:
        """Newest records first. Read-only; used by tests and the anomaly module."""
        return _decoded(self.db.query("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)))

    def by_outcome(self, *outcomes: str) -> list[dict]:
        """Rows with one of the given outcomes, oldest first (the anomaly module restores the
        suspensions in force from them at start-up, D-014)."""
        marks = ", ".join("?" for _ in outcomes)
        return _decoded(self.db.query(
            f"SELECT * FROM audit_logs WHERE outcome IN ({marks}) ORDER BY id", outcomes))

    def query(self, *, agent: str | None = None, user: str | None = None, tool: str | None = None,
              decision: str | None = None, since: str | None = None, until: str | None = None,
              after_id: int | None = None, before_id: int | None = None, limit: int = 100) -> list[dict]:
        """Filtered read for the dashboard (FR-28), newest first. ``tool`` matches a prefix
        (``erp.`` finds every ERP tool); times are ISO 8601 and compared as text, which is correct
        because every row is written in the same UTC format. ``after_id`` returns only rows newer
        than the one the caller already has (live view); ``before_id`` pages backwards."""
        where, args = [], []
        for column, value in (("agent", agent), ("on_behalf_of", user), ("decision", decision)):
            if value:
                where.append(f"{column} = ?")
                args.append(value)
        if tool:
            where.append("tool LIKE ? ESCAPE '\\'")
            args.append(tool.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
        if since:
            where.append("ts >= ?")
            args.append(since)
        if until:
            where.append("ts <= ?")
            args.append(until)
        if after_id is not None:
            where.append("id > ?")
            args.append(after_id)
        if before_id is not None:
            where.append("id < ?")
            args.append(before_id)
        sql = "SELECT * FROM audit_logs" + (" WHERE " + " AND ".join(where) if where else "")
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(max(1, min(int(limit), 1000)))
        return _decoded(self.db.query(sql, args))

    def get(self, record_id: int) -> dict | None:
        rows = self.query(after_id=record_id - 1, before_id=record_id + 1, limit=1)
        return rows[0] if rows else None

    def stats(self, since: str | None = None) -> dict:
        """Counts for the dashboard's overview: by decision, by outcome, by agent and by tool,
        plus the latency of allowed calls. Read-only aggregates; no row is returned."""
        cond, args = ("WHERE ts >= ?", [since]) if since else ("", [])
        also = cond + (" AND" if cond else "WHERE")
        out: dict = {}
        for key, column in (("decisions", "decision"), ("outcomes", "outcome"),
                            ("agents", "agent"), ("users", "on_behalf_of"), ("tools", "tool")):
            rows = self.db.rows(
                f"SELECT {column}, COUNT(*) FROM audit_logs {cond} GROUP BY {column} "
                f"ORDER BY COUNT(*) DESC LIMIT 20", args)
            out[key] = {str(k): v for k, v in rows if k is not None}
        total, last_id = self.db.one(f"SELECT COUNT(*), MAX(id) FROM audit_logs {cond}", args)
        out["total"], out["last_id"] = total, last_id
        # latency the gateway adds to an ordinary call; held calls would count the wait for a person
        mean = self.db.one(f"SELECT AVG(latency_ms) FROM audit_logs {also} decision = ?", [*args, "allow"])[0]
        out["mean_latency_ms"] = float(mean) if mean is not None else None
        flagged = self.db.one(f"SELECT COUNT(*) FROM audit_logs {also} detector LIKE ?",
                              [*args, "flagged%"])[0]
        screened = self.db.one(f"SELECT COUNT(*) FROM audit_logs {also} detector IS NOT NULL", args)[0]
        out["screened"], out["flagged"] = screened, flagged
        return out

    def timeline(self, since: str, bucket_s: int = 60) -> list[dict]:
        """Calls per time bucket and decision since ``since`` (for the live traffic chart)."""
        rows = self.db.rows("SELECT ts, decision FROM audit_logs WHERE ts >= ? ORDER BY id", (since,))
        buckets: dict[int, dict] = {}
        for ts, decision in rows:
            t = datetime.fromisoformat(ts).timestamp()
            key = int(t // bucket_s * bucket_s)
            b = buckets.setdefault(key, {"t": key, "allow": 0, "deny": 0, "critical": 0, "other": 0})
            group = decision if decision in ("allow", "deny") else (
                "critical" if decision in ("critical", "approved", "approve") else "other")
            b[group] += 1
        return [buckets[k] for k in sorted(buckets)]

    def writable(self) -> bool:
        """Whether the database answers now; checked before a call runs (fail closed, D-017)."""
        try:
            self.db.one("SELECT 1")
            return True
        except Exception:  # noqa: BLE001 - any failure means: do not run unrecorded
            return False

    def count(self) -> int:
        return self.db.one("SELECT COUNT(*) FROM audit_logs")[0]

    def close(self) -> None:
        self.db.close()


def _decoded(rows: list[dict]) -> list[dict]:
    for row in rows:
        row["params"] = json.loads(row["params"])
    return rows
