"""The gateway under load, in a process of its own:

    python -m perf.server <tokens.json> <database-url | -> <detector-url | off>

Builds the same lab as the penetration test (pentest.harness.Lab: the real ``create_app`` under
uvicorn, mock connectors, the stand-in detector, the trained anomaly model) with two changes for
load: the rate limits of the shipped policy are raised far above the offered load, because they
would otherwise answer most calls with 429 and the test would measure the limiter (it is tested in
pentest DS-01); and the anomaly module scores every call but does not suspend, because random load
from hundreds of agents is unusual by design. It writes tokens for 400 agent identities, prints
READY <url> and serves until stdin closes.
"""

from __future__ import annotations

import json
import re
import sys

from pentest.harness import ROOT, Lab

ROLES = [("sales-agent", "user:ayse.demir"), ("reporting-agent", "user:mert.kaya")]


def load_policy() -> str:
    text = (ROOT / "config" / "policies.toml").read_text(encoding="utf-8")
    return re.sub(r"rate_limit = \{[^}]*\}", "rate_limit = { per_minute = 1000000, burst = 100000 }", text)


def main() -> None:
    tokens_path, database_url, detector = sys.argv[1], sys.argv[2], sys.argv[3]
    lab = Lab(
        None if database_url == "-" else database_url,
        policy_text=load_policy(),
        detector_url=None if detector == "off" else detector,
        screening=detector != "off",
    )
    if lab.anomaly is not None:
        lab.anomaly.suspend_enabled = False
    tokens = []
    for i in range(400):
        role, user = ROLES[1 if i % 4 == 3 else 0]  # three sales assistants to one reporting agent
        tokens.append(
            {"role": role, "token": lab.token(agent=f"agent:load-{i:03d}", user=user, role=role, ttl_s=3600)}
        )
    with open(tokens_path, "w", encoding="utf-8") as f:
        json.dump(tokens, f)
    print(f"READY {lab.url}", flush=True)
    try:
        sys.stdin.read()
    finally:
        lab.close()


if __name__ == "__main__":
    main()
