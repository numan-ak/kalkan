"""Online scoring of audit events with both models (anomaly flowchart, steps 1–4).

``Scorer.observe(event)`` is called once per audit row, in time order. It updates the actor's
window and the actor's LSTM state and returns a ``Score``:

* ``forest``   Isolation Forest score of the window ending with this event;
* ``sequence`` the mean surprisal of the actor's last ``SMOOTH`` events: one odd call in a normal
  session is common (a mistyped argument), a run of them is not;
* each turned into a percentile of the same score on normal validation traffic, so the two
  become comparable ("this is more unusual than 99.8 % of normal windows");
* ``combined`` = the mean of the two percentiles, or 1 when a window feature left the training range:
  an alarm needs both models to find the event unusual, which halved the false alerts of "either
  model alone" at the same detection rate (D-014); a value never seen in training is enough alone;
* ``reasons``: why, in words an administrator can check against the audit log.

The same class runs in the gateway (``anomaly.monitor``) and in the evaluation, so the numbers in
the report are the numbers of the running system.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from .events import Event
from .features import FEATURES, SESSION_GAP_S, Windows, vector
from .model import Bundle, continuous

SMOOTH = 3
#: the forest judges windows of at least this many events; the first call of a session says little
#: about rates and mixes, and the sequence model already scores it
MIN_EVENTS = 3


#: margin outside the training range before a feature counts as "never seen" (see ``range_guard``)
GUARD_MARGIN = 0.1
GUARD_FLOOR = 0.05
GUARD_SKIP = ("hour_sin", "hour_cos")


@dataclass
class Score:
    forest: float
    sequence: float
    p_forest: float
    p_sequence: float
    surprisal: float
    expected: list[tuple[str, float]] = field(default_factory=list)
    features: dict[str, float] = field(default_factory=dict)
    unseen: list[tuple[str, float, float, float]] = field(default_factory=list)  # name, value, min, max

    @property
    def p_window(self) -> float:
        """The window's percentile: the forest's, or 1 when a feature left the training range."""
        return 1.0 if self.unseen else self.p_forest

    @property
    def combined(self) -> float:
        return 1.0 if self.unseen else (self.p_forest + self.p_sequence) / 2

    def explain(self, normal: dict[str, tuple[float, float]], event: Event, top: int = 3) -> list[dict]:
        """Why the event looks unusual, as data the dashboard can put into words in either language.

        Each item has a ``kind``: ``unseen`` (a feature outside everything training showed), ``call``
        (the sequence model did not expect this call; with the calls it did expect) or ``feature``
        (a feature at least three standard deviations from normal traffic). Values are in the
        units a person reads: calls per minute and seconds, not the log scale the forest sees.
        """
        out: list[dict] = [{"kind": "unseen", "feature": name, "value": shown(name, value),
                            "min": shown(name, lo), "max": shown(name, hi)}
                           for name, value, lo, hi in self.unseen[:top]]
        if self.p_sequence >= self.p_forest or self.p_sequence > 0.99:
            out.append({"kind": "call", "call": event.key, "p": round(math.exp(-self.surprisal), 4),
                        "expected": [[k, round(p, 3)] for k, p in self.expected]})
        deviations = []
        named = {d["feature"] for d in out if d["kind"] == "unseen"}
        for name, value in self.features.items():
            mean, std = normal.get(name, (0.0, 1.0))
            z = (value - mean) / (std or 1e-6)
            if abs(z) >= 3 and name not in GUARD_SKIP and name not in named:
                deviations.append((abs(z), name, value, mean))
        for z, name, value, mean in sorted(deviations, reverse=True)[:top]:
            out.append({"kind": "feature", "feature": name, "value": shown(name, value),
                        "normal": shown(name, mean), "z": round(z, 1)})
        return out

    def reasons(self, normal: dict[str, tuple[float, float]], event: Event, top: int = 3) -> list[str]:
        """The same explanation as short English lines, for the log and the alert details."""
        return [reason_line(d) for d in self.explain(normal, event, top)]


#: features the forest sees on a log scale (log1p); shown to people in their own units
LOG_SCALED = ("rate_per_min", "gap_median_s", "gap_min_s")


def shown(name: str, value: float) -> float:
    """A feature value in the unit a person reads it in."""
    return round(math.expm1(value) if name in LOG_SCALED else value, 3)


def reason_line(d: dict) -> str:
    if d["kind"] == "unseen":
        return (f"{d['feature']} {d['value']:.2f} never seen in training "
                f"(range {d['min']:.2f} to {d['max']:.2f})")
    if d["kind"] == "call":
        likely = ", ".join(f"{k} ({p:.0%})" for k, p in d["expected"]) or "-"
        return f"unexpected call {d['call']} (p={d['p']:.3f}); expected {likely}"
    return f"{d['feature']} {d['value']:.2f} (normal {d['normal']:.2f})"


class _ActorState:
    __slots__ = ("actor", "h", "c", "logp", "last_t", "recent")

    def __init__(self, bundle: Bundle, actor: str):
        self.actor = bundle.sequence.actor(actor)
        self.h, self.c, self.logp = bundle.sequence.initial(self.actor)
        self.last_t: float | None = None
        self.recent: deque[float] = deque(maxlen=SMOOTH)


class Scorer:
    def __init__(self, bundle: Bundle):
        self.bundle = bundle
        self.windows = Windows()
        self._state: dict[str, _ActorState] = {}
        self._profiles = {k: set(v) for k, v in bundle.profiles.items()}
        agents: dict[str, set[str]] = {}
        for actor, tools in self._profiles.items():
            agents.setdefault(actor.split("|", 1)[0], set()).update(tools)
        self._agent_profiles = agents
        self.normal = {k: tuple(v) for k, v in bundle.meta.get("feature_normal", {}).items()}
        ranges = bundle.meta.get("feature_range", {})
        self._guard = []
        for i, name in enumerate(FEATURES):
            if name in ranges and name not in GUARD_SKIP:
                lo, hi = ranges[name]
                margin = GUARD_MARGIN * (hi - lo) + GUARD_FLOOR
                self._guard.append((i, name, lo, hi, lo - margin, hi + margin))

    def range_guard(self, x: np.ndarray) -> list[tuple[str, float, float, float]]:
        """Features outside what training ever showed. An Isolation Forest cannot split on a feature
        that was constant in training (no rate-limited call, no walked ids), so such a window looks
        ordinary to it however extreme the value; this check covers that blind spot (D-014)."""
        return [(name, float(x[i]), lo, hi) for i, name, lo, hi, low, high in self._guard
                if x[i] < low or x[i] > high]

    def forget(self, actor: str) -> None:
        """Start the actor afresh: an administrator reviewed it and lifted its suspension, so the
        calls that led to it must not suspend it again on its next ordinary call."""
        self.windows.forget(actor)
        self._state.pop(actor, None)

    def known_tools(self, e: Event) -> set[str]:
        """Tools the actor used in training; for a new user of a known agent, the agent's tools."""
        return self._profiles.get(e.actor) or self._agent_profiles.get(e.agent, set())

    def observe(self, e: Event) -> Score:
        b = self.bundle
        window = self.windows.push(e)
        x = vector(window, self.known_tools(e))
        short = len(window) < MIN_EVENTS
        f_score = 0.0 if short else b.forest.score(x)

        st = self._state.get(e.actor)
        gap = None if st is None or st.last_t is None else e.t - st.last_t
        if st is None or (gap is not None and gap > SESSION_GAP_S):
            st = self._state[e.actor] = _ActorState(b, e.actor)
            gap = None
        symbol = b.sequence.symbol(e.key)
        surprisal = float(-st.logp[symbol])
        expected = b.sequence.top(st.logp)
        st.recent.append(surprisal)
        st.h, st.c, st.logp = b.sequence.step(st.h, st.c, symbol, st.actor, continuous(e, gap))
        st.last_t = e.t
        s_score = float(np.mean(st.recent))
        return Score(f_score, s_score, b.cal_if(f_score), b.cal_seq(s_score), surprisal, expected,
                     dict(zip(FEATURES, (float(v) for v in x), strict=True)),
                     [] if short else self.range_guard(x))
