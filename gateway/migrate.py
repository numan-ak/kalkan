"""Create the gateway's tables as their owner and the least-privileged role the gateway runs as (D-016).

    GATEWAY_DATABASE_URL=postgresql://owner:…@db/kalkan GATEWAY_APP_PASSWORD=… python -m gateway.migrate

Docker Compose runs this once before the gateway starts. The owner creates the four tables, their
indexes and the append-only triggers; the role ``GATEWAY_APP_ROLE`` (default ``kalkan_app``) gets
only what the gateway needs:

    audit_logs, policy_versions   SELECT, INSERT          history: never changed
    alerts, approvals             SELECT, INSERT, UPDATE  an alert gains events, a request is decided

The gateway then connects as that role with ``GATEWAY_DATABASE_SCHEMA=off``. It owns nothing, so
it cannot drop a trigger, alter a table or delete a row, whatever runs inside it. Running this
again is safe: every step is idempotent and the role's password is set to the given one.
"""

from __future__ import annotations

import os
import re
import sys

from . import approval
from .alerts import AlertLog
from .audit import AuditLog
from .db import Database
from .policy_store import store_from_env

HISTORY = ("audit_logs", "policy_versions")
CHANGING = ("alerts", "approvals")
_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def create_tables(db: Database) -> None:
    AuditLog(db)
    AlertLog(db)
    # the table only: opening the queue would close the pending requests now, and the gateway's
    # own start must do that, so it writes the audit rows that say so
    db.create(approval._SCHEMA)
    db.create("CREATE INDEX IF NOT EXISTS approvals_status ON approvals (status)")
    store_from_env(db)  # seeds the policy from the file when the table is empty


def grant(db: Database, role: str, password: str) -> None:
    if db.dialect != "postgresql":
        raise SystemExit("roles exist only in PostgreSQL; SQLite needs no migration step")
    if not _NAME.match(role):
        raise SystemExit(f"not a plain role name: {role!r}")
    exists = db.one("SELECT 1 FROM pg_roles WHERE rolname = ?", (role,))
    verb = "ALTER" if exists else "CREATE"
    # the password cannot be a bound parameter in CREATE/ALTER ROLE; quote it as a literal
    literal = "'" + password.replace("'", "''") + "'"
    db._script(f"{verb} ROLE {role} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT "
               f"PASSWORD {literal}")
    database = db.one("SELECT current_database()")[0]
    db._script(f'GRANT CONNECT ON DATABASE "{database}" TO {role}')
    db._script(f"GRANT USAGE ON SCHEMA public TO {role}")
    db._script(f"REVOKE CREATE ON SCHEMA public FROM {role}")
    for table in HISTORY:
        db._script(f"REVOKE ALL ON {table} FROM {role}")
        db._script(f"GRANT SELECT, INSERT ON {table} TO {role}")
    for table in CHANGING:
        db._script(f"REVOKE ALL ON {table} FROM {role}")
        db._script(f"GRANT SELECT, INSERT, UPDATE ON {table} TO {role}")
    for table in HISTORY:  # the id sequences of the history tables
        db._script(f"GRANT USAGE ON SEQUENCE {table}_id_seq TO {role}")


def main() -> int:
    url = os.environ.get("GATEWAY_DATABASE_URL", "").strip()
    if not url:
        print("GATEWAY_DATABASE_URL is not set", file=sys.stderr)
        return 2
    db = Database(url)
    create_tables(db)
    role = os.environ.get("GATEWAY_APP_ROLE", "kalkan_app")
    password = os.environ.get("GATEWAY_APP_PASSWORD", "")
    if db.dialect == "postgresql":
        if not password:
            print("GATEWAY_APP_PASSWORD is not set", file=sys.stderr)
            return 2
        grant(db, role, password)
        print(f"tables ready; role {role} may read and write rows, nothing else")
    else:
        print("tables ready (SQLite)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
