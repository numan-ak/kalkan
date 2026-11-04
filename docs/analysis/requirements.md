# Requirements Specification

**Project:** MCP Agent Gateway
**Version:** 0.2 (Report 2 — Analysis & Design)
**Last updated:** 04.11.2026

---

## 1. Scope

The gateway sits between AI agents and enterprise systems. Agents never reach Salesforce or the ERP directly; every tool call passes through the gateway, which authenticates, authorises, screens, optionally holds for approval, forwards, and records it.

Out of scope: building an LLM or an agent (existing MCP clients are used), production deployment.

## 2. Actors

| Actor | Description |
|---|---|
| **AI agent** | MCP client acting on behalf of a user; calls tools exposed by the gateway |
| **Business user** | The person on whose behalf the agent works; owns the agent's permissions |
| **Security administrator** | Manages roles and policies, approves critical actions, reviews logs and alerts |
| **Enterprise system** | Salesforce (CRM) and the mock ERP that receive forwarded tool calls |
| **Injection detector** | External service (Tasarım project) that classifies content as attack / normal |

## 3. Functional requirements

### 3.1 Gateway core (MCP)

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | The gateway shall act as an MCP server and expose the tools of all connected enterprise systems through a single endpoint. | Must |
| FR-02 | The gateway shall list to each agent only the tools that agent's role is allowed to use. | Must |
| FR-03 | The gateway shall forward an allowed tool call to the correct connector and return the result to the agent. | Must |
| FR-04 | The gateway shall return a clear, structured error when a call is denied, without revealing internal details. | Must |

### 3.2 Authentication and authorisation

| ID | Requirement | Priority |
|---|---|---|
| FR-05 | Every agent request shall carry a signed token identifying both the agent and the business user it acts for. | Must |
| FR-06 | Requests with missing, expired or invalid tokens shall be rejected. | Must |
| FR-07 | Permissions shall be assigned to roles, and roles to agents and users (RBAC). | Must |
| FR-08 | A policy shall be able to restrict a tool by operation (read / write / delete), object type and maximum record count. | Must |
| FR-09 | An agent's effective permissions shall never exceed those of the user it acts for (least privilege). | Must |
| FR-10 | The gateway shall apply rate limits per agent. | Should |

### 3.3 Threat detection

| ID | Requirement | Priority |
|---|---|---|
| FR-11 | Tool outputs that contain free text (emails, notes, descriptions) shall be sent to the injection detector before being returned to the agent. | Must |
| FR-12 | Content classified as an attack shall be blocked or sanitised according to policy, and the event shall raise an alert. | Must |
| FR-13 | If the detector is unavailable, the gateway shall follow a configurable fail-open / fail-closed policy. | Should |
| FR-14 | The anomaly module shall learn normal tool-call behaviour per agent from the audit log. | Must |
| FR-15 | The anomaly module shall score new tool-call sequences and raise an alert above a threshold. | Must |
| FR-16 | Two anomaly models shall be implemented and compared: Isolation Forest and an LSTM sequence model. | Must |

### 3.4 Human approval

| ID | Requirement | Priority |
|---|---|---|
| FR-17 | Policies shall mark actions as critical (e.g. delete, bulk export, record count above a limit). | Must |
| FR-18 | Critical actions shall be held in an approval queue until an administrator approves or rejects them. | Must |
| FR-19 | Pending approvals shall expire after a configurable time and be rejected automatically. | Should |

### 3.5 Audit log

| ID | Requirement | Priority |
|---|---|---|
| FR-20 | Every tool call shall be logged with: timestamp, agent, user, tool, parameters, policy decision, detector result, approval status, result status, latency. | Must |
| FR-21 | Audit records shall be append-only; the application shall provide no update or delete operation for them. | Must |
| FR-22 | Sensitive parameter values (e.g. personal data) shall be masked in the log. | Should |

### 3.6 Connectors

| ID | Requirement | Priority |
|---|---|---|
| FR-23 | The Salesforce connector shall support reading, creating and updating Accounts, Contacts and Opportunities via the REST API. | Must |
| FR-24 | The mock ERP connector shall support orders, stock and invoices with seeded test data. | Must |
| FR-25 | New connectors shall be addable through a common interface without changing the gateway core. | Should |

### 3.7 Admin dashboard

| ID | Requirement | Priority |
|---|---|---|
| FR-26 | Administrators shall log in to the dashboard with their own credentials. | Must |
| FR-27 | The dashboard shall allow managing agents, roles and policies. | Must |
| FR-28 | The dashboard shall show the audit log with filtering by agent, user, tool, decision and date. | Must |
| FR-29 | The dashboard shall show the approval queue with approve / reject actions. | Must |
| FR-30 | The dashboard shall show injection and anomaly alerts. | Must |

## 4. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Performance | Mean overhead added by the gateway per tool call < 100 ms (excluding detector and enterprise system time). |
| NFR-02 | Scalability | Stable operation with at least 50 concurrent agent sessions in load tests. |
| NFR-03 | Security | Zero-trust: every request is authenticated and authorised; no implicit trust based on network location. |
| NFR-04 | Security | Secrets (Salesforce credentials, signing keys) shall be read from environment variables, never committed. |
| NFR-05 | Security | All external communication shall use HTTPS. |
| NFR-06 | Effectiveness | Attack success rate in penetration tests shall drop significantly with the gateway compared with a direct connection. |
| NFR-07 | Reliability | A failing connector shall not affect calls to other connectors. |
| NFR-08 | Auditability | Every decision shall be traceable from the audit log. |
| NFR-09 | Usability | Dashboard pages shall work on desktop browsers and show key information without extra navigation. |
| NFR-10 | Portability | The full system shall start with a single `docker compose up` command. |
| NFR-11 | Maintainability | Code shall be unit-tested and pass CI on every push. |
| NFR-12 | Cost | All components shall be free or open source (Salesforce Developer Edition is free). |

## 5. Use cases

| ID | Use case | Actor | Main flow |
|---|---|---|---|
| UC-01 | Call a tool | AI agent | Send tool call → authenticate → authorise → (detect) → forward → log → return result |
| UC-02 | List available tools | AI agent | Request tool list → receive only tools allowed for its role |
| UC-03 | Approve critical action | Security administrator | Open approval queue → review details → approve / reject |
| UC-04 | Manage roles and policies | Security administrator | Create / edit role → assign tools and limits → save |
| UC-05 | Review audit log | Security administrator | Filter log → inspect a call and its decisions |
| UC-06 | Handle alert | Security administrator | Receive injection / anomaly alert → inspect → suspend agent if needed |
| UC-07 | Register agent | Security administrator | Create agent → bind to user and role → issue token |
| UC-08 | Screen content | Gateway → Injection detector | Send tool output text → receive label → block or pass |
| UC-09 | Train anomaly model | Security administrator | Select log period → train → activate model |

## 6. Conceptual data model

Main entities (detailed ER diagram in Report 2):

| Entity | Key attributes |
|---|---|
| **User** | id, name, email, role |
| **Agent** | id, name, owner user, role, status (active / suspended) |
| **Role** | id, name, description |
| **Policy** | id, role, tool, allowed operations, object types, max records, is critical |
| **Tool** | id, connector, name, operation type |
| **Connector** | id, name, type (salesforce / erp), status |
| **AuditLog** | id, timestamp, agent, user, tool, parameters (masked), decision, detector result, approval, result status, latency |
| **ApprovalRequest** | id, audit log entry, status, requested at, decided by, decided at |
| **Alert** | id, type (injection / anomaly), severity, related audit entries, status |
