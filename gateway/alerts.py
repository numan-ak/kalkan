"""Security alerts for the administrator (FR-12, FR-15, FR-30).

An alert is raised when the detector finds a prompt injection in a tool's output, and when the
anomaly module scores an agent's behaviour as unusual (D-014). Alerts are listed through
``GET /api/v1/alerts`` and shown in the dashboard (D-013, D-015). With a database they are kept in
the ``alerts`` table and survive a restart (D-016); the newest ``KEEP`` are also held in memory,
which is what the dashboard reads every few seconds. An alert can change after it is raised (the
anomaly module adds events to it, an administrator lifts a suspension): ``update`` writes that.

An alert keeps the first 200 characters of the flagged text, so the administrator can judge it
without opening the source system; the full text stays where it came from.

The same poisoned e-mail read again by the same agent for the same person is one incident, not a
new one (D-022): within ``REPEAT_WINDOW_S`` the existing injection alert counts the repeat
(``repeats``, ``last_at``) instead of a new alert being raised, so one document cannot flood the
list. Every call is still in the audit log.
"""

from __future__ import annotations

import json
import secrets
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Literal

from .db import Database

Kind = Literal["injection", "anomaly"]


@dataclass
class Alert:
    id: str
    kind: Kind
    agent: str
    on_behalf_of: str | None
    tool: str | None
    request_id: str | None
    action: str  # what the gateway did: sanitized, blocked, reported, suspended
    details: dict
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


_SCHEMA = """
CREATE TABLE IF NOT EXISTS alerts (
    id           TEXT PRIMARY KEY,
    kind         TEXT NOT NULL,
    agent        TEXT NOT NULL,
    on_behalf_of TEXT,
    tool         TEXT,
    request_id   TEXT,
    action       TEXT NOT NULL,
    details      TEXT NOT NULL,
    created_at   {real} NOT NULL
)
"""

KEEP = 1000  # alerts held in memory; older ones stay in the table
REPEAT_WINDOW_S = 3600.0  # a repeat of the same injection within this time joins the existing alert


class AlertLog:
    def __init__(self, db: Database | None = None, clock=time.time):
        self.db = db
        self.clock = clock
        self._items: list[Alert] = []
        self._lock = threading.Lock()
        if db is not None:
            db.create(_SCHEMA)
            db.create("CREATE INDEX IF NOT EXISTS alerts_created ON alerts (created_at)")
            rows = db.query("SELECT * FROM alerts ORDER BY created_at DESC LIMIT ?", (KEEP,))
            self._items = [Alert(**{**r, "details": json.loads(r["details"])}) for r in reversed(rows)]

    def raise_alert(self, kind: Kind, *, agent: str, on_behalf_of: str | None, tool: str | None,
                    request_id: str | None, action: str, details: dict) -> Alert:
        now = self.clock()
        if kind == "injection":
            same = self._repeat_of(agent, on_behalf_of, tool, action, details, now)
            if same is not None:
                same.details["repeats"] = int(same.details.get("repeats", 1)) + 1
                same.details["last_at"] = now
                same.details["last_request_id"] = request_id
                self.update(same)
                return same
        alert = Alert(f"alr_{secrets.token_hex(6)}", kind, agent, on_behalf_of, tool, request_id, action,
                      details, now)
        with self._lock:
            if self.db is not None:
                self.db.insert("alerts", {**alert.to_dict(), "details": _json(alert.details)}, returning=None)
            self._items.append(alert)
            del self._items[:-KEEP]
        return alert

    def _repeat_of(self, agent, on_behalf_of, tool, action, details, now) -> Alert | None:
        with self._lock:
            for a in reversed(self._items):
                last = a.details.get("last_at", a.created_at)
                if now - last > REPEAT_WINDOW_S:
                    continue
                who = (a.agent, a.on_behalf_of, a.tool, a.action) == (agent, on_behalf_of, tool, action)
                key = ("path", "excerpt")
                what = all(a.details.get(k) == details.get(k) for k in key)
                if a.kind == "injection" and who and what:
                    return a
        return None

    def update(self, alert: Alert) -> None:
        """Write a change to an alert's action or details."""
        if self.db is not None:
            with self._lock:
                self.db.execute("UPDATE alerts SET action = ?, details = ? WHERE id = ?",
                                (alert.action, _json(alert.details), alert.id))

    def get(self, alert_id: str) -> Alert | None:
        with self._lock:
            return next((a for a in self._items if a.id == alert_id), None)

    def list(self, kind: Kind | None = None, limit: int = 100) -> list[Alert]:
        with self._lock:
            items = [a for a in self._items if kind is None or a.kind == kind]
        return list(reversed(items))[:limit]  # newest first


def _json(details: dict) -> str:
    return json.dumps(details, ensure_ascii=False, default=str)
