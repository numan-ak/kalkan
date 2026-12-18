"""Dashboard log-in (FR-26), audit log filters (FR-28), overview, policies and the policy check."""

import pytest
from fastapi.testclient import TestClient

from connectors.erp_mock import MockERPConnector
from gateway.admin import AdminCredentials
from gateway.approval import ApprovalQueue
from gateway.audit import AuditRecord
from gateway.router import ToolRouter
from gateway.server import create_app
from gateway.sessions import (
    MAX_FAILURES,
    Account,
    LoginThrottled,
    SessionStore,
    check_password,
    hash_password,
    load_accounts,
)

PASSWORD = "correct horse battery"
SCRIPT_TOKEN = "s" * 40


class Clock:
    def __init__(self):
        self.now = 10_000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(clock):
    return SessionStore({"numan": Account("numan", "Numan", hash_password(PASSWORD))}, clock=clock)


@pytest.fixture
def gw(audit, verifier, policy, limiter, store):
    app = create_app(router=ToolRouter([MockERPConnector()]), audit=audit, verifier=verifier, policy=policy,
                     limiter=limiter, approvals=ApprovalQueue(), screener=None, sessions=store,
                     admin=AdminCredentials.from_token("script", SCRIPT_TOKEN))
    return TestClient(app)


def login(gw, username="numan", password=PASSWORD):
    return gw.post("/api/v1/auth/login", json={"username": username, "password": password})


def auth(token):
    return {"Authorization": f"Bearer {token}"}


# --- passwords and sessions ------------------------------------------------------------------

def test_password_hash_round_trip_and_salt():
    a, b = hash_password(PASSWORD), hash_password(PASSWORD)
    assert a != b  # random salt
    assert check_password(PASSWORD, a) and not check_password("wrong password!", a)
    assert not check_password(PASSWORD, "garbage")


def test_short_password_refused():
    with pytest.raises(ValueError):
        hash_password("short")


def test_sessions_expire_when_idle_and_at_the_end(store, clock):
    token, _ = store.login("numan", PASSWORD)
    clock.now += 29 * 60
    assert store.check(token) is not None
    clock.now += 31 * 60
    assert store.check(token) is None  # idle for more than 30 minutes
    token, _ = store.login("numan", PASSWORD)
    for _ in range(17):  # keep it busy for 8.5 hours
        clock.now += 30 * 60 - 1
        last = store.check(token)
    assert last is None


def test_failed_logins_are_throttled(store):
    for _ in range(MAX_FAILURES):
        assert store.login("numan", "wrong password!") is None
    with pytest.raises(LoginThrottled):
        store.login("numan", PASSWORD)


def test_accounts_file(tmp_path):
    path = tmp_path / "admins.toml"
    body = f'[admins.numan]\nname = "Numan"\npassword = "{hash_password(PASSWORD)}"\n'
    path.write_text(body, encoding="utf-8")
    accounts = load_accounts(path)
    assert accounts["numan"].display_name == "Numan"
    assert load_accounts(tmp_path / "missing.toml") == {}


# --- log-in over HTTP ------------------------------------------------------------------------

def test_login_logout(gw):
    r = login(gw)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    token = r.json()["token"]
    assert gw.get("/api/v1/me", headers=auth(token)).json() == {"username": "numan", "name": "Numan",
                                                                "kind": "session"}
    assert gw.post("/api/v1/auth/logout", headers=auth(token)).json() == {"ok": True}
    assert gw.get("/api/v1/me", headers=auth(token)).status_code == 401


def test_wrong_password_and_unknown_user_look_the_same(gw):
    a, b = login(gw, password="wrong password!"), login(gw, username="nobody")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_script_token_still_works(gw):
    assert gw.get("/api/v1/me", headers=auth(SCRIPT_TOKEN)).json()["kind"] == "token"


def test_everything_needs_authentication(gw):
    for path in ("/api/v1/overview", "/api/v1/audit-logs", "/api/v1/policies", "/api/v1/tools", "/api/v1/me"):
        assert gw.get(path).status_code == 401


# --- audit log, overview, policies -----------------------------------------------------------

def record(**kw):
    base = dict(agent="agent:a", on_behalf_of="user:ayse.demir", tool="erp.get_order",
                params={"order_id": "S-1"}, decision="allow", outcome="ok", latency_ms=3.0)
    return AuditRecord(**{**base, **kw})


def test_audit_filters_and_live_paging(gw, audit):
    token = login(gw).json()["token"]
    audit.append(record())
    audit.append(record(agent="agent:b", tool="mail.list_inbox", decision="deny", outcome="tool_not_allowed"))
    audit.append(record(tool="erp.list_orders"))
    get = lambda **q: gw.get("/api/v1/audit-logs", params=q, headers=auth(token)).json()  # noqa: E731
    assert len(get()["records"]) == 3
    assert [r["agent"] for r in get(decision="deny")["records"]] == ["agent:b"]
    assert {r["tool"] for r in get(tool="erp.")["records"]} == {"erp.get_order", "erp.list_orders"}
    assert get(tool="erp%")["records"] == []  # wildcards in the filter are literal
    newest = get()["last_id"]
    assert get(after_id=newest)["records"] == []
    audit.append(record(tool="erp.get_stock"))
    assert [r["tool"] for r in get(after_id=newest)["records"]] == ["erp.get_stock"]
    assert gw.get("/api/v1/audit-logs/1", headers=auth(token)).json()["tool"] == "erp.get_order"
    assert gw.get("/api/v1/audit-logs/999", headers=auth(token)).status_code == 404


def test_overview_counts(gw, audit):
    token = login(gw).json()["token"]
    audit.append(record())
    audit.append(record(decision="deny", outcome="tool_not_allowed"))
    o = gw.get("/api/v1/overview", params={"window": "1h"}, headers=auth(token)).json()
    assert o["stats"]["total"] == 2
    assert o["stats"]["decisions"] == {"allow": 1, "deny": 1}
    assert sum(b["allow"] + b["deny"] for b in o["timeline"]) == 2
    assert gw.get("/api/v1/overview", params={"window": "3y"}, headers=auth(token)).status_code == 422


def test_policies_and_check(gw):
    token = login(gw).json()["token"]
    p = gw.get("/api/v1/policies", headers=auth(token)).json()
    kinds = {r["name"]: r["kind"] for r in p["roles"]}
    assert kinds["sales-agent"] == "agent" and kinds["sales-rep"] == "human"
    check = lambda **b: gw.post("/api/v1/policies/check", json=b, headers=auth(token)).json()  # noqa: E731
    assert check(role="sales-agent", user="user:ayse.demir", tool="erp.get_order")["allowed"] is True
    critical = check(role="sales-agent", user="user:ayse.demir", tool="erp.cancel_order")
    assert critical["allowed"] and critical["critical"]
    intern = check(role="sales-agent", user="user:elif.sahin", tool="erp.get_order")
    assert intern["reason"] == "user_not_permitted"
    assert gw.post("/api/v1/policies/check", json={"role": "x", "user": "y", "tool": "nope"},
                   headers=auth(token)).status_code == 404


def test_session_decisions_are_recorded_under_the_persons_name(gw, audit):
    from gateway.approval import ApprovalQueue  # noqa: F401
    token = login(gw).json()["token"]
    queue = gw.app.state.approvals
    item = queue.submit(agent="agent:a", on_behalf_of="user:ayse.demir", role="sales-agent",
                        tool="erp.cancel_order", operation="write", object_type="order",
                        params={"order_id": "S-1"}, reason="critical_rule")
    r = gw.post(f"/api/v1/approvals/{item.id}/decision", json={"decision": "reject", "note": "no"},
                headers=auth(token))
    assert r.status_code == 200 and r.json()["decided_by"] == "admin:numan"
    assert audit.recent(1)[0]["agent"] == "admin:numan"


def test_dashboard_is_served_with_a_strict_policy(audit, verifier, policy, limiter, store, tmp_path):
    (tmp_path / "index.html").write_text("<!doctype html><title>k</title>", encoding="utf-8")
    app = create_app(router=ToolRouter([MockERPConnector()]), audit=audit, verifier=verifier, policy=policy,
                     limiter=limiter, screener=None, sessions=store, admin=None, dashboard_dir=str(tmp_path))
    client = TestClient(app)
    page = client.get("/dashboard/")
    assert page.status_code == 200
    csp = page.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
    login = client.post("/api/v1/auth/login", json={"username": "x", "password": "y"})
    assert login.headers["cache-control"] == "no-store"
