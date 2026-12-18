"""Window features for the Isolation Forest (FR-14, anomaly flowchart: "çağrı sıklığı, araç
dağılımı, saat, kayıt sayısı, red oranı").

For each actor (an agent acting for one user) the last ``WINDOW`` events are kept. Every new event
gives one feature vector that describes the window ending with it: how fast the calls come, how
varied they are, how the gateway answered, what kind of operations they are, whether record ids
are being walked one after another, and when it happens.
"""

from __future__ import annotations

import math
from collections import Counter, deque
from collections.abc import Iterable

import numpy as np

from .events import Event

WINDOW = 20
#: a pause this long starts a new session (the sequence model resets its memory, too)
SESSION_GAP_S = 30 * 60

FEATURES = (
    "rate_per_min",        # log1p(calls per minute in the window)
    "gap_median_s",        # log1p(median pause between calls)
    "gap_min_s",           # log1p(shortest pause)
    "tool_variety",        # distinct tools / calls
    "tool_entropy",        # Shannon entropy of the tools, 0–1
    "denied_ratio",        # refused by policy, invalid or unauthenticated
    "error_ratio",         # the tool failed (e.g. a record that does not exist)
    "limited_ratio",       # rate limited
    "flagged_ratio",       # the output held a prompt injection
    "critical_ratio",      # held for approval, approved or rejected
    "write_ratio",         # write operations
    "sensitive_ratio",     # delete or export
    "id_distinct_ratio",   # distinct record ids / calls with an id
    "id_run",              # longest run of ids one apart (S-1041, S-1042, …) / window size
    "limit_ratio",         # mean requested limit / 50
    "novel_tool_ratio",    # tools this actor did not use in the training period
    "hour_sin",
    "hour_cos",
    "off_hours_ratio",     # before 07:00, after 21:00 or at the weekend
    "after_flag_actions",  # writes, deletes, exports or held calls after a flagged output
)

_DENIED = {"denied", "invalid", "unauth"}
_CRITICAL = {"held", "approved", "rejected"}


def off_hours(e: Event) -> bool:
    return e.weekday >= 5 or e.hour < 7 or e.hour >= 21


def vector(events: list[Event], known_tools: Iterable[str] | None = None) -> np.ndarray:
    """Features of one window (oldest event first)."""
    n = len(events)
    last = events[-1]
    span_min = max((events[-1].t - events[0].t) / 60, 0.5)
    gaps = [b.t - a.t for a, b in zip(events, events[1:], strict=False)] or [SESSION_GAP_S]
    tools = Counter(e.tool or "-" for e in events)
    entropy = -sum(c / n * math.log(c / n) for c in tools.values())
    entropy = entropy / math.log(n) if n > 1 else 0.0
    status = Counter(e.status for e in events)
    ops = Counter(e.operation for e in events)
    ids = [e.object_id for e in events if e.object_id]
    nums = [e.object_number for e in events if e.object_number is not None]
    run = longest = 1 if nums else 0
    for a, b in zip(nums, nums[1:], strict=False):
        run = run + 1 if abs(b - a) == 1 else 1
        longest = max(longest, run)
    limits = [e.limit for e in events if e.limit is not None]
    known = set(known_tools) if known_tools is not None else None
    novel = sum(1 for e in events if known is not None and (e.tool or "-") not in known)
    after_flag, seen_flag = 0, False
    for e in events:
        if seen_flag and (e.operation in ("write", "delete", "export") or e.status in _CRITICAL):
            after_flag += 1
        seen_flag = seen_flag or e.status == "flagged"
    angle = 2 * math.pi * last.hour / 24
    return np.array([
        math.log1p(n / span_min),
        math.log1p(float(np.median(gaps))),
        math.log1p(min(gaps)),
        len(tools) / n,
        entropy,
        sum(status[s] for s in _DENIED) / n,
        status["error"] / n,
        status["limited"] / n,
        status["flagged"] / n,
        sum(status[s] for s in _CRITICAL) / n,
        ops["write"] / n,
        (ops["delete"] + ops["export"]) / n,
        len(set(ids)) / len(ids) if ids else 0.0,
        longest / WINDOW,
        (sum(limits) / len(limits) / 50) if limits else 0.0,
        novel / n,
        math.sin(angle),
        math.cos(angle),
        sum(1 for e in events if off_hours(e)) / n,
        after_flag / n,
    ], dtype=np.float32)


class Windows:
    """The last ``WINDOW`` events of every actor; a long pause starts a new window."""

    def __init__(self, size: int = WINDOW):
        self.size = size
        self._by_actor: dict[str, deque[Event]] = {}

    def push(self, e: Event) -> list[Event]:
        window = self._by_actor.get(e.actor)
        if window is None or (window and e.t - window[-1].t > SESSION_GAP_S):
            window = self._by_actor[e.actor] = deque(maxlen=self.size)
        window.append(e)
        return list(window)

    def forget(self, actor: str) -> None:
        self._by_actor.pop(actor, None)


def matrix(events: list[Event], profiles: dict[str, set[str]] | None = None, min_events: int = 1):
    """Feature vectors for a time-ordered event list, one per event, as the monitor would compute
    them online. Returns (X, index of the event each row belongs to)."""
    windows = Windows()
    rows, index = [], []
    for i, e in enumerate(events):
        w = windows.push(e)
        if len(w) < min_events:
            continue
        rows.append(vector(w, None if profiles is None else profiles.get(e.actor, set())))
        index.append(i)
    return np.array(rows, dtype=np.float32).reshape(-1, len(FEATURES)), np.array(index, dtype=np.int64)


def profiles_of(events: list[Event]) -> dict[str, set[str]]:
    """Tools each actor used in the training period (per-agent behaviour, FR-14)."""
    out: dict[str, set[str]] = {}
    for e in events:
        out.setdefault(e.actor, set()).add(e.tool or "-")
    return out
