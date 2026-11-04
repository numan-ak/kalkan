<div align="center">

# MCP Agent Gateway

**A security gateway that lets AI agents use enterprise systems through the Model Context Protocol — with access control, human approval, audit logging and AI-based threat detection on every tool call.**

![Status](https://img.shields.io/badge/status-in%20development-F2B33D)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/protocol-MCP-1B2A6B)
![License](https://img.shields.io/badge/license-MIT-1B2A6B)

**English** · [Türkçe](README.tr.md)

</div>

---

## Overview

Companies are connecting LLM agents to CRM and ERP systems. In practice an agent often runs on a single, broadly privileged service account, which means:

- there is no record of **which agent did what, on whose behalf**,
- critical actions such as deleting records or bulk exports have **no approval step**,
- a manipulated or misbehaving agent **goes unnoticed**.

The [Model Context Protocol (MCP)](https://modelcontextprotocol.io) standardises how agents reach tools, and recent research documents serious security gaps in its ecosystem. This project places a **zero-trust policy enforcement point** between agents and enterprise systems.

## Architecture

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#F3F5FA","primaryBorderColor":"#1B2A6B","primaryTextColor":"#1B2A6B","lineColor":"#4A63B5","fontFamily":"arial"}}}%%
flowchart LR
    AG["AI agent<br/>(MCP client)"] --> AUTH

    subgraph GW["MCP Agent Gateway"]
        direction TB
        AUTH["Authentication"] --> RBAC["Role-based<br/>access control"]
        RBAC --> DET["Injection<br/>detection"]
        DET --> APR["Human approval<br/>(critical actions)"]
        APR --> RT["Connector<br/>router"]
    end

    RT --> SF["Salesforce<br/>REST API"]
    RT --> ERP["Mock ERP<br/>service"]

    GW -. every decision .-> LOG[("Audit log<br/>PostgreSQL")]
    LOG --> AN["Anomaly detection<br/>Isolation Forest · LSTM"]
    AN --> DB["Admin dashboard"]
    APR <-. approval queue .-> DB

    style GW fill:#F3F5FA,stroke:#1B2A6B
    style DET fill:#1B2A6B,stroke:#1B2A6B,color:#FFFFFF
    style AN fill:#1B2A6B,stroke:#1B2A6B,color:#FFFFFF
```

## Components

| Component | Description |
|---|---|
| **Gateway core** | MCP server acting as the single entry point for agents; routes tool calls to connectors |
| **Access control** | Token-based authentication, role-based access control, least privilege — following NIST SP 800-207 zero-trust principles |
| **Human approval** | Critical actions wait in an approval queue until an administrator confirms them |
| **Audit log** | Every tool call recorded: agent, user, tool, parameters, decision, result, timestamp |
| **Injection detection** | Uses the [Prompt Injection Detector](https://github.com/numanak-b221210105/prompt-injection-detector) service to screen content before it reaches the agent |
| **Anomaly detection** | Learns normal agent behaviour from tool-call sequences; compares Isolation Forest with an LSTM sequence model |
| **Connectors** | Salesforce Developer Edition (REST API) and a mock ERP for reproducible tests |
| **Admin dashboard** | Roles and policies, audit logs, approval queue, anomaly alerts |

## Evaluation plan

| Test | Method | Target |
|---|---|---|
| Penetration testing | Scenarios adapted from AgentDojo and InjecAgent | Significant drop in attack success rate with the gateway |
| Latency | Overhead added per tool call | < 100 ms on average |
| Load | Concurrent agent sessions (Locust) | Stable under expected load |
| Anomaly detection | Injected abnormal behaviour in logs | Precision / recall comparison of both models |

## Project structure

```
mcp-agent-gateway/
├── gateway/         MCP server, authentication, access control, approval, routing
├── connectors/      Salesforce and mock ERP connectors
├── anomaly/         Anomaly detection models
├── dashboard/       Admin web interface
├── tests/
└── docs/            Reports and diagrams
```

## Tech stack

Python · MCP Python SDK · FastAPI · PostgreSQL · JWT / OAuth 2.0 · scikit-learn · PyTorch · React · TypeScript · Docker Compose · pytest · Locust · GitHub Actions

## Roadmap

| Milestone | Date | Status |
|---|---|---|
| R1 — Proposal & planning | 25.10.2026 | ✅ Done |
| R2 — Analysis & design | 22.11.2026 | 🔄 In progress |
| R3 — Implementation | 13.12.2026 | ⏳ Planned |
| R4 — Testing & evaluation | 02.01.2027 | ⏳ Planned |
| Final — Thesis & presentation | 15.01.2027 | ⏳ Planned |

Detailed task list: [ROADMAP.md](ROADMAP.md)

## Academic context

| | |
|---|---|
| **Course** | BSM498 Graduation Project |
| **University** | Sakarya University, Faculty of Computer and Information Sciences |
| **Advisor** | Prof. Cemil Öz |
| **Author** | Numan Ak |
| **Term** | 2026–2027 Fall |

## License

[MIT](LICENSE)
