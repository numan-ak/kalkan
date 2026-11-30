# API Design

The gateway has two interfaces: the **MCP endpoint** used by AI agents and the **admin REST API**
used by the dashboard. Requirement IDs refer to [requirements.md](requirements.md).

## 1. MCP endpoint (agents)

| | |
|---|---|
| Transport | MCP Streamable HTTP: `POST /mcp`, JSON-RPC 2.0; the server may answer with an SSE stream |
| Authentication | `Authorization: Bearer <JWT>` on every request (FR-05, FR-06, NFR-03) |
| Methods | `initialize`, `tools/list` (FR-02), `tools/call` (FR-01, FR-03) |

### 1.1 Token claims

| Claim | Meaning |
|---|---|
| `sub` | Agent id, e.g. `agent:sales-assistant` |
| `act.sub` | Business user the agent acts for, e.g. `user:ayse.demir` |
| `role` | Agent role, e.g. `sales-assistant` |
| `iat`, `exp` | Issued / expires; lifetime ≤ 1 hour |
| `jti` | Unique token id, used to revoke a suspended agent's token |

Signed with an asymmetric key (RS256 or EdDSA); the `none` algorithm is rejected. Effective rights
are the intersection of the role's policy and the user's rights (FR-09).

### 1.2 `tools/list`

Returns only the tools the agent's role may use (FR-02). Tool names are prefixed by connector:
`sf.query`, `sf.update_case`, `erp.get_order`, `erp.export`, …

### 1.3 `tools/call`

```json
{ "jsonrpc": "2.0", "id": 7, "method": "tools/call",
  "params": { "name": "sf.update_case", "arguments": { "id": "500XX0000012", "status": "Closed" } } }
```

Processing order (see the sequence diagram and the request flowchart): authenticate → authorise →
rate limit → approval if critical → connector call → screen free text with the injection
detector → write audit record → return.

**Critical actions (FR-17, FR-18).** The gateway files an approval request and answers with an
SSE stream (`Content-Type: text/event-stream`). While the request waits it sends MCP progress
notifications every 5 s (`notifications/progress`, message "awaiting approval apv_…") if the agent
sent `_meta.progressToken`, otherwise SSE comment lines that keep the connection alive. When an
administrator decides, or the request expires (default 15 minutes, `GATEWAY_APPROVAL_TTL_S`,
FR-19), the last event carries the JSON-RPC result or error and the stream closes. A client that
does not accept `text/event-stream` gets the same final answer as plain JSON. Before an approved
call runs, the token is checked for revocation again. If the agent disconnects while waiting, the
request is withdrawn (`cancelled`) so it can never run later.

### 1.4 Errors

Returned as JSON-RPC errors; messages are short and reveal no internal detail (FR-04).

| HTTP | JSON-RPC code | `data.reason` | When |
|---|---|---|---|
| 401 | -32001 | `unauthenticated` | Missing, expired or invalid token |
| 200 | -32003 | `forbidden` | Tool or operation not allowed for the role |
| 200 | -32004 | `approval_rejected` / `approval_expired` | Critical action rejected or timed out |
| 200 | -32004 | `approval_unavailable` | Critical action, but no administrator is configured (fail closed) |
| 200 | -32001 | `token_revoked` | Token revoked while the critical action waited for approval |
| 429 | -32029 | `rate_limited` | Per-agent rate limit exceeded (FR-10) |
| 200 | -32050 | `upstream_error` | Connector failed; other connectors unaffected (NFR-07) |

**Screening (FR-11 – FR-13, D-008).** After the connector answers, every free-text string in its
output (≥ 20 characters with a space) is sent to the detection service (`GATEWAY_DETECTOR_URL`,
`POST /detect/batch`). A string classified as an attack is replaced by
`[removed by mcp-agent-gateway: possible prompt injection, score 0.96, alert alr_…]`
(`GATEWAY_DETECTOR_MODE=sanitize`, default) or the whole output is withheld and the agent gets a
tool result with `isError: true` (`block`). If the detector does not answer within
`GATEWAY_DETECTOR_TIMEOUT_S` (3 s), the output is withheld (`GATEWAY_DETECTOR_FAILURE=closed`,
default) or passed on unscreened (`open`). Every finding raises an alert; the audit row records
the result in its `detector` column. `GET /health` shows the screening setting.

## 2. Admin REST API (dashboard)

Base path `/api/v1`, JSON, HTTPS. Administrators log in with their own account (FR-26); session
cookie `HttpOnly`, `Secure`, `SameSite=Strict`, plus CSRF token on state-changing requests.

**Implemented so far (R3):** the approval endpoints and `GET /alerts`, protected by an interim administrator bearer
token until the dashboard log-in exists (D-007). Responses: `401` wrong or missing token, `404`
unknown id, `409` already decided / expired / cancelled, `422` invalid body, `503` no
administrator configured. An approval record holds: `id`, `agent`, `on_behalf_of`, `role`,
`tool`, `operation`, `object_type`, `params`, `reason` (`critical_rule`, `critical_operation`,
`record_limit`), `created_at`, `expires_at`, `status` (`pending`, `approved`, `rejected`,
`expired`, `cancelled`), `decided_by`, `decided_at`, `note`.

| Method | Path | Purpose | Req. |
|---|---|---|---|
| `POST` | `/auth/login`, `/auth/logout` | Administrator session | FR-26 |
| `GET` `POST` | `/agents` | List / register agents | UC-07 |
| `POST` | `/agents/{id}/token` | Issue a token bound to user and role | FR-05, UC-07 |
| `POST` | `/agents/{id}/suspend` | Suspend agent, revoke its tokens | UC-06 |
| `GET` `POST` `PUT` | `/roles`, `/policies` | Manage roles and policies | FR-07, FR-08, FR-27 |
| `GET` | `/audit-logs?agent=&user=&tool=&decision=&from=&to=` | Filter the audit log | FR-28 |
| `GET` | `/audit-logs/{id}` | One record with its decisions | UC-05 |
| `GET` | `/approvals?status=pending` | Approval queue | FR-29 |
| `POST` | `/approvals/{id}/decision` | `{ "decision": "approve" \| "reject", "note": "…" }` | FR-18, FR-29 |
| `GET` | `/alerts?type=injection\|anomaly` | Alerts (newest first): `id`, `kind`, `agent`, `on_behalf_of`, `tool`, `request_id`, `action`, `details` (`path`, `score`, first 200 characters) | FR-30 |
| `POST` | `/anomaly/train` | Train on a chosen log period | FR-14, UC-09 |
| `GET` | `/health` | Liveness and component status | — |

There is deliberately **no update or delete endpoint for audit records** (FR-21).
