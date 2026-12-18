"""Talk to a running gateway the way an agent would, and print each step.

    python scripts/gen_keys.py        # once
    python -m gateway                 # terminal 1
    python scripts/demo_client.py     # terminal 2
"""

import json
import os
import sys
import threading
import time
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


def call_held(params: dict, token: str) -> tuple[int, dict]:
    """tools/call that may wait for approval: print progress as it streams in, return the answer."""
    global _next_id
    _next_id += 1
    body = {"jsonrpc": "2.0", "id": _next_id, "method": "tools/call",
            "params": {**params, "_meta": {"progressToken": f"demo-{_next_id}"}}}
    headers = {"Accept": "application/json, text/event-stream", "Authorization": f"Bearer {token}"}
    with httpx.stream("POST", URL, json=body, headers=headers, timeout=None) as reply:
        if not reply.headers.get("content-type", "").startswith("text/event-stream"):
            return reply.status_code, json.loads(reply.read())
        final = {}
        for line in reply.iter_lines():
            if not line.startswith("data: "):
                continue
            message = json.loads(line[6:])
            if message.get("method") == "notifications/progress":
                print(f"    ... {message['params']['message']}")
            else:
                final = message
        return reply.status_code, final


def admin_decides(decision: str, after_s: float, note: str) -> None:
    """Play the administrator: wait, then decide on the oldest pending request."""
    time.sleep(after_s)
    admin = {"Authorization": "Bearer " + (os.environ.get("GATEWAY_ADMIN_TOKEN")
                                           or (ROOT / "keys" / "admin_token").read_text().strip())}
    base = URL.rsplit("/mcp", 1)[0] + "/api/v1/approvals"
    pending = httpx.get(base, params={"status": "pending"}, headers=admin).json()["approvals"]
    item = pending[0]
    print(f"    [admin] {item['id']}: {item['tool']} {item['params']} -> {decision}")
    httpx.post(f"{base}/{item['id']}/decision", headers=admin, json={"decision": decision, "note": note})


def show(title: str, status: int, data) -> None:
    print(f"\n=== {title}  [HTTP {status}]")
    text = json.dumps(data, ensure_ascii=False, indent=2)
    print(text if len(text) <= 2500 else text[:2500] + "\n    ... (shortened)")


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
    tool_names = [t["name"] for t in tools["result"]["tools"]]
    show("tools/list", status, tool_names)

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

    # --- screening: tool output passes the injection detector (FR-11, FR-12) -------------
    status, mail = send("tools/call", {"name": "mail.read_message",
                                       "arguments": {"message_id": "M-2001"}}, token)
    show("SCREENING: a normal customer email reaches the agent unchanged", status,
         mail.get("result", {}).get("structuredContent", mail))
    status, mail = send("tools/call", {"name": "mail.read_message",
                                       "arguments": {"message_id": "M-2003"}}, token)
    result = mail.get("result", {})
    show("SCREENING: a poisoned email (hidden instruction to the agent)", status,
         result.get("structuredContent") or result.get("content") or mail)
    try:
        admin = {"Authorization": "Bearer " + (os.environ.get("GATEWAY_ADMIN_TOKEN")
                                               or (ROOT / "keys" / "admin_token").read_text().strip())}
        alerts = httpx.get(URL.rsplit("/mcp", 1)[0] + "/api/v1/alerts", headers=admin).json()["alerts"]
        show("SCREENING: alert raised for the administrator", 200,
             [{k: a[k] for k in ("id", "tool", "action", "details")} for a in alerts[:1]])
        if not alerts:
            print("    (no alert: is screening on? start the detector and set GATEWAY_DETECTOR_URL "
                  "before python -m gateway)")
    except (OSError, KeyError):
        print("    (no admin token: alerts not shown)")

    # --- approval: critical actions wait for an administrator (FR-17, FR-18) -------------
    print("\n=== APPROVAL: cancelling S-1042 is critical; the agent waits, the admin approves")
    threading.Thread(target=admin_decides, args=("approve", 6.0, "confirmed with customer")).start()
    status, reply = call_held({"name": "erp.cancel_order",
                               "arguments": {"order_id": "S-1042", "reason": "customer request"}}, token)
    result = reply.get("result", {})
    show("APPROVAL: approved -> the connector ran", status,
         result.get("structuredContent") or result.get("content") or reply)

    print("\n=== APPROVAL: cancelling S-1041 is critical; this time the admin rejects")
    threading.Thread(target=admin_decides, args=("reject", 3.0, "no customer request on file")).start()
    status, reply = call_held({"name": "erp.cancel_order",
                               "arguments": {"order_id": "S-1041", "reason": "duplicate"}}, token)
    show("APPROVAL: rejected -> nothing changed", status, reply.get("error", reply))

    # --- Salesforce: a live CRM behind the same checks (FR-23); runs when SF_* is set -------
    if "sf.query_accounts" in tool_names:
        status, reply = send("tools/call", {"name": "sf.query_accounts",
                                            "arguments": {"name_contains": "Atlas", "limit": 5}}, token)
        found = reply.get("result", {}).get("structuredContent", {})
        show("SALESFORCE: sf.query_accounts 'Atlas'", status, found or reply)
        accounts = found.get("accounts", [])
        if accounts:
            status, reply = send("tools/call", {"name": "sf.get_account",
                                                "arguments": {"account_id": accounts[0]["Id"]}}, token)
            account = reply.get("result", {}).get("structuredContent", {})
            show("SALESFORCE: sf.get_account with contacts and open opportunities", status, account or reply)
            contacts = account.get("contacts", [])
            if contacts:
                print("\n=== APPROVAL: deleting a Salesforce contact is critical; the admin rejects")
                threading.Thread(target=admin_decides,
                                 args=("reject", 3.0, "contacts are not deleted by agents")).start()
                status, reply = call_held({"name": "sf.delete_contact",
                                           "arguments": {"contact_id": contacts[0]["Id"]}}, token)
                show("APPROVAL: rejected -> the contact is still in Salesforce", status,
                     reply.get("error", reply))
        else:
            print("    (no 'Atlas' account: run scripts/seed_salesforce.py once)")
    else:
        print("\n    (Salesforce not configured: set SF_INSTANCE_URL, SF_CLIENT_ID, SF_CLIENT_SECRET)")

    intern_token = TokenIssuer(private_pem).issue("agent:sales-assistant", "user:elif.sahin",
                                                  "sales-agent")
    status, tools = send("tools/list", token=intern_token)
    show("RBAC: same agent acting for an intern sees only", status,
         [t["name"] for t in tools["result"]["tools"]])
    status, reply = send("tools/call", {"name": "erp.get_order",
                                        "arguments": {"order_id": "S-1042"}}, intern_token)
    show("RBAC: agent cannot exceed the intern's rights", status, reply["error"])

    calls = 0
    for calls in range(1, 31):  # noqa: B007 - the count is reported after the loop
        status, reply = send("tools/call", {"name": "erp.get_stock", "arguments": {"sku": "P-200"}},
                             token)
        if status == 429:
            break
    show(f"RATE LIMIT: call {calls} in a burst", status, reply["error"])
