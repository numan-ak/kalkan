"""Create or update a personal administrator account for the dashboard (FR-26).

    python scripts/add_admin.py numan "Numan Ak"

Asks for the password twice without showing it, and writes only its scrypt hash to
keys/admins.toml (git-ignored, NFR-04), or to the file in GATEWAY_ADMINS_FILE. Restart the
gateway afterwards.
"""

import getpass
import os
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gateway.sessions import MIN_PASSWORD_LENGTH, hash_password  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if len(sys.argv) < 2 or not re.fullmatch(r"[a-z0-9._-]{2,32}", sys.argv[1]):
        sys.exit("usage: python scripts/add_admin.py <username: a-z 0-9 . _ -> [display name]")
    username = sys.argv[1]
    name = " ".join(sys.argv[2:]) or username
    path = Path(os.environ.get("GATEWAY_ADMINS_FILE", ROOT / "keys" / "admins.toml"))
    if path.is_dir():
        # Docker creates an empty folder when it is asked to mount a file that does not exist yet
        if any(path.iterdir()):
            sys.exit(f"{path} is a folder, not a file; move it away and run this again")
        path.rmdir()
        print(f"{path} was an empty folder (left by docker compose); it becomes the accounts file")
    password = getpass.getpass(f"password for {username} (at least {MIN_PASSWORD_LENGTH} characters): ")
    if password != getpass.getpass("again: "):
        sys.exit("the passwords differ; nothing written")
    try:
        hashed = hash_password(password)
    except ValueError as exc:
        sys.exit(str(exc))
    admins = tomllib.loads(path.read_text(encoding="utf-8")).get("admins", {}) if path.is_file() else {}
    admins[username] = {"name": name, "password": hashed}
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Dashboard administrators (scripts/add_admin.py). Only password hashes; never commit.", ""]
    for user, body in admins.items():
        display = body["name"].replace("\\", "\\\\").replace('"', '\\"')
        lines += [f"[admins.{user}]", f'name = "{display}"', f'password = "{body["password"]}"', ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"{username} -> {path}. Restart the gateway to use the account.")


if __name__ == "__main__":
    main()
