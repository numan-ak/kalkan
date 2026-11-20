"""Issue an agent token for local testing (stand-in for the admin API, UC-07).

    python scripts/issue_token.py agent:sales-assistant user:ayse.demir sales-agent
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gateway.tokens import TokenIssuer  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    agent, user, role = sys.argv[1:4]
    private_pem = (ROOT / "keys" / "private.pem").read_text(encoding="ascii")
    print(TokenIssuer(private_pem).issue(agent, user, role))
