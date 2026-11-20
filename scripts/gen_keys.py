"""Create the Ed25519 key pair used to sign and verify agent tokens.

    python scripts/gen_keys.py

Writes keys/private.pem (keep secret: whoever has it can issue tokens) and keys/public.pem (the
gateway's verification key). The keys/ folder is git-ignored (NFR-04).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gateway.tokens import generate_key_pair  # noqa: E402

KEYS = Path(__file__).resolve().parents[1] / "keys"

if __name__ == "__main__":
    private_path, public_path = KEYS / "private.pem", KEYS / "public.pem"
    if private_path.exists() and "--force" not in sys.argv:
        sys.exit(f"{private_path} already exists. Use --force to replace it "
                 "(all tokens issued with the old key stop working).")
    KEYS.mkdir(exist_ok=True)
    private_pem, public_pem = generate_key_pair()
    private_path.write_text(private_pem, encoding="ascii")
    public_path.write_text(public_pem, encoding="ascii")
    print(f"private key -> {private_path}  (secret, never commit)")
    print(f"public key  -> {public_path}  (the gateway reads this one)")
