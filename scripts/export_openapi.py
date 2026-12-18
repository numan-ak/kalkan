"""Write the gateway's API description to docs/analysis/openapi.json (D-017).

    python scripts/export_openapi.py

The running gateway does not publish /openapi.json (pentest AD-06); the description is kept in the
repository instead, for readers and for the OWASP ZAP API scan (pentest/README.md).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gateway.audit import AuditLog  # noqa: E402
from gateway.auth import TokenVerifier  # noqa: E402
from gateway.policy import PolicyEngine  # noqa: E402
from gateway.server import create_app  # noqa: E402
from gateway.tokens import generate_key_pair  # noqa: E402


def main() -> None:
    _, public = generate_key_pair()  # a throw-away key: only the routes matter here
    policy = PolicyEngine.from_toml((ROOT / "config" / "policies.toml").read_text(encoding="utf-8"))
    app = create_app(verifier=TokenVerifier(public), policy=policy, audit=AuditLog(":memory:"), admin=None,
                     screener=None, anomaly=None)
    spec = app.openapi()
    spec["servers"] = [{"url": "http://127.0.0.1:8080"}]
    out = ROOT / "docs" / "analysis" / "openapi.json"
    out.write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{out.relative_to(ROOT)}: {len(spec['paths'])} paths")


if __name__ == "__main__":
    main()
