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

## D-006 · 2026-11-21 · Policies in a TOML file first, critical calls refused until approval exists
- **Plan:** Roles and policies in PostgreSQL, edited from the dashboard (ER diagram, FR-27).
- **Problem:** The database and the admin API come later (R4), but RBAC has to protect every call
  now. A half-finished approval queue would also be worse than none: a critical call must never
  slip through because the queue is missing.
- **Decision:** `gateway/policy.py` reads `config/policies.toml` (path in `GATEWAY_POLICY_FILE`),
  using the same model as the ER diagram: roles with allow rules (tool pattern, operation, object
  type, `max_records`, `critical`), users with roles. Effective permission = agent role ∩ user
  roles (FR-09); default deny; unknown keys in the file stop start-up, so a typo cannot widen a
  rule. Calls marked critical (rule, delete/export, record count above the limit) are refused with
  `-32004 approval_unavailable` until `approval.py` holds them in a queue (fail closed).
- **Impact:** RBAC is fully tested before the database exists; moving to PostgreSQL only replaces
  the loader (`PolicyEngine.from_dict`). Per-agent rate limits are kept in memory (token bucket);
  Redis is needed only for several gateway instances.

## D-007 · 2026-11-30 · Approval flow: held calls answered over SSE, interim admin token
- **Problem:** Critical calls (FR-17) must wait for a person, possibly for minutes, without the
  agent timing out and without the call ever running unapproved. The dashboard with personal
  log-ins (FR-26) comes in R4, but approvals are needed now (demo step 3).
- **Decision:** A held `tools/call` is answered with an SSE stream: MCP progress notifications
  while it waits, then the result or `-32004` (MCP Streamable HTTP allows this; checked with the
  official Python SDK client, whose `progress_callback` receives the notifications). The queue
  (`gateway/approval.py`) expires requests after 15 minutes (FR-19) and withdraws them if the agent
  disconnects, so an approval given later can never trigger a call nobody is waiting for. Before
  an approved call runs, the token's revocation is checked again. Administrators decide through
  `/api/v1/approvals` (and `scripts/approvals.py`) with one bearer token from
  `keys/admin_token` / `GATEWAY_ADMIN_TOKEN`, compared in constant time. Without it the gateway
  refuses critical calls (fail closed). Every hold, decision and outcome is a separate audit row,
  linked by request id and approval id (NFR-08).
- **Impact:** The final demo's approval step works end to end. Limits, accepted for now: the queue
  lives in memory (a restart loses pending requests, the waiting agents get an error), and the
  admin token is shared rather than personal. PostgreSQL (R4) and the dashboard log-in (FR-26)
  replace both without changing the interface.

## D-008 · 2026-11-30 · Screening tool output: every free-text string, sanitise by default, fail closed
- **Problem:** Indirect prompt injection arrives inside data the agent reads (emails, CRM notes,
  documents). The gateway must pass that text through the detector of the companion project
  (`prompt-injection-detector`) before the agent sees it (FR-11), act on what it finds (FR-12)
  and behave predictably when the detector is down (FR-13).
- **Decision:** `gateway/screening.py` walks the connector's JSON output and sends every string of
  20 or more characters that contains a space to `POST /detect/batch` (subjects included: an
  instruction fits in one line; ids, dates and addresses are skipped). Long strings are split into
  8,000-character chunks with 500 characters of overlap, batches stay within the service limits.
  A flagged string is replaced by a notice naming the alert (`sanitize`, default) or the whole
  output is withheld (`block`); each finding raises an alert (`GET /api/v1/alerts`, FR-30) and the
  audit row gets a `detector` column (`clean:0/2`, `flagged:1/2`, `unavailable:0/2`; FR-20). If the
  detector cannot be reached within 3 s the output is withheld (`GATEWAY_DETECTOR_FAILURE=closed`)
  unless an operator chooses `open`, which is then visible in every audit row.
- **Alternatives:** screening only known fields (`body`, `notes`) — misses new connectors and
  attacker-chosen fields; blocking by default — one poisoned email would stop the agent from
  reading the rest of the inbox.
- **Impact:** Demo step 2 (poisoned email) works end to end with the detector container. A new
  mock mail connector (`mail.*`, read-only) provides the inbox. Known limits: the whole string is
  removed, not only the attacking sentence (span-level removal is planned with the detector's
  window scores), and the detector's false positives on hard negatives (≈ 39 %, its D-011) reach
  the agent as removed text; both are measured in R4.
