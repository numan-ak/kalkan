"""Limits found missing by the penetration test (D-017): request size, nesting depth, a published API
description, connector timeouts and isolation, and time filters that are not times."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from connectors.base import Connector, ToolSpec
from connectors.erp_mock import MockERPConnector
from gateway.admin import AdminCredentials
from gateway.limits import Bulkheads, ConnectorBusy, ConnectorTimeout
from gateway.router import ToolRouter
from gateway.server import create_app

ADMIN = {"Authorization": "Bearer " + "x" * 40}


class Slow(Connector):
    prefix = "slow"

    def __init__(self, seconds: float):
        self.seconds = seconds
        self.release = threading.Event()

    def tools(self):
        return [ToolSpec("slow.get", "waits", {"type": "object", "properties": {}}, "read", "record")]

    def call(self, tool, arguments):
        self.release.wait(self.seconds)
        return {"ok": True}


def test_a_connector_that_hangs_times_out_and_then_is_refused_at_once():
    slow = Slow(5)
    bulk = Bulkheads(timeout_s=0.2, workers=2)
    for _ in range(2):
        with pytest.raises(ConnectorTimeout):
            bulk.call(slow, "slow.get", {})
    started = time.perf_counter()
    with pytest.raises(ConnectorBusy):  # both slots still held by calls that have not ended
        bulk.call(slow, "slow.get", {})
    assert time.perf_counter() - started < 0.05
    assert bulk.busy() == {"slow": 2}
    slow.release.set()
    time.sleep(0.1)
    assert bulk.call(slow, "slow.get", {}) == {"ok": True} and bulk.busy() == {"slow": 0}


def test_one_hanging_system_does_not_slow_another():
    slow, erp = Slow(5), MockERPConnector()
    bulk = Bulkheads(timeout_s=0.2, workers=2)
    for _ in range(2):
        with pytest.raises(ConnectorTimeout):
            bulk.call(slow, "slow.get", {})
    started = time.perf_counter()
    assert bulk.call(erp, "erp.get_stock", {"sku": "P-200"})
    assert time.perf_counter() - started < 0.1
    slow.release.set()


@pytest.fixture
def gw(audit, verifier, policy, limiter):
    app = create_app(
        router=ToolRouter([MockERPConnector()]),
        audit=audit,
        verifier=verifier,
        policy=policy,
        limiter=limiter,
        admin=AdminCredentials.from_token("numan", "x" * 40),
        screener=None,
        max_body_bytes=4096,
    )
    return TestClient(app)


def test_a_body_over_the_limit_is_refused_before_it_is_read(gw, token):
    big = '{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":"' + "A" * 5000 + '"}}'
    r = gw.post(
        "/mcp", content=big, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    )
    assert r.status_code == 413 and r.json() == {"error": "body_too_large"}
    chunked = gw.post(
        "/mcp",
        content=iter([big[:2000].encode(), big[2000:].encode()]),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    assert chunked.status_code == 413
    assert gw.post("/mcp", content=b"{}", headers={"Content-Length": "abc"}).status_code == 400


def test_deep_json_is_a_parse_error_not_a_crash(audit, verifier, policy, limiter, token):
    app = create_app(
        router=ToolRouter([MockERPConnector()]),
        audit=audit,
        verifier=verifier,
        policy=policy,
        limiter=limiter,
        admin=AdminCredentials.from_token("numan", "x" * 40),
        screener=None,
    )
    c = TestClient(app, raise_server_exceptions=False)
    deep = '{"jsonrpc":"2.0","id":1,"method":"ping","params":' + '{"a":' * 50_000 + "1" + "}" * 50_000 + "}"
    r = c.post(
        "/mcp", content=deep, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    )
    assert r.status_code == 400 and r.json()["error"]["code"] == -32700
    admin = c.post(
        "/api/v1/policies/preview",
        content='{"source":' + "[" * 50_000 + "]" * 50_000 + "}",
        headers={**ADMIN, "Content-Type": "application/json"},
    )
    assert admin.status_code == 400


def test_the_api_description_is_not_published(gw):
    assert [gw.get(p).status_code for p in ("/openapi.json", "/docs", "/redoc")] == [404, 404, 404]


def test_audit_time_filters_take_any_zone_and_refuse_what_is_not_a_time(gw, token):
    gw.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "erp.get_stock", "arguments": {"sku": "P-200"}},
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    now_utc = gw.get("/api/v1/audit-logs", headers=ADMIN).json()["records"][0]["ts"]
    hour = now_utc[:13]
    # the same instant written in Istanbul time (UTC+3) must find the same row
    local = f"{int(hour[11:13]) + 3:02d}" if int(hour[11:13]) < 21 else None
    if local:
        since = f"{hour[:11]}{local}:00:00+03:00"
        assert gw.get("/api/v1/audit-logs", params={"from": since}, headers=ADMIN).json()["records"]
    assert gw.get("/api/v1/audit-logs", params={"from": "' OR ''='"}, headers=ADMIN).status_code == 422
    assert gw.get("/api/v1/audit-logs", params={"to": "yesterday"}, headers=ADMIN).status_code == 422


def test_no_call_runs_while_the_audit_log_cannot_be_written(gw, token, audit):
    real = audit.db._execute
    audit.db._execute = lambda sql, args: (_ for _ in ()).throw(RuntimeError("down"))
    try:
        r = gw.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "erp.get_stock", "arguments": {"sku": "P-200"}},
            },
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        audit.db._execute = real
    assert r.status_code == 503 and r.json()["error"]["data"]["reason"] == "audit_unavailable"


def test_every_response_carries_the_browser_hardening(gw):
    """ZAP baseline (D-017): nosniff and CORP on every response, strict CSP and isolation on the page."""
    health = gw.get("/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["cross-origin-resource-policy"] == "same-origin"
    page = gw.get("/dashboard/")
    if page.status_code == 200:  # the built dashboard is in the repository
        assert "unsafe-inline" not in page.headers["content-security-policy"]
        assert page.headers["cross-origin-opener-policy"] == "same-origin"
        assert page.headers["cross-origin-embedder-policy"] == "require-corp"
