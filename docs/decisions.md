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

