"""Write random database passwords into .env for docker compose (D-016).

    python scripts/gen_db_password.py

POSTGRES_PASSWORD is the database owner's (used once by the migrate step), POSTGRES_APP_PASSWORD
the gateway's own role, which may only read and write rows. .env is git-ignored. A value already
set is kept, because the database volume was created with it; passwords are never printed.
"""

import re
import secrets
from pathlib import Path

ENV = Path(__file__).resolve().parents[1] / ".env"
NAMES = ("POSTGRES_PASSWORD", "POSTGRES_APP_PASSWORD")


def main() -> None:
    text = ENV.read_text(encoding="utf-8") if ENV.is_file() else ""
    for name in NAMES:
        line = re.compile(rf"^{name}=(.*)$", re.MULTILINE)
        found = line.search(text)
        if found and found.group(1).strip():
            print(f"{ENV.name}: {name} is already set, left as it is")
            continue
        password = secrets.token_urlsafe(24)  # URL-safe: it goes into a database URL as it is
        if found:
            text = line.sub(f"{name}={password}", text, count=1)
        else:
            text += ("" if not text or text.endswith("\n") else "\n") + f"{name}={password}\n"
        print(f"{ENV.name}: {name} written")
    ENV.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
