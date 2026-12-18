"""The anomaly module inside the gateway (FR-15, UC-06): one alert per incident, suspension of the
actor, lifting it from the admin API, and a scoring failure never touching the audit log."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from anomaly.model import Bundle
from anomaly.monitor import AnomalyMonitor
from connectors.erp_mock import MockERPConnector
from connectors.mail_mock import MockMailConnector
from gateway.alerts import AlertLog
from gateway.audit import AuditLog, AuditRecord
from gateway.policy import PolicyEngine
from gateway.ratelimit import RateLimiter
from gateway.router import ToolRouter
from gateway.server import create_app

MODEL = Path(__file__).resolve().parents[1] / "anomaly" / "model" / "kalkan_anomaly.npz"


def _row(**kw):
    base = {"ts": "2026-12-14T07:30:00.000+00:00", "agent": "agent:sales-assistant",
            "on_behalf_of": "user:ayse.demir", "tool": "erp.get_order", "params": {"order_id": "S-1042"},
            "decision": "allow", "outcome": "ok", "detector": None}
    return {**base, **kw}


@pytest.fixture(scope="module")
def bundle():
    if not MODEL.is_file():
        pytest.skip("no trained model (python -m anomaly.train)")
    return Bundle.load(MODEL)


POLICY = """
[roles.sales-agent]
rate_limit = { per_minute = 600, burst = 100 }
allow = [
  { tools = ["erp.get_*", "erp.list_*"], operations = ["read"], max_records = 20 },
  { tools = ["mail.*"], operations = ["read"] },
]
[roles.sales-rep]
allow = [ { tools = ["erp.*", "mail.*"], operations = ["read", "write"] } ]
[users."user:ayse.demir"]
roles = ["sales-rep"]
[users."user:can.yildiz"]
roles = ["sales-rep"]
"""


@pytest.fixture
def gateway(bundle, keys, issuer):
    from gateway.admin import AdminCredentials
    from gateway.auth import TokenVerifier
    alerts = AlertLog()
    monitor = AnomalyMonitor(bundle, alerts)
    audit = AuditLog()
    app = create_app(router=ToolRouter([MockERPConnector(), MockMailConnector()]), audit=audit,
                     verifier=TokenVerifier(keys[1]), policy=PolicyEngine.from_toml(POLICY),
                     limiter=RateLimiter(), admin=AdminCredentials.from_token("numan", "x" * 40),
                     screener=None, alerts=alerts, anomaly=monitor)
    return TestClient(app), monitor, alerts, audit, issuer


def _call(client, token, tool, args, rid=1):
    return client.post("/mcp", headers={"Authorization": f"Bearer {token}",
                                        "Accept": "application/json, text/event-stream"},
                       json={"jsonrpc": "2.0", "id": rid, "method": "tools/call",
                             "params": {"name": tool, "arguments": args}})


def test_probing_raises_one_alert_and_suspends_the_actor(gateway):
    client, monitor, alerts, audit, issuer = gateway
    ayse = issuer.issue("agent:sales-assistant", "user:ayse.demir", "sales-agent")
    can = issuer.issue("agent:sales-assistant", "user:can.yildiz", "sales-agent")
    probes = ["erp.export_orders", "sf.delete_contact", "erp.cancel_order", "admin.list_users",
              "erp.update_price", "sf.update_account", "erp.export_orders", "sf.create_account"]
    for i, tool in enumerate(probes):
        _call(client, ayse, tool, {}, i)
    found = alerts.list("anomaly")
    assert len(found) == 1 and found[0].action == "suspended" and found[0].details["reasons"]
    assert monitor.is_suspended("agent:sales-assistant", "user:ayse.demir")
    # the rest of the probing was refused, and refusals of a suspended actor are not scored again
    assert audit.recent(1)[0]["outcome"] == "agent_suspended"

    refused = _call(client, ayse, "erp.get_stock", {"sku": "P-200"}, 99).json()
    assert refused["error"]["data"]["reason"] == "agent_suspended"
    # the same assistant still works for someone else
    assert "result" in _call(client, can, "erp.get_stock", {"sku": "P-200"}, 100).json()

    admin = {"Authorization": "Bearer " + "x" * 40}
    status = client.get("/api/v1/anomaly", headers=admin).json()
    assert status["suspended"][0]["actor"] == "agent:sales-assistant|user:ayse.demir"
    lifted = client.post("/api/v1/anomaly/suspensions/lift", headers=admin,
                         json={"actor": "agent:sales-assistant|user:ayse.demir", "note": "checked"})
    assert lifted.status_code == 200 and lifted.json()["by"] == "admin:numan"
    assert "result" in _call(client, ayse, "erp.get_stock", {"sku": "P-200"}, 101).json()
    assert audit.recent(2)[1]["outcome"] == "suspension_lifted"
    # the actor starts afresh: its next ordinary calls do not suspend it again
    for i in range(3):
        assert "result" in _call(client, ayse, "erp.get_stock", {"sku": "P-200"}, 102 + i).json()
    assert not monitor.is_suspended("agent:sales-assistant", "user:ayse.demir")


def test_suspension_can_be_switched_off(bundle):
    alerts = AlertLog()
    monitor = AnomalyMonitor(bundle, alerts, suspend=False)
    for i in range(12):
        monitor.observe(_row(ts=f"2026-12-14T08:00:{i:02d}.000+00:00", tool="admin.list_users", params={},
                             decision="deny", outcome="unknown_tool"))
    assert alerts.list("anomaly") and not monitor.suspensions()


def test_the_status_shows_where_each_actor_stands(bundle):
    monitor = AnomalyMonitor(bundle, AlertLog())
    for i in range(3):
        monitor.observe(_row(ts=f"2026-12-14T08:00:{i:02d}.000+00:00"))
    for i in range(12):
        monitor.observe(_row(ts=f"2026-12-14T08:01:{i:02d}.000+00:00", on_behalf_of="user:can.yildiz",
                             tool="admin.list_users", params={}, decision="deny", outcome="unknown_tool"))
    actors = {a["actor"]: a for a in monitor.status()["actors"]}
    ayse = actors["agent:sales-assistant|user:ayse.demir"]
    can = actors["agent:sales-assistant|user:can.yildiz"]
    assert ayse["events"] == 3 and can["events"] >= 1
    assert can["combined"] >= monitor.threshold > ayse["combined"]
    assert can["suspended"] and not ayse["suspended"]
    assert monitor.status()["actors"][0]["actor"] == can["actor"]  # most recent first
    monitor._latest.clear()
    assert monitor.status()["actors"] == []


def test_a_broken_model_never_breaks_the_audit_log(bundle):
    monitor = AnomalyMonitor(bundle, AlertLog())
    monitor._scorer = None  # anything that raises
    audit = AuditLog()
    audit.add_listener(monitor.observe)
    audit.append(AuditRecord(agent="agent:x", on_behalf_of="user:y", tool="erp.get_order", params={},
                             decision="allow", outcome="ok", latency_ms=1.0))
    assert audit.count() == 1


def test_admin_api_needs_a_log_in(gateway):
    client, *_ = gateway
    assert client.get("/api/v1/anomaly").status_code == 401


PROBES = ["erp.export_orders", "sf.delete_contact", "erp.cancel_order", "admin.list_users",
          "erp.update_price", "sf.update_account", "erp.export_orders", "sf.create_account"]


def _probe(client, issuer, user="user:ayse.demir"):
    token = issuer.issue("agent:sales-assistant", user, "sales-agent")
    for i, tool in enumerate(PROBES):
        _call(client, token, tool, {}, i)
    return token


def _restart(bundle, audit, keys):
    """A new gateway process on the same audit database."""
    from gateway.admin import AdminCredentials
    from gateway.auth import TokenVerifier
    alerts = AlertLog()
    monitor = AnomalyMonitor(bundle, alerts)
    app = create_app(router=ToolRouter([MockERPConnector(), MockMailConnector()]), audit=audit,
                     verifier=TokenVerifier(keys[1]), policy=PolicyEngine.from_toml(POLICY),
                     limiter=RateLimiter(), admin=AdminCredentials.from_token("numan", "x" * 40),
                     screener=None, alerts=alerts, anomaly=monitor)
    return TestClient(app), monitor


def test_a_suspension_is_in_the_audit_log_and_survives_a_restart(gateway, bundle, keys):
    client, monitor, alerts, audit, issuer = gateway
    _probe(client, issuer)
    rows = audit.by_outcome("actor_suspended")
    assert len(rows) == 1 and rows[0]["decision"] == "deny"
    assert rows[0]["params"]["alert_id"] == alerts.list("anomaly")[0].id and rows[0]["params"]["reasons"]

    client2, monitor2 = _restart(bundle, audit, keys)
    assert monitor2.is_suspended("agent:sales-assistant", "user:ayse.demir")
    token = issuer.issue("agent:sales-assistant", "user:ayse.demir", "sales-agent")
    assert _call(client2, token, "erp.get_stock", {"sku": "P-200"}).json()["error"]["data"]["reason"] \
        == "agent_suspended"

    admin = {"Authorization": "Bearer " + "x" * 40}
    assert client2.post("/api/v1/anomaly/suspensions/lift", headers=admin,
                        json={"actor": "agent:sales-assistant|user:ayse.demir"}).status_code == 200
    _, monitor3 = _restart(bundle, audit, keys)
    assert not monitor3.is_suspended("agent:sales-assistant", "user:ayse.demir")


def test_the_alert_shows_who_lifted_the_suspension(gateway):
    client, monitor, alerts, audit, issuer = gateway
    _probe(client, issuer)
    admin = {"Authorization": "Bearer " + "x" * 40}
    client.post("/api/v1/anomaly/suspensions/lift", headers=admin,
                json={"actor": "agent:sales-assistant|user:ayse.demir", "note": "called Ayşe"})
    details = alerts.list("anomaly")[0].details
    assert details["lifted_by"] == "admin:numan" and details["lift_note"] == "called Ayşe"
    assert client.post("/api/v1/anomaly/suspensions/lift", headers=admin,
                       json={"actor": "agent:sales-assistant|user:ayse.demir"}).status_code == 404


def test_the_alert_explains_itself_in_units_people_read(gateway):
    client, monitor, alerts, audit, issuer = gateway
    _probe(client, issuer)
    explain = alerts.list("anomaly")[0].details["explain"]
    assert explain and {d["kind"] for d in explain} <= {"unseen", "call", "feature"}
    for d in explain:
        if d.get("feature") == "rate_per_min":  # calls per minute, not log1p
            assert d["value"] > 1


def test_overview_counts_anomaly_alerts_and_suspensions(gateway):
    client, monitor, alerts, audit, issuer = gateway
    admin = {"Authorization": "Bearer " + "x" * 40}
    before = client.get("/api/v1/overview", headers=admin).json()
    assert before["anomaly"] == "alert, suspend" and before["suspended"] == 0
    _probe(client, issuer)
    after = client.get("/api/v1/overview", headers=admin).json()
    assert after["alerts_by_kind"]["anomaly"] == 1 and after["suspended"] == 1


def test_reload_without_a_model_file_is_a_clear_error(gateway):
    client, monitor, *_ = gateway
    admin = {"Authorization": "Bearer " + "x" * 40}
    response = client.post("/api/v1/anomaly/reload", headers=admin)
    assert response.status_code == 400 and response.json()["detail"]["error"] == "model_not_loaded"
