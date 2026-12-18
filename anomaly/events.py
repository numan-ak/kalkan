"""Turn audit-log rows into the events the anomaly models read (FR-14).

The models never see raw parameters. From each row they take who acted (agent and user), which
tool was called, how the gateway answered (a coarse status), when, and two facts about the
arguments: the id of the record asked for (to notice one record after another being walked
through) and the number of records requested (``limit``). Parameters are already masked when the
row is written (``gateway.masking``), and none of these fields is personal data.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime

#: Turkey keeps UTC+3 all year (no daylight saving since 2016); the hour of day is read in local time
#: because "working hours" are local. Set GATEWAY_ANOMALY_UTC_OFFSET for another site.
DEFAULT_UTC_OFFSET_H = 3.0

STATUSES = ("ok", "flagged", "error", "denied", "invalid", "limited", "held", "approved", "rejected",
            "unauth")

#: ``gateway.auth.AuthError`` reasons
_AUTH_FAILURES = frozenset({"invalid_claims", "invalid_scheme", "invalid_signature", "lifetime_too_long",
                            "malformed_token", "missing_token", "token_expired", "token_revoked",
                            "unsupported_algorithm"})
_ID_KEYS = re.compile(r"(_id|^sku)$")
_NUMBER = re.compile(r"(\d+)$")


def status_of(decision: str, outcome: str, detector: str | None = None) -> str:
    """A coarse status for the row, from the decision and outcome the gateway recorded."""
    outcome = outcome or ""
    if decision == "deny":
        if outcome == "rate_limited":
            return "limited"
        if outcome in ("invalid_params", "unknown_tool"):
            return "invalid"
        if outcome in _AUTH_FAILURES:
            return "unauth"
        return "denied"
    if decision == "critical":
        return "held" if outcome.startswith("pending") else "denied"
    if decision in ("rejected", "expired", "cancelled"):
        return "rejected"
    # allow, or approved: the call ran
    if outcome in ("sanitized", "blocked") or (detector or "").startswith("flagged"):
        return "flagged"
    if outcome == "ok":
        return "approved" if decision == "approved" else "ok"
    return "error"


def operation_of(tool: str | None, operations: dict[str, str] | None = None) -> str:
    """The tool's operation (read, write, delete, export) from the router's specs, or from its name."""
    if not tool:
        return "none"
    if operations and tool in operations:
        return operations[tool]
    verb = tool.split(".", 1)[-1].split("_", 1)[0]
    if verb in ("get", "list", "query", "read", "search"):
        return "read"
    if verb in ("delete", "export"):
        return verb
    return "write"


@dataclass(frozen=True)
class Event:
    t: float  # Unix time
    actor: str  # agent + user: the same agent acting for two people is two behaviours
    agent: str
    user: str | None
    tool: str | None
    status: str
    operation: str
    object_id: str | None
    limit: int | None
    hour: float  # local hour of day, 0–24
    weekday: int  # 0 = Monday

    @property
    def key(self) -> str:
        """The event's symbol for the sequence model: tool and status."""
        return f"{self.tool or '-'}:{self.status}"

    @property
    def object_number(self) -> int | None:
        """Trailing number of the record id (S-1042 → 1042), to spot ids walked one after another."""
        if not self.object_id:
            return None
        m = _NUMBER.search(self.object_id)
        return int(m.group(1)) if m else None


def is_scored(row: dict) -> bool:
    """Rows the models learn from and score: calls made by an authenticated agent. Failed log-ins
    have no identity (the rate limit and alerts on them are separate), administrators' own actions
    (approvals, lifted suspensions) are people, not agents, and a suspension and the refusals of a
    suspended actor are the gateway's answer, not new behaviour."""
    agent = row.get("agent") or ""
    return bool(agent) and agent != "unauthenticated" and not agent.startswith("admin:") \
        and row.get("outcome") not in GATEWAY_OUTCOMES


#: rows the gateway writes about an actor rather than for it (D-014)
GATEWAY_OUTCOMES = ("actor_suspended", "agent_suspended", "suspension_lifted")


def actor_of(agent: str, user: str | None) -> str:
    return f"{agent}|{user or '-'}"


def from_row(row: dict, operations: dict[str, str] | None = None,
             utc_offset_h: float = DEFAULT_UTC_OFFSET_H) -> Event:
    """One audit-log row (``AuditLog.query`` / ``recent`` or a JSON line) → an event."""
    ts = row["ts"]
    when = datetime.fromisoformat(ts) if isinstance(ts, str) else ts
    t = when.timestamp()
    local = t + utc_offset_h * 3600
    hour = (local % 86400) / 3600
    weekday = int((local // 86400 + 3) % 7)  # 1970-01-01 was a Thursday
    params = row.get("params") or {}
    if isinstance(params, str):
        try:
            params = json.loads(params)
        except ValueError:
            params = {}
    object_id = None
    for key, value in params.items():
        if isinstance(value, str) and _ID_KEYS.search(key):
            object_id = value
            break
    limit = params.get("limit")
    limit = limit if isinstance(limit, int) and not isinstance(limit, bool) else None
    tool = row.get("tool")
    return Event(t=t, actor=actor_of(row["agent"], row.get("on_behalf_of")), agent=row["agent"],
                 user=row.get("on_behalf_of"), tool=tool,
                 status=status_of(row.get("decision", ""), row.get("outcome", ""), row.get("detector")),
                 operation=operation_of(tool, operations), object_id=object_id, limit=limit,
                 hour=hour, weekday=weekday)
