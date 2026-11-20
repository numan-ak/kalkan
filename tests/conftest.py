import pytest
from fastapi.testclient import TestClient

from connectors.erp_mock import MockERPConnector
from gateway.audit import AuditLog
from gateway.router import ToolRouter
from gateway.server import create_app


@pytest.fixture
def audit():
    log = AuditLog(":memory:")
    yield log
    log.close()


@pytest.fixture
def client(audit):
    app = create_app(router=ToolRouter([MockERPConnector()]), audit=audit)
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
