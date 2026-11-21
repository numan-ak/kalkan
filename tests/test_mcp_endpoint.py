"""The MCP endpoint end to end: protocol handshake, tool listing, tool calls, errors."""

from fastapi.testclient import TestClient

from connectors.base import Connector, ConnectorError, ToolSpec
from gateway import jsonrpc
from gateway.audit import AuditLog
from gateway.policy import PolicyEngine
from gateway.router import ToolRouter
from gateway.server import create_app


# --- handshake -------------------------------------------------------------------------

def test_initialize_returns_capabilities_and_version(rpc):
    r = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "test", "version": "1"}})
    assert r.status_code == 200
    result = r.json()["result"]
    assert result["protocolVersion"] == "2025-06-18"
    assert "tools" in result["capabilities"]
    assert result["serverInfo"]["name"] == "mcp-agent-gateway"


def test_initialize_with_unknown_version_falls_back_to_latest(rpc):
    r = rpc("initialize", {"protocolVersion": "1999-01-01"})
    assert r.json()["result"]["protocolVersion"] == "2025-11-25"


def test_notification_is_accepted_without_body(client):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert r.status_code == 202
    assert r.content == b""


def test_ping(rpc):
    assert rpc("ping").json()["result"] == {}


# --- tools/list --------------------------------------------------------------------------

def test_tools_list_returns_erp_tools_with_schemas(rpc):
    tools = rpc("tools/list").json()["result"]["tools"]
    names = {t["name"] for t in tools}
    assert {"erp.get_order", "erp.list_orders", "erp.get_stock"} <= names
    for tool in tools:
        assert tool["inputSchema"]["type"] == "object"
        assert tool["description"]


# --- tools/call: the walking skeleton ----------------------------------------------------

def test_call_get_order_returns_the_order_and_writes_audit(rpc, audit):
    r = rpc("tools/call", {"name": "erp.get_order", "arguments": {"order_id": "S-1042"}})
    result = r.json()["result"]
    assert result["isError"] is False
    order = result["structuredContent"]["order"]
    assert order["id"] == "S-1042"
    assert order["customer_name"] == "Atlas Boya San. A.Ş."
    assert "S-1042" in result["content"][0]["text"]

    [row] = audit.recent()
    assert row["tool"] == "erp.get_order"
    assert row["params"] == {"order_id": "S-1042"}
    assert row["decision"] == "allow"
    assert row["outcome"] == "ok"
    assert row["agent"] == "agent:sales-assistant"
    assert row["on_behalf_of"] == "user:ayse.demir"
    assert row["latency_ms"] >= 0


def test_list_orders_filters_by_status(rpc):
    r = rpc("tools/call", {"name": "erp.list_orders", "arguments": {"status": "open"}})
    orders = r.json()["result"]["structuredContent"]["orders"]
    assert orders and all(o["status"] == "open" for o in orders)


def test_missing_order_is_a_tool_error_not_a_protocol_error(rpc, audit):
    r = rpc("tools/call", {"name": "erp.get_order", "arguments": {"order_id": "S-9999"}})
    result = r.json()["result"]
    assert result["isError"] is True
    assert "not found" in result["content"][0]["text"]
    assert audit.recent()[0]["outcome"] == "tool_error"


# --- tools/call: rejected requests ---------------------------------------------------------

def test_unknown_tool_is_rejected_and_audited(rpc, audit):
    r = rpc("tools/call", {"name": "erp.delete_everything", "arguments": {}})
    err = r.json()["error"]
    assert err["code"] == jsonrpc.INVALID_PARAMS
    assert err["data"]["reason"] == "unknown_tool"
    row = audit.recent()[0]
    assert (row["decision"], row["outcome"]) == ("deny", "unknown_tool")


def test_missing_argument_is_rejected(rpc):
    err = rpc("tools/call", {"name": "erp.get_order", "arguments": {}}).json()["error"]
    assert err["code"] == jsonrpc.INVALID_PARAMS
    assert "order_id" in err["message"]


def test_extra_argument_is_rejected(rpc):
    """An agent cannot smuggle extra parameters to the backend."""
    err = rpc("tools/call", {"name": "erp.get_order",
                             "arguments": {"order_id": "S-1042", "fields": "*"}}).json()["error"]
    assert err["data"]["reason"] == "invalid_arguments"


def test_out_of_range_limit_is_rejected(rpc):
    err = rpc("tools/call", {"name": "erp.list_orders",
                             "arguments": {"limit": 10_000}}).json()["error"]
    assert err["code"] == jsonrpc.INVALID_PARAMS


def test_unknown_method(rpc):
    assert rpc("resources/list").json()["error"]["code"] == jsonrpc.METHOD_NOT_FOUND


# --- transport rules -------------------------------------------------------------------------

def test_malformed_json_is_a_parse_error(client):
    r = client.post("/mcp", content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == jsonrpc.PARSE_ERROR


def test_batch_requests_are_rejected(client):
    r = client.post("/mcp", json=[{"jsonrpc": "2.0", "id": 1, "method": "ping"}])
    assert r.status_code == 400


def test_foreign_browser_origin_is_rejected(rpc):
    r = rpc("ping", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_local_origin_is_allowed(rpc):
    assert rpc("ping", headers={"Origin": "http://localhost:5173"}).status_code == 200


def test_unsupported_protocol_header_is_rejected(rpc):
    r = rpc("ping", headers={"MCP-Protocol-Version": "1999-01-01"})
    assert r.status_code == 400


def test_get_stream_is_not_offered(client):
    assert client.get("/mcp").status_code == 405


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["connectors"] == ["erp"]


# --- a failing backend ---------------------------------------------------------------------

class BrokenConnector(Connector):
    prefix = "broken"

    def tools(self):
        return [ToolSpec("broken.ping", "Always fails.", {"type": "object", "properties": {}},
                         "read", "none")]

    def call(self, tool, arguments):
        raise ConnectorError("connection refused to 10.0.0.5:8443 (password=hunter2)")


def test_upstream_failure_hides_internal_detail(verifier, token):
    audit = AuditLog(":memory:")
    policy = PolicyEngine.from_toml("""
[roles.sales-agent]
allow = [ { tools = ["broken.*"] } ]
[users."user:ayse.demir"]
roles = ["sales-agent"]
""")
    app = create_app(router=ToolRouter([BrokenConnector()]), audit=audit, verifier=verifier,
                     policy=policy)
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "broken.ping", "arguments": {}}})
    err = r.json()["error"]
    assert err["code"] == jsonrpc.UPSTREAM_ERROR
    assert "10.0.0.5" not in r.text and "hunter2" not in r.text
    assert audit.recent()[0]["outcome"] == "upstream_error"
