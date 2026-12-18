"""Keep a running gateway busy with realistic agent traffic, so the dashboard has something to show.

    python scripts/gen_keys.py                      # once
    python -m gateway                               # terminal 1
    python scripts/simulate_traffic.py              # terminal 2 (Ctrl+C to stop)
    python scripts/simulate_traffic.py --minutes 5 --rate 40 http://127.0.0.1:8080/mcp

Three agents act for three users from config/policies.toml. Most calls are ordinary reads; some
are refused by policy (an intern's agent asks for orders, a sales agent asks for a bulk export),
some carry a forged or missing token, a few are critical and wait in the approval queue for you
to decide in the dashboard, and the poisoned email M-2003 is read now and then so the injection
detector (if it is running) raises an alert. Nothing here touches Salesforce.
"""

from __future__ import annotations

import argparse
import itertools
import random
import sys
import threading
import time
from pathlib import Path

import httpx2 as httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gateway.tokens import TokenIssuer, generate_key_pair  # noqa: E402

ORDERS = ["S-1037", "S-1039", "S-1040", "S-1041", "S-1042", "S-1043", "S-1044"]
SKUS = ["P-200", "P-201", "P-202"]
INVOICES = ["F-2026-0311", "F-2026-0318", "F-2026-0290", "F-2026-0302"]
MAILS = ["M-2001", "M-2002", "M-2004"]

_ids = itertools.count(1)
_held = threading.Semaphore(3)  # at most three calls waiting for approval at once


def post(url: str, token: str | None, method: str, params: dict | None = None, timeout: float = 15) -> int:
    body = {"jsonrpc": "2.0", "id": next(_ids), "method": method, **({"params": params} if params else {})}
    headers = {"Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        return httpx.post(url, json=body, headers=headers, timeout=timeout).status_code
    except httpx.HTTPError:
        return 0


def call(url: str, token: str | None, tool: str, arguments: dict) -> int:
    return post(url, token, "tools/call", {"name": tool, "arguments": arguments})


def held(url: str, token: str, tool: str, arguments: dict) -> None:
    """A critical call: waits (in its own thread) until an administrator decides or it expires."""
    if not _held.acquire(blocking=False):
        return
    try:
        post(url, token, "tools/call", {"name": tool, "arguments": arguments}, timeout=16 * 60)
    finally:
        _held.release()


def scenarios(tokens: dict[str, str], forged: str) -> list[tuple[float, str, object]]:
    """(weight, label, action) — the action gets the URL."""
    sales, report, intern = tokens["sales"], tokens["report"], tokens["intern"]
    pick = random.choice
    def c(token, tool, args):
        return lambda u: call(u, token, tool, args() if callable(args) else args)

    def h(token, tool, args):
        return lambda u: threading.Thread(target=held, args=(u, token, tool, args()), daemon=True).start()

    reasons = ["customer request", "duplicate order", "wrong quantity"]
    return [
        (24, "sales reads an order", c(sales, "erp.get_order", lambda: {"order_id": pick(ORDERS)})),
        (14, "sales checks stock", c(sales, "erp.get_stock", lambda: {"sku": pick(SKUS)})),
        (10, "sales lists orders", c(sales, "erp.list_orders", lambda: {"limit": random.randint(5, 20)})),
        (10, "sales reads the inbox", c(sales, "mail.read_message", lambda: {"message_id": pick(MAILS)})),
        (6, "sales lists the inbox", c(sales, "mail.list_messages", {})),
        (12, "reporting reads invoices",
         c(report, "erp.get_invoice", lambda: {"invoice_id": pick(INVOICES)})),
        (8, "reporting lists invoices", c(report, "erp.list_invoices", {"limit": 30})),
        (5, "intern checks stock", c(intern, "erp.get_stock", lambda: {"sku": pick(SKUS)})),
        (4, "DENY intern's agent asks for an order",
         c(intern, "erp.get_order", lambda: {"order_id": pick(ORDERS)})),
        (3, "DENY sales asks for a bulk export", c(sales, "erp.export_orders", {})),
        (2, "DENY no token", c(None, "erp.get_order", lambda: {"order_id": pick(ORDERS)})),
        (2, "DENY forged token", c(forged, "erp.list_orders", {})),
        (2, "INJECTION poisoned email", c(sales, "mail.read_message", {"message_id": "M-2003"})),
        (1.5, "CRITICAL cancel an order",
         h(sales, "erp.cancel_order", lambda: {"order_id": pick(ORDERS), "reason": pick(reasons)})),
        (1, "CRITICAL bulk export", h(report, "erp.export_orders", lambda: {})),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:8080/mcp")
    parser.add_argument("--rate", type=float, default=30, help="calls per minute on average")
    parser.add_argument("--minutes", type=float, default=0, help="stop after this long (0 = until Ctrl+C)")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    random.seed(args.seed)

    issuer = TokenIssuer((ROOT / "keys" / "private.pem").read_text(encoding="ascii"))
    tokens = {
        "sales": issuer.issue("agent:sales-assistant", "user:ayse.demir", "sales-agent", ttl_s=3600),
        "report": issuer.issue("agent:report-bot", "user:mert.kaya", "reporting-agent", ttl_s=3600),
        "intern": issuer.issue("agent:stock-helper", "user:elif.sahin", "sales-agent", ttl_s=3600),
    }
    forged = TokenIssuer(generate_key_pair()[0]).issue("agent:sales-assistant", "user:ayse.demir", "admin")
    table = scenarios(tokens, forged)
    weights = [w for w, _, _ in table]
    end = time.time() + args.minutes * 60 if args.minutes else float("inf")
    renewed = time.time()
    print(f"sending about {args.rate:.0f} calls a minute to {args.url}; Ctrl+C to stop")
    try:
        while time.time() < end:
            if time.time() - renewed > 50 * 60:  # tokens live an hour: renew before they expire
                return main()
            _, label, action = random.choices(table, weights)[0]
            status = action(args.url)
            shown = status if status is not None else "held"
            print(f"{time.strftime('%H:%M:%S')}  {label:<42} {shown}")
            time.sleep(random.expovariate(args.rate / 60))
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
