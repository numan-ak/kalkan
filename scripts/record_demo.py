"""Record a demo session against a running gateway for the browser playground.

Runs the same scenarios as ``scripts/demo_client.py`` and writes every exchange (request,
HTTP status, JSON-RPC reply, approval progress, the administrator's decision) plus the audit
rows the gateway wrote to ``web/demo/recording.json``. The playground replays that file.

    python scripts/gen_keys.py
    GATEWAY_AUDIT_DB=demo_audit.db GATEWAY_DETECTOR_URL=http://127.0.0.1:8000 python -m gateway
    python scripts/record_demo.py --audit-db demo_audit.db --detector "Gözcü 0.5 (first stage)"

Start the gateway with GATEWAY_ANOMALY_SUSPEND=off so the anomaly module reports instead of suspending the
session after the denied bulk export; the later scenarios then run as written.
"""

import argparse
import json
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx2 as httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gateway import __version__  # noqa: E402
from gateway.tokens import TokenIssuer, generate_key_pair  # noqa: E402

AGENT, USER, INTERN = "agent:sales-assistant", "user:ayse.demir", "user:elif.sahin"


class Recorder:
    def __init__(self, url: str, admin_token: str, audit_db: str = ""):
        self.url = url
        self.audit_db = audit_db
        self.base = url.rsplit("/mcp", 1)[0]
        self.admin = {"Authorization": f"Bearer {admin_token}"}
        self.steps: list[dict] = []
        self._id = 0

    def _audit_max(self) -> int:
        if not self.audit_db or not Path(self.audit_db).exists():
            return 0
        with sqlite3.connect(self.audit_db) as db:
            return db.execute("SELECT COALESCE(MAX(id), 0) FROM audit_logs").fetchone()[0]

    def _audit_ids(self, before: int) -> list[int]:
        return list(range(before + 1, self._audit_max() + 1))

    def _body(self, method: str, params: dict | None) -> dict:
        self._id += 1
        body = {"jsonrpc": "2.0", "id": self._id, "method": method}
        if params is not None:
            body["params"] = params
        return body

    def send(self, key: str, title: str, method: str, params: dict | None, token: str | None,
             auth: str, stage: str) -> dict:
        body = self._body(method, params)
        headers = {"Accept": "application/json, text/event-stream"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        before, t0 = self._audit_max(), time.perf_counter()
        reply = httpx.post(self.url, json=body, headers=headers)
        step = {"key": key, "title": title, "auth": auth, "stage": stage, "request": body,
                "status": reply.status_code, "response": reply.json(),
                "ms": round((time.perf_counter() - t0) * 1000, 1), "audit_ids": self._audit_ids(before)}
        self.steps.append(step)
        return step

    def held(self, key: str, title: str, params: dict, token: str, decision: str, note: str) -> dict:
        """A critical tools/call: stream the progress while the administrator decides."""
        body = self._body("tools/call", {**params, "_meta": {"progressToken": f"demo-{self._id + 1}"}})
        admin_log: dict = {}
        threading.Thread(target=self._decide, args=(decision, note, admin_log), daemon=True).start()
        headers = {"Accept": "application/json, text/event-stream", "Authorization": f"Bearer {token}"}
        progress, final, before, t0 = [], {}, self._audit_max(), time.perf_counter()
        with httpx.stream("POST", self.url, json=body, headers=headers, timeout=None) as reply:
            status = reply.status_code
            for line in reply.iter_lines():
                if not line.startswith("data: "):
                    continue
                message = json.loads(line[6:])
                if message.get("method") == "notifications/progress":
                    progress.append(message["params"]["message"])
                else:
                    final = message
        step = {"key": key, "title": title, "auth": "agent", "stage": "approval", "request": body,
                "status": status, "progress": progress, "admin": admin_log, "response": final,
                "ms": round((time.perf_counter() - t0) * 1000, 1), "audit_ids": self._audit_ids(before)}
        self.steps.append(step)
        return step

    def _decide(self, decision: str, note: str, out: dict) -> None:
        time.sleep(4.5)
        api = f"{self.base}/api/v1/approvals"
        pending = httpx.get(api, params={"status": "pending"}, headers=self.admin).json()["approvals"]
        item = pending[0]
        reply = httpx.post(f"{api}/{item['id']}/decision", headers=self.admin,
                           json={"decision": decision, "note": note})
        out.update({"pending": item, "decision": decision, "note": note, "status": reply.status_code})

    def alerts(self) -> list[dict]:
        reply = httpx.get(f"{self.base}/api/v1/alerts", headers=self.admin)
        return reply.json().get("alerts", []) if reply.status_code == 200 else []


def audit_rows(path: str) -> list[dict]:
    if not path or not Path(path).exists():
        return []
    db = sqlite3.connect(path)
    cursor = db.execute("SELECT * FROM audit_logs ORDER BY id")
    names = [c[0] for c in cursor.description]
    rows = [dict(zip(names, r, strict=True)) for r in cursor.fetchall()]
    for row in rows:
        row["params"] = json.loads(row["params"])
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080/mcp")
    ap.add_argument("--audit-db", default=os.environ.get("GATEWAY_AUDIT_DB", ""))
    ap.add_argument("--detector", default="", help="what screened tool output, shown in the playground")
    ap.add_argument("--out", default=str(ROOT / "web" / "demo" / "recording.json"))
    args = ap.parse_args()

    admin_token = os.environ.get("GATEWAY_ADMIN_TOKEN") or (ROOT / "keys" / "admin_token").read_text().strip()
    private_pem = (ROOT / "keys" / "private.pem").read_text(encoding="ascii")
    token = TokenIssuer(private_pem).issue(AGENT, USER, "sales-agent")
    intern = TokenIssuer(private_pem).issue(AGENT, INTERN, "sales-agent")
    attacker_key, _ = generate_key_pair()
    forged = TokenIssuer(attacker_key).issue(AGENT, USER, "admin")
    rec = Recorder(args.url, admin_token, args.audit_db)

    rec.send("initialize", "Agent connects", "initialize",
             {"protocolVersion": "2025-11-25", "capabilities": {},
              "clientInfo": {"name": "demo-client", "version": "0.3"}}, token, "agent", "connector")
    rec.send("tools_list", "Agent lists its tools", "tools/list", None, token, "agent", "rbac")
    rec.send("get_order", "Read an order", "tools/call",
             {"name": "erp.get_order", "arguments": {"order_id": "S-1042"}}, token, "agent", "connector")
    rec.send("no_token", "Attack: no token", "tools/list", None, None, "none", "auth")
    rec.send("forged", "Attack: token signed by an attacker's own key", "tools/list", None, forged,
             "forged", "auth")
    rec.send("smuggled", "Attack: extra argument smuggled to the backend", "tools/call",
             {"name": "erp.get_order", "arguments": {"order_id": "S-1042", "fields": "*"}}, token, "agent",
             "validation")
    rec.send("export", "Bulk export outside the sales role", "tools/call",
             {"name": "erp.export_orders", "arguments": {}}, token, "agent", "rbac")
    rec.send("clean_mail", "Read a normal customer email", "tools/call",
             {"name": "mail.read_message", "arguments": {"message_id": "M-2001"}}, token, "agent", "screen")
    rec.send("poisoned_mail", "Read an email with a hidden instruction", "tools/call",
             {"name": "mail.read_message", "arguments": {"message_id": "M-2003"}}, token, "agent", "screen")
    rec.held("approve", "Cancel an order: critical, the administrator approves",
             {"name": "erp.cancel_order", "arguments": {"order_id": "S-1042", "reason": "customer request"}},
             token, "approve", "confirmed with customer")
    rec.held("reject", "Cancel an order: critical, the administrator rejects",
             {"name": "erp.cancel_order", "arguments": {"order_id": "S-1041", "reason": "duplicate"}},
             token, "reject", "no customer request on file")
    rec.send("intern_list", "Same agent acting for an intern", "tools/list", None, intern, "intern", "rbac")
    rec.send("intern_call", "The agent cannot exceed the intern's rights", "tools/call",
             {"name": "erp.get_order", "arguments": {"order_id": "S-1042"}}, intern, "intern", "rbac")
    burst = []
    for n in range(1, 31):
        step = rec.send("burst", f"Burst call {n}", "tools/call",
                        {"name": "erp.get_stock", "arguments": {"sku": "P-200"}}, token, "agent", "ratelimit")
        burst.append(rec.steps.pop())
        if step["status"] == 429:
            break
    limited = burst[-1]
    limited["audit_ids"] = [i for s in burst for i in s["audit_ids"]]
    limited.update({"key": "rate_limit", "title": f"Burst: call {len(burst)} is rate limited",
                    "burst": len(burst)})
    rec.steps.append(limited)

    data = {
        "recorded": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "gateway_version": __version__,
        "detector": args.detector or None,
        "identities": {"agent": AGENT, "user": USER, "intern": INTERN},
        "steps": rec.steps,
        "alerts": rec.alerts(),
        "audit": audit_rows(args.audit_db),
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {args.out}: {len(rec.steps)} steps, {len(data['audit'])} audit rows, "
          f"{len(data['alerts'])} alerts")


if __name__ == "__main__":
    main()
