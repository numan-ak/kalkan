"""Talk to a running gateway the way an agent would, and print each step.

    python -m gateway                 # terminal 1
    python scripts/demo_client.py     # terminal 2
"""

import json
import sys

import httpx2 as httpx

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080/mcp"
_next_id = 0


def send(method: str, params: dict | None = None) -> dict:
    global _next_id
    _next_id += 1
    body = {"jsonrpc": "2.0", "id": _next_id, "method": method}
    if params is not None:
        body["params"] = params
    reply = httpx.post(URL, json=body, headers={"Accept": "application/json, text/event-stream"})
    return reply.json()


def show(title: str, data) -> None:
    print(f"\n=== {title}")
    print(json.dumps(data, ensure_ascii=False, indent=2)[:900])


if __name__ == "__main__":
    init = send("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                               "clientInfo": {"name": "demo-client", "version": "0.1"}})
    show("initialize", init["result"]["serverInfo"])
    httpx.post(URL, json={"jsonrpc": "2.0", "method": "notifications/initialized"})

    tools = send("tools/list")["result"]["tools"]
    show("tools/list", [t["name"] for t in tools])

    order = send("tools/call", {"name": "erp.get_order", "arguments": {"order_id": "S-1042"}})
    show("tools/call erp.get_order S-1042", order["result"]["structuredContent"])

    missing = send("tools/call", {"name": "erp.get_order", "arguments": {"order_id": "S-9999"}})
    show("tools/call erp.get_order S-9999 (tool error)", missing["result"])

    smuggle = send("tools/call", {"name": "erp.get_order",
                                  "arguments": {"order_id": "S-1042", "fields": "*"}})
    show("tools/call with an extra argument (rejected)", smuggle["error"])
