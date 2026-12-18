"""Create the secrets the gateway needs locally.

    python scripts/gen_keys.py            # creates what is missing
    python scripts/gen_keys.py --force    # replaces the key pair too

Writes keys/private.pem (keep secret: whoever has it can issue tokens), keys/public.pem (the
gateway's verification key) and keys/admin_token (the interim administrator token for the
approval API, D-007) and an empty keys/admins.toml for dashboard accounts (scripts/add_admin.py,
FR-26). The keys/ folder is git-ignored (NFR-04).
"""

import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gateway.tokens import generate_key_pair  # noqa: E402

KEYS = Path(__file__).resolve().parents[1] / "keys"

if __name__ == "__main__":
    KEYS.mkdir(exist_ok=True)
    private_path, public_path = KEYS / "private.pem", KEYS / "public.pem"
    if private_path.exists() and "--force" not in sys.argv:
        print(f"{private_path} already exists, kept (use --force to replace it; all tokens issued "
              "with the old key then stop working).")
    else:
        private_pem, public_pem = generate_key_pair()
        private_path.write_text(private_pem, encoding="ascii")
        public_path.write_text(public_pem, encoding="ascii")
        print(f"private key -> {private_path}  (secret, never commit)")
        print(f"public key  -> {public_path}  (the gateway reads this one)")

    admin_path = KEYS / "admin_token"
    if admin_path.exists():
        print(f"{admin_path} already exists, kept.")
    else:
        admin_path.write_text(secrets.token_urlsafe(32), encoding="ascii")
        print(f"admin token -> {admin_path}  (secret; for the approval API and scripts/approvals.py)")

    admins_path = KEYS / "admins.toml"
    if not admins_path.exists():
        header = '# Dashboard administrators: python scripts/add_admin.py <username> "<name>"\n'
        admins_path.write_text(header, encoding="utf-8")
        print(f"admins      -> {admins_path}  (empty; add an account with scripts/add_admin.py)")
