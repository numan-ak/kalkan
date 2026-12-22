"""The hosted demo mode (D-023): off unless asked for, read-only tokens, CORS only for the site."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gateway.server import create_app

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://numan-ak.github.io"
HDR = {"Accept": "application/json, text/event-stream"}


@pytest.fixture
def live(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no keys/ here: the gateway makes its own pair
    monkeypatch.setenv("GATEWAY_LIVE_DEMO", "on")
    monkeypatch.setenv("GATEWAY_AUDIT_DB", str(tmp_path / "audit.db"))
    monkeypatch.setenv("GATEWAY_POLICY_FILE", str(ROOT / "config" / "policies.toml"))
    monkeypatch.delenv("GATEWAY_DETECTOR_URL", raising=False)
    monkeypatch.delenv("GATEWAY_DATABASE_URL", raising=False)
    return TestClient(create_app())


def rpc(client, method, params=None, token=None, origin=None, i=1):
    headers = dict(HDR)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if origin:
        headers["Origin"] = origin
    body = {"jsonrpc": "2.0", "id": i, "method": method, **({"params": params} if params else {})}
    return client.post("/mcp", json=body, headers=headers)


def test_off_by_default(monkeypatch, tmp_path, keys):
    monkeypatch.delenv("GATEWAY_LIVE_DEMO", raising=False)
    monkeypatch.setenv("GATEWAY_JWT_PUBLIC_KEY", keys[1])
    monkeypatch.setenv("GATEWAY_AUDIT_DB", str(tmp_path / "audit.db"))
    client = TestClient(create_app())
    assert client.post("/demo/token").status_code in (404, 405)
    preflight = {"Origin": SITE, "Access-Control-Request-Method": "POST"}
    assert client.options("/mcp", headers=preflight).status_code != 204


def test_visitor_token_reads_its_own_message(live):
    token = live.post("/demo/token").json()["token"]
    tools = {t["name"] for t in rpc(live, "tools/list", token=token, origin=SITE).json()["result"]["tools"]}
    assert "demo.read_mail" in tools and "erp.get_order" in tools
    forbidden = ("erp.cancel_order", "erp.export_orders")
    assert not any(t.startswith(("mail.", "sf.")) or t in forbidden for t in tools)
    call = {"name": "demo.read_mail", "arguments": {"body": "Merhaba, siparişim ne durumda?"}}
    reply = rpc(live, "tools/call", call, token=token, origin=SITE)
    assert reply.headers["access-control-allow-origin"] == SITE
    assert "siparişim" in reply.text


def test_visitor_cannot_write_or_export(live):
    token = live.post("/demo/token").json()["token"]
    for name, args in (("erp.cancel_order", {"order_id": "S-1042"}), ("erp.export_orders", {})):
        reply = rpc(live, "tools/call", {"name": name, "arguments": args}, token=token).json()
        assert "error" in reply or reply["result"].get("isError")


def test_preflight_only_for_the_site(live):
    ok = live.options("/mcp", headers={"Origin": SITE, "Access-Control-Request-Method": "POST",
                                       "Access-Control-Request-Headers": "authorization, content-type"})
    assert ok.status_code == 204 and ok.headers["access-control-allow-origin"] == SITE
    evil = "https://evil.example"
    bad = live.options("/mcp", headers={"Origin": evil, "Access-Control-Request-Method": "POST"})
    assert bad.status_code == 403 and "access-control-allow-origin" not in bad.headers
    init = {"protocolVersion": "2025-11-25", "capabilities": {}}
    assert rpc(live, "initialize", init, origin=evil).status_code == 403


def test_tokens_are_rate_limited(live):
    one_ip = {"X-Forwarded-For": "203.0.113.9"}
    codes = [live.post("/demo/token", headers=one_ip).status_code for _ in range(8)]
    assert codes[:6] == [200] * 6 and codes[-1] == 429
    assert live.post("/demo/token", headers={"X-Forwarded-For": "203.0.113.10"}).status_code == 200
