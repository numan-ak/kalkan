"""RBAC policy engine, rate limiting and how the endpoint applies them (FR-02, FR-07–FR-10, FR-17)."""

import pytest
from fastapi.testclient import TestClient

from connectors.base import ToolExecutionError
from connectors.erp_mock import MockERPConnector
from gateway import jsonrpc
from gateway import policy as P
from gateway.auth import Identity
from gateway.policy import PolicyEngine, PolicyError
from gateway.ratelimit import RateLimiter

from .conftest import AGENT, ROLE, USER

SPECS = {s.name: s for s in MockERPConnector().tools()}


def who(role=ROLE, user=USER, agent=AGENT):
    return Identity(agent=agent, user=user, role=role, token_id="t-1", expires_at=0)


def call(rpc, name, arguments):
    return rpc("tools/call", {"name": name, "arguments": arguments})


# --- the engine ------------------------------------------------------------------------------

def test_read_tool_allowed_for_role_and_user(policy):
    d = policy.decide(who(), SPECS["erp.get_order"], {"order_id": "S-1042"})
    assert d.allowed and not d.critical and d.label == "allow"


def test_unknown_role_is_denied(policy):
    d = policy.decide(who(role="admin"), SPECS["erp.get_order"])
    assert (d.allowed, d.reason) == (False, P.UNKNOWN_ROLE)


def test_tool_outside_every_rule_is_denied(policy):
    d = policy.decide(who(), SPECS["erp.export_orders"])
    assert (d.allowed, d.reason) == (False, P.TOOL_NOT_ALLOWED)


def test_tool_named_but_wrong_operation_is_denied():
    engine = PolicyEngine.from_toml("""
[roles.r]
allow = [ { tools = ["erp.*"], operations = ["read"] } ]
[users."user:ayse.demir"]
roles = ["r"]
""")
    d = engine.decide(who(role="r"), SPECS["erp.cancel_order"])
    assert (d.allowed, d.reason) == (False, P.OPERATION_NOT_ALLOWED)


def test_object_type_restriction():
    engine = PolicyEngine.from_toml("""
[roles.r]
allow = [ { tools = ["erp.*"], object_types = ["stock"] } ]
[users."user:ayse.demir"]
roles = ["r"]
""")
    assert engine.decide(who(role="r"), SPECS["erp.get_stock"]).allowed
    assert not engine.decide(who(role="r"), SPECS["erp.get_order"]).allowed


def test_unknown_user_is_denied_even_if_agent_role_allows(policy):
    d = policy.decide(who(user="user:stranger"), SPECS["erp.get_order"])
    assert (d.allowed, d.reason) == (False, P.UNKNOWN_USER)


def test_agent_never_exceeds_the_user_it_acts_for(policy):
    """FR-09: the agent role allows orders, but the intern it acts for may only see stock."""
    intern = who(user="user:elif.sahin")
    assert policy.decide(intern, SPECS["erp.get_stock"]).allowed
    d = policy.decide(intern, SPECS["erp.get_order"])
    assert (d.allowed, d.reason) == (False, P.USER_NOT_PERMITTED)


def test_broad_user_does_not_widen_a_narrow_agent(policy):
    """The sales rep may write anything in the ERP, the agent role has no rule for export."""
    assert not policy.decide(who(), SPECS["erp.export_orders"]).allowed


def test_rule_marked_critical(policy):
    d = policy.decide(who(), SPECS["erp.cancel_order"], {"order_id": "S-1042", "reason": "x"})
    assert d.allowed and d.critical and d.reason == P.RULE_CRITICAL and d.label == "critical"


def test_export_is_critical_by_default():
    engine = PolicyEngine.from_toml("""
[roles.r]
allow = [ { tools = ["erp.*"] } ]
[users."user:ayse.demir"]
roles = ["r"]
""")
    d = engine.decide(who(role="r"), SPECS["erp.export_orders"])
    assert d.allowed and d.critical and d.reason == P.CRITICAL_OPERATION


def test_record_count_above_limit_is_critical(policy):
    spec = SPECS["erp.list_orders"]
    assert not policy.decide(who(), spec, {"limit": 20}).critical
    d = policy.decide(who(), spec, {"limit": 21})
    assert d.allowed and d.critical and d.reason == P.RECORD_LIMIT


def test_tighter_of_agent_and_user_record_limit_wins():
    engine = PolicyEngine.from_toml("""
[roles.agent]
allow = [ { tools = ["erp.*"], max_records = 30 } ]
[roles.person]
allow = [ { tools = ["erp.*"], max_records = 5 } ]
[users."user:ayse.demir"]
roles = ["person"]
""")
    assert engine.decide(who(role="agent"), SPECS["erp.list_orders"]).max_records == 5


def test_visible_tools(policy):
    assert [s.name for s in policy.visible_tools(who(), list(SPECS.values()))] == [
        "erp.get_order", "erp.list_orders", "erp.get_stock", "erp.cancel_order", "erp.get_invoice",
        "erp.list_invoices"]
    intern = who(user="user:elif.sahin")
    assert [s.name for s in policy.visible_tools(intern, list(SPECS.values()))] == ["erp.get_stock"]


@pytest.mark.parametrize("text, message", [
    ("[roles.r]\nallow = [ { tools = ['erp.*'], operation = ['read'] } ]", "unknown key"),
    ("[roles.r]\nallow = [ { tools = ['erp.*'], operations = ['erase'] } ]", "unknown operation"),
    ("[roles.r]\nallow = [ { tools = [] } ]", "non-empty"),
    ("[roles.r]\nallow = [ { tools = ['erp.*'], max_records = 0 } ]", "positive"),
    ("[users.'user:x']\nroles = ['ghost']", "unknown role"),
    ("[roles.r]\nrate_limit = { per_minute = 0, burst = 1 }", "rate_limit"),
    ("[roles.r\n", "not valid TOML"),
])
def test_invalid_policy_files_are_refused(text, message):
    with pytest.raises(PolicyError, match=message):
        PolicyEngine.from_toml(text)


def test_missing_policy_file_is_refused(tmp_path):
    with pytest.raises(PolicyError, match="not found"):
        PolicyEngine.from_file(tmp_path / "nope.toml")


def test_shipped_policy_file_loads():
    engine = PolicyEngine.from_file("config/policies.toml")
    assert {"sales-agent", "reporting-agent", "sales-rep"} <= set(engine.roles)
    assert engine.rate_for(who()) == (30.0, 10)


# --- rate limiter ----------------------------------------------------------------------------

def test_token_bucket_allows_burst_then_refills(clock):
    limiter = RateLimiter(clock)
    assert all(limiter.acquire("a", 60, 3) == 0 for _ in range(3))
    wait = limiter.acquire("a", 60, 3)
    assert wait == pytest.approx(1.0)  # 60/min = one token per second
    clock.now += 1.0
    assert limiter.acquire("a", 60, 3) == 0
    assert limiter.acquire("b", 60, 3) == 0  # every agent has its own bucket


def test_retry_after_is_whole_seconds():
    assert RateLimiter.retry_after(0.2) == "1"
    assert RateLimiter.retry_after(2.01) == "3"


# --- the endpoint ----------------------------------------------------------------------------

def test_tools_list_is_filtered_by_role_and_user(rpc):
    names = [t["name"] for t in rpc("tools/list").json()["result"]["tools"]]
    assert "erp.export_orders" not in names
    assert "erp.cancel_order" in names  # critical, but the agent may ask


def test_tools_list_for_an_agent_acting_for_an_intern(app, issuer):
    client = TestClient(app, headers={
        "Authorization": f"Bearer {issuer.issue(AGENT, 'user:elif.sahin', ROLE)}"})
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert [t["name"] for t in r.json()["result"]["tools"]] == ["erp.get_stock"]


def test_forbidden_call_is_rejected_and_audited(rpc, audit):
    r = call(rpc, "erp.export_orders", {})
    assert r.status_code == 200
    err = r.json()["error"]
    assert err["code"] == jsonrpc.FORBIDDEN and err["data"]["reason"] == P.TOOL_NOT_ALLOWED
    row = audit.recent()[0]
    assert (row["decision"], row["outcome"], row["tool"]) == ("deny", P.TOOL_NOT_ALLOWED,
                                                              "erp.export_orders")


def test_unknown_role_in_a_valid_token_is_forbidden(app, issuer):
    client = TestClient(app, headers={"Authorization": f"Bearer {issuer.issue(AGENT, USER, 'admin')}"})
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "erp.get_order", "arguments": {"order_id": "S-1042"}}})
    assert r.json()["error"]["data"]["reason"] == P.UNKNOWN_ROLE


def test_critical_call_is_held_not_executed(rpc, audit, app):
    r = call(rpc, "erp.cancel_order", {"order_id": "S-1042", "reason": "customer asked"})
    err = r.json()["error"]
    assert err["code"] == jsonrpc.APPROVAL_FAILED and err["data"]["reason"] == "approval_unavailable"
    assert audit.recent()[0]["decision"] == "critical"
    order = call(rpc, "erp.get_order", {"order_id": "S-1042"}).json()["result"]["structuredContent"]
    assert order["order"]["status"] == "open"  # nothing was changed


def test_record_limit_above_policy_needs_approval(rpc):
    r = call(rpc, "erp.list_orders", {"limit": 50})
    assert r.json()["error"]["code"] == jsonrpc.APPROVAL_FAILED


def test_policy_record_limit_is_applied_when_agent_gives_none(rpc, audit):
    call(rpc, "erp.list_orders", {})
    assert audit.recent()[0]["params"] == {"limit": 20}


def test_rate_limit_returns_429_with_retry_after(rpc, audit, policy):
    per_minute, burst = policy.rate_for(who())
    for _ in range(burst):
        assert "result" in call(rpc, "erp.get_stock", {"sku": "P-200"}).json()
    r = call(rpc, "erp.get_stock", {"sku": "P-200"})
    assert r.status_code == 429
    assert r.headers["retry-after"] == "1"
    assert r.json()["error"]["code"] == jsonrpc.RATE_LIMITED
    assert audit.recent()[0]["outcome"] == "rate_limited"


def test_rate_limit_recovers_with_time(rpc, policy, clock):
    _, burst = policy.rate_for(who())
    for _ in range(burst + 1):
        call(rpc, "erp.get_stock", {"sku": "P-200"})
    clock.now += 1.0
    assert "result" in call(rpc, "erp.get_stock", {"sku": "P-200"}).json()


def test_hidden_tool_does_not_reveal_its_schema(rpc):
    """Authorisation runs before validation: wrong arguments to a forbidden tool → Forbidden."""
    err = call(rpc, "erp.export_orders", {"bogus": 1}).json()["error"]
    assert err["code"] == jsonrpc.FORBIDDEN and "bogus" not in err["message"]


# --- the write and export tools of the mock ERP (called directly; the gateway holds them) -----

def test_cancel_open_order():
    erp = MockERPConnector()
    out = erp.call("erp.cancel_order", {"order_id": "S-1042", "reason": "customer request"})
    assert out["order"]["status"] == "cancelled"
    assert out["order"]["cancel_reason"] == "customer request"


@pytest.mark.parametrize("order_id, message", [("S-1040", "shipped"), ("S-9999", "not found")])
def test_cancel_refuses_shipped_or_missing_orders(order_id, message):
    with pytest.raises(ToolExecutionError, match=message):
        MockERPConnector().call("erp.cancel_order", {"order_id": order_id, "reason": "x"})


def test_export_returns_every_order():
    out = MockERPConnector().call("erp.export_orders", {})
    assert out["count"] == 7 and [o["id"] for o in out["orders"]][0] == "S-1037"


def test_connectors_do_not_share_state():
    a, b = MockERPConnector(), MockERPConnector()
    a.call("erp.cancel_order", {"order_id": "S-1041", "reason": "x"})
    assert b.call("erp.get_order", {"order_id": "S-1041"})["order"]["status"] == "open"
