"""Approval queue for critical actions (pipeline step 4; FR-17, FR-18, FR-19).

When the policy engine marks a call as critical, the gateway does not run it. It files an
*approval request* here and keeps the agent's HTTP stream open; an administrator approves or
rejects the request through the admin API (later the dashboard), and only then is the
connector called. A request nobody decides on expires after ``GATEWAY_APPROVAL_TTL_S`` seconds
(default 15 minutes) and counts as rejected (fail closed).

With a database (D-016) every request and its decision are kept in the ``approvals`` table, so the
history survives a restart. A request still pending when the gateway stops cannot be carried
over: the agent's connection that waited for it is gone. At the next start such requests are
closed as ``cancelled`` with the note ``gateway restarted`` and the audit log says so (fail
closed). The parameters are stored masked, like in the audit log; the original arguments, which
an approved call runs with, live only in memory while the agent waits.

Waiting is done by polling the request's status every few hundred milliseconds instead of with
an ``asyncio.Event``. Decisions arrive at human speed, and polling works no matter which thread
or event loop the decision comes from.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, fields
from enum import StrEnum

from .db import Database
from .masking import mask

DEFAULT_TTL_S = 15 * 60
POLL_S = 0.05
KEEP = 500  # closed requests held in memory for the dashboard's history; older ones stay in the table
RESTARTED = "gateway restarted"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals (
    id           TEXT PRIMARY KEY,
    agent        TEXT NOT NULL,
    on_behalf_of TEXT NOT NULL,
    role         TEXT NOT NULL,
    tool         TEXT NOT NULL,
    operation    TEXT NOT NULL,
    object_type  TEXT,
    params       TEXT NOT NULL,
    reason       TEXT NOT NULL,
    created_at   {real} NOT NULL,
    expires_at   {real} NOT NULL,
    request_id   TEXT,
    status       TEXT NOT NULL,
    decided_by   TEXT,
    decided_at   {real},
    note         TEXT
)
"""


class Status(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED = "cancelled"  # the agent disconnected before a decision


class ApprovalClosed(Exception):
    """The request was already decided or has expired."""

    def __init__(self, status: Status):
        super().__init__(status.value)
        self.status = status


@dataclass
class Approval:
    id: str
    agent: str
    on_behalf_of: str
    role: str
    tool: str
    operation: str
    object_type: str | None
    params: dict
    reason: str  # why the call is critical: critical_rule, critical_operation, record_limit
    created_at: float
    expires_at: float
    request_id: str | None = None
    status: Status = Status.PENDING
    decided_by: str | None = None
    decided_at: float | None = None
    note: str | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def to_dict(self) -> dict:
        data = {f.name: getattr(self, f.name) for f in fields(self) if not f.name.startswith("_")}
        data["params"] = dict(self.params)
        data["status"] = self.status.value
        return data


class ApprovalQueue:
    def __init__(self, ttl_s: float = DEFAULT_TTL_S, clock: Callable[[], float] = time.time,
                 db: Database | None = None):
        if ttl_s <= 0:
            raise ValueError("ttl_s must be positive")
        self.ttl_s = ttl_s
        self._clock = clock
        self._items: dict[str, Approval] = {}
        self._lock = threading.Lock()
        self.db = db
        self.closed_at_start: list[Approval] = []  # pending when the gateway stopped (see above)
        if db is not None:
            db.create(_SCHEMA)
            db.create("CREATE INDEX IF NOT EXISTS approvals_status ON approvals (status)")
            self._load()

    def _load(self) -> None:
        now = self._clock()
        for row in self.db.query("SELECT * FROM approvals WHERE status = ?", (Status.PENDING.value,)):
            self.db.execute("UPDATE approvals SET status = ?, decided_at = ?, note = ? WHERE id = ?",
                            (Status.CANCELLED.value, now, RESTARTED, row["id"]))
            self.closed_at_start.append(_from_row({**row, "status": Status.CANCELLED.value,
                                                   "decided_at": now, "note": RESTARTED}))
        rows = self.db.query("SELECT * FROM approvals ORDER BY created_at DESC LIMIT ?", (KEEP,))
        self._items = {r["id"]: _from_row(r) for r in reversed(rows)}

    def _save(self, item: Approval) -> None:
        if self.db is not None:
            self.db.execute("UPDATE approvals SET status = ?, decided_by = ?, decided_at = ?, note = ? "
                            "WHERE id = ?", (item.status.value, item.decided_by, item.decided_at,
                                             item.note, item.id))

    # ------------------------------------------------------------------ filing
    def submit(self, *, agent: str, on_behalf_of: str, role: str, tool: str, operation: str,
               object_type: str | None, params: dict, reason: str,
               request_id: str | None = None) -> Approval:
        now = self._clock()
        item = Approval(id=f"apv_{secrets.token_hex(6)}", agent=agent, on_behalf_of=on_behalf_of,
                        role=role, tool=tool, operation=operation, object_type=object_type,
                        params=dict(params), reason=reason, created_at=now,
                        expires_at=now + self.ttl_s, request_id=request_id)
        with self._lock:
            if self.db is not None:
                row = item.to_dict()
                row["params"] = json.dumps(mask(row["params"]), ensure_ascii=False, default=str)
                self.db.insert("approvals", row, returning=None)
            self._items[item.id] = item
            self._trim()
        return item

    def _trim(self) -> None:
        """Keep every pending request and the newest closed ones in memory."""
        if len(self._items) <= KEEP:
            return
        closed = [i for i in self._items.values() if i.status is not Status.PENDING]
        for old in sorted(closed, key=lambda i: i.created_at)[:len(self._items) - KEEP]:
            del self._items[old.id]

    # ------------------------------------------------------------------ reading
    def get(self, approval_id: str) -> Approval:
        item = self._items[approval_id]  # KeyError for unknown ids
        self._expire_if_due(item)
        return item

    def list(self, status: Status | None = None) -> list[Approval]:
        with self._lock:
            items = list(self._items.values())
        for item in items:
            self._expire_if_due(item)
        items = [i for i in items if status is None or i.status == status]
        return sorted(items, key=lambda i: i.created_at)

    # ------------------------------------------------------------------ deciding
    def decide(self, approval_id: str, approve: bool, admin: str, note: str | None = None) -> Approval:
        item = self.get(approval_id)
        with item._lock:
            if item.status is not Status.PENDING:
                raise ApprovalClosed(item.status)
            item.status = Status.APPROVED if approve else Status.REJECTED
            item.decided_by = admin
            item.decided_at = self._clock()
            item.note = note
            self._save(item)
        return item

    def cancel(self, approval_id: str) -> bool:
        """Withdraw a pending request (the waiting agent went away). True if it was pending."""
        item = self.get(approval_id)
        with item._lock:
            if item.status is not Status.PENDING:
                return False
            item.status = Status.CANCELLED
            item.decided_at = self._clock()
            self._save(item)
            return True

    def _expire_if_due(self, item: Approval) -> None:
        with item._lock:
            if item.status is Status.PENDING and self._clock() >= item.expires_at:
                item.status = Status.EXPIRED
                item.decided_at = item.expires_at
                self._save(item)

    # ------------------------------------------------------------------ waiting
    async def wait(self, approval_id: str, timeout: float) -> Status:
        """Wait up to `timeout` seconds for a decision; returns the status then (maybe pending)."""
        deadline = time.monotonic() + timeout
        while True:
            status = self.get(approval_id).status
            if status is not Status.PENDING or time.monotonic() >= deadline:
                return status
            await asyncio.sleep(min(POLL_S, max(0.0, deadline - time.monotonic())))


def _from_row(row: dict) -> Approval:
    data = {k: row[k] for k in row if k in _FIELDS}
    data["params"] = json.loads(row["params"])
    data["status"] = Status(row["status"])
    return Approval(**data)


_FIELDS = {f.name for f in fields(Approval) if not f.name.startswith("_")}


def ttl_from_env() -> float:
    return float(os.environ.get("GATEWAY_APPROVAL_TTL_S", DEFAULT_TTL_S))
