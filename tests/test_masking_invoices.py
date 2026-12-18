"""FR-22 masking in the audit log and FR-24 invoices in the mock ERP."""

import json

import pytest

from connectors.base import ArgumentError, ToolExecutionError, validate_arguments
from connectors.erp_mock import MockERPConnector
from gateway.audit import AuditLog, AuditRecord
from gateway.masking import mask, mask_text


@pytest.mark.parametrize("raw, masked", [
    ("selin.arslan@atlas-boya.example", "s***@atlas-boya.example"),
    ("Ara: 0532 123 45 67", "Ara: *** *** ** 67"),
    ("+90 532 123 45 67", "*** *** ** 67"),
    ("TC 10000000146", "TC *********46"),
    ("IBAN TR33 0006 1005 1978 6457 8413 26", "IBAN TR** **** **** **** **** **26"),
    ("kart 4111 1111 1111 1111", "kart **** **** **** 1111"),
])
def test_personal_values_are_masked(raw, masked):
    assert mask_text(raw) == masked


def test_business_identifiers_stay_readable():
    text = "S-1042 için C-104, 003g700000vcPRBAA2, F-2026-0318, 185000 TRY, 2026-12-15"
    assert mask_text(text) == text


def test_secret_keys_and_nesting():
    params = {"contact": {"email": "can.ozkan@deniz-lojistik.example", "phone": "0541 222 33 44"},
              "api_key": "abc", "Authorization": "Bearer x", "ids": ["S-1042", "zeynep@kuzey.example"]}
    out = mask(params)
    assert out["api_key"] == "***" and out["Authorization"] == "***"
    assert out["contact"]["email"] == "c***@deniz-lojistik.example"
    assert out["contact"]["phone"] == "*** *** ** 44"
    assert out["ids"] == ["S-1042", "z***@kuzey.example"]
    assert params["api_key"] == "abc"  # the original is untouched


def test_audit_log_never_stores_the_personal_data():
    log = AuditLog()
    log.append(AuditRecord(agent="agent:a", on_behalf_of="user:u", tool="sf.create_contact",
                           params={"last_name": "Kaya", "email": "mert.kaya@atlas-boya.example",
                                   "phone": "0532 123 45 67"},
                           decision="allow", outcome="ok", latency_ms=1.0))
    row = log.recent(1)[0]
    stored = row["params"] if isinstance(row["params"], str) else json.dumps(row["params"])
    assert "mert.kaya@" not in stored and "123 45" not in stored
    assert "m***@atlas-boya.example" in stored and "Kaya" in stored


def test_invoices_can_be_read_and_filtered():
    erp = MockERPConnector()
    inv = erp.call("erp.get_invoice", {"invoice_id": "F-2026-0318"})["invoice"]
    assert inv["order_id"] == "S-1043" and inv["customer_name"] == "Kuzey Plastik A.Ş."
    overdue = erp.call("erp.list_invoices", {"status": "overdue"})
    assert overdue["count"] == 2 and overdue["unpaid_total"] == {"TRY": 52800.0, "EUR": 18250.0}
    atlas = erp.call("erp.list_invoices", {"customer_id": "C-101"})["invoices"]
    assert [i["id"] for i in atlas] == ["F-2026-0311"]
    with pytest.raises(ToolExecutionError, match="not found"):
        erp.call("erp.get_invoice", {"invoice_id": "F-0"})


def test_every_invoice_points_to_a_known_order_and_customer():
    from connectors.erp_mock import data
    for inv in data.INVOICES.values():
        assert inv["order_id"] in data.ORDERS and inv["customer_id"] in data.CUSTOMERS
        assert data.ORDERS[inv["order_id"]]["customer_id"] == inv["customer_id"]


def test_invoice_status_is_validated():
    spec = next(t for t in MockERPConnector().tools() if t.name == "erp.list_invoices")
    with pytest.raises(ArgumentError):
        validate_arguments(spec, {"status": "lost"})
    assert spec.operation == "read" and spec.object_type == "invoice"
