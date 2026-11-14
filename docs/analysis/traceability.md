# Requirements Traceability Matrix

Status as of 14.11.2026: design complete for all 30 functional requirements; implementation starts after R2.

Each requirement is traced to the use case it serves, the design artefact that realises it, and how it is verified. Requirement texts: [requirements.md](requirements.md); interfaces: [api_design.md](api_design.md).

## Functional requirements

| Requirement | Use case | Design artefact | Verification (planned) |
|---|---|---|---|
| FR-01 | UC-01, UC-02 | Architecture; sequence | Integration test (R3) |
| FR-02 | UC-02 | Use-case (agent) | Per-role `tools/list` test (R3) |
| FR-03 | UC-01 | Sequence steps 10–11; request flowchart | Integration test (R3) |
| FR-04 | UC-01 | Request flowchart (error collector) | Error-format test (R3) |
| FR-05 | UC-01 | Sequence steps 2–3; ER `agents`, `users` | Token tests (R3); STRIDE AuthN rows |
| FR-06 | UC-01 | Request flowchart (401) | Invalid / expired / missing token tests (R3, R4 pentest) |
| FR-07 | UC-04 | ER `roles`, `policies`; policies wireframe | RBAC unit tests (R3) |
| FR-08 | UC-04 | ER `policies`; policies wireframe | Policy engine tests (R3) |
| FR-09 | UC-01 | Threat model (spoofing row) | Least-privilege test (R3) |
| FR-10 | UC-01 | Request flowchart (429) | Load test above limit (R4) |
| FR-11 | UC-08 | Sequence `opt` 12–13; request flowchart | Integration test with detector (R4) |
| FR-12 | UC-08, UC-06 | Request flowchart (mask + alert) | Injection suite (R4) |
| FR-13 | UC-08 | Threat model (DoS row) | Detector-down test (R4) |
| FR-14 | UC-09 | Anomaly flowchart | Model training run (R4) |
| FR-15 | UC-06 | Anomaly flowchart; ER `alerts` | Replay of abnormal sequences (R4) |
| FR-16 | UC-09 | Anomaly flowchart (two models) | Model comparison (R4) |
| FR-17 | UC-04 | ER `policies`; request flowchart | Policy tests (R3) |
| FR-18 | UC-03 | Sequence `opt` 8–9; approvals wireframe; ER `approval_requests` | Approval flow tests (R3/R4) |
| FR-19 | UC-03 | Request flowchart (timeout) | Expiry test (R4) |
| FR-20 | UC-05 | ER `audit_logs`; sequence step 14 | Log completeness test (R3) |
| FR-21 | UC-05 | Threat model (audit row) | Update / delete attempt test (R3) |
| FR-22 | UC-05 | ER `audit_logs` | Masking test (R3) |
| FR-23 | UC-01 | Architecture (connectors) | Salesforce integration test (R3) |
| FR-24 | UC-01 | Architecture (mock ERP) | Connector tests (R3) |
| FR-25 | — | Architecture (connector interface) | Second connector added without core change (R3) |
| FR-26 | UC-03..07 | Use-case (admin precondition) | Login tests; ZAP scan (R4) |
| FR-27 | UC-04, UC-07 | Policies wireframe | UI test (R4) |
| FR-28 | UC-05 | Audit wireframe | UI test (R4) |
| FR-29 | UC-03 | Approvals wireframe | UI test; user test (R4) |
| FR-30 | UC-06 | Overview wireframe | UI test (R4) |

## Non-functional requirements

| Requirement | Verification |
|---|---|
| NFR-01 | Latency benchmark (R4) |
| NFR-02 | Load test, 50 sessions (R4) |
| NFR-03 | Pentest against threat model (R4) |
| NFR-04 | Secret scan in CI |
| NFR-05 | TLS check (R4) |
| NFR-06 | ASR direct vs through gateway (R4) |
| NFR-07 | Connector fault test (R4) |
| NFR-08 | Log review per decision (R3) |
| NFR-09 | User test (R4) |
| NFR-10 | `docker compose up` smoke test (R3) |
| NFR-11 | CI on every push |
| NFR-12 | Cost analysis: 0 TL tooling |
