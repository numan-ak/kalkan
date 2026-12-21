# Connecting your own agent and systems

This guide takes a company from "we have an AI agent and an ERP" to "every call the agent makes passes
the gateway". It uses only what is in this repository. Türkçe: [integration.tr.md](integration.tr.md).

```
your agent ──MCP (Streamable HTTP, bearer token)──▶ gateway :8080/mcp ──connector──▶ your system
                                                        │
                                   dashboard :8080/dashboard/ (approvals, audit, policies)
```

## 1. Run the gateway

```bash
python scripts/gen_keys.py          # signing keys and the admin token in keys/ (never commit this folder)
python scripts/gen_db_password.py   # database passwords in .env
docker compose up --build -d        # gateway, PostgreSQL and the injection detector
python scripts/add_admin.py <login> "<Full Name>"   # your dashboard account; you type the password
```

The MCP endpoint is `http://<host>:8080/mcp` (HTTPS on `:8443` through Caddy) and the dashboard is
`/dashboard/`. Without Docker, `python -m gateway` runs the same gateway with SQLite.

## 2. Describe your system as a connector

A connector owns a tool-name prefix and lists the tools an agent may see. Each tool says which
operation it is (`read`, `write`, `delete`, `export`); the policy engine and the approval queue work
from that. A minimal connector for an in-house CRM:

```python
# connectors/crm/connector.py
import httpx
from connectors.base import Connector, ConnectorError, ToolExecutionError, ToolSpec

class CRMConnector(Connector):
    prefix = "crm"

    def __init__(self, base_url: str, api_key: str):
        self._http = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=10)

    def tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(name="crm.get_customer", description="One customer by id, e.g. C-104.",
                     input_schema={"type": "object", "properties": {"customer_id": {"type": "string", "maxLength": 20,
                                   "pattern": "C-[0-9]+"}}, "required": ["customer_id"], "additionalProperties": False},
                     operation="read", object_type="customer"),
            ToolSpec(name="crm.delete_customer", description="Delete a customer record.",
                     input_schema={"type": "object", "properties": {"customer_id": {"type": "string", "maxLength": 20}},
                                   "required": ["customer_id"], "additionalProperties": False},
                     operation="delete", object_type="customer"),
        ]

    def call(self, tool: str, arguments: dict) -> dict:
        try:
            if tool == "crm.get_customer":
                r = self._http.get(f"/customers/{arguments['customer_id']}")
            else:
                r = self._http.delete(f"/customers/{arguments['customer_id']}")
        except httpx.HTTPError as e:
            raise ConnectorError("CRM unreachable") from e          # JSON-RPC -32050, no internal detail
        if r.status_code == 404:
            raise ToolExecutionError("customer not found")           # the agent reads this and can correct itself
        r.raise_for_status()
        return r.json()
```

The gateway validates arguments against `input_schema` before `call` runs: unknown keys, wrong types,
too long strings and pattern mismatches never reach your system. Keep the backend credentials in
environment variables, as `connectors/salesforce` does.

Register the connector where the router is built, in `gateway/server.py`:

```python
router = ToolRouter([MockERPConnector(), MockMailConnector(), CRMConnector(os.environ["CRM_URL"], os.environ["CRM_KEY"])])
```

The ready connectors are a mock ERP (`erp.*`), a mock mailbox (`mail.*`) and Salesforce (`sf.*`,
enabled by the `SF_*` variables in `connectors/salesforce/README.md`).

## 3. Write the policy

Open `config/policies.toml`. An agent gets one role from its token; a user gets roles here. A call is
allowed only if the agent's role **and** one of the user's roles allow it. Anything without a rule is
denied.

```toml
[defaults]
critical_operations = ["delete", "export"]    # always held for a person's approval

[roles.support-agent]                          # the agent
description = "Support assistant: reads customers, may ask to delete one."
rate_limit = { per_minute = 30, burst = 10 }
allow = [
  { tools = ["crm.get_*"], operations = ["read"], max_records = 20 },
  { tools = ["crm.delete_customer"], operations = ["delete"] },   # critical: waits for approval
]

[roles.support-lead]                           # the person the agent works for
allow = [ { tools = ["crm.*"], operations = ["read", "delete"] } ]

[users."user:zeynep.aydin"]
roles = ["support-lead"]
```

The file seeds the database at the first start. After that, change policies in the dashboard's
**Policies** page: every version is kept and can be compared or restored.

## 4. Give the agent a token

A token binds one agent to one user and one role, is signed with Ed25519 and lives 15 minutes by
default:

```bash
python scripts/issue_token.py agent:support-bot user:zeynep.aydin support-agent
```

In production the service that starts the agent asks for a fresh token when the old one expires.

## 5. Point the agent at the gateway

Any MCP client that speaks Streamable HTTP can connect. Most clients take a server entry like this:

```json
{
  "mcpServers": {
    "kalkan": {
      "type": "http",
      "url": "https://gateway.example.com/mcp",
      "headers": { "Authorization": "Bearer ${KALKAN_TOKEN}" }
    }
  }
}
```

Or by hand, which is what `scripts/demo_client.py` does:

```python
import httpx, os
URL, H = "http://127.0.0.1:8080/mcp", {"Accept": "application/json, text/event-stream",
                                        "Authorization": f"Bearer {os.environ['KALKAN_TOKEN']}"}
rpc = lambda i, m, p=None: httpx.post(URL, headers=H, json={"jsonrpc": "2.0", "id": i, "method": m, **({"params": p} if p else {})}).json()
rpc(1, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "support-bot", "version": "1"}})
print(rpc(2, "tools/list"))                                   # only the tools the policy allows
print(rpc(3, "tools/call", {"name": "crm.get_customer", "arguments": {"customer_id": "C-104"}}))
```

## 6. What the agent sees

| Situation | Answer |
|---|---|
| Allowed call | the tool result |
| Not allowed by the policy | JSON-RPC error, logged with the rule that denied it |
| Critical call | held; with a `progressToken` the agent gets progress notifications while a person decides in **Approvals**; approved calls run, rejected or expired ones return an error |
| Tool output with a hidden instruction | the free text is screened by the detector (`GATEWAY_DETECTOR_URL`); a poisoned answer is replaced before the agent reads it and an alert is raised |
| Too many calls / unusual behaviour | rate limit error; the anomaly detector can suspend the agent until an administrator lifts it |

## 7. Check before going live

- [ ] `keys/` and `.env` are outside version control and backed up
- [ ] dashboard reached over HTTPS only, each administrator with a personal account
- [ ] every tool has the right `operation`; deletes and exports are critical
- [ ] detector running and `GATEWAY_DETECTOR_URL` set; a test mail with an instruction raises an alert
- [ ] `python -m pentest` against the deployed gateway stops all attacks
- [ ] agent tokens renewed by the service, never pasted into prompts or code
