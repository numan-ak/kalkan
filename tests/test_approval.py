"""Approval flow for critical actions (FR-17, FR-18, FR-19, FR-29) and the admin API."""

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from connectors.erp_mock import MockERPConnector
from gateway import jsonrpc
from gateway.admin import AdminCredentials
from gateway.approval import ApprovalClosed, ApprovalQueue, Status
from gateway.router import ToolRouter
from gateway.server import create_app

from .conftest import AGENT, ROLE, USER

ADMIN_TOKEN = "t" * 40
ADMIN = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
CANCEL = {"name": "erp.cancel_order", "arguments": {"order_id": "S-1042", "reason": "customer request"}}


class Clock:
    def __init__(self):
        self.now = 1_000.0

    def __call__(self):
        return self.now


def submit(queue, **extra):
    fields = dict(agent=AGENT, on_behalf_of=USER, role=ROLE, tool="erp.cancel_order", operation="write",
                  object_type="order", params={"order_id": "S-1042"}, reason="critical_rule")
    return queue.submit(**{**fields, **extra})


# --- the queue -------------------------------------------------------------------------------

def test_queue_decides_once():
    queue = ApprovalQueue(ttl_s=60)
    item = submit(queue)
    assert item.id.startswith("apv_") and item.status is Status.PENDING
    queue.decide(item.id, True, "admin:root", "ok")
    assert (item.status, item.decided_by, item.note) == (Status.APPROVED, "admin:root", "ok")
    with pytest.raises(ApprovalClosed):
        queue.decide(item.id, False, "admin:root")


def test_queue_expires_after_ttl():
    clock = Clock()
    queue = ApprovalQueue(ttl_s=60, clock=clock)
    item = submit(queue)
    clock.now += 59
    assert queue.get(item.id).status is Status.PENDING
    clock.now += 1
    assert queue.get(item.id).status is Status.EXPIRED
    with pytest.raises(ApprovalClosed) as exc:
        queue.decide(item.id, True, "admin:root")
    assert exc.value.status is Status.EXPIRED


def test_queue_lists_by_status_and_cancels():
    queue = ApprovalQueue(ttl_s=60)
    a, b = submit(queue), submit(queue)
    queue.decide(a.id, False, "admin:root")
    assert [i.id for i in queue.list(Status.PENDING)] == [b.id]
    assert queue.cancel(b.id) and not queue.cancel(b.id)
    assert queue.get(b.id).status is Status.CANCELLED
    with pytest.raises(KeyError):
        queue.get("apv_missing")


def test_admin_token_must_be_long():
    with pytest.raises(ValueError):
        AdminCredentials.from_token("root", "short")


# --- the gateway with an administrator --------------------------------------------------------

@pytest.fixture
def queue():
    return ApprovalQueue(ttl_s=30)


@pytest.fixture
def gw(audit, verifier, policy, limiter, queue):
    app = create_app(router=ToolRouter([MockERPConnector()]), audit=audit, verifier=verifier, policy=policy,
                     limiter=limiter, approvals=queue, admin=AdminCredentials.from_token("ayse", ADMIN_TOKEN),
                     progress_interval_s=0.05)
    with TestClient(app) as client:
        yield client


def call(client, token, params, accept="application/json, text/event-stream", progress=True):
    params = dict(params)
    if progress:
        params["_meta"] = {"progressToken": "p-1"}
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": params},
                       headers={"Authorization": f"Bearer {token}", "Accept": accept})


def in_background(fn):
    out = {}
    thread = threading.Thread(target=lambda: out.setdefault("response", fn()), daemon=True)
    thread.start()
    return thread, out


def wait_for_pending(client, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        items = client.get("/api/v1/approvals?status=pending", headers=ADMIN).json()["approvals"]
        if items:
            return items[0]
        time.sleep(0.02)
    raise AssertionError("no approval request appeared")


def events(response):
    """JSON-RPC messages from an SSE body."""
    assert response.headers["content-type"].startswith("text/event-stream")
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


def test_approved_call_runs_after_approval(gw, token, audit):
    thread, out = in_background(lambda: call(gw, token, CANCEL))
    pending = wait_for_pending(gw)
    assert pending["tool"] == "erp.cancel_order" and pending["on_behalf_of"] == USER
    assert pending["params"] == CANCEL["arguments"] and pending["reason"] == "critical_rule"
    time.sleep(0.15)  # let a few progress notifications go out
    r = gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN,
                json={"decision": "approve", "note": "confirmed by phone"})
    assert r.status_code == 200 and r.json()["decided_by"] == "admin:ayse"
    thread.join(5)

    messages = events(out["response"])
    progress, final = messages[:-1], messages[-1]
    assert progress and all(m["method"] == "notifications/progress" for m in progress)
    assert [m["params"]["progress"] for m in progress] == list(range(1, len(progress) + 1))
    assert progress[0]["params"]["progressToken"] == "p-1"
    assert final["id"] == 7 and final["result"]["structuredContent"]["order"]["status"] == "cancelled"

    trail = [(r["agent"], r["decision"], r["outcome"]) for r in reversed(audit.recent())]
    assert trail == [(AGENT, "critical", f"pending:{pending['id']}"),
                     ("admin:ayse", "approve", "approval:approved"),
                     (AGENT, "approved", "ok")]


def test_rejected_call_never_runs(gw, token):
    thread, out = in_background(lambda: call(gw, token, CANCEL))
    pending = wait_for_pending(gw)
    gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN, json={"decision": "reject"})
    thread.join(5)
    final = events(out["response"])[-1]
    assert final["error"]["code"] == jsonrpc.APPROVAL_FAILED
    assert final["error"]["data"]["reason"] == "approval_rejected"
    check = call(gw, token, {"name": "erp.get_order", "arguments": {"order_id": "S-1042"}}, progress=False)
    assert check.json()["result"]["structuredContent"]["order"]["status"] == "open"


def test_undecided_call_expires(audit, verifier, policy, limiter, token):
    app = create_app(router=ToolRouter([MockERPConnector()]), audit=audit, verifier=verifier, policy=policy,
                     limiter=limiter, approvals=ApprovalQueue(ttl_s=0.2),
                     admin=AdminCredentials.from_token("ayse", ADMIN_TOKEN), progress_interval_s=0.05)
    with TestClient(app) as client:
        final = events(call(client, token, CANCEL))[-1]
    assert final["error"]["data"]["reason"] == "approval_expired"
    assert audit.recent()[0]["decision"] == "expired"


def test_client_without_sse_gets_plain_json(gw, token):
    thread, out = in_background(lambda: call(gw, token, CANCEL, accept="application/json", progress=False))
    pending = wait_for_pending(gw)
    gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN, json={"decision": "approve"})
    thread.join(5)
    r = out["response"]
    assert r.headers["content-type"].startswith("application/json")
    assert r.json()["result"]["structuredContent"]["order"]["status"] == "cancelled"


def test_no_progress_token_sends_keepalive_comments(gw, token):
    thread, out = in_background(lambda: call(gw, token, CANCEL, progress=False))
    pending = wait_for_pending(gw)
    time.sleep(0.12)
    gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN, json={"decision": "approve"})
    thread.join(5)
    body = out["response"].text
    assert ": awaiting approval" in body and "notifications/progress" not in body
    assert len(events(out["response"])) == 1


def test_token_revoked_while_waiting_blocks_execution(gw, token, revoked):
    thread, out = in_background(lambda: call(gw, token, CANCEL))
    pending = wait_for_pending(gw)
    revoked.add(_jti(token))  # an administrator revokes the agent's token meanwhile
    gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN, json={"decision": "approve"})
    thread.join(5)
    final = events(out["response"])[-1]
    assert final["error"]["data"]["reason"] == "token_revoked"
    assert MockERPConnector().call("erp.get_order", {"order_id": "S-1042"})["order"]["status"] == "open"


def _jti(token):
    import jwt
    return jwt.decode(token, options={"verify_signature": False})["jti"]


def test_record_limit_above_policy_runs_once_approved(gw, token):
    big_list = {"name": "erp.list_orders", "arguments": {"limit": 50}}
    thread, out = in_background(lambda: call(gw, token, big_list))
    pending = wait_for_pending(gw)
    assert pending["reason"] == "record_limit"
    gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN, json={"decision": "approve"})
    thread.join(5)
    assert "orders" in events(out["response"])[-1]["result"]["structuredContent"]


# --- admin API -----------------------------------------------------------------------------

def test_admin_api_requires_the_admin_token(gw, token):
    assert gw.get("/api/v1/approvals").status_code == 401
    assert gw.get("/api/v1/approvals", headers={"Authorization": "Bearer " + "x" * 40}).status_code == 401
    # an agent token is not an admin token
    assert gw.get("/api/v1/approvals", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert gw.get("/api/v1/approvals", headers=ADMIN).json() == {"approvals": []}


def test_admin_api_errors(gw, token):
    assert gw.get("/api/v1/approvals/apv_missing", headers=ADMIN).status_code == 404
    assert gw.post("/api/v1/approvals/apv_missing/decision", headers=ADMIN,
                   json={"decision": "approve"}).status_code == 404
    thread, _ = in_background(lambda: call(gw, token, CANCEL))
    pending = wait_for_pending(gw)
    assert gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN,
                   json={"decision": "maybe"}).status_code == 422
    gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN, json={"decision": "reject"})
    thread.join(5)
    again = gw.post(f"/api/v1/approvals/{pending['id']}/decision", headers=ADMIN,
                    json={"decision": "approve"})
    assert again.status_code == 409 and again.json()["detail"]["status"] == "rejected"


def test_admin_api_closed_without_configuration(app):
    assert TestClient(app).get("/api/v1/approvals").status_code == 503


def test_admin_token_read_from_env_or_file(tmp_path, monkeypatch):
    from gateway.admin import admin_from_env

    monkeypatch.delenv("GATEWAY_ADMIN_TOKEN", raising=False)
    monkeypatch.setenv("GATEWAY_ADMIN_TOKEN_FILE", str(tmp_path / "missing"))
    assert admin_from_env() is None  # nothing configured: admin API closed
    (tmp_path / "admin_token").write_text(ADMIN_TOKEN + "\n", encoding="ascii")
    monkeypatch.setenv("GATEWAY_ADMIN_TOKEN_FILE", str(tmp_path / "admin_token"))
    monkeypatch.setenv("GATEWAY_ADMIN_NAME", "mert")
    creds = admin_from_env()
    assert creds.name == "mert" and creds.matches(ADMIN_TOKEN)
