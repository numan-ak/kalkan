"""The anomaly module inside the gateway (FR-15, UC-06; anomaly flowchart, steps 5–8).

The audit log calls ``AnomalyMonitor.observe`` after every row it writes. The monitor scores the
row (``anomaly.scorer``) and, when the combined percentile reaches the alert threshold, raises an
``anomaly`` alert for the administrator with the reasons. Further unusual events of the same actor
within ``COOLDOWN_S`` are added to that alert instead of opening new ones, so one incident is one
alert.

When both models are very sure at once (``high_risk``), the actor is suspended: the gateway
refuses its calls (``agent_suspended``) until an administrator lifts the suspension in the
dashboard. Both, because a false suspension stops someone's work; on the test traffic this
caught most incidents with no false suspension in the validation week (docs/results/anomaly).
The suspension is per actor (agent acting for one user), not for the whole agent, so the same
assistant keeps working for the other people it serves.

Settings (environment):

    GATEWAY_ANOMALY_MODEL      path of the trained bundle (default anomaly/model/kalkan_anomaly.npz)
    GATEWAY_ANOMALY            off: do not load the module
    GATEWAY_ANOMALY_THRESHOLD  alert threshold as a percentile of normal traffic (default 0.998)
    GATEWAY_ANOMALY_SUSPEND    off: alerts only, never suspend
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .events import actor_of, from_row, is_scored
from .model import Bundle
from .scorer import Scorer, reason_line

log = logging.getLogger("anomaly")

DEFAULT_MODEL = "anomaly/model/kalkan_anomaly.npz"
THRESHOLD = 0.998
HIGH_RISK = 0.9995
MAX_ACTORS_SHOWN = 200
COOLDOWN_S = 600


@dataclass
class Suspension:
    actor: str
    agent: str
    user: str | None
    since: float
    alert_id: str
    reasons: list[str]

    def to_dict(self) -> dict:
        return {"actor": self.actor, "agent": self.agent, "user": self.user, "since": self.since,
                "alert_id": self.alert_id, "reasons": self.reasons}


class AnomalyMonitor:
    def __init__(self, bundle: Bundle, alerts, *, threshold: float = THRESHOLD, high_risk: float = HIGH_RISK,
                 suspend: bool = True, operations: dict[str, str] | None = None,
                 model_path: str | None = None, on_suspend=None,
                 clock=time.time):
        self.bundle = bundle
        self.alerts = alerts
        self.threshold = threshold
        self.high_risk = high_risk
        self.suspend_enabled = suspend
        self.operations = operations or {}
        self.model_path = model_path
        self.on_suspend = on_suspend  # writes the suspension to the audit log (D-014)
        self._clock = clock
        self._scorer = Scorer(bundle)
        self._open: dict[str, tuple[float, object]] = {}  # actor -> (last unusual event time, alert)
        self._suspended: dict[str, Suspension] = {}
        self._lock = threading.Lock()
        self.observed = 0
        self.score_ms_total = 0.0
        # the latest score of every actor, for the dashboard's behaviour map; bounded, oldest dropped
        self._latest: dict[str, dict] = {}

    # ------------------------------------------------------------------ scoring
    def observe(self, row: dict) -> None:
        """Called by the audit log after each row; never raises into the gateway's request path."""
        if not is_scored(row):
            return
        try:
            started = time.perf_counter()
            event = from_row(row, self.operations)
            with self._lock:
                score = self._scorer.observe(event)
                self.observed += 1
                self.score_ms_total += (time.perf_counter() - started) * 1000
                self._remember(event, score)
                if score.combined < self.threshold:
                    return
                suspended = self._report(row, event, score)
        except Exception:  # a broken model must not break the audit log
            log.exception("anomaly scoring failed")
            return
        if suspended is not None and self.on_suspend is not None:
            # outside the lock: the audit log calls observe again for the row it writes
            try:
                self.on_suspend(suspended)
            except Exception:
                log.exception("anomaly: could not record the suspension of %s", suspended.actor)

    def _report(self, row: dict, event, score) -> Suspension | None:
        explain = score.explain(self._scorer.normal, event)
        reasons = [reason_line(d) for d in explain]
        details = {"actor": event.actor, "score": round(score.combined, 5),
                   "forest": round(score.p_window, 5), "sequence": round(score.p_sequence, 5),
                   "reasons": reasons, "explain": explain, "audit_id": row.get("id"), "events": 1,
                   "first_at": event.t, "last_at": event.t, "model": self.bundle.meta.get("trained_at")}
        high = min(score.p_window, score.p_sequence) >= self.high_risk
        opened = self._open.get(event.actor)
        if opened and event.t - opened[0] <= COOLDOWN_S:
            alert = opened[1]
            alert.details["events"] = alert.details.get("events", 1) + 1
            alert.details["last_audit_id"] = row.get("id")
            alert.details["last_at"] = event.t
            if score.combined > alert.details.get("score", 0):
                alert.details.update(score=details["score"], forest=details["forest"],
                                     sequence=details["sequence"], reasons=reasons, explain=explain)
            self._open[event.actor] = (event.t, alert)
        else:
            alert = self.alerts.raise_alert(
                "anomaly", agent=event.agent, on_behalf_of=event.user, tool=event.tool,
                request_id=row.get("request_id"), action="reported", details=details)
            self._open[event.actor] = (event.t, alert)
        suspension = None
        if high and self.suspend_enabled and event.actor not in self._suspended:
            suspension = Suspension(event.actor, event.agent, event.user, self._clock(), alert.id, reasons)
            self._suspended[event.actor] = suspension
            alert.action = "suspended"
            log.warning("anomaly: suspended %s (alert %s)", event.actor, alert.id)
        if opened and event.t - opened[0] <= COOLDOWN_S or suspension is not None:
            _save(self.alerts, alert)
        return suspension

    def _remember(self, event, score) -> None:
        last = self._latest.pop(event.actor, None)
        self._latest[event.actor] = {
            "actor": event.actor, "agent": event.agent, "user": event.user, "at": event.t,
            "forest": round(score.p_window, 6), "sequence": round(score.p_sequence, 6),
            "combined": round(score.combined, 6), "unseen": bool(score.unseen),
            "events": (last or {}).get("events", 0) + 1}
        while len(self._latest) > MAX_ACTORS_SHOWN:
            self._latest.pop(next(iter(self._latest)))

    def actors(self) -> list[dict]:
        """Every actor's latest score, most recent first: where each agent and person stands now."""
        with self._lock:
            out = [dict(a, suspended=k in self._suspended) for k, a in self._latest.items()]
        return sorted(out, key=lambda a: a["at"], reverse=True)

    # ------------------------------------------------------------------ suspensions
    def is_suspended(self, agent: str, user: str | None) -> bool:
        return actor_of(agent, user) in self._suspended

    def suspensions(self) -> list[dict]:
        with self._lock:
            return [s.to_dict() for s in self._suspended.values()]

    def restore(self, rows: list[dict]) -> int:
        """Suspensions that were in force when the gateway stopped (D-014). ``rows`` are the audit
        log's ``actor_suspended`` and ``suspension_lifted`` rows, oldest first; the last one per actor
        wins. Without this a restart would quietly let a suspended actor work again."""
        state: dict[str, dict | None] = {}
        for row in rows:
            actor = actor_of(row["agent"], row.get("on_behalf_of"))
            state[actor] = row if row.get("outcome") == "actor_suspended" else None
        with self._lock:
            for actor, row in state.items():
                if row is None or actor in self._suspended:
                    continue
                params = row.get("params") or {}
                since = _epoch(row.get("ts"))
                self._suspended[actor] = Suspension(actor, row["agent"], row.get("on_behalf_of"), since,
                                                    str(params.get("alert_id", "")),
                                                    list(params.get("reasons") or []))
            return len(self._suspended)

    def lift(self, actor: str) -> Suspension | None:
        with self._lock:
            self._open.pop(actor, None)
            lifted = self._suspended.pop(actor, None)
            if lifted is not None:
                self._scorer.forget(actor)
            return lifted

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        meta = self.bundle.meta
        return {"enabled": True, "threshold": self.threshold, "high_risk": self.high_risk,
                "suspend": self.suspend_enabled, "model": {
                    **{k: meta.get(k) for k in ("trained_at", "train_period", "val_period", "train_events",
                                                "val_events")},
                    "actors": meta.get("actors") or len(self.bundle.profiles)},
                "observed": self.observed,
                "mean_ms_per_event": round(self.score_ms_total / self.observed, 3) if self.observed else None,
                "suspended": self.suspensions(), "actors": self.actors()}

    def reload(self) -> dict:
        """Activate a newly trained model (UC-09): state starts fresh, suspensions stay."""
        if not self.model_path:
            raise RuntimeError("no model path")
        bundle = Bundle.load(self.model_path)
        with self._lock:
            self.bundle = bundle
            self._scorer = Scorer(bundle)
            self._open.clear()
            self._latest.clear()
        return self.status()


def _save(alerts, alert) -> None:
    """Write an alert that changed after it was raised (the alert log may be a plain list in tests)."""
    update = getattr(alerts, "update", None)
    if update is not None:
        update(alert)


def _epoch(ts: str | None) -> float:
    try:
        return datetime.fromisoformat(ts).timestamp() if ts else time.time()
    except ValueError:
        return time.time()


def monitor_from_env(alerts, operations: dict[str, str] | None = None) -> AnomalyMonitor | None:
    if os.environ.get("GATEWAY_ANOMALY", "on").lower() == "off":
        return None
    path = Path(os.environ.get("GATEWAY_ANOMALY_MODEL", DEFAULT_MODEL))
    if not path.is_file():
        log.warning("anomaly: no model at %s, module off (python -m anomaly.train)", path)
        return None
    return AnomalyMonitor(Bundle.load(path), alerts,
                          threshold=float(os.environ.get("GATEWAY_ANOMALY_THRESHOLD", THRESHOLD)),
                          suspend=os.environ.get("GATEWAY_ANOMALY_SUSPEND", "on").lower() != "off",
                          operations=operations, model_path=str(path))
