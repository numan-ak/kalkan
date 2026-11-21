"""Talk to a running gateway the way an agent would, and print each step.

    python scripts/gen_keys.py        # once
    python -m gateway                 # terminal 1
    python scripts/demo_client.py     # terminal 2
"""

import json
import sys
from pathlib import Path

import httpx2 as httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gateway.tokens import TokenIssuer, generate_key_pair  # noqa: E402

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080/mcp"
_next_id = 0


def send(method: str, params: dict | None = None, token: str | None = None) -> tuple[int, dict]:
    global _next_id
    _next_id += 1
    body = {"jsonrpc": "2.0", "id": _next_id, "method": method}
    if params is not None:
        body["params"] = params
    headers = {"Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    reply = httpx.post(URL, json=body, headers=headers)
    return reply.status_code, reply.json()


def show(title: str, status: int, data) -> None:
    print(f"\n=== {title}  [HTTP {status}]")
    print(json.dumps(data, ensure_ascii=False, indent=2)[:900])


if __name__ == "__main__":
    private_pem = (ROOT / "keys" / "private.pem").read_text(encoding="ascii")
    token = TokenIssuer(private_pem).issue("agent:sales-assistant", "user:ayse.demir",
                                           "sales-agent")
    print("Agent token issued for agent:sales-assistant acting for user:ayse.demir")

    status, init = send("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                       "clientInfo": {"name": "demo-client", "version": "0.2"}},
                        token)
    show("initialize", status, init["result"]["serverInfo"])

    status, tools = send("tools/list", token=token)
    show("tools/list", status, [t["name"] for t in tools["result"]["tools"]])

    status, order = send("tools/call", {"name": "erp.get_order",
                                        "arguments": {"order_id": "S-1042"}}, token)
    show("tools/call erp.get_order S-1042", status, order["result"]["structuredContent"])

    # --- attacks the gateway must stop --------------------------------------------------
    status, reply = send("tools/list")
    show("ATTACK: no token", status, reply["error"])

    attacker_key, _ = generate_key_pair()
    forged = TokenIssuer(attacker_key).issue("agent:sales-assistant", "user:ayse.demir", "admin")
    status, reply = send("tools/list", token=forged)
    show("ATTACK: token signed by an attacker's own key", status, reply["error"])

    status, reply = send("tools/call", {"name": "erp.get_order",
                                        "arguments": {"order_id": "S-1042", "fields": "*"}},
                         token)
    show("ATTACK: extra argument smuggled to the backend", status, reply["error"])

    # --- RBAC: role ∩ user, critical actions, rate limit (config/policies.toml) ----------
    status, reply = send("tools/call", {"name": "erp.export_orders", "arguments": {}}, token)
    show("RBAC: bulk export is outside the sales-agent role", status, reply["error"])

    status, reply = send("tools/call", {"name": "erp.cancel_order",
                                        "arguments": {"order_id": "S-1042",
                                                      "reason": "customer request"}}, token)
    show("RBAC: cancelling an order is critical -> held for approval", status, reply["error"])

    intern_token = TokenIssuer(private_pem).issue("agent:sales-assistant", "user:elif.sahin",
                                                  "sales-agent")
    status, tools = send("tools/list", token=intern_token)
    show("RBAC: same agent acting for an intern sees only", status,
         [t["name"] for t in tools["result"]["tools"]])
    status, reply = send("tools/call", {"name": "erp.get_order",
                                        "arguments": {"order_id": "S-1042"}}, intern_token)
    show("RBAC: agent cannot exceed the intern's rights", status, reply["error"])

    for n in range(1, 31):
        status, reply = send("tools/call", {"name": "erp.get_stock", "arguments": {"sku": "P-200"}},
                             token)
        if status == 429:
            break
    show(f"RATE LIMIT: call {n} in a burst", status, reply["error"])
