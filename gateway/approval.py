"""Approval queue for critical actions (pipeline step 4; FR-17, FR-18, FR-19).

When the policy engine marks a call as critical, the gateway does not run it. It files an
*approval request* here and keeps the agent's HTTP stream open; an administrator approves or
rejects the request through the admin API (later the dashboard), and only then is the
connector called. A request nobody decides on expires after ``GATEWAY_APPROVAL_TTL_S`` seconds
(default 15 minutes) and counts as rejected (fail closed).

The queue is in memory for now: a restart forgets pending requests, and the waiting agents get
an error. PostgreSQL replaces it together with the audit log (planned); the interface stays.

Waiting is done by polling the request's status every few hundred milliseconds instead of with
an ``asyncio.Event``. Decisions arrive at human speed, and polling works no matter which thread
or event loop the decision comes from.
"""

from __future__ import annotations

import asyncio
import os
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, fields
from enum import StrEnum

DEFAULT_TTL_S = 15 * 60
POLL_S = 0.05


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
    def __init__(self, ttl_s: float = DEFAULT_TTL_S, clock: Callable[[], float] = time.time):
        if ttl_s <= 0:
            raise ValueError("ttl_s must be positive")
        self.ttl_s = ttl_s
        self._clock = clock
        self._items: dict[str, Approval] = {}
        self._lock = threading.Lock()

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
            self._items[item.id] = item
        return item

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
        return item

    def cancel(self, approval_id: str) -> bool:
        """Withdraw a pending request (the waiting agent went away). True if it was pending."""
        item = self.get(approval_id)
        with item._lock:
            if item.status is not Status.PENDING:
                return False
            item.status = Status.CANCELLED
            item.decided_at = self._clock()
            return True

    def _expire_if_due(self, item: Approval) -> None:
        with item._lock:
            if item.status is Status.PENDING and self._clock() >= item.expires_at:
                item.status = Status.EXPIRED
                item.decided_at = item.expires_at

    # ------------------------------------------------------------------ waiting
    async def wait(self, approval_id: str, timeout: float) -> Status:
        """Wait up to `timeout` seconds for a decision; returns the status then (maybe pending)."""
        deadline = time.monotonic() + timeout
        while True:
            status = self.get(approval_id).status
            if status is not Status.PENDING or time.monotonic() >= deadline:
                return status
            await asyncio.sleep(min(POLL_S, max(0.0, deadline - time.monotonic())))


def ttl_from_env() -> float:
    return float(os.environ.get("GATEWAY_APPROVAL_TTL_S", DEFAULT_TTL_S))
