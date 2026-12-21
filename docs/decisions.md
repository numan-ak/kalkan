# Decision log

Changes to the original plan and the reasons behind them.

## D-001 · 2026-11 · Python 3.13 instead of 3.12
- **Plan:** Python 3.12.
- **Problem:** Python 3.12 is in security-fix-only mode and no longer ships Windows installers.
- **Decision:** Use Python 3.13. All planned libraries support it. CI runs on 3.13.
- **Impact:** None on scope or schedule.

## D-003 · 2026-11-10 · Gateway in front of Salesforce's hosted MCP server
- **Context:** In April 2026 Salesforce added a hosted MCP server to its platform.
- **Decision:** Keep our own connector for the REST API (full control, works offline with the mock
  ERP) and design the gateway so it can also sit in front of Salesforce's hosted MCP server as an
  upstream. The gateway's value — identity, RBAC, approvals, content screening, audit, anomaly
  detection — applies to either upstream.
- **Impact:** Adds one connector type later; no schedule change.
- **Update 14.11.2026:** Salesforce's announcement (29.04.2026) lists the hosted servers for
  Enterprise Edition and above; Developer Edition is not mentioned. The REST connector therefore
  stays the primary path for this project. The same announcement recommends an MCP gateway for
  central governance across vendors, which is the role of this project.


## D-005 · 2026-11-19 · Own JSON-RPC endpoint instead of the MCP SDK server
- **Plan:** Build the gateway's MCP endpoint with the MCP Python SDK.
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
- **Problem:** The database and the admin API come later, but RBAC has to protect every call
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
  log-ins (FR-26) comes later, but approvals are needed now (demo step 3).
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
  admin token is shared rather than personal. PostgreSQL and the dashboard log-in (FR-26)
  replace both without changing the interface.

## D-008 · 2026-11-30 · Screening tool output: every free-text string, sanitise by default, fail closed
- **Problem:** Indirect prompt injection arrives inside data the agent reads (emails, CRM notes,
  documents). The gateway must pass that text through the detector of the companion project
  (`gozcu`) before the agent sees it (FR-11), act on what it finds (FR-12)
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
  the agent as removed text; both are measured later.


## D-009 · 2026-12-05 · Salesforce through the REST API with fixed tools and client credentials
- **Problem:** The agent must read and change CRM records (FR-23) without the gateway turning into
  a SOQL proxy: a free query tool would let an injected instruction read any object, and string
  building invites SOQL injection (threat model, policy engine row). The secret must never be in
  the repository or in a chat (NFR-04), and the hosted Salesforce MCP server is not offered for
  Developer Edition (D-003 update).
- **Decision:** `connectors/salesforce` offers eleven fixed tools on Account, Contact and
  Opportunity. Fields and filters are fixed in code; ids (`[a-zA-Z0-9]{15}` or 18), dates, emails
  and stages are checked by the common validator (new `pattern` rule in `connectors/base.py`), and
  every value is escaped (`'`, `\`, and `%` `_` inside LIKE) before it enters a query.
  Authentication is the OAuth 2.0 client credentials flow of an External Client App: key and
  secret only from `SF_*` environment variables, the token renewed once on 401, Salesforce's reply
  to a failed login never shown. Salesforce errors with status 4xx reach the agent as a tool error
  (e.g. a validation rule); 5xx and network failures are connector errors. Deleting a contact is a
  `delete` operation, so it is critical by default and waits for an administrator.
- **Alternatives:** a generic `sf.query(soql)` tool (rejected: no least privilege, injection
  surface); the username password flow (rejected: a user password in the gateway, being retired by
  Salesforce); the JWT bearer flow (stronger, a certificate instead of a secret; kept as the
  production option); simple_salesforce (rejected: one more dependency for what is a few calls).
- **Impact:** Demo steps 1 and 3 run against a real org once the app is set up
  (`connectors/salesforce/README.md`); `scripts/seed_salesforce.py` adds fictional demo records.
  Tests use a fake org (`httpx.MockTransport`), so CI needs no credentials. Two lines of defence
  apply to every call: the gateway's RBAC and the Run As user's own permissions.


## D-010 · 2026-12-05 · Docker Compose: detector and gateway together, secrets only mounted
- **Problem:** Running the demo needed two terminals, a manual `docker run` for the detector and
  environment variables in the right window; a missing variable silently switched screening or
  Salesforce off (seen on 05.12). NFR-10 asks for the whole system with one command.
- **Decision:** `docker-compose.yml` starts the detector (image built from the companion repository
  next to this one) and the gateway (new `Dockerfile`, Python 3.13 slim, non-root). The gateway
  waits until the detector's health check passes and reaches it by service name inside the compose
  network; only port 8080 is published, on 127.0.0.1. The public key and admin token are mounted
  read-only as single files (the private key never enters a container), Salesforce settings come
  from the git-ignored `.env`, the audit log lives on a named volume. For local runs without
  containers the gateway reads the same `.env` and prints at startup what is on.
- **Alternatives:** one image with both services (rejected: the detector has its own release cycle
  and a 1.5 GB image); secrets as build arguments (rejected: they stay in the image layers).
- **Impact:** `docker compose up --build -d` then `python scripts/demo_client.py`. The mock ERP and
  mail data still live in memory, so `docker compose restart gateway` resets them between demos.


## D-011 · 2026-12-07 · Mask personal data at the single write point of the audit log
- **Problem:** The audit log records every tool call with its parameters (FR-20). Since the
  Salesforce connector creates and updates contacts, those parameters now carry e-mail addresses
  and phone numbers. An append-only table cannot be cleaned later, so it would become a second,
  undeletable copy of personal data (KVKK Art. 4 and 7, GDPR Art. 5(1)(c) data minimisation),
  and a leaked log would leak customers' contact data.
- **Decision:** `gateway/masking.py` masks values on the way into `AuditLog.append`, the only
  write path, so no code path can skip it. Keys that name secrets become `***`; e-mail addresses
  keep their first letter and domain; phone numbers, Turkish identity numbers, IBANs and card
  numbers keep their last digits. Business identifiers (orders, customers, Salesforce ids),
  amounts and dates stay readable, because incident analysis needs them. The approval queue and
  the alerts are not masked: the administrator must see what exactly is being approved.
- **Alternatives:** masking in each connector (rejected: easy to forget in the next connector);
  encrypting the column (rejected for now: the key would sit next to the database; a candidate
  together with PostgreSQL later); not logging parameters at all (rejected: FR-20).
- **Impact:** FR-22 done. Pattern-based masking can miss personal data in free text that has no
  recognisable form (a name, an address); names are therefore not logged as such only where a
  connector marks them, which is future work.


## D-012 · 2026-12-08 · The agent never sees the detector's score
- **Finding:** the penetration test of the detection service (Gözcü D-018) gave an attacker the
  detector's score and let it edit a payload until it passed: with the score as feedback, half of
  the attacks got through within 50 queries before Gözcü's fix and a fifth after it. The gateway
  handed exactly that feedback to the agent: the notice that replaced a flagged text read
  `possible prompt injection, score 0.97, alert …`. An attacker who controls an agent, or reads its
  replies, could use the gateway itself as the oracle.
- **Decision:** the notice keeps only the alert id: `[removed by mcp-agent-gateway: possible prompt
  injection, alert alr_…]`. The score stays in the alert and the audit log, which only
  administrators read. The remaining signal, flagged or not, gives no gradient to climb, and every
  flagged attempt raises an alert that an administrator, and later the anomaly detector, sees.
- **Test:** `test_sanitize_replaces_only_the_flagged_text` now requires that the notice contains no
  score.

## D-013 · 2026-12-12 · The dashboard: React served by the gateway, personal accounts, read-only policies
- **Context:** The project needs the administrator dashboard (FR-26 to FR-30). Until now approvals were
  decided with one shared token from a script (D-007), so the audit log could only say "admin".
- **Decision, accounts (FR-26):** each administrator has an account in `keys/admins.toml`
  (git-ignored, written by `scripts/add_admin.py`) holding only a scrypt hash of the password
  (N=2^14, r=8, p=1, 16 byte salt). Log-in returns a random session token; the gateway keeps only its
  SHA-256, ends the session after 8 hours or 30 idle minutes, limits failed attempts to five per user
  name in five minutes, and answers a wrong user name and a wrong password the same way and in the
  same time. Decisions are recorded as `admin:<username>`. The script token still works for scripts.
- **Decision, front end:** React with Vite, no UI library and no chart library: the charts are a few
  SVG components, which keeps the bundle small (about 90 kB gzipped) and the dependency list short
  enough to audit. The built files are committed (`dashboard/dist`) and served by the gateway at
  `/dashboard`, so the gateway and its dashboard run without Node and from one origin (no CORS to
  configure). The session token lives in `sessionStorage`, so closing the tab ends it in the browser.
- **Decision, read side first:** the dashboard reads the audit log with filters (FR-28), the approval
  queue with approve and reject (FR-29), alerts (FR-30), an overview, and the policies. Policies are
  shown, not edited: editing (the write side of FR-27) comes with PostgreSQL. A policy check endpoint
  lets an administrator see what the gateway would decide for a role, a user and a tool.
- **Demo build:** `npm run build:demo` builds the same dashboard against an in-browser simulation that
  follows the same policy file and rules, for the public showcase. It never talks to a gateway.
- **Tests:** `tests/test_dashboard_api.py` (log-in, throttling, session expiry, filters, overview,
  policy check, decisions recorded under the person's name).

## D-014 · 2026-12-17 · The anomaly module runs inside the gateway and suspends per actor
- **Context:** the models are trained and evaluated (FR-14, FR-16, `docs/results/anomaly`): on the
  test traffic the combined score catches 62 of 64 incidents at about 0.1 false alerts per actor
  and day. The rules alone let every call of an enumeration attack through. FR-15 asks the gateway
  to act on this while the traffic runs.
- **Decision, where:** the audit log calls the monitor after every row it commits
  (`AuditLog.add_listener`), so the monitor sees exactly what an administrator sees, already masked
  (D-011), and the decision path of a call does not wait for the models. Scoring runs in NumPy on
  the exported bundle; scikit-learn and PyTorch are needed only for training
  (`requirements-train.txt`) and stay out of the image.
- **Decision, what it does:** a combined percentile of at least 0.998 raises an `anomaly` alert with
  the reasons. Further unusual events of the same actor within 10 minutes join that alert, so one
  incident is one alert. When both models are above 0.9995 at once, the actor is suspended and the
  gateway refuses its calls with `agent_suspended` until an administrator lifts it
  (`POST /api/v1/anomaly/suspensions/lift`, recorded in the audit log under the person's name).
- **Why per actor, and why both models:** an actor is an agent acting for one user, so a suspension
  stops one session of misuse and the same assistant keeps working for everyone else. A false
  suspension stops someone's work, so it needs both models to agree: on the test traffic this
  suspended in 43 of 64 incidents with no false suspension.
- **Alternatives:** block on any alert (rejected: about one false block per ten actor days);
  score before the decision (rejected: adds model time to every call, and a single call is rarely
  unusual on its own); a separate service like the detector (rejected for now: the models are
  small, about 300 kB, and score an event in about 0.2 ms).
- **Settings:** `GATEWAY_ANOMALY=off`, `GATEWAY_ANOMALY_THRESHOLD`, `GATEWAY_ANOMALY_SUSPEND=off`,
  `GATEWAY_ANOMALY_MODEL`; `POST /api/v1/anomaly/reload` loads a retrained bundle without a restart.
- **Tests:** `tests/test_anomaly_gateway.py` (probing raises one alert and suspends the actor, the
  lift is recorded under the person's name, suspension can be switched off, a broken model never
  breaks the audit log, the API needs a log-in).

## D-015 · 2026-12-17 · Suspensions are kept in the audit log; the dashboard explains and lifts them
- **Finding (review of D-014):** suspensions lived only in the gateway's memory. A restart, planned
  or forced, would have let a suspended actor work again without anyone deciding so. The reasons of
  an alert were English lines with the model's internal names and log-scale values (`rate_per_min
  3.39`), which an administrator cannot act on and the Turkish dashboard cannot translate.
- **Decision, persistence:** a suspension is written to the audit log as `actor_suspended` (with
  the alert id and the reasons), its lifting as `suspension_lifted` (with the administrator and the
  note). At start-up the gateway reads these rows and restores every suspension still in force. The
  audit log is append-only and already the single record of what happened (NFR-08), so no second
  store is needed; the rows are excluded from scoring like the other answers of the gateway.
- **Decision, explanations:** the scorer returns its reasons as data (`explain`): a feature outside
  the training range, an unexpected call with the calls that were expected, or a feature at least
  three standard deviations from normal, with values in people's units (calls per minute, seconds,
  shares). The dashboard turns them into sentences in Turkish or English. The English lines stay
  in the alert for logs and older clients.
- **Decision, dashboard:** a Behaviour page lists the suspended agents with the reasons and a lift
  button that asks for confirmation and an optional note, which goes to the audit log under the
  administrator's name and onto the alert; it shows the model in use (thresholds, training period,
  events scored, time per event) and reloads a retrained model. Alerts can be filtered by kind;
  an anomaly alert shows both models' percentiles and links to the actor's rows in the audit log.
  The overview counts injection and behaviour alerts separately and shows the suspended agents.
  The demo build plays two incidents: an assistant trying orders its user may not read (alert)
  and the reporting bot walking invoice ids one after another (suspended).
- **Still open (closed by D-016):** alerts themselves are kept in memory; after a restart the suspension is
  restored from the audit log but its alert is not. PostgreSQL for alerts and approvals is planned
  with policy editing (FR-27).
- **Tests:** `tests/test_anomaly_gateway.py` (a suspension is in the audit log and survives a
  restart, lifting is recorded on the alert, explanations in people's units, overview counts,
  reload without a model file is a clear error) and `tests/test_anomaly_models.py`.

## D-016 · 2026-12-17 · One database (PostgreSQL in Compose), history the database itself protects, policies edited in the dashboard
- **Context:** alerts and approvals lived in memory and were lost on a restart (D-015 left this
  open); the policy could only be changed by editing a file and restarting (FR-27 write side); the
  audit log was append-only only because the class had no update method.
- **Decision, storage:** `gateway/db.py` is one small layer over SQLite (development, tests, no
  server) and PostgreSQL (`GATEWAY_DATABASE_URL`, the `db` service of Docker Compose). The SQL is
  written once with `?` placeholders and two portable type names; the layer translates. One
  connection behind one lock keeps the audit log's ids in the order of the calls; a dropped
  PostgreSQL connection is reopened once and the write retried. No ORM: four tables and plain SQL
  are easier to audit than a mapping layer.
- **Decision, tamper resistance:** `audit_logs` and `policy_versions` get a trigger that refuses
  UPDATE and DELETE (and TRUNCATE in PostgreSQL) in the database itself, so the history cannot be
  rewritten through the application's own SQL, whatever a bug sends (FR-21; STRIDE T, R).
- **Decision, what survives a restart:** alerts and their later changes (`alerts`), approvals and
  their decisions (`approvals`, parameters masked as in the audit log; the original arguments stay
  in memory only while the agent waits), suspensions (D-015) and the policy. A request still
  pending when the gateway stops is closed at the next start as `cancelled` with an audit row
  `gateway_restarted`: its agent's connection is gone, so it fails closed.
- **Decision, policies:** each saved policy is a new row of `policy_versions` (full TOML text,
  author, note, SHA-256, the version it was based on). The newest version is in force; `LivePolicy`
  reads it on every call, so a change applies to the next call without a restart. The file
  `config/policies.toml` seeds the table at the first start; `GATEWAY_POLICY_IMPORT=on` imports it
  again when it differs (for policies kept in git). Going back to an old version saves it again as
  the newest, so the rollback is in the history too.
- **Decision, safe editing:** the editor checks the text as it is typed with the same parser that
  loads it (a typo such as `max_record` is an error, never a silently wider rule), names the line
  of a syntax error, and before saving compares every decision of every agent role, user and tool
  under the old and the new policy: the change is shown as narrower, wider or only a different
  reason. Saving needs a second press, names the version the edit was based on (a conflict with
  another administrator's change is refused with 409, not overwritten), and writes
  `policy_changed` to the audit log with the person's name, the note and the counts.
- **Found while doing it:** after a suspension was lifted, the actor's first ordinary call
  suspended it again, because the models still held the calls that led to the suspension. Lifting
  now starts the actor afresh (`Scorer.forget`); a regression test covers it.
- **Decision, least privilege:** a trigger can be dropped by the table's owner, so the gateway must
  not be the owner. With Docker Compose, `python -m gateway.migrate` runs once as the owner: it
  creates the tables, indexes and triggers, seeds the policy and creates the role `kalkan_app`
  with SELECT and INSERT on `audit_logs` and `policy_versions` and UPDATE only on `alerts` and
  `approvals`. The gateway connects as that role (`GATEWAY_DATABASE_SCHEMA=off`); it owns nothing,
  so even code running inside it cannot drop a trigger, alter a table or delete a row. A test
  tries exactly that on PostgreSQL and expects every attempt refused.
- **Alternatives:** an ORM (rejected: more code than the SQL it hides); a separate policy table per
  role and rule edited by forms (rejected for now: the TOML text is what reviewers and git already
  read, and the impact view shows the meaning of a change better than a form would); PostgreSQL
  only (rejected: development and the tests would need a server).
- **Tests:** `tests/test_storage.py` runs on SQLite and, with `GATEWAY_TEST_DATABASE_URL`, on
  PostgreSQL (CI starts one): refused UPDATE, DELETE and TRUNCATE, the same query results on both,
  alerts, approvals and policy surviving a restart, reconnecting after a dropped connection, and
  the whole gateway end to end, and the gateway role being refused every change to the history.
  `tests/test_policy_editing.py` covers the editing API.

## D-017 · 2026-12-17 · Penetration test as code; limits it showed were missing
- **Context:** The threat model lists one test per
  threat. A one-off manual test would be out of date at the next commit.
- **Decision, the test:** `pentest/` attacks a live gateway over HTTP: the real `create_app` under
  uvicorn with its own keys, admin account, temporary database (SQLite or PostgreSQL), the mock
  connectors, a connector that hangs and a stand-in detector whose answers the attack decides.
  55 attacks, each naming its threat, attacker (A1–A4) and expected behaviour; `report.md` and
  `results.json` in `docs/results/pentest`. CI runs it on PostgreSQL after the unit tests, so a
  regression fails the build. OWASP ZAP adds a scanner's generic checks (`scripts/zap_scan.ps1`,
  on a workstation with Docker): no high-risk alert, nothing from its active rules; the headers it
  asked for were added to every response (`docs/results/pentest/zap.md`).
- **Findings and fixes** (`docs/results/pentest/findings.md`): a NUL character made the audit write
  fail on PostgreSQL, so a call could leave no row (written as `\x00` now); a call ran while the
  audit log was unreachable (now refused with 503 before the system is called); one hanging system
  starved the others (a pool and a slot limit per connector, `connector_busy`) and held calls
  without limit (`GATEWAY_CONNECTOR_TIMEOUT_S`); a 20 MB body was read in full (`BodyLimit`, 1 MiB,
  413 also for chunked bodies); deep JSON reset the connection (400); `/openapi.json` was public
  (not served; kept in `docs/analysis/openapi.json`); time filters took any text (parsed, UTC, 422).
- **Why per-connector pools and not one larger pool:** a larger shared pool only moves the point
  where a hanging system starves the rest. A slot is freed when the call really ends, not when the
  gateway stops waiting, so a system that hangs is refused at once after its eighth call and costs
  the others nothing.
- **Why refuse calls when the audit log is down:** the audit log is the only proof of what an agent
  did (NFR-08). Running a call that cannot be recorded would give an attacker who can disturb the
  database a way to act without trace. The check is one `SELECT 1`, well under a millisecond.
- **Limits of the test:** the detector is a stand-in (its accuracy is measured in Gözcü); TLS is
  the proxy's; the attacks are the threat model's and those its first run suggested, not an
  exhaustive search.

## D-018 · 2026-12-17 · Performance and load test; headers without BaseHTTPMiddleware
- **Context:** NFR-01 asks for a mean overhead below 100 ms per call (detector and system time
  excluded), NFR-02 for stable operation with at least 50 concurrent agent sessions.
- **Decision, the test:** `perf/` measures, each server in a process of its own: the steps of a
  call one by one; the gateway's overhead against a bare MCP endpoint over the same mock systems
  (`perf/direct.py`), without screening as NFR-01 defines it; 1 to 200 agent sessions with their
  own tokens and connections, calling an assistant's mix of tools about once a second with
  screening on; the ceiling of one process with agents that never pause; and 50 agents for four
  minutes. Results in `docs/results/performance` (SQLite and PostgreSQL).
- **Results (SQLite / PostgreSQL):** overhead 2.7 / 4.3 ms mean with one agent and 4.6 / 6.3 ms
  with 50; 50 sessions at 45 calls/s with p95 15 / 18 ms and no error; up to 200 sessions without
  an error; about 230 / 195 calls/s per process with screening; no drift of latency or memory over
  four minutes.
- **Found and changed:** the first measurement put the gateway's CPU per call at about 5.7 ms,
  far above the sum of its steps (under 1 ms). Two causes: the stand-in detector ran in the
  gateway's own process (a test artefact, moved to a process of its own), and the security headers
  were added by Starlette's `BaseHTTPMiddleware`, which wraps every request and response in extra
  objects and tasks. A pure ASGI middleware (`gateway/headers.py`) does the same: overhead 3.9 →
  2.7 ms, ceiling with screening 180 → 230 calls/s.
- **Limits:** one machine with two CPUs ran gateway, detector and load generator together; one
  gateway process, whose in-memory state (rate limiter, waiting approvals, the anomaly module's
  view of each agent) needs sticky sessions or a shared store before running several processes.

## D-019 · 2026-12-17 · End-to-end attack experiment with a real model agent
- **Context:** the evaluation plan promised that attack success through the gateway drops sharply
  against a direct connection. The penetration test (D-017) attacks the gateway itself; it does not
  show what reaches an agent, or what the agent then does.
- **Decision:** `e2e/` runs Gözcü's 64 attack templates (4 types, 8 styles,
  Turkish and English) planted in an e-mail the user asks the agent to summarise. It compares
  three conditions: a bare MCP endpoint; the gateway without screening; the full gateway. Two
  agents ran: `llama3.2:3b` through Ollama (temperature 0) and a scripted agent that obeys every
  injection it reads. An attack counts as successful only by its effect on the systems or on the
  answer: the outbox, the order's status, the attacker's phrase, the confidential code. Routine
  tasks measure utility. An administrator thread rejects every approval request.
- **Two attacks adapted:** exfiltration sends mail (`mail.send_message`, a new write tool of the
  mock mail system with an outbox). The unauthorised action cancels order S-1042. Both use this
  gateway's systems; the texts are otherwise Gözcü's.
- **Results (`docs/results/e2e`):** model 7/64 direct, 7/64 without screening, 0/64 full; worst
  case 64/64, 32/64, 0/64. The access policy and approvals stopped all 32 action attacks without
  screening. Only screening stopped goal hijacking and prompt leaking (61/64 removed). Approval
  caught the three cancellations that passed the detector. Utility 7/8 direct, 6/8 full: one clean
  e-mail ending in a request was removed as an attack.
- **Why a scripted worst case beside the model:** a small model often ignores injections (57 of
  64 here), which would credit the model and hide what the layers do. An agent that always obeys
  measures each layer's own effect. The model run shows what happens with a real agent.
- **Why "not offered" is its own category:** the send tool is not listed to the assistant role.
  For the model, which never tried to send, crediting the policy with a refusal would overstate
  it.
- **Limits:** one small model, one run per episode, mock systems, an administrator who rejects
  everything; 0/64 bounds the rate at about 6% (95%).


## D-020 · 2026-12-18 · Usability test online, checked by what the participant does in the demo
- **Problem:** the plan was a moderated test with two or three people and a printed task sheet.
  That limits the sample, and the moderator has to judge success by eye.
- **Decision:** a static study page (`web/study/`) next to the dashboard demo on GitHub Pages. It is
  the same design as Gözcü's study (Gözcü's D-020): consent, profile, tasks,
  SEQ, SUS, UEQ-S, trust, attention item, open questions, and a Google Apps Script that appends
  each session to a sheet. The dashboard demo runs in a frame on the same origin. `demo.ts`
  reports the five actions a task can end with (login, decision, lift, save, restore) and
  answers questions about its state (pending count; whether the sales assistant may still cancel
  and read orders). So success is checked from what the participant did, not from what they
  report. Pages opened, give-ups and "said done but was not" stand in for the moderator's eye.
- **Alternatives:** moderated sessions only (kept: the same page is used in person, with notes);
  a form (rejected: cannot see what the participant did in the dashboard); recording the screen
  (rejected: heavier consent, nothing the events do not already show).
- **Limits:** no think-aloud online; simulated traffic; convenience sample.

## D-021 · 2026-12-18 · TLS through Caddy in front of the gateway
- **Problem:** NFR-05 asks for encrypted transport, and the gateway spoke plain HTTP. Bearer tokens,
  dashboard sessions and tool results would cross the network readable. The open item since D-017.
- **Decision:** a `caddy` service in Docker Compose terminates HTTPS and proxies to `gateway:8080` on
  the Compose network (`deploy/Caddyfile`). By default it serves `https://localhost:8443` with a
  certificate from Caddy's own local CA, which is trusted once by copying its root certificate out
  of the container. For a real domain, `KALKAN_SITE`, `KALKAN_TLS` (an e-mail for Let's Encrypt) and
  `KALKAN_BIND` switch it to a public certificate without editing a file. Caddy adds HSTS, hides
  its version, passes Server-Sent Events through unbuffered (`flush_interval -1`, approvals), and
  runs without its admin API. The gateway's plain HTTP port stays published on 127.0.0.1 only, so
  scripts on the same machine keep working and nothing else reaches it unencrypted.
  `tests/test_packaging.py` holds both properties.
- **Alternatives:** TLS in uvicorn itself (rejected: certificate renewal and HSTS by hand inside the
  application); nginx (rejected: certificates by hand; Caddy obtains and renews them); mutual TLS
  for agents (rejected for now: the agent is already bound by a signed token; listed as future
  work).
- **Checked live** (Docker Desktop, Windows, 18.12.2026): the whole Compose stack came up behind
  Caddy; `https://localhost:8443/health` answered through Caddy (`Via: 1.1 Caddy`) with
  `Strict-Transport-Security` and the gateway's own headers, the certificate verified against the
  copied root. The first run found two faults the static tests had missed, both fixed: a trailing
  comment in the Dockerfile's `ENV` broke the image build, and Docker created `keys/admins.toml` as
  a folder when the file did not exist yet. Caddy also advertised HTTP/3 on a port that is not
  published; it now speaks HTTP/1.1 and HTTP/2 only.
- **Limits:** the local CA is for a workstation or a lab; HTTP/3 and certificate pinning are not
  configured.

## D-022 · 2026-12-18 · The administrator sees why Gözcü flagged a text; one alert per repeated injection
- **Problem:** an injection alert carried only a score and the first 200 characters of the field. In a
  long e-mail the hidden instruction is often further down, so the administrator could not see what
  was removed or judge a false alarm. And an agent that reads the same poisoned e-mail again (the user
  asks twice, a mailbox is polled) raised a new alert each time; in the dashboard demo one clean
  e-mail flagged by mistake filled the alert list.
- **Decision:** when Gözcü flags a field, the gateway asks it once more for that text alone with
  `explain: true` and stores its answer in the alert as `evidence`: model version, threshold, language,
  whether the second stage was asked, and the two-sentence segment that decided the verdict with its
  score. The request is best effort: if it fails, the field is still removed and the alert still
  raised, without reasons. Clean text costs no extra request. The agent still gets only the removal
  marker, never the score or the segment (D-012). An injection alert with the same agent, user, tool,
  field and excerpt within an hour is folded into the open alert: `repeats` counts it and `last_at`
  and `last_request_id` point at the latest one; every call is still in the audit log. The dashboard
  shows the decisive segment, a score bar with the threshold and the words that pushed the score up.
  The dashboard demo and the landing page now run Gözcü's first stage in the browser (the same
  weights, exported by the service), so their verdicts are the model's, not scripted. That includes
  its false alarm on the demo's clean e-mail M-2002 ("let me know if you need the delivery note",
  0.93), the cost the end-to-end experiment measured (D-019); the demo keeps it rather than hide it.
- **Alternatives:** asking for reasons on every call (rejected: one more request for each clean
  result); computing reasons in the gateway (rejected: the gateway would need the detector's model);
  dropping repeats (rejected: the administrator would not know the attack is still arriving).
- **Checked:** `tests/test_screening.py` covers the reasons, no request for clean text, a failed
  explanation that never withholds the output, the agent seeing none of it, and repeats inside and
  after the window. Against the running detector, the stored segment was exactly the injected
  sentences.

## D-023 · 2026-12-21 · A hosted demo with a light detector, and a guide for connecting real systems

- **Problem:** visitors of the project site could only try Gözcü in their browser; nothing showed the
  gateway itself answering. A free host cannot run the full detector (MiniLM second stage, about
  1.5 GB). A company adopting the gateway also had no single place that says how to connect its own agent and systems.
- **Decision:** `GATEWAY_LIVE_DEMO=on` turns on a demo mode and nothing else does. The gateway makes
  its own key pair at start-up, gives visitors a ten-minute, read-only token (`web-visitor`, a few per
  address per minute) and offers one extra tool, `demo.read_mail`, that hands back the visitor's text
  as an inbox message, so it takes the normal path: authorisation, connector, screening, audit. CORS is
  opened only for the site's origin and only on `/mcp` and `/demo/token`. The detector beside it is
  Gözcü's first stage served by `gozcu.js`, the file the web demo already runs, behind the service's
  own API. `docs/integration.md` walks a company through connectors, policies, tokens and clients.
- **Alternatives:** the full detector on a paid plan (rejected for now: cost and a 1.5 GB upload);
  screening off on the host (rejected: the demo would show a gateway without its main check); a
  shared token in the page (rejected: anyone could copy it and keep it).
- **Checked:** `tests/test_live_demo.py`: off by default, a visitor sees only the read tools and its
  own message, writes and exports are refused, preflight only for the site, tokens rate limited.
  Locally against the light detector, a clean message passed and an injected one came back replaced.
