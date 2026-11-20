import pytest
from fastapi.testclient import TestClient

from connectors.erp_mock import MockERPConnector
from gateway.audit import AuditLog
from gateway.auth import TokenVerifier
from gateway.router import ToolRouter
from gateway.server import create_app
from gateway.tokens import TokenIssuer, generate_key_pair

AGENT = "agent:sales-assistant"
USER = "user:ayse.demir"
ROLE = "sales-agent"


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
def app(audit, verifier):
    return create_app(router=ToolRouter([MockERPConnector()]), audit=audit, verifier=verifier)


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
