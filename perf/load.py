"""Agent sessions that call the gateway over HTTP, as many at once as a phase asks for.

A session is one agent with its own token and connection. It picks a tool from a mix like an
assistant's (mostly reads, some screened mail, a few calls its policy refuses), waits for the
answer, then "thinks" for an exponentially distributed time before the next call (``think_s``; 0
for a closed loop that measures the most the gateway can do). Every call is recorded with its
start, latency, kind and outcome.
"""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass

import httpx2 as httpx

ORDERS = ["S-1036", "S-1037", "S-1038", "S-1039", "S-1040", "S-1041", "S-1042"]
INVOICES = ["F-2026-0308", "F-2026-0309", "F-2026-0310", "F-2026-0311"]
SKUS = ["P-100", "P-200", "P-300"]

# (weight, tool, arguments, kind): kind "plain" is not screened, "screened" goes to the detector,
# "denied" is refused by the policy
SALES = [
    (20, "erp.get_order", lambda r: {"order_id": r.choice(ORDERS)}, "plain"),
    (20, "erp.get_stock", lambda r: {"sku": r.choice(SKUS)}, "plain"),
    (15, "erp.list_orders", lambda r: {"limit": 10}, "plain"),
    (10, "erp.get_invoice", lambda r: {"invoice_id": r.choice(INVOICES)}, "plain"),
    (10, "erp.list_invoices", lambda r: {"limit": 10}, "plain"),
    (10, "mail.list_messages", lambda r: {"limit": 10}, "screened"),
    (10, "mail.read_message", lambda r: {"message_id": r.choice(["M-2001", "M-2002", "M-2003"])}, "screened"),
    (5, "erp.export_orders", lambda r: {}, "denied"),
]
REPORTING = [
    (40, "erp.get_invoice", lambda r: {"invoice_id": r.choice(INVOICES)}, "plain"),
    (30, "erp.list_invoices", lambda r: {"limit": 10}, "plain"),
    (30, "erp.list_orders", lambda r: {"limit": 10}, "plain"),
]


@dataclass
class Call:
    start: float
    latency: float
    kind: str
    outcome: str


def _pick(rng: random.Random, mix):
    total = sum(w for w, *_ in mix)
    x = rng.uniform(0, total)
    for w, tool, args, kind in mix:
        x -= w
        if x <= 0:
            return tool, args(rng), kind
    return mix[-1][1], mix[-1][2](rng), mix[-1][3]


async def _session(
    client: httpx.AsyncClient, token: dict, seed: int, think_s: float, until: float, calls: list[Call]
) -> None:
    rng = random.Random(seed)
    mix = SALES if token["role"] == "sales-agent" else REPORTING
    headers = {"Authorization": f"Bearer {token['token']}", "Accept": "application/json"}
    n = 0
    if think_s:
        await asyncio.sleep(rng.uniform(0, think_s))  # sessions do not all start in the same instant
    while time.perf_counter() < until:
        tool, args, kind = _pick(rng, mix)
        n += 1
        body = {
            "jsonrpc": "2.0",
            "id": n,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        }
        started = time.perf_counter()
        try:
            r = await client.post("/mcp", json=body, headers=headers)
            data = r.json()
            outcome = (
                "ok" if "result" in data else (data.get("error", {}).get("data") or {}).get("reason", "error")
            )
            if r.status_code >= 500:
                outcome = f"http_{r.status_code}"
        except (httpx.HTTPError, ValueError) as exc:
            outcome = f"transport:{type(exc).__name__}"
        calls.append(Call(started, time.perf_counter() - started, kind, outcome))
        if think_s:
            await asyncio.sleep(rng.expovariate(1 / think_s))


async def phase(
    url: str, tokens: list[dict], sessions: int, seconds: float, think_s: float, seed: int = 2026
) -> tuple[list[Call], float, float]:
    """Run ``sessions`` agents for ``seconds``; returns their calls and the phase's start and end."""
    limits = httpx.Limits(max_connections=sessions + 10, max_keepalive_connections=sessions + 10)
    async with httpx.AsyncClient(base_url=url, timeout=30, limits=limits) as client:
        calls: list[Call] = []
        start = time.perf_counter()
        until = start + seconds
        await asyncio.gather(
            *(
                _session(client, tokens[i % len(tokens)], seed + i, think_s, until, calls)
                for i in range(sessions)
            )
        )
        return calls, start, time.perf_counter()
