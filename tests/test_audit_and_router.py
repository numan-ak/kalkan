import pytest

from connectors.base import ArgumentError, validate_arguments
from connectors.erp_mock import MockERPConnector
from gateway.audit import AuditLog, AuditRecord
from gateway.router import ToolRouter


def _record(**overrides):
    base = dict(agent="agent:test", on_behalf_of="user:test", tool="erp.get_order",
                params={"order_id": "S-1"}, decision="allow", outcome="ok", latency_ms=1.0)
    return AuditRecord(**{**base, **overrides})


def test_audit_log_has_no_update_or_delete():
    """FR-21: the API offers append and read only."""
    public = {name for name in dir(AuditLog) if not name.startswith("_")}
    assert public == {"append", "recent", "count", "close", "query", "get", "stats", "timeline",
                      "add_listener", "by_outcome", "writable"}


def test_audit_records_survive_reopening(tmp_path):
    path = str(tmp_path / "audit.db")
    log = AuditLog(path)
    log.append(_record())
    log.append(_record(outcome="tool_error"))
    log.close()

    reopened = AuditLog(path)
    assert reopened.count() == 2
    assert reopened.recent()[0]["outcome"] == "tool_error"  # newest first
    reopened.close()


def test_router_rejects_duplicate_tool_names():
    with pytest.raises(ValueError, match="duplicate"):
        ToolRouter([MockERPConnector(), MockERPConnector()])


def test_router_resolves_and_rejects_unknown():
    router = ToolRouter([MockERPConnector()])
    connector, spec = router.resolve("erp.get_stock")
    assert spec.operation == "read"
    with pytest.raises(KeyError):
        router.resolve("sf.query")


def test_boolean_is_not_accepted_as_integer():
    spec = ToolRouter([MockERPConnector()]).resolve("erp.list_orders")[1]
    with pytest.raises(ArgumentError):
        validate_arguments(spec, {"limit": True})
