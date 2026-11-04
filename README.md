# MCP Agent Gateway

A security gateway that lets AI agents use enterprise systems (CRM / ERP) through the **Model Context Protocol (MCP)** — with authentication, role-based access control, human approval, audit logging, prompt-injection detection and AI-based anomaly detection on every tool call.

> **Status:** 🟡 In progress — Analysis & design phase (Report 2 due 22.11.2026)
> Academic project · BSM498 Graduation Project · Sakarya University · 2026–2027 Fall

---

## Why

Companies are connecting LLM agents to their business systems. In practice an agent often gets one broad service account, so:

- nobody can tell **which agent did what on whose behalf**,
- critical actions (deleting records, bulk exports) have **no approval step**,
- a prompt-injected or misbehaving agent **goes unnoticed**.

MCP standardises how agents reach tools, but recent work documents serious security gaps in the MCP ecosystem (Hou et al., 2025; Radosevich & Halloran, 2025). OWASP lists *Excessive Agency* among the top LLM risks. This project puts a zero-trust policy enforcement point between agents and enterprise systems.

## Architecture (planned)

```
 AI agent (MCP client)
        │
        ▼
┌─────────────────── MCP Agent Gateway ───────────────────┐
│  AuthN (token) → RBAC policy → Injection detector  →    │
│  Human approval (critical actions) → Connector router   │
│                    │                                    │
│               Audit log (PostgreSQL) → Anomaly detector │
└────────────────────┬────────────────────────────────────┘
          ┌──────────┴──────────┐
          ▼                     ▼
  Salesforce (REST API)    Mock ERP service
```

## Components

| Component | Description |
|---|---|
| **Gateway** (`gateway/`) | MCP server acting as the single entry point for agents; routes tool calls to connectors |
| **AuthN / RBAC** | Token-based authentication, role-based access control, least privilege (NIST SP 800-207 zero-trust) |
| **Human-in-the-loop** | Critical actions wait in an approval queue |
| **Audit log** | Every tool call: who, on whose behalf, which tool, parameters, decision, result |
| **Injection detection** | Integrates the [Prompt Injection Detector](https://github.com/numanak-b221210105/prompt-injection-detector) service |
| **Anomaly detection** (`anomaly/`) | Isolation Forest vs LSTM sequence model on agent tool-call logs |
| **Connectors** (`connectors/`) | Salesforce Developer Edition (REST API) and a mock ERP |
| **Dashboard** (`dashboard/`) | Roles & policies, logs, approval queue, alerts |

## Planned evaluation

- Penetration tests with scenarios adapted from AgentDojo and InjecAgent — attack success rate **without vs with** the gateway
- Added latency per tool call (target: < 100 ms) and load tests
- Anomaly detection: precision / recall on injected abnormal behaviour

## Tech stack

Python 3.12 · MCP Python SDK · FastAPI · PostgreSQL · JWT / OAuth 2.0 · scikit-learn · PyTorch · React + TypeScript · Salesforce Developer Edition · Docker Compose · pytest · Locust · GitHub Actions

## Roadmap

See [ROADMAP.md](ROADMAP.md). Each interim report is tagged as a release (`v0.1-R1`, `v0.2-R2`, …).

---

## 🇹🇷 Türkçe Özet

**Kurumsal Sistemler İçin MCP Tabanlı Güvenli Yapay Zekâ Ajan Ağ Geçidi**

Bu proje, yapay zekâ ajanları ile CRM/ERP gibi kurumsal sistemler arasına yerleşen; her araç çağrısını kimlik doğrulama, rol tabanlı yetkilendirme, saldırı tespiti, insan onayı ve denetim kaydından geçiren ve ajan davranışlarındaki anomalileri yapay zekâ ile tespit eden MCP uyumlu bir ağ geçidi geliştirmeyi amaçlamaktadır. Sistem Salesforce ve örnek bir ERP servisi üzerinde sızma ve performans testleriyle değerlendirilecektir.

- **Öğrenci:** Numan AK
- **Danışman:** Prof. Dr. Cemil ÖZ
- **Ders:** BSM498 Bitirme Çalışması — Sakarya Üniversitesi, Bilgisayar ve Bilişim Bilimleri Fakültesi
