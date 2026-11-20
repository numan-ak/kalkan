# Decision log

Changes to the original plan and the reasons behind them. Each entry feeds the
"change management" and "problems and solutions" sections of the interim reports.

## D-001 · 2026-11 · Python 3.13 instead of 3.12
- **Plan:** Python 3.12 (R1).
- **Problem:** Python 3.12 is in security-fix-only mode and no longer ships Windows installers.
- **Decision:** Use Python 3.13. All planned libraries support it. CI runs on 3.13.
- **Impact:** None on scope or schedule.

## D-003 · 2026-11-10 · Gateway in front of Salesforce's hosted MCP server
- **Context:** In April 2026 Salesforce added a hosted MCP server to its platform.
- **Decision:** Keep our own connector for the REST API (full control, works offline with the mock
  ERP) and design the gateway so it can also sit in front of Salesforce's hosted MCP server as an
  upstream. The gateway's value — identity, RBAC, approvals, content screening, audit, anomaly
  detection — applies to either upstream.
- **Impact:** Adds one connector type in R3; no schedule change.
- **Update 14.11.2026:** Salesforce's announcement (29.04.2026) lists the hosted servers for
  Enterprise Edition and above; Developer Edition is not mentioned. The REST connector therefore
  stays the primary path for this project. The same announcement recommends an MCP gateway for
  central governance across vendors, which is the role of this project.


## D-005 · 2026-11-19 · Own JSON-RPC endpoint instead of the MCP SDK server
- **Plan:** Build the gateway's MCP endpoint with the MCP Python SDK (R1 tech stack).
- **Problem:** The SDK server hides request handling inside its own session machinery. The
  gateway must run authentication, policy, approval, screening and audit between "request
  received" and "connector called", and return its own error codes (api_design.md §1.4).
- **Decision:** Implement the server side of MCP Streamable HTTP for the methods the gateway
  needs (`initialize`, `ping`, `tools/list`, `tools/call`) on FastAPI, so every security step is
  explicit in `gateway/server.py`. Compatibility is checked with the official MCP Python SDK
  client (protocol 2025-11-25): handshake, tool listing and tool calls work unchanged.
- **Impact:** About 150 lines more code; full control over the security pipeline. The SDK client
  is used to check compatibility after protocol-level changes.
