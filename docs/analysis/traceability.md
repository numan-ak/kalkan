# Requirements Traceability Matrix

Status as of 18.12.2026: all 30 functional requirements implemented and verified by tests; 269 tests pass (277 with PostgreSQL). The non-functional requirements are checked by the penetration, performance, end-to-end and usability tests below.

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
| FR-14 | UC-09 | Anomaly flowchart | `anomaly/train.py` on simulated traffic decided by the real policy; `test_simulation_is_reproducible_and_decided_by_the_real_policy`, `test_bundle_round_trip`; `docs/results/anomaly` (D-014) | Done |
| FR-15 | UC-06 | Anomaly flowchart; ER `alerts` | `test_probing_raises_one_alert_and_suspends_the_actor`, `test_a_suspension_is_in_the_audit_log_and_survives_a_restart`, `test_the_alert_explains_itself_in_units_people_read` (D-014, D-015) | Done |
| FR-16 | UC-09 | Anomaly flowchart (two models) | `test_forest_scores_equal_scikit_learn`, `test_lstm_step_equals_pytorch`; Isolation Forest vs. LSTM on labelled replays (`docs/results/anomaly`) | Done |
| FR-17 | UC-04 | ER `policies`; request flowchart | `test_rule_marked_critical`, `test_export_is_critical_by_default`, `test_record_count_above_limit_is_critical` | Done |
| FR-18 | UC-03 | Sequence `opt` 8–9; approvals wireframe; ER `approval_requests` | `test_approved_call_runs_after_approval`, `test_rejected_call_never_runs`, `test_token_revoked_while_waiting_blocks_execution` | Done |
| FR-19 | UC-03 | Request flowchart (timeout) | `test_queue_expires_after_ttl`, `test_undecided_call_expires` | Done |
| FR-20 | UC-05 | ER `audit_logs`; sequence step 14 | `test_call_get_order_returns_the_order_and_writes_audit`, `test_poisoned_email_reaches_the_agent_sanitised` (detector column); parameters masked (FR-22) | Done |
| FR-21 | UC-05 | Threat model (audit row) | `test_audit_log_has_no_update_or_delete`, `test_audit_records_survive_reopening` | Done |
| FR-22 | UC-05 | ER `audit_logs`; D-011 | `test_personal_values_are_masked`, `test_business_identifiers_stay_readable`, `test_audit_log_never_stores_the_personal_data` | Done |
| FR-23 | UC-01 | Architecture (connectors); D-009 | `test_create_update_delete`, `test_accounts_contacts_and_opportunities_can_be_created_and_updated`, `test_injection_attempt_stays_inside_the_literal`, `test_expired_token_is_renewed_once` (fake org); live run against the Developer Edition org with `scripts/seed_salesforce.py` and the demo | Done |
| FR-24 | UC-01 | Architecture (mock ERP) | `test_cancel_open_order`, `test_export_returns_every_order`, `test_invoices_can_be_read_and_filtered`, `test_every_invoice_points_to_a_known_order_and_customer` | Done |
| FR-25 | — | Architecture (connector interface) | `test_router_rejects_duplicate_tool_names`, `test_router_resolves_and_rejects_unknown`; `Connector` base class; Salesforce added without changing the gateway core (one line in `server.py`) | Done |
| FR-26 | UC-03..07 | Use-case (admin precondition) | `test_login_logout`, `test_failed_logins_are_throttled`, `test_sessions_expire_when_idle_and_at_the_end`; OWASP ZAP baseline and API scans (`docs/results/pentest/zap.md`) | Done |
| FR-27 | UC-04, UC-07 | Policies wireframe | `test_policies_and_check`, `test_the_preview_lists_every_decision_the_change_changes`, `test_a_saved_change_applies_to_the_next_call_and_is_audited`, `test_two_administrators_cannot_overwrite_each_other`, `test_going_back_saves_the_old_version_again` (D-016); usability tasks G5, G6 | Done |
| FR-28 | UC-05 | Audit wireframe | `test_audit_filters_and_live_paging`, `test_audit_time_filters_take_any_zone_and_refuse_what_is_not_a_time`; usability study (D-020) | Done |
| FR-29 | UC-03 | Approvals wireframe | Admin API: `test_admin_api_requires_the_admin_token`, `test_admin_api_errors`; `test_session_decisions_are_recorded_under_the_persons_name`; dashboard approval screen; usability task G2 (D-020) | Done |
| FR-30 | UC-06 | Overview wireframe | Alerts API: `test_poisoned_email_reaches_the_agent_sanitised`, `test_alerts_api_needs_the_admin_token`; dashboard alerts and overview screens | Done |

## Non-functional requirements

| Requirement | Verification |
|---|---|
| NFR-01 | `python -m perf`: 2.7 ms mean overhead per call with one agent, 4.6 ms with 50 (D-018, `docs/results/performance`) |
| NFR-02 | `python -m perf`: 50 concurrent sessions, p95 15 ms, no error; 4-minute soak stable (D-018) |
| NFR-03 | Every MCP message is authenticated, notifications included (`test_notifications_also_need_a_token`); `python -m pentest`: 55 attacks, all stopped (D-017) |
| NFR-04 | Keys, admin token and Salesforce secret only from environment / git-ignored `keys/` (`test_configured_only_from_environment`, `test_wrong_secret_fails_closed_without_echoing_it`, `test_env_file_is_git_ignored`); every tracked file scanned for credentials on every push (`tests/test_secrets.py`: private keys, cloud and API tokens, JWTs, secrets in assignments; `.env`, `keys/`, `*.pem` never tracked) |
| NFR-05 | Caddy terminates HTTPS in front of the gateway (local CA or Let's Encrypt), HSTS; the plain port is bound to 127.0.0.1 only (`test_other_machines_reach_the_gateway_only_over_tls`, `test_caddy_sends_hsts_and_streams_approvals`, D-021) |
| NFR-06 | `python -m e2e`: attack success 7/64 direct, 0/64 through the gateway with a real model agent; 64/64 to 0/64 with the worst-case agent (D-019) |
| NFR-07 | `test_a_connector_that_hangs_times_out_and_then_is_refused_at_once`, `test_one_hanging_system_does_not_slow_another`, `test_detector_down_fails_closed_by_default` (D-017) |
| NFR-08 | Hold, decision and outcome of each critical call are separate, linked audit rows (`test_approved_call_runs_after_approval`) |
| NFR-09 | Online usability study next to the dashboard demo: six tasks checked from the demo, SEQ, SUS, UEQ-S (D-020) |
| NFR-10 | `docker compose up --build` starts detector and gateway; `tests/test_packaging.py` checks that no secret enters image or container; demo run against the containers |
| NFR-11 | `ruff` (PEP 8) and `pytest` in GitHub Actions on every push |
| NFR-12 | Cost analysis: 0 TL tooling |
