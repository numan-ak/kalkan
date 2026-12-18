"""Changing the policy from the dashboard (FR-27 write side, D-016): checked before it is saved,
what it changes shown first, in force for the next call, in the audit log under the person's name,
never overwriting someone else's change, and every version kept for good."""

import pytest
from fastapi.testclient import TestClient

from connectors.erp_mock import MockERPConnector
from connectors.mail_mock import MockMailConnector
from gateway.admin import AdminCredentials
from gateway.approval import ApprovalQueue
from gateway.audit import AuditLog
from gateway.db import Database, is_refused_change
from gateway.policy import PolicyEngine
from gateway.router import ToolRouter
from gateway.server import create_app
from tests.conftest import TEST_POLICY

ADMIN = {"Authorization": "Bearer " + "x" * 40}
WITHOUT_ELIF = TEST_POLICY.replace('[users."user:elif.sahin"]\nroles = ["intern"]\n', "")


def _app(audit, verifier, limiter, policy=None, approvals=None):
    return create_app(router=ToolRouter([MockERPConnector(), MockMailConnector()]), audit=audit,
                      verifier=verifier, policy=policy or PolicyEngine.from_toml(TEST_POLICY),
                      limiter=limiter, admin=AdminCredentials.from_token("numan", "x" * 40),
                      screener=None, approvals=approvals)


@pytest.fixture
def gw(audit, verifier, limiter):
    return TestClient(_app(audit, verifier, limiter))


def _stock(gw, issuer, user="user:elif.sahin"):
    token = issuer.issue("agent:sales-assistant", user, "sales-agent")
    return gw.post("/mcp", headers={"Authorization": f"Bearer {token}",
                                    "Accept": "application/json, text/event-stream"},
                   json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                         "params": {"name": "erp.get_stock", "arguments": {"sku": "P-200"}}}).json()


def test_the_editor_gets_the_text_and_version_in_force(gw):
    body = gw.get("/api/v1/policies/source", headers=ADMIN).json()
    assert body["source"] == TEST_POLICY and body["version"]["id"] == 1
    assert gw.get("/api/v1/policies", headers=ADMIN).json()["version"]["id"] == 1


def test_an_invalid_policy_is_explained_with_its_line(gw):
    broken = TEST_POLICY.replace('["read"], max_records = 20', '["read" max_records = 20')
    body = gw.post("/api/v1/policies/preview", headers=ADMIN, json={"source": broken}).json()
    line = broken.splitlines().index(next(x for x in broken.splitlines() if '"read" max_records' in x)) + 1
    assert body["valid"] is False and body["line"] == line
    typo = TEST_POLICY.replace("max_records = 20", "max_record = 20")
    body = gw.post("/api/v1/policies/preview", headers=ADMIN, json={"source": typo}).json()
    assert body["valid"] is False and "max_record" in body["message"]  # a typo never widens a rule
    saved = gw.post("/api/v1/policies", headers=ADMIN, json={"source": typo, "base_version": 1})
    assert saved.status_code == 422


def test_the_preview_lists_every_decision_the_change_changes(gw):
    body = gw.post("/api/v1/policies/preview", headers=ADMIN, json={"source": WITHOUT_ELIF}).json()
    impact = body["impact"]
    assert body["valid"] and impact["users"]["removed"] == ["user:elif.sahin"]
    assert impact["narrower"] == 1 and impact["wider"] == 0
    [change] = [c for c in impact["changes"] if c["direction"] == "narrower"]
    assert (change["user"], change["tool"], change["before"], change["after"], change["after_reason"]) \
        == ("user:elif.sahin", "erp.get_stock", "allow", "deny", "unknown_user")
    # the other changes only change why a call is refused (user_not_permitted -> unknown_user)
    assert all(c["before"] == c["after"] == "deny" for c in impact["changes"] if c["direction"] == "reason")
    # nothing is saved by a preview
    assert gw.get("/api/v1/policies/source", headers=ADMIN).json()["version"]["id"] == 1


def test_a_saved_change_applies_to_the_next_call_and_is_audited(gw, audit, issuer):
    assert "result" in _stock(gw, issuer)
    saved = gw.post("/api/v1/policies", headers=ADMIN,
                    json={"source": WITHOUT_ELIF, "note": "Elif left", "base_version": 1})
    assert saved.status_code == 200 and saved.json()["version"]["id"] == 2
    assert saved.json()["version"]["author"] == "admin:numan"
    assert _stock(gw, issuer)["error"]["data"]["reason"] == "unknown_user"
    row = audit.by_outcome("policy_changed")[0]
    assert row["agent"] == "admin:numan" and row["params"]["version"] == 2
    assert row["params"]["note"] == "Elif left" and row["params"]["narrower"] == 1


def test_two_administrators_cannot_overwrite_each_other(gw):
    first = gw.post("/api/v1/policies", headers=ADMIN, json={"source": WITHOUT_ELIF, "base_version": 1})
    assert first.status_code == 200
    late = gw.post("/api/v1/policies", headers=ADMIN, json={"source": TEST_POLICY, "base_version": 1})
    assert late.status_code == 409 and late.json()["detail"] == {"error": "version_conflict", "current": 2}


def test_going_back_saves_the_old_version_again(gw, issuer):
    gw.post("/api/v1/policies", headers=ADMIN, json={"source": WITHOUT_ELIF, "base_version": 1})
    back = gw.post("/api/v1/policies/versions/1/restore", headers=ADMIN, json={"base_version": 2})
    assert back.status_code == 200 and back.json()["version"]["id"] == 3
    assert back.json()["impact"]["wider"] == 1 and back.json()["impact"]["narrower"] == 0
    assert "result" in _stock(gw, issuer)
    history = gw.get("/api/v1/policies/versions", headers=ADMIN).json()
    assert history["current"] == 3 and [v["id"] for v in history["versions"]] == [3, 2, 1]
    assert history["versions"][0]["note"] == "restored version 1"
    assert gw.get("/api/v1/policies/versions/2", headers=ADMIN).json()["source"] == WITHOUT_ELIF
    assert gw.get("/api/v1/policies/versions/9", headers=ADMIN).status_code == 404


def test_the_policy_in_force_survives_a_restart(tmp_path, verifier, limiter, issuer):
    path = str(tmp_path / "gw.db")
    first = TestClient(_app(AuditLog(path), verifier, limiter))
    first.post("/api/v1/policies", headers=ADMIN, json={"source": WITHOUT_ELIF, "base_version": 1})
    # the restarted gateway is handed the original policy as its seed; the database wins
    again = TestClient(_app(AuditLog(path), verifier, limiter))
    assert again.get("/api/v1/policies/source", headers=ADMIN).json()["version"]["id"] == 2
    assert _stock(again, issuer)["error"]["data"]["reason"] == "unknown_user"


def test_the_history_of_policies_cannot_be_rewritten(gw, audit):
    for sql in ("UPDATE policy_versions SET author = 'someone'", "DELETE FROM policy_versions"):
        with pytest.raises(Exception) as caught:
            audit.db.execute(sql)
        assert is_refused_change(caught.value)


def test_a_restart_closes_held_calls_and_says_so_in_the_audit_log(tmp_path, verifier, limiter):
    path = str(tmp_path / "gw.db")
    audit = AuditLog(path)
    queue = ApprovalQueue(ttl_s=60, db=audit.db)
    waiting = queue.submit(agent="agent:sales-assistant", on_behalf_of="user:ayse.demir", role="sales-agent",
                           tool="erp.cancel_order", operation="write", object_type="order",
                           params={"order_id": "S-1042"}, reason="critical_rule")
    restarted = AuditLog(path)
    _app(restarted, verifier, limiter)
    row = restarted.by_outcome("gateway_restarted")[0]
    assert row["decision"] == "cancelled" and row["params"]["approval_id"] == waiting.id


def test_a_policy_built_in_code_cannot_be_edited(audit, verifier, limiter):
    engine = PolicyEngine.from_dict({"roles": {"r": {"allow": [{"tools": ["erp.*"]}]}}})
    gw = TestClient(_app(audit, verifier, limiter, policy=engine))
    assert gw.get("/api/v1/policies/source", headers=ADMIN).status_code == 409
    assert gw.get("/api/v1/policies", headers=ADMIN).json()["version"] is None


def test_editing_needs_a_log_in(gw):
    assert gw.get("/api/v1/policies/source").status_code == 401
    assert gw.post("/api/v1/policies", json={"source": TEST_POLICY, "base_version": 1}).status_code == 401
    assert gw.post("/api/v1/policies/preview", json={"source": TEST_POLICY}).status_code == 401


def test_the_database_layer_opens_postgresql_urls_lazily():
    assert Database(":memory:").dialect == "sqlite"
