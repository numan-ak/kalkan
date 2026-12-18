"""The gateway's database (D-016) on SQLite and PostgreSQL: the same results on both, history that
cannot be rewritten, and what survives a restart (alerts, approvals, policy versions)."""

from urllib.parse import urlsplit, urlunsplit

import pytest

from gateway.alerts import AlertLog
from gateway.approval import RESTARTED, ApprovalQueue, Status
from gateway.audit import AuditLog, AuditRecord
from gateway.db import Database, is_refused_change


def _rec(**kw):
    base = dict(agent="agent:a", on_behalf_of="user:u", tool="erp.get_order", params={"order_id": "S-1"},
                decision="allow", outcome="ok", latency_ms=2.0)
    return AuditRecord(**{**base, **kw})


def test_the_audit_log_cannot_be_changed_or_deleted_in_the_database(db_url):
    audit = AuditLog(db_url)
    audit.append(_rec())
    for sql in ("UPDATE audit_logs SET outcome = 'forged'", "DELETE FROM audit_logs"):
        with pytest.raises(Exception) as caught:
            audit.db.execute(sql)
        assert is_refused_change(caught.value)
    if audit.db.dialect == "postgresql":
        with pytest.raises(Exception) as caught:
            audit.db.execute("TRUNCATE audit_logs")
        assert is_refused_change(caught.value)
    assert audit.count() == 1 and audit.recent(1)[0]["outcome"] == "ok"


def test_queries_give_the_same_answers_on_both_engines(db_url):
    audit = AuditLog(db_url)
    audit.append(_rec(ts="2026-12-17T08:00:00.000+00:00"))
    audit.append(_rec(ts="2026-12-17T08:00:30.000+00:00", decision="deny", outcome="tool_not_allowed",
                      tool="erp_x.y%z"))
    audit.append(_rec(ts="2026-12-17T08:01:10.000+00:00", detector="flagged:1/3", outcome="sanitized",
                      tool="mail.read_message"))
    stats = audit.stats("2026-12-17T00:00:00.000+00:00")
    assert stats["total"] == 3 and stats["flagged"] == 1 and stats["screened"] == 1
    assert stats["decisions"] == {"allow": 2, "deny": 1} and stats["mean_latency_ms"] == 2.0
    # a prefix with SQL wildcards in it matches literally
    assert [r["tool"] for r in audit.query(tool="erp_")] == ["erp_x.y%z"]
    assert [r["tool"] for r in audit.query(tool="erp.")] == ["erp.get_order"]
    assert [b["allow"] + b["deny"] for b in audit.timeline("2026-12-17T00:00:00.000+00:00", 60)] == [2, 1]
    assert [r["outcome"] for r in audit.by_outcome("sanitized", "ok")] == ["ok", "sanitized"]


def test_alerts_and_their_changes_survive_a_restart(db_url):
    alerts = AlertLog(Database(db_url))
    a = alerts.raise_alert("anomaly", agent="agent:a", on_behalf_of="user:u", tool=None, request_id="7",
                           action="reported", details={"score": 0.999, "reasons": ["x"]})
    a.action = "suspended"
    a.details["lifted_by"] = "admin:numan"
    alerts.update(a)
    again = AlertLog(Database(db_url)).get(a.id)
    assert again.action == "suspended" and again.details == {"score": 0.999, "reasons": ["x"],
                                                              "lifted_by": "admin:numan"}


def test_approvals_keep_their_history_and_a_pending_one_is_closed_by_a_restart(db_url):
    queue = ApprovalQueue(ttl_s=60, db=Database(db_url))
    decided = queue.submit(agent="agent:a", on_behalf_of="user:u", role="r", tool="erp.cancel_order",
                           operation="write", object_type="order",
                           params={"order_id": "S-1", "email": "ayse@example.com"}, reason="critical_rule")
    queue.decide(decided.id, approve=True, admin="admin:numan", note="ok")
    waiting = queue.submit(agent="agent:a", on_behalf_of="user:u", role="r", tool="erp.export_orders",
                           operation="export", object_type="order", params={}, reason="critical_operation")
    assert decided.params["email"] == "ayse@example.com"  # the call itself runs with the real arguments

    restarted = ApprovalQueue(ttl_s=60, db=Database(db_url))
    old = restarted.get(decided.id)
    assert old.status is Status.APPROVED and old.decided_by == "admin:numan"
    assert "ayse@example.com" not in str(old.params)  # stored masked, like the audit log
    closed = restarted.get(waiting.id)
    assert closed.status is Status.CANCELLED and closed.note == RESTARTED
    assert [i.id for i in restarted.closed_at_start] == [waiting.id]
    assert ApprovalQueue(ttl_s=60, db=Database(db_url)).closed_at_start == []  # only once


def test_the_gateway_reconnects_when_postgresql_drops_the_connection(db_url):
    db = Database(db_url)
    if db.dialect != "postgresql":
        pytest.skip("PostgreSQL only")
    audit = AuditLog(db)
    audit.append(_rec())
    pid = db.one("SELECT pg_backend_pid()")[0]
    Database(db_url).execute("SELECT pg_terminate_backend(?)", (pid,))
    audit.append(_rec(outcome="after"))  # reconnects once and writes
    assert [r["outcome"] for r in audit.recent(2)] == ["after", "ok"]


def test_the_whole_gateway_runs_on_either_database(db_url, verifier, limiter, issuer):
    """A call, a policy change and a restart, end to end, on the database of the parameter."""
    from fastapi.testclient import TestClient

    from tests.test_policy_editing import ADMIN, WITHOUT_ELIF, _app, _stock

    gw = TestClient(_app(AuditLog(db_url), verifier, limiter))
    assert "result" in _stock(gw, issuer)
    assert gw.post("/api/v1/policies", headers=ADMIN,
                   json={"source": WITHOUT_ELIF, "note": "Elif left", "base_version": 1}).status_code == 200
    restarted = TestClient(_app(AuditLog(db_url), verifier, limiter))
    assert _stock(restarted, issuer)["error"]["data"]["reason"] == "unknown_user"
    overview = restarted.get("/api/v1/overview", headers=ADMIN).json()
    assert overview["stats"]["outcomes"]["policy_changed"] == 1 and overview["stats"]["total"] >= 3


def test_the_gateway_role_can_write_rows_but_never_rewrite_history(db_url, monkeypatch):
    """docker compose: tables created by the owner (python -m gateway.migrate), the gateway runs as
    a role that owns nothing (D-016)."""
    owner = Database(db_url)
    if owner.dialect != "postgresql":
        pytest.skip("PostgreSQL only")
    from gateway.migrate import create_tables, grant

    monkeypatch.setenv("GATEWAY_POLICY_FILE", "config/policies.toml")
    create_tables(owner)
    grant(owner, "kalkan_test_app", "app-pass")
    grant(owner, "kalkan_test_app", "app-pass")  # running it again changes nothing
    parts = urlsplit(db_url)
    host = f"{parts.hostname}:{parts.port or 5432}"
    app_url = urlunsplit(parts._replace(netloc=f"kalkan_test_app:app-pass@{host}"))
    app = Database(app_url, manage_schema=False)
    audit = AuditLog(app)
    audit.append(_rec())
    alerts = AlertLog(app)
    a = alerts.raise_alert("anomaly", agent="agent:a", on_behalf_of=None, tool=None, request_id=None,
                           action="reported", details={})
    a.action = "suspended"
    alerts.update(a)  # alerts may change
    for sql in ("UPDATE audit_logs SET outcome = 'x'", "DELETE FROM audit_logs", "TRUNCATE audit_logs",
                "DROP TRIGGER audit_logs_no_change ON audit_logs",
                "ALTER TABLE audit_logs DROP COLUMN detector",
                "DELETE FROM alerts", "UPDATE policy_versions SET author = 'x'"):
        with pytest.raises(Exception) as caught:
            app.execute(sql)
        assert "permission denied" in str(caught.value) or "must be owner" in str(caught.value), sql
    assert audit.count() == 1


def test_a_nul_character_never_makes_a_call_unloggable(db_url):
    """PostgreSQL refuses NUL in text; the row is written with a visible \\x00 instead (D-017)."""
    audit = AuditLog(db_url)
    audit.append(_rec(tool="erp.get_order\x00", request_id="r\x00", params={"sku": "P\x00"}))
    row = audit.recent(1)[0]
    assert row["tool"] == "erp.get_order\\x00" and row["request_id"] == "r\\x00"
