"""Security alerts for the administrator (FR-12, FR-15, FR-30).

An alert is raised when the detector finds a prompt injection in a tool's output (and, from R4,
when the anomaly module scores an agent's behaviour as unusual). Alerts are kept in memory for
now and listed through ``GET /api/v1/alerts``; PostgreSQL and the dashboard come in R4.

An alert keeps the first 200 characters of the flagged text, so the administrator can judge it
without opening the source system; the full text stays where it came from.
"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Literal

Kind = Literal["injection", "anomaly"]


@dataclass
class Alert:
    id: str
    kind: Kind
    agent: str
    on_behalf_of: str | None
    tool: str | None
    request_id: str | None
    action: str  # what the gateway did: sanitized, blocked
    details: dict
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


class AlertLog:
    def __init__(self):
        self._items: list[Alert] = []
        self._lock = threading.Lock()

    def raise_alert(self, kind: Kind, *, agent: str, on_behalf_of: str | None, tool: str | None,
                    request_id: str | None, action: str, details: dict) -> Alert:
        alert = Alert(f"alr_{secrets.token_hex(6)}", kind, agent, on_behalf_of, tool, request_id, action,
                      details)
        with self._lock:
            self._items.append(alert)
        return alert

    def list(self, kind: Kind | None = None, limit: int = 100) -> list[Alert]:
        with self._lock:
            items = [a for a in self._items if kind is None or a.kind == kind]
        return list(reversed(items))[:limit]  # newest first
