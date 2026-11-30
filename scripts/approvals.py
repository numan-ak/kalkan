"""The administrator's side of the approval flow, until the dashboard exists (FR-18, FR-29).

    python scripts/approvals.py                       # pending requests
    python scripts/approvals.py approve apv_1a2b3c [note]
    python scripts/approvals.py reject  apv_1a2b3c [note]

Uses the admin token in keys/admin_token (or GATEWAY_ADMIN_TOKEN) and the gateway at
GATEWAY_URL (default http://127.0.0.1:8080).
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import httpx2 as httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8080").rstrip("/") + "/api/v1"


def admin_headers() -> dict:
    token = os.environ.get("GATEWAY_ADMIN_TOKEN") or (ROOT / "keys" / "admin_token").read_text().strip()
    return {"Authorization": f"Bearer {token}"}


def list_pending() -> list[dict]:
    reply = httpx.get(f"{BASE}/approvals", params={"status": "pending"}, headers=admin_headers())
    reply.raise_for_status()
    return reply.json()["approvals"]


def decide(approval_id: str, decision: str, note: str | None = None) -> dict:
    reply = httpx.post(f"{BASE}/approvals/{approval_id}/decision", headers=admin_headers(),
                       json={"decision": decision, "note": note})
    if reply.status_code >= 400:
        sys.exit(f"{reply.status_code}: {reply.json()['detail']}")
    return reply.json()


def show(items: list[dict]) -> None:
    if not items:
        print("No pending approvals.")
    for a in items:
        left = int(a["expires_at"] - datetime.now().timestamp())
        print(f"{a['id']}  {a['tool']:<20} {a['agent']} for {a['on_behalf_of']}  "
              f"reason={a['reason']}  expires in {left // 60}m{left % 60:02d}s")
        print(f"    params: {json.dumps(a['params'], ensure_ascii=False)}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] in ("approve", "reject"):
        result = decide(sys.argv[2], sys.argv[1], " ".join(sys.argv[3:]) or None)
        print(f"{result['id']} -> {result['status']} by {result['decided_by']}")
    elif len(sys.argv) == 1:
        show(list_pending())
    else:
        sys.exit(__doc__)
