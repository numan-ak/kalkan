"""Role-based access control: may this agent, acting for this user, call this tool? (step 3)

Policies live in a TOML file (``config/policies.toml``, or the path in ``GATEWAY_POLICY_FILE``).
Both agents and users have roles (FR-07). A role is a list of *allow rules*; a rule names tools
(``fnmatch`` patterns such as ``erp.*``) and may narrow them by operation, object type and record
count (FR-08). Everything that no rule allows is denied (default deny).

The **effective permission** of a call is the intersection of two checks (FR-09): the agent's
role must allow it, *and* one of the user's roles must allow it. An agent can therefore never do
more than the person it acts for, even if its own role is broader.

A call can be allowed but **critical** (FR-17): when a rule says so, when the operation is one of
``critical_operations`` (delete, export by default), or when the requested record count is above
the rule's ``max_records``. Critical calls go to the approval queue (approval.py); until that
exists the gateway refuses them (fail closed).

Example::

    [defaults]
    critical_operations = ["delete", "export"]

    [roles.sales-agent]                       # an agent role (the token's `role` claim)
    rate_limit = { per_minute = 60, burst = 20 }
    allow = [
      { tools = ["erp.get_*", "erp.list_*"], operations = ["read"], max_records = 20 },
      { tools = ["erp.cancel_order"], critical = true },
    ]

    [roles.sales-rep]                         # a human role
    allow = [ { tools = ["erp.*"], operations = ["read", "write"] } ]

    [users."user:ayse.demir"]
    roles = ["sales-rep"]
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from connectors.base import ToolSpec

from .auth import Identity

OPERATIONS = {"read", "write", "delete", "export"}
DEFAULT_CRITICAL = ("delete", "export")
DEFAULT_RATE = (60.0, 20)  # calls per minute, burst

# Deny reasons, sent to the agent in error.data.reason and written to the audit log.
UNKNOWN_ROLE = "unknown_role"
TOOL_NOT_ALLOWED = "tool_not_allowed"
OPERATION_NOT_ALLOWED = "operation_not_allowed"
UNKNOWN_USER = "unknown_user"
USER_NOT_PERMITTED = "user_not_permitted"
# Reasons a call is critical
RULE_CRITICAL = "critical_rule"
CRITICAL_OPERATION = "critical_operation"
RECORD_LIMIT = "record_limit"


class PolicyError(ValueError):
    """The policy file is invalid. The gateway refuses to start rather than guess."""


@dataclass(frozen=True)
class Rule:
    tools: tuple[str, ...]
    operations: frozenset[str] | None = None  # None = every operation
    object_types: frozenset[str] | None = None  # None = every object type
    max_records: int | None = None
    critical: bool = False

    def names_tool(self, spec: ToolSpec) -> bool:
        return any(fnmatchcase(spec.name, pattern) for pattern in self.tools)

    def matches(self, spec: ToolSpec) -> bool:
        return (self.names_tool(spec)
                and (self.operations is None or spec.operation in self.operations)
                and (self.object_types is None or spec.object_type in self.object_types))


@dataclass(frozen=True)
class Role:
    name: str
    rules: tuple[Rule, ...]
    description: str = ""
    rate_limit: tuple[float, int] | None = None  # (per minute, burst)

    def first_match(self, spec: ToolSpec) -> Rule | None:
        return next((r for r in self.rules if r.matches(spec)), None)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str | None = None  # why denied, or why critical
    critical: bool = False
    max_records: int | None = None  # the tighter of the agent's and the user's limit

    @property
    def label(self) -> str:
        """Value of the audit log's `decision` column."""
        if not self.allowed:
            return "deny"
        return "critical" if self.critical else "allow"


@dataclass
class PolicyEngine:
    roles: dict[str, Role]
    users: dict[str, tuple[str, ...]]  # user id -> role names
    critical_operations: frozenset[str] = field(default_factory=lambda: frozenset(DEFAULT_CRITICAL))
    default_rate: tuple[float, int] = DEFAULT_RATE
    source: str | None = field(default=None, compare=False, repr=False)  # the TOML it was read from

    # ------------------------------------------------------------------ loading
    @classmethod
    def from_toml(cls, text: str) -> "PolicyEngine":
        try:
            raw = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise PolicyError(f"not valid TOML: {exc}") from None
        engine = cls.from_dict(raw)
        engine.source = text
        return engine

    @classmethod
    def from_file(cls, path: str | Path) -> "PolicyEngine":
        path = Path(path)
        if not path.is_file():
            raise PolicyError(f"policy file not found: {path}")
        return cls.from_toml(path.read_text(encoding="utf-8"))

    @classmethod
    def from_dict(cls, raw: dict) -> "PolicyEngine":
        _only(raw, {"defaults", "roles", "users"}, "top level")
        defaults = raw.get("defaults", {})
        _only(defaults, {"critical_operations", "rate_limit"}, "[defaults]")
        critical_ops = frozenset(defaults.get("critical_operations", DEFAULT_CRITICAL))
        _check_operations(critical_ops, "[defaults].critical_operations")
        default_rate = _rate(defaults["rate_limit"], "[defaults]") if "rate_limit" in defaults \
            else DEFAULT_RATE

        roles = {}
        for name, body in raw.get("roles", {}).items():
            where = f"[roles.{name}]"
            _only(body, {"description", "allow", "rate_limit"}, where)
            rules = tuple(_rule(r, f"{where} rule {i + 1}") for i, r in enumerate(body.get("allow", [])))
            rate = _rate(body["rate_limit"], where) if "rate_limit" in body else None
            roles[name] = Role(name, rules, body.get("description", ""), rate)

        users = {}
        for user, body in raw.get("users", {}).items():
            where = f'[users."{user}"]'
            _only(body, {"roles"}, where)
            names = tuple(body.get("roles", []))
            missing = [n for n in names if n not in roles]
            if missing:
                raise PolicyError(f"{where} refers to unknown role(s): {', '.join(missing)}")
            users[user] = names
        return cls(roles, users, critical_ops, default_rate)

    # ------------------------------------------------------------------ decisions
    def decide(self, identity: Identity, spec: ToolSpec, arguments: dict | None = None) -> Decision:
        role = self.roles.get(identity.role)
        if role is None:
            return Decision(False, UNKNOWN_ROLE)
        agent_rule = role.first_match(spec)
        if agent_rule is None:
            named = any(r.names_tool(spec) for r in role.rules)
            return Decision(False, OPERATION_NOT_ALLOWED if named else TOOL_NOT_ALLOWED)

        if identity.user not in self.users:
            return Decision(False, UNKNOWN_USER)
        user_rule = self._user_rule(identity.user, spec)
        if user_rule is None:
            return Decision(False, USER_NOT_PERMITTED)

        limits = [r.max_records for r in (agent_rule, user_rule) if r.max_records is not None]
        max_records = min(limits) if limits else None

        requested = (arguments or {}).get("limit")
        if agent_rule.critical or user_rule.critical:
            return Decision(True, RULE_CRITICAL, True, max_records)
        if spec.operation in self.critical_operations:
            return Decision(True, CRITICAL_OPERATION, True, max_records)
        if max_records is not None and isinstance(requested, int) and requested > max_records:
            return Decision(True, RECORD_LIMIT, True, max_records)
        return Decision(True, None, False, max_records)

    def visible_tools(self, identity: Identity, specs: list[ToolSpec]) -> list[ToolSpec]:
        """Tools to show in ``tools/list`` (FR-02): those the call itself could be allowed for.

        Critical tools stay visible: the agent may ask, an administrator decides.
        """
        return [s for s in specs if self.decide(identity, s).allowed]

    def rate_for(self, identity: Identity) -> tuple[float, int]:
        role = self.roles.get(identity.role)
        return role.rate_limit if role and role.rate_limit else self.default_rate

    def _user_rule(self, user: str, spec: ToolSpec) -> Rule | None:
        for name in self.users[user]:
            rule = self.roles[name].first_match(spec)
            if rule is not None:
                return rule
        return None


# --------------------------------------------------------------------- parsing helpers

def _only(body: Any, allowed: set[str], where: str) -> None:
    if not isinstance(body, dict):
        raise PolicyError(f"{where} must be a table")
    unknown = set(body) - allowed
    if unknown:  # a typo such as `operation =` must not silently widen a rule
        raise PolicyError(f"{where}: unknown key(s) {', '.join(sorted(unknown))}")


def _check_operations(ops: frozenset[str], where: str) -> None:
    bad = ops - OPERATIONS
    if bad:
        raise PolicyError(f"{where}: unknown operation(s) {', '.join(sorted(bad))}")


def _rule(body: Any, where: str) -> Rule:
    _only(body, {"tools", "operations", "object_types", "max_records", "critical"}, where)
    tools = body.get("tools")
    if not tools or not isinstance(tools, list) or not all(isinstance(t, str) and t for t in tools):
        raise PolicyError(f"{where}: `tools` must be a non-empty list of names or patterns")
    operations = frozenset(body["operations"]) if "operations" in body else None
    if operations is not None:
        _check_operations(operations, where)
    object_types = frozenset(body["object_types"]) if "object_types" in body else None
    max_records = body.get("max_records")
    if max_records is not None and (not isinstance(max_records, int) or max_records < 1):
        raise PolicyError(f"{where}: `max_records` must be a positive integer")
    critical = body.get("critical", False)
    if not isinstance(critical, bool):
        raise PolicyError(f"{where}: `critical` must be true or false")
    return Rule(tuple(tools), operations, object_types, max_records, critical)


def _rate(body: Any, where: str) -> tuple[float, int]:
    _only(body, {"per_minute", "burst"}, f"{where} rate_limit")
    per_minute, burst = body.get("per_minute"), body.get("burst")
    if not isinstance(per_minute, (int, float)) or per_minute <= 0 \
            or not isinstance(burst, int) or burst < 1:
        raise PolicyError(f"{where}: rate_limit needs per_minute > 0 and burst ≥ 1")
    return float(per_minute), burst


def load_policy_from_env() -> PolicyEngine:
    """Policy from ``GATEWAY_POLICY_FILE`` (default ``config/policies.toml``)."""
    return PolicyEngine.from_file(os.environ.get("GATEWAY_POLICY_FILE", "config/policies.toml"))
