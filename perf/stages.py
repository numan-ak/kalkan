"""Where the time of one tool call goes inside the gateway (NFR-01): each stage of the pipeline run
on its own, in this process, many times. The HTTP round trip and uvicorn are measured by the load
phases; these are the gateway's own steps.
"""

from __future__ import annotations

import statistics
import tempfile
import time
from pathlib import Path

from anomaly.model import Bundle
from anomaly.monitor import AnomalyMonitor
from connectors.erp_mock import MockERPConnector
from gateway.alerts import AlertLog
from gateway.audit import AuditLog, AuditRecord
from gateway.auth import TokenVerifier
from gateway.masking import mask
from gateway.policy import PolicyEngine
from gateway.ratelimit import RateLimiter
from gateway.router import ToolRouter
from connectors.base import validate_arguments
from gateway.tokens import TokenIssuer, generate_key_pair
from pentest.harness import MODEL, ROOT

N = 2000


def _time(fn, n: int = N) -> dict:
    for _ in range(min(200, n)):  # warm-up
        fn()
    samples = []
    for _ in range(n):
        started = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - started) * 1000)
    samples.sort()
    return {
        "mean_ms": round(statistics.fmean(samples), 4),
        "p50_ms": round(samples[len(samples) // 2], 4),
        "p95_ms": round(samples[int(len(samples) * 0.95)], 4),
        "n": n,
    }


def run(database_url: str | None = None) -> dict:
    private, public = generate_key_pair()
    token = TokenIssuer(private).issue("agent:stage", "user:ayse.demir", "sales-agent", 3600)
    verifier = TokenVerifier(public)
    identity = verifier.verify(token)
    policy = PolicyEngine.from_toml((ROOT / "config" / "policies.toml").read_text(encoding="utf-8"))
    erp = MockERPConnector()
    router = ToolRouter([erp])
    _, spec = router.resolve("erp.get_order")
    args = {"order_id": "S-1042"}
    limiter = RateLimiter()
    tmp = tempfile.TemporaryDirectory(prefix="perf-")
    audit = AuditLog(database_url or str(Path(tmp.name) / "stages.db"))

    def record() -> AuditRecord:
        return AuditRecord(
            agent="agent:stage",
            on_behalf_of="user:ayse.demir",
            tool="erp.get_order",
            params=args,
            decision="allow",
            outcome="ok",
            latency_ms=1.0,
        )

    out = {
        "1 verify token (EdDSA signature)": _time(lambda: verifier.verify(token)),
        "2 policy decision": _time(lambda: policy.decide(identity, spec, args)),
        "3 argument schema": _time(lambda: validate_arguments(spec, args)),
        "4 rate limiter": _time(lambda: limiter.acquire("agent:stage", 1e9, 10**9)),
        "5 connector (mock ERP)": _time(lambda: erp.call("erp.get_order", args)),
        "6 masking of the parameters": _time(lambda: mask(args)),
        "7 audit check before the call": _time(audit.writable),
        "8 audit write": _time(lambda: audit.append(record()), 1000),
    }
    if MODEL.is_file():
        monitor = AnomalyMonitor(Bundle.load(MODEL), AlertLog())
        monitor.suspend_enabled = False
        audit.add_listener(monitor.observe)
        out["9 audit write + anomaly scoring"] = _time(lambda: audit.append(record()), 1000)
    audit.close()
    tmp.cleanup()
    return out
