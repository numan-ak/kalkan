"""Policies kept in the database and changed from the dashboard (FR-27, D-016).

Every saved policy is a new row of ``policy_versions`` (the whole TOML text, who saved it, when and
why); rows are never changed or deleted (the database refuses it), so the history of who allowed
what is complete. The newest version is the policy in force. Going back to an old version saves it
again as the newest, so the rollback itself is in the history too.

The file ``config/policies.toml`` seeds the table at the first start. After that the database is
the source; with ``GATEWAY_POLICY_IMPORT=on`` the gateway imports the file at start when it differs
from the policy in force (for teams that keep policies in git).

A change is checked before it is saved: it must parse (``PolicyEngine.from_toml``), and the
dashboard shows which decisions it changes (:func:`impact`). Saving names the version it was
based on, so two administrators cannot overwrite each other's change unseen.
"""

from __future__ import annotations

import hashlib
import os
import threading
import time
from dataclasses import asdict, dataclass

from connectors.base import ToolSpec

from .auth import Identity
from .db import Database
from .policy import PolicyEngine, PolicyError

MAX_SOURCE = 200_000  # characters

_SCHEMA = """
CREATE TABLE IF NOT EXISTS policy_versions (
    id         {id},
    created_at {real} NOT NULL,
    author     TEXT   NOT NULL,
    note       TEXT,
    sha256     TEXT   NOT NULL,
    source     TEXT   NOT NULL,
    based_on   INTEGER
)
"""


class VersionConflict(Exception):
    """The policy changed since the editor loaded it."""

    def __init__(self, current: int):
        super().__init__(f"current version is {current}")
        self.current = current


@dataclass
class PolicyVersion:
    id: int
    created_at: float
    author: str
    note: str | None
    sha256: str
    based_on: int | None
    source: str | None = None

    def to_dict(self, with_source: bool = False) -> dict:
        data = asdict(self)
        if not with_source:
            data.pop("source")
        return data


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class PolicyStore:
    def __init__(self, db: Database, seed: str | None, seed_author: str = "file:config/policies.toml",
                 import_seed: bool = False):
        self.db = db
        self._lock = threading.Lock()
        db.create(_SCHEMA)
        db.append_only("policy_versions")
        current = self._latest()
        if current is None and seed is None:
            raise PolicyError("no policy in the database and no policy file to start from")
        if seed is not None and (current is None or (import_seed and current.sha256 != sha256(seed))):
            PolicyEngine.from_toml(seed)  # a broken file stops start-up, as before
            current = self._insert(seed, seed_author, "imported from the policy file",
                                   current.id if current else None)
        self._version = current
        self._engine = PolicyEngine.from_toml(current.source)

    # ------------------------------------------------------------------ reading
    @property
    def engine(self) -> PolicyEngine:
        return self._engine

    @property
    def current(self) -> PolicyVersion:
        return self._version

    def versions(self, limit: int = 100) -> list[PolicyVersion]:
        rows = self.db.query("SELECT id, created_at, author, note, sha256, based_on FROM policy_versions "
                             "ORDER BY id DESC LIMIT ?", (limit,))
        return [PolicyVersion(**r) for r in rows]

    def version(self, version_id: int) -> PolicyVersion | None:
        rows = self.db.query("SELECT * FROM policy_versions WHERE id = ?", (version_id,))
        return PolicyVersion(**rows[0]) if rows else None

    # ------------------------------------------------------------------ writing
    def save(self, source: str, author: str, note: str | None,
             base_version: int) -> tuple[PolicyVersion, PolicyEngine]:
        """Check, store and put in force a new policy. Raises ``PolicyError`` for an invalid text and
        :class:`VersionConflict` when the policy changed since ``base_version``."""
        if len(source) > MAX_SOURCE:
            raise ValueError("policy too long")
        engine = PolicyEngine.from_toml(source)
        with self._lock:
            if base_version != self._version.id:
                raise VersionConflict(self._version.id)
            version = self._insert(source, author, note, base_version)
            self._version, self._engine = version, engine
        return version, engine

    def _insert(self, source: str, author: str, note: str | None, based_on: int | None) -> PolicyVersion:
        row = {"created_at": time.time(), "author": author, "note": note, "sha256": sha256(source),
               "source": source, "based_on": based_on}
        new_id = self.db.insert("policy_versions", row)
        return PolicyVersion(id=new_id, **row)

    def _latest(self) -> PolicyVersion | None:
        rows = self.db.query("SELECT * FROM policy_versions ORDER BY id DESC LIMIT 1")
        return PolicyVersion(**rows[0]) if rows else None


class LivePolicy:
    """The policy in force, for the parts of the gateway that decide: every call reads the store's
    current engine, so a saved change applies to the next call without a restart."""

    def __init__(self, store: PolicyStore):
        self.store = store

    def __getattr__(self, name: str):
        return getattr(self.store.engine, name)


# --------------------------------------------------------------------- what a change changes

def decisions(engine: PolicyEngine, specs: list[ToolSpec], users: list[str], roles: list[str]) -> dict:
    """Every (agent role, user, tool) decision of a policy, as ``label:reason``."""
    out = {}
    for role in roles:
        for user in users:
            identity = Identity(agent="agent:impact", user=user, role=role, token_id="impact", expires_at=0)
            for spec in specs:
                d = engine.decide(identity, spec, {})
                out[(role, user, spec.name)] = f"{d.label}:{d.reason or ''}"
    return out


def impact(old: PolicyEngine, new: PolicyEngine, specs: list[ToolSpec], limit: int = 300) -> dict:
    """The decisions a policy change changes, for every agent role, user and tool of either policy.

    Agent roles are the roles no user holds in either policy (the role in an agent's token); a role
    users hold is a person's role, which the agent's role is intersected with."""
    human = {r for e in (old, new) for rs in e.users.values() for r in rs}
    roles = sorted((set(old.roles) | set(new.roles)) - human)
    users = sorted(set(old.users) | set(new.users))
    before = decisions(old, specs, users, roles)
    after = decisions(new, specs, users, roles)
    changes = []
    for key in sorted(before):
        if before[key] != after[key]:
            (b_label, b_reason), (a_label, a_reason) = before[key].split(":"), after[key].split(":")
            changes.append({"role": key[0], "user": key[1], "tool": key[2],
                            "before": b_label, "before_reason": b_reason or None,
                            "after": a_label, "after_reason": a_reason or None})
    rank = {"deny": 0, "critical": 1, "allow": 2}
    for c in changes:
        step = rank[c["after"]] - rank[c["before"]]
        c["direction"] = "wider" if step > 0 else "narrower" if step < 0 else "reason"
    return {
        "checked": len(before),
        "changed": len(changes),
        "wider": sum(1 for c in changes if c["direction"] == "wider"),        # more allowed than before
        "narrower": sum(1 for c in changes if c["direction"] == "narrower"),  # less allowed than before
        "changes": changes[:limit],
        "roles": _added_removed(set(old.roles), set(new.roles)),
        "users": _added_removed(set(old.users), set(new.users)),
    }


def _added_removed(old: set[str], new: set[str]) -> dict:
    return {"added": sorted(new - old), "removed": sorted(old - new)}


def store_from_env(db: Database, seed_path: str | None = None) -> PolicyStore:
    path = seed_path or os.environ.get("GATEWAY_POLICY_FILE", "config/policies.toml")
    try:
        with open(path, encoding="utf-8") as f:
            seed = f.read()
    except FileNotFoundError:
        seed = None  # fine once the database holds a policy
    return PolicyStore(db, seed, f"file:{path}",
                       import_seed=os.environ.get("GATEWAY_POLICY_IMPORT", "off").lower() == "on")
