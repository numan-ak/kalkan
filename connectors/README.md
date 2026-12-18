# Connectors

Tool connectors the gateway routes calls to.

- `salesforce/` — Salesforce Developer Edition via REST API (accounts, contacts, opportunities); setup in [salesforce/README.md](salesforce/README.md)
- `erp_mock/` — a small mock ERP (orders, stock, invoices with paid / open / overdue status) for reproducible tests
- `mail_mock/` — a read-only mock inbox with one poisoned email for the screening demo

A connector subclasses `Connector` in `base.py`: `tools()` returns its tool specs (name, operation,
object type, JSON schema) and `call()` runs one. The router rejects duplicate names; the gateway
core does not change when a connector is added (FR-25).
