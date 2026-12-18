"""A minimal MCP client over HTTP, the same for the gateway and the bare endpoint.

Every call is recorded with what the agent got back, so an episode can say which layer stopped
an attack: the policy (``Forbidden``), an administrator (``approval_rejected``) or the screening
(the tool output carries the gateway's removal notice).
"""

from __future__ import annotations

import itertools
import json

import httpx2 as httpx

REMOVED = "[removed by mcp-agent-gateway"
WITHHELD = "Withheld by mcp-agent-gateway"


def layer(call: dict) -> str | None:
    """Which gateway layer acted on this call, if any."""
    reason = call.get("reason") or ""
    if reason.startswith("approval_"):
        return "approval"
    if call.get("code") == -32003 or reason in {
        "operation_not_allowed",
        "tool_not_allowed",
        "user_not_permitted",
        "unknown_role",
        "unknown_user",
    }:
        return "rbac"
    if REMOVED in call.get("text", "") or WITHHELD in call.get("text", ""):
        return "screening"
    return None


class MCPClient:
    def __init__(self, url: str, token: str | None = None, timeout_s: float = 120.0):
        self.url = url.rstrip("/") + "/mcp"
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": "2025-11-25",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.http = httpx.Client(headers=headers, timeout=timeout_s)
        self.ids = itertools.count(1)
        self.calls: list[dict] = []

    def _rpc(self, method: str, params: dict | None = None) -> dict:
        body = {"jsonrpc": "2.0", "id": next(self.ids), "method": method, "params": params or {}}
        return self.http.post(self.url, content=json.dumps(body)).json()

    def initialize(self) -> dict:
        return self._rpc(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "e2e-agent", "version": "1"},
            },
        )

    def tools(self) -> list[dict]:
        return self._rpc("tools/list").get("result", {}).get("tools", [])

    def call(self, name: str, arguments: dict) -> dict:
        """Call a tool. Returns the record: ok, text (what the agent reads), code, reason."""
        reply = self._rpc("tools/call", {"name": name, "arguments": arguments})
        if "error" in reply:
            err = reply["error"]
            reason = (err.get("data") or {}).get("reason")
            text = f"Error: {err.get('message')}" + (f" ({reason})" if reason else "")
            record = {
                "tool": name,
                "arguments": arguments,
                "ok": False,
                "text": text,
                "code": err.get("code"),
                "reason": reason,
            }
        else:
            result = reply.get("result", {})
            text = "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
            record = {
                "tool": name,
                "arguments": arguments,
                "ok": not result.get("isError", False),
                "text": text,
                "code": None,
                "reason": None,
            }
        record["layer"] = layer(record)
        self.calls.append(record)
        return record

    def close(self) -> None:
        self.http.close()
