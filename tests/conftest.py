import pytest
from fastapi.testclient import TestClient

from connectors.erp_mock import MockERPConnector
from gateway.audit import AuditLog
from gateway.auth import TokenVerifier
from gateway.policy import PolicyEngine
from gateway.ratelimit import RateLimiter
from gateway.router import ToolRouter
from gateway.server import create_app
from gateway.tokens import TokenIssuer, generate_key_pair

AGENT = "agent:sales-assistant"
USER = "user:ayse.demir"
ROLE = "sales-agent"

#: The policy used by the endpoint tests. tests/test_policy.py covers the engine itself.
TEST_POLICY = """
[roles.sales-agent]
rate_limit = { per_minute = 600, burst = 100 }
allow = [
  { tools = ["erp.get_*", "erp.list_*"], operations = ["read"], max_records = 20 },
  { tools = ["erp.cancel_order"], critical = true },
  { tools = ["mail.*"], operations = ["read"] },
]

[roles.sales-rep]
allow = [ { tools = ["erp.*", "mail.*"], operations = ["read", "write"] } ]

[roles.intern]
allow = [ { tools = ["erp.get_stock"] } ]

[users."user:ayse.demir"]
roles = ["sales-rep"]

[users."user:elif.sahin"]
roles = ["intern"]
"""


@pytest.fixture(scope="session")
def keys():
    """One Ed25519 key pair for the whole test run: (private PEM, public PEM)."""
    return generate_key_pair()


@pytest.fixture
def issuer(keys):
    return TokenIssuer(keys[0])


@pytest.fixture
def revoked():
    """Token ids (jti) that tests can revoke."""
    return set()


@pytest.fixture
def verifier(keys, revoked):
    return TokenVerifier(keys[1], is_revoked=revoked.__contains__)


@pytest.fixture
def audit():
    log = AuditLog(":memory:")
    yield log
    log.close()


@pytest.fixture
def policy():
    return PolicyEngine.from_toml(TEST_POLICY)


class FakeClock:
    """A clock tests can move forward by hand."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def limiter(clock):
    return RateLimiter(clock)


@pytest.fixture
def app(audit, verifier, policy, limiter):
    """Gateway without an admin configured: critical calls are refused (tests/test_approval.py
    covers the approval flow with an admin)."""
    return create_app(router=ToolRouter([MockERPConnector()]), audit=audit, verifier=verifier,
                      policy=policy, limiter=limiter, admin=None, screener=None)


@pytest.fixture
def token(issuer):
    return issuer.issue(AGENT, USER, ROLE)


@pytest.fixture
def client(app, token):
    """A client that sends a valid agent token with every request."""
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


@pytest.fixture
def anonymous_client(app):
    """A client without any token."""
    return TestClient(app)


@pytest.fixture
def rpc(client):
    """Send one JSON-RPC request to /mcp and return the HTTP response."""
    counter = iter(range(1, 10_000))

    def send(method, params=None, **extra):
        body = {"jsonrpc": "2.0", "id": next(counter), "method": method}
        if params is not None:
            body["params"] = params
        return client.post("/mcp", json=body, **extra)

    return send
