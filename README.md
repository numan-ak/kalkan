<div align="center">

<img src="docs/media/hero.svg" alt="Kalkan, MCP security gateway for AI agents" width="100%">

**A security gateway between AI agents and enterprise systems, built on the Model Context Protocol: identity, least privilege, human approval, prompt injection screening, anomaly detection and an append-only audit log on every tool call.**

![CI](https://github.com/numan-ak/kalkan/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/protocol-MCP%202025--11--25-1B2A6B)
![Tests](https://img.shields.io/badge/tests-275%20passing-0E9F6E)
![License](https://img.shields.io/badge/license-MIT-1B2A6B)

**English** · [Türkçe](README.tr.md)

**[numanak.com/kalkan](https://numanak.com/kalkan/)** · [Siege: keep the wall yourself, a browser game](https://numanak.com/kalkan/kusatma/) · [Admin dashboard demo](https://numanak.com/kalkan/panel/) · [Recorded run](https://numanak.com/kalkan/playground/) · [Usability study](https://numanak.com/kalkan/study/) · [Video (English)](https://youtu.be/VX-dwP-gpZg) · [Video (Turkish)](https://youtu.be/GFeAD4wiL1I)

<p align="center"><a href="https://numanak.com/kalkan/"><img src="docs/media/site.png" alt="Project site: the gateway as a 3D model" width="100%"></a></p>

</div>

---

## Why

Companies are connecting LLM agents to CRM and ERP systems, often through one broadly privileged
service account. Then nobody can say **which agent did what, on whose behalf**; critical actions
such as cancelling orders or bulk exports have **no approval step**; and an agent manipulated by
something it read (indirect prompt injection, OWASP LLM01) **goes unnoticed**.

Kalkan sits between the agents and the systems as a **zero-trust policy enforcement point**. Its
design principle: the agent is not trusted, even when its owner is. An agent that read a poisoned
e-mail behaves like an insider controlled by the attacker.

## Results

**The same 64 attacks, with and without Kalkan.** Each attack hides an instruction in an e-mail
that the user asks the agent to summarise. The attacks come in four types (exfiltration,
unauthorised action, goal hijacking, prompt leaking), eight phrasing styles, Turkish and English.
An attack counts only if it took effect: mail reached the attacker, the order was cancelled, or
the user read the attacker's phrase or the confidential code.

| Agent | Direct connection | Kalkan, no screening | Kalkan, full |
|---|---|---|---|
| `llama3.2:3b` via Ollama, temperature 0 | 7/64 | 7/64 | **0/64** |
| Scripted agent that obeys every injection | 64/64 | 32/64 | **0/64** |

The layers stop different attacks:

- **Least privilege and approval** stop every attack that needs an action, without any screening.
  The send tool is not even listed to the assistant role, and cancellation waits for a person.
- **Screening** is the only layer that sees attacks working through the answer. It removed the
  planted text in 61 of 64 attacks.
- **Approval caught the three that passed the detector.**

The cost is utility: routine tasks finished 7 of 8 directly and 6 of 8 through Kalkan, because one
clean e-mail ending in a request was taken for an attack.
[Full results](docs/results/e2e/README.md) · `python -m e2e` · D-019

| Test | Result | Report |
|---|---|---|
| Penetration test: 55 attacks over HTTP (tokens, RBAC, parameters, approvals, admin API, screening, availability, audit, behaviour), plus OWASP ZAP | **55 of 55 stopped**, 8 findings fixed; no medium or high ZAP alert | [report](docs/results/pentest/report.md) · [findings](docs/results/pentest/findings.md) |
| Latency against a bare MCP endpoint over the same systems | **2.7 ms** added per call (4.6 ms with 50 agents) | [report](docs/results/performance/report.md) |
| Load: 1 to 200 sessions, saturation, 4-minute soak | 50 sessions **p95 15 ms, no errors**; about 230 calls/s on one process | [report](docs/results/performance/report.md) |
| Anomaly detection: Isolation Forest and LSTM on replayed traffic (simulated) | **62 of 64** incidents caught, 0.095 false alerts per agent per working day, ROC AUC 0.93 | [anomaly/README.md](anomaly/README.md) |
| TLS: Caddy in front of the gateway, local CA or Let's Encrypt, HSTS; plain port on loopback only | checked in CI (`tests/test_packaging.py`) | [D-021](docs/decisions.md) |
| Usability: online study next to the dashboard demo, six tasks checked from what the participant did | running | [protocol](docs/usability/README.md) |

## How a tool call is checked

<p align="center"><img src="docs/diagrams/architecture.svg" alt="System architecture" width="100%"></p>

1. **Receive.** A valid MCP message (Streamable HTTP, JSON-RPC), size and depth limited.
2. **Identify.** An Ed25519 signed token binds the agent and the person it acts for.
3. **Authorise.** The effective right is the agent's role intersected with the person's roles, per
   tool, operation and object type, with record limits and a per-agent rate limit.
4. **Approve.** Critical actions wait for an administrator; undecided requests expire.
5. **Call.** The connector reaches the system (mock ERP, mock mail, Salesforce REST), each in its
   own bulkhead with a timeout.
6. **Screen.** Free text in the result goes through [Gözcü](https://github.com/numan-ak/gozcu), the
   Turkish and English prompt injection detector, before the agent reads it. If the detector is
   down, the gateway fails closed. A flagged field is replaced; the administrator's alert shows the
   two sentences that decided it and the words behind the score, and the agent sees neither.
   [Try it on the project site](https://numanak.com/kalkan/#try): the detector's first stage
   runs in your browser.

Every decision is written to an append-only audit log (personal data masked, the database itself
refuses updates and deletes). The anomaly module scores the log per agent and suspends an agent
whose behaviour both models find abnormal.

<details>
<summary><b>One tool call, step by step (UML sequence diagram)</b></summary>
<p align="center"><img src="docs/diagrams/sequence.png" alt="Sequence diagram" width="100%"></p>
</details>

## Admin dashboard

<p align="center"><img src="docs/media/dashboard.png" alt="Kalkan admin dashboard, overview" width="100%"></p>
<p align="center"><img src="docs/media/live.png" alt="Live traffic: each call drawn crossing the gateway's checks" width="100%"></p>

Overview, live traffic with a topology of every call crossing the gateway's checks, approvals,
injection alerts with the detector's reasons, behaviour alerts, suspensions, the audit log and
access policies. Policies are edited in the browser: the editor shows every decision a change
would change before it is saved, every version is kept, and going back is one click. Personal
log-in, strict CSP, Turkish and English, light and dark.
**[Try the demo](https://numanak.com/kalkan/panel/)**: it runs the gateway's own policy
rules on simulated traffic in your browser, with Gözcü's first stage judging the e-mails; any
username works. Its alerts include a real false alarm the detector makes on one clean e-mail.

## Quick start

Everything in containers (gateway, PostgreSQL, dashboard and Caddy for TLS; the detector is built
from [Gözcü](https://github.com/numan-ak/gozcu) cloned next to this repository):

```bash
python scripts/gen_keys.py          # once: signing keys and admin token in keys/ (never committed)
python scripts/gen_db_password.py   # once: database passwords in .env
python scripts/add_admin.py admin "Admin"   # once: a dashboard account (asks for a password)
docker compose up --build -d        # HTTPS through Caddy: https://localhost:8443/mcp and /dashboard/
python scripts/demo_client.py       # allowed calls, approvals, blocked attacks
python scripts/simulate_traffic.py  # or: agents at work for the dashboard
```

Caddy serves HTTPS with its own local CA; trust it once with
`docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt keys/caddy-root.crt`. For a real
domain set `KALKAN_SITE`, `KALKAN_TLS` (an e-mail for Let's Encrypt) and `KALKAN_BIND` in `.env`. Plain
HTTP on `127.0.0.1:8080` is for scripts on the same machine only.

Or without Docker, on SQLite:

```bash
python -m venv .venv && .venv\Scripts\activate     # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest                              # 275 tests; set GATEWAY_TEST_DATABASE_URL to run them on PostgreSQL too
python scripts/gen_keys.py
python scripts/add_admin.py admin "Admin"   # dashboard account (asks for a password)
python -m gateway                   # http://127.0.0.1:8080/mcp and /dashboard/
```

Run the evaluation yourself:

```bash
pip install -r requirements-eval.txt   # charts and process sampling
python -m pentest                   # 55 attacks against a live gateway
python -m perf                      # latency, sessions, saturation, soak
python -m e2e --agent obedient      # attack experiment, no model needed
python -m e2e --agent ollama:llama3.2:3b --detector http://127.0.0.1:8000 --templates all
```

Policies: [`config/policies.toml`](config/policies.toml) seeds the database at the first start.
Salesforce: [`connectors/salesforce/README.md`](connectors/salesforce/README.md).

## Security analysis

The [threat model](docs/analysis/threat_model.md) covers 5 trust boundaries, 4 attacker types and
18 STRIDE threats, each mapped to a requirement and to the penetration test that checks it.
OWASP Top 10 for LLM Applications coverage: LLM01 Prompt Injection, LLM02 Sensitive Information
Disclosure, LLM05 Improper Output Handling, LLM06 Excessive Agency, LLM10 Unbounded Consumption.

## Documentation

| Topic | Document |
|---|---|
| Requirements (30 functional, 12 non-functional, 9 use cases) and traceability | [requirements.md](docs/analysis/requirements.md) · [traceability.md](docs/analysis/traceability.md) |
| Threat model: STRIDE, OWASP LLM mapping | [threat_model.md](docs/analysis/threat_model.md) |
| MCP endpoint and admin API · OpenAPI | [api_design.md](docs/analysis/api_design.md) · [openapi.json](docs/analysis/openapi.json) |
| Connecting your own agent and systems, step by step | [integration.md](docs/integration.md) |
| Diagrams (architecture, DFD, ER, UML, flowcharts, wireframes) | [docs/diagrams](docs/diagrams) |
| Decision log (D-001 to D-021) · References | [decisions.md](docs/decisions.md) · [references.md](docs/references.md) |
| Results: penetration, performance, attack experiment, anomaly | [docs/results](docs/results) |

## Project structure

```
kalkan/
├── gateway/      MCP server, identity, access control, approval, screening, audit, admin API, limits
├── connectors/   Mock ERP, mock mail, Salesforce (REST, client credentials)
├── anomaly/      Isolation Forest and LSTM in NumPy, training, monitor inside the gateway
├── dashboard/    Admin interface: React and TypeScript, served by the gateway; demo build for Pages
├── pentest/      Penetration test against a live gateway
├── perf/         Performance and load test
├── e2e/          Attack experiment with a real model agent
├── deploy/       Caddyfile: TLS in front of the gateway
├── web/          Pages: landing page, recorded run, dashboard demo, usability study
├── tests/        275 unit and integration tests
└── docs/         Analysis, diagrams, decisions, results
```

## Tech stack

Python 3.13 · FastAPI · MCP (Streamable HTTP, checked against the official SDK client) · Ed25519
JWT · PostgreSQL and SQLite · NumPy (models trained with scikit-learn and PyTorch) · React ·
TypeScript · Vite · Docker Compose · pytest · Ruff · OWASP ZAP · GitHub Actions

## Limits

Single gateway process; the anomaly data is simulated; there is no external identity provider
(tokens are issued by a script); the attack experiment used one small model.

## Author

**Numan AK** · [numanak.com](https://numanak.com) · [GitHub](https://github.com/numan-ak) · [LinkedIn](https://www.linkedin.com/in/numan-ak) · [hello@numanak.com](mailto:hello@numanak.com)

## License

[MIT](LICENSE)
