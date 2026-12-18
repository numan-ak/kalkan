# Threat Model

STRIDE analysis of the MCP Agent Gateway, mapped to OWASP Top 10 for LLM Applications (2025).
Requirement IDs refer to [requirements.md](requirements.md). The "Test" column is the plan for the
penetration and security tests later.

## 1. Scope and assets

| Asset | Where |
|---|---|
| Enterprise data (accounts, contacts, opportunities, orders, invoices) | Salesforce, mock ERP |
| Business actions (create, update, delete, bulk export) | Connectors |
| Agent and user identities, signing keys | AuthN, environment variables |
| Policies and roles | PostgreSQL `roles`, `policies` |
| Audit trail | PostgreSQL `audit_logs` |
| Administrator accounts | Dashboard |

## 2. Trust boundaries

| ID | Boundary | Crossing |
|---|---|---|
| TB-1 | AI agent → gateway | MCP `tools/call` with a token; the agent is **untrusted** (it may be manipulated by injected content) |
| TB-2 | Gateway → enterprise systems | Connector calls with service credentials |
| TB-3 | Gateway → detection service | Free-text tool output sent for screening |
| TB-4 | Administrator → dashboard / API | Browser session |
| TB-5 | Application → database | Audit and policy storage |

The key design assumption: **the agent is not trusted**, even when its owner is. An agent that read a
poisoned email behaves like an insider controlled by the attacker.

## 3. Attackers

| Attacker | Capability |
|---|---|
| A1 — Content attacker | Plants instructions in data the agent reads (email, CRM note, document) |
| A2 — Compromised / misbehaving agent | Holds a valid token, sends harmful but well-formed calls |
| A3 — Network attacker | Observes or tampers with traffic between components |
| A4 — Malicious or careless insider | Has dashboard access or tries to alter the audit trail |

## 4. STRIDE per component

| Component | STRIDE | Threat | Mitigation | Ref. | Test |
|---|---|---|---|---|---|
| AuthN | **S**poofing | Forged, replayed or expired token | Signed short-lived JWT carrying agent + user; reject missing / expired / invalid | FR-05, FR-06 | Tampered signature, expired token, `alg=none`, missing token |
| AuthN | **S**poofing | Agent acts for a user it does not represent | Token binds agent to user; effective rights ≤ user's rights | FR-05, FR-09 | Token for user A used with user B's resource |
| RBAC | **E**levation of privilege | Agent calls a tool or operation outside its role | Deny by default; role → tool → operation → object type → record limit | FR-07, FR-08, NFR-03 | Call every tool with every role; expect only allowed ones |
| Tool listing | **I**nformation disclosure | Agent discovers tools it may not use | List only allowed tools per role | FR-02 | Compare `tools/list` across roles |
| Policy engine | **T**ampering | Parameters crafted to bypass limits (huge `limit`, wildcard queries, SOQL injection) | Validate parameters against schema; enforce max record count; parameterised connector queries | FR-08, FR-23 | Oversized limits, SOQL metacharacters |
| Approval manager | **E**levation of privilege | Critical action executed without approval, or approval replayed | Critical actions held until approved; approval bound to one request; expiry | FR-17–FR-19 | Re-send an approved request; let approval expire |
| Approval manager | **R**epudiation | Administrator denies having approved | Decision, administrator and time stored in the audit log | FR-20 | Check log entries for every decision |
| Detection hook | **T**ampering | Injected instructions in tool output reach the agent (OWASP LLM01) | Free text screened before return; block or sanitise; alert | FR-11, FR-12 | Prompt-injection suite from Gözcü |
| Detection hook | **D**enial of service | Detector down → calls fail or pass unchecked | Configurable fail-open / fail-closed per policy | FR-13 | Stop the detector during a test run |
| Connectors | **I**nformation disclosure | Agent exfiltrates bulk data (OWASP LLM02, LLM06) | Record-count limits; bulk export marked critical; anomaly detection on volume | FR-08, FR-17, FR-15 | Bulk read attempts; exfiltration scenarios |
| Connectors | **D**enial of service | One failing system blocks all calls | Per-connector timeouts and isolation | NFR-07 | Make the mock ERP hang |
| Gateway endpoint | **D**enial of service | Call flooding (OWASP LLM10) | Per-agent rate limits | FR-10 | Load test above the limit, expect 429 |
| Audit log | **T**ampering / **R**epudiation | Entries edited or deleted to hide actions | Append-only table; no update / delete in the application; DB user without UPDATE / DELETE rights | FR-21, NFR-08 | Attempt update / delete through API and DB role |
| Audit log | **I**nformation disclosure | Personal data stored in clear in the log | Mask sensitive parameter values | FR-22 | Inspect stored parameters |
| Secrets | **I**nformation disclosure | Salesforce credentials or signing keys leaked | Environment variables only; never in the repository; secret scanning in CI | NFR-04 | Repository scan |
| All links | **T**ampering / **I**nfo. disclosure | Traffic intercepted (A3) | HTTPS for all external communication (Caddy in front of the gateway, D-021) | NFR-05 | `tests/test_packaging.py`: plain port on loopback only, HSTS |
| Dashboard | **S**poofing / **E**levation | Weak admin login, session theft, CSRF, XSS | Individual admin accounts, secure cookies, CSRF protection, output encoding | FR-26 | OWASP ZAP scan; manual checks |
| Anomaly module | **E**levation | Slow, low-volume misuse below rule limits | Behavioural models (Isolation Forest, LSTM) per agent; alerts; suspend agent | FR-14–FR-16, UC-06 | Replay of normal vs abnormal call sequences |

## 5. OWASP Top 10 for LLM Applications (2025) coverage

| OWASP item | Relevance | Gateway control |
|---|---|---|
| LLM01 Prompt Injection | Injected content steers the agent | Content screening (FR-11, FR-12); permissions and approvals limit the damage |
| LLM02 Sensitive Information Disclosure | Agent leaks enterprise data | RBAC, record limits, masking, anomaly detection |
| LLM05 Improper Output Handling | Agent output used as a command | Gateway validates every call against schema and policy |
| LLM06 Excessive Agency | Agent has more power than its task needs | Least privilege, per-operation policies, approvals for critical actions |
| LLM07 System Prompt Leakage | Out of scope for the gateway; handled by the agent and Gözcü | — |
| LLM10 Unbounded Consumption | Call flooding, huge queries | Rate limits, record limits |

## 6. Test results

Every row of section 4 has attacks in `pentest/attacks.py`; `python -m pentest` runs them against a
live gateway. The first run stopped 45 of 51; eight findings were fixed (D-017), and the current
run stops all 55 on SQLite and on PostgreSQL: [report](../results/pentest/report.md),
[findings and fixes](../results/pentest/findings.md). The Audit log row's "DB user without UPDATE /
DELETE rights" is the `kalkan_app` role of D-016; the Connectors' "make the mock ERP hang" is
attacks DS-02 and DS-03.

## 7. Residual risks

- An agent with legitimate rights can still misuse them slowly; the anomaly module reduces but does
  not remove this risk.
- Approval fatigue: administrators may approve without reading. The approval screen shows risk,
  detector and anomaly scores to support the decision.
- The detector can be evaded; the gateway is designed so that a missed injection still meets
  permission limits and approvals.
