# Requirements Traceability Matrix

Status as of 30.11.2026: 19 of 30 functional requirements implemented and verified by tests, 3 partly (FR-24, FR-29, FR-30); 128 tests pass in CI.

Each requirement is traced to the use case it serves, the design artefact that realises it, and how it is verified. Requirement texts: [requirements.md](requirements.md); interfaces: [api_design.md](api_design.md).

## Functional requirements

| Requirement | Use case | Design artefact | Verification | Status |
|---|---|---|---|---|
| FR-01 | UC-01, UC-02 | Architecture; sequence | `test_call_get_order_returns_the_order_and_writes_audit`, `test_initialize_returns_capabilities_and_version`; MCP SDK client check (D-005) | Done |
| FR-02 | UC-02 | Use-case (agent) | `test_tools_list_is_filtered_by_role_and_user`, `test_tools_list_for_an_agent_acting_for_an_intern` | Done |
| FR-03 | UC-01 | Sequence steps 10–11; request flowchart | `test_call_get_order_returns_the_order_and_writes_audit`, `test_list_orders_filters_by_status` | Done |
| FR-04 | UC-01 | Request flowchart (error collector) | `test_upstream_failure_hides_internal_detail`, `test_unknown_method`, `test_malformed_json_is_a_parse_error` | Done |
| FR-05 | UC-01 | Sequence steps 2–3; ER `agents`, `users` | `test_valid_token_gives_agent_user_and_role`, `test_missing_or_wrong_claims_are_refused` | Done |
| FR-06 | UC-01 | Request flowchart (401) | `test_request_without_token_gets_401`, `test_expired_token_is_refused`, `test_alg_none_is_refused`, `test_hs256_key_confusion_is_refused`, `test_revoked_token_is_refused` | Done |
| FR-07 | UC-04 | ER `roles`, `policies`; policies wireframe | `test_read_tool_allowed_for_role_and_user`, `test_unknown_role_is_denied` | Done |
| FR-08 | UC-04 | ER `policies`; policies wireframe | `test_tool_named_but_wrong_operation_is_denied`, `test_object_type_restriction`, `test_tighter_of_agent_and_user_record_limit_wins` | Done |
| FR-09 | UC-01 | Threat model (spoofing row) | `test_agent_never_exceeds_the_user_it_acts_for`, `test_broad_user_does_not_widen_a_narrow_agent` | Done |
| FR-10 | UC-01 | Request flowchart (429) | `test_rate_limit_returns_429_with_retry_after`, `test_rate_limit_recovers_with_time` | Done |
| FR-11 | UC-08 | Sequence `opt` 12–13; request flowchart | `test_poisoned_email_reaches_the_agent_sanitised`, `test_only_free_text_is_screened`, `test_client_merges_the_chunks_of_a_long_text` | Done |
| FR-12 | UC-08, UC-06 | Request flowchart (mask + alert) | `test_sanitize_replaces_only_the_flagged_text`, `test_block_mode_returns_a_tool_error`; alert raised in both | Done |
| FR-13 | UC-08 | Threat model (DoS row) | `test_detector_down_fails_closed_by_default`, `test_detector_down_fail_open_passes_unscreened`, `test_client_failures_mean_unavailable` | Done |
| FR-14 | UC-09 | Anomaly flowchart | Model training run (planned) | Planned |
| FR-15 | UC-06 | Anomaly flowchart; ER `alerts` | Replay of abnormal sequences (planned) | Planned |
| FR-16 | UC-09 | Anomaly flowchart (two models) | Model comparison (planned) | Planned |
| FR-17 | UC-04 | ER `policies`; request flowchart | `test_rule_marked_critical`, `test_export_is_critical_by_default`, `test_record_count_above_limit_is_critical` | Done |
| FR-18 | UC-03 | Sequence `opt` 8–9; approvals wireframe; ER `approval_requests` | `test_approved_call_runs_after_approval`, `test_rejected_call_never_runs`, `test_token_revoked_while_waiting_blocks_execution` | Done |
| FR-19 | UC-03 | Request flowchart (timeout) | `test_queue_expires_after_ttl`, `test_undecided_call_expires` | Done |
| FR-20 | UC-05 | ER `audit_logs`; sequence step 14 | `test_call_get_order_returns_the_order_and_writes_audit`, `test_poisoned_email_reaches_the_agent_sanitised` (detector column); masking (FR-22) still open | Done |
| FR-21 | UC-05 | Threat model (audit row) | `test_audit_log_has_no_update_or_delete`, `test_audit_records_survive_reopening` | Done |
| FR-22 | UC-05 | ER `audit_logs` | Masking test | Open |
| FR-23 | UC-01 | Architecture (connectors) | Salesforce integration test | Open |
| FR-24 | UC-01 | Architecture (mock ERP) | `test_cancel_open_order`, `test_export_returns_every_order` (orders and stock; invoices open) | Partly done |
| FR-25 | — | Architecture (connector interface) | `test_router_rejects_duplicate_tool_names`, `test_router_resolves_and_rejects_unknown`; `Connector` base class | Done |
| FR-26 | UC-03..07 | Use-case (admin precondition) | Login tests; ZAP scan (planned) | Planned |
| FR-27 | UC-04, UC-07 | Policies wireframe | UI test (planned) | Planned |
| FR-28 | UC-05 | Audit wireframe | UI test (planned) | Planned |
| FR-29 | UC-03 | Approvals wireframe | Admin API: `test_admin_api_requires_the_admin_token`, `test_admin_api_errors`; dashboard screen and user test (planned) | Partly done |
| FR-30 | UC-06 | Overview wireframe | Alerts API: `test_poisoned_email_reaches_the_agent_sanitised`, `test_alerts_api_needs_the_admin_token`; dashboard (planned) | Partly done |

## Non-functional requirements

| Requirement | Verification |
|---|---|
| NFR-01 | Latency benchmark (planned) |
| NFR-02 | Load test, 50 sessions (planned) |
| NFR-03 | Every MCP message is authenticated, notifications included (`test_notifications_also_need_a_token`); pentest (planned) |
| NFR-04 | Keys and admin token only from environment / git-ignored `keys/`; secret scan in CI (open) |
| NFR-05 | TLS check (planned) |
| NFR-06 | ASR direct vs through gateway (planned) |
| NFR-07 | Connector fault test (planned) |
| NFR-08 | Hold, decision and outcome of each critical call are separate, linked audit rows (`test_approved_call_runs_after_approval`) |
| NFR-09 | User test (planned) |
| NFR-10 | `docker compose up` smoke test |
| NFR-11 | `ruff` (PEP 8) and `pytest` in GitHub Actions on every push |
| NFR-12 | Cost analysis: 0 TL tooling |
