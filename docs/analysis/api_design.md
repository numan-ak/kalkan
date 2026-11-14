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

**Critical actions (FR-17, FR-18).** The gateway keeps the stream open and sends MCP progress
notifications (`notifications/progress`, message "awaiting approval") until an administrator decides
or the request expires (default 15 minutes, FR-19). The agent then receives the result or an error.

### 1.4 Errors

Returned as JSON-RPC errors; messages are short and reveal no internal detail (FR-04).

| HTTP | JSON-RPC code | `data.reason` | When |
|---|---|---|---|
| 401 | -32001 | `unauthenticated` | Missing, expired or invalid token |
| 200 | -32003 | `forbidden` | Tool or operation not allowed for the role |
| 200 | -32004 | `approval_rejected` / `approval_expired` | Critical action rejected or timed out |
| 429 | -32029 | `rate_limited` | Per-agent rate limit exceeded (FR-10) |
| 200 | -32050 | `upstream_error` | Connector failed; other connectors unaffected (NFR-07) |

Content flagged by the detector is returned **sanitised**, with a notice in place of the removed
text, or blocked, depending on the policy (FR-12).

## 2. Admin REST API (dashboard)

Base path `/api/v1`, JSON, HTTPS. Administrators log in with their own account (FR-26); session
cookie `HttpOnly`, `Secure`, `SameSite=Strict`, plus CSRF token on state-changing requests.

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
| `GET` | `/alerts?type=injection\|anomaly` | Alerts | FR-30 |
| `POST` | `/anomaly/train` | Train on a chosen log period | FR-14, UC-09 |
| `GET` | `/health` | Liveness and component status | — |

There is deliberately **no update or delete endpoint for audit records** (FR-21).
