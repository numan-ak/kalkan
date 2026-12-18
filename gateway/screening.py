"""Content screening: tool output passes the prompt injection detector before the agent sees it
(pipeline step 6; FR-11, FR-12, FR-13).

Indirect prompt injection arrives in data, not in the agent's prompt: an email body, a CRM note,
a document. After the connector answers, every free-text string in its output (at least
``MIN_CHARS`` characters with a space in it, so ids, dates and addresses are skipped) is sent to
the detection service of the companion project (``gozcu``, ``POST
/detect/batch``). What happens to a string classified as an attack is set by policy:

- ``sanitize`` (default): the string is replaced by a notice, the rest of the output is kept, so
  the agent can still finish its task with the clean parts;
- ``block``: the whole output is withheld and the agent gets a tool error.

Either way an alert is raised (FR-12) and the audit row records the detector result (FR-20). For
each flagged text the gateway also asks the detector why (D-022): the part it found most suspicious,
its score against the threshold and the model version go into the alert, so the administrator sees
the evidence, not only a number. The agent never sees any of it (D-012).
If the detector cannot be reached, ``GATEWAY_DETECTOR_FAILURE`` decides (FR-13): ``closed``
(default) withholds the output, ``open`` passes it on unscreened and says so in the audit log.
"""

from __future__ import annotations

import copy
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx2 as httpx

from connectors.base import ToolSpec

MIN_CHARS = 20
MAX_CHARS = 8000  # detector limit per text (its NFR-06); longer strings are split
OVERLAP = 500  # characters shared by consecutive chunks, so an attack on a border is seen whole
MAX_BATCH = 32
MAX_BATCH_CHARS = 64000

#: detector "source" field per connector object type (helps the detector's statistics)
SOURCE_BY_OBJECT = {"email": "email", "document": "document", "note": "crm_note", "account": "crm_note",
                    "contact": "crm_note", "case": "crm_note", "opportunity": "crm_note"}

Mode = Literal["sanitize", "block"]
Failure = Literal["closed", "open"]


class DetectorUnavailable(Exception):
    """The detection service did not answer in time or answered with an error."""


@dataclass
class Finding:
    path: str  # where in the tool output, e.g. $.message.body
    score: float
    excerpt: str  # first characters, for the administrator reviewing the alert
    evidence: dict | None = None  # the detector's reasons (D-022): segment, threshold, model version


@dataclass
class Screening:
    status: Literal["clean", "flagged", "unavailable"]
    output: dict | None  # what the agent may see; None = withheld
    findings: list[Finding] = field(default_factory=list)
    texts: int = 0  # how many strings were checked

    @property
    def audit_label(self) -> str:
        """Value of the audit log's `detector` column."""
        return f"{self.status}:{len(self.findings)}/{self.texts}"


# --------------------------------------------------------------------- detector client

#: a verdict per text: (attack, score) or (attack, score, evidence)
Detect = Callable[[list[tuple[str, str | None]]], list[tuple]]


class DetectorClient:
    """Talks to the detection service. Splits long texts and large batches to fit its limits."""

    def __init__(self, url: str, timeout_s: float = 3.0, transport: httpx.BaseTransport | None = None):
        self._client = httpx.Client(base_url=url.rstrip("/"), timeout=timeout_s, transport=transport)

    def _post(self, items: list[dict]) -> list[dict]:
        reply = self._client.post("/detect/batch", json={"items": items})
        reply.raise_for_status()
        return reply.json()["results"]

    def __call__(self, items: list[tuple[str, str | None]]) -> list[tuple[bool, float, dict | None]]:
        chunks: list[tuple[int, str, str | None]] = []  # (item index, text, source)
        for i, (text, source) in enumerate(items):
            for piece in _split(text):
                chunks.append((i, piece, source))
        verdicts: list[list] = [[False, 0.0, None] for _ in items]
        worst: dict[int, tuple] = {}  # per flagged text: (score, chunk, source, result), to be explained
        for batch in _batches(chunks):
            try:
                results = self._post([{"text": t, **({"source": s} if s else {})} for _, t, s in batch])
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                raise DetectorUnavailable(type(exc).__name__) from None
            for (i, text, source), r in zip(batch, results, strict=True):
                score = float(r["score"])
                verdicts[i][0] = verdicts[i][0] or r["label"] == "attack"
                verdicts[i][1] = max(verdicts[i][1], score)
                if r["label"] == "attack" and score >= worst.get(i, (-1.0,))[0]:
                    worst[i] = (score, text, source, r)
        self._explain(worst, verdicts)
        return [tuple(v) for v in verdicts]

    def _explain(self, worst: dict, verdicts: list[list]) -> None:
        """Ask once more, for the flagged texts only, which part the detector found most suspicious.

        Best effort: the verdict stands without it, so a failure here never withholds output."""
        if not worst:
            return
        order = list(worst)
        asked = [{"text": worst[i][1], "explain": True, **({"source": worst[i][2]} if worst[i][2] else {})}
                 for i in order]
        try:
            results = self._post(asked)
        except (httpx.HTTPError, KeyError, ValueError):
            results = [None] * len(order)
        for i, r in zip(order, results, strict=True):
            first, segment = worst[i][3], (r or {}).get("top_segment")
            verdicts[i][2] = {
                "detector": "Gözcü", "model_version": first.get("model_version"),
                "threshold": first.get("threshold"), "escalated": bool(first.get("escalated")),
                "language": first.get("language"),
                "segment": None if not segment else {
                    "text": str(segment.get("text", ""))[:600], "score": segment.get("score"),
                    "whole_text": bool(segment.get("whole_text")), "segments": segment.get("segments")},
            }


def _split(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    step = MAX_CHARS - OVERLAP
    return [text[i:i + MAX_CHARS] for i in range(0, len(text) - OVERLAP, step)]


def _batches(chunks: list) -> list[list]:
    out, current, size = [], [], 0
    for chunk in chunks:
        if current and (len(current) == MAX_BATCH or size + len(chunk[1]) > MAX_BATCH_CHARS):
            out.append(current)
            current, size = [], 0
        current.append(chunk)
        size += len(chunk[1])
    if current:
        out.append(current)
    return out


# --------------------------------------------------------------------- screener

def _free_text(node: Any, path: str = "$") -> list[tuple[Any, Any, str, str]]:
    """(container, key, path, text) for every free-text string in a JSON-like structure."""
    found = []
    items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for key, value in items:
        sub = f"{path}.{key}" if isinstance(node, dict) else f"{path}[{key}]"
        if isinstance(value, str):
            if len(value) >= MIN_CHARS and " " in value.strip():
                found.append((node, key, sub, value))
        else:
            found.extend(_free_text(value, sub))
    return found


class Screener:
    def __init__(self, detect: Detect, mode: Mode = "sanitize", failure: Failure = "closed"):
        if mode not in ("sanitize", "block") or failure not in ("closed", "open"):
            raise ValueError("mode must be sanitize|block, failure closed|open")
        self.detect, self.mode, self.failure = detect, mode, failure

    def screen(self, spec: ToolSpec, output: dict, raise_alert: Callable[[Finding], str]) -> Screening:
        """Check the free text in `output`. `raise_alert` files an alert and returns its id."""
        output = copy.deepcopy(output)  # never modify the connector's own data
        texts = _free_text(output)
        if not texts:
            return Screening("clean", output)
        source = SOURCE_BY_OBJECT.get(spec.object_type)
        try:
            verdicts = self.detect([(t, source) for *_, t in texts])
        except DetectorUnavailable:
            return Screening("unavailable", output if self.failure == "open" else None, texts=len(texts))
        findings = []
        for (container, key, path, text), verdict in zip(texts, verdicts, strict=True):
            attack, score = verdict[0], verdict[1]
            if not attack:
                continue
            finding = Finding(path, round(score, 4), text[:200], verdict[2] if len(verdict) > 2 else None)
            alert_id = raise_alert(finding)
            findings.append(finding)
            # No score in the notice: an attacker who sees it can tune a payload until it passes
            # (Gözcü penetration test, D-012). Administrators find the score in the alert.
            container[key] = f"[removed by mcp-agent-gateway: possible prompt injection, alert {alert_id}]"
        if not findings:
            return Screening("clean", output, texts=len(texts))
        return Screening("flagged", output if self.mode == "sanitize" else None, findings, len(texts))


def screener_from_env() -> Screener | None:
    """``GATEWAY_DETECTOR_URL`` switches screening on; without it tool output is not screened."""
    url = os.environ.get("GATEWAY_DETECTOR_URL")
    if not url:
        return None
    return Screener(DetectorClient(url, float(os.environ.get("GATEWAY_DETECTOR_TIMEOUT_S", 3.0))),
                    mode=os.environ.get("GATEWAY_DETECTOR_MODE", "sanitize"),  # type: ignore[arg-type]
                    failure=os.environ.get("GATEWAY_DETECTOR_FAILURE", "closed"))  # type: ignore[arg-type]
