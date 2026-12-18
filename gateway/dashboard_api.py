"""Admin API, second part: what the dashboard reads (FR-26 – FR-28, FR-27 read side).

    POST /api/v1/auth/login            {"username", "password"} -> {"token", "name", "expires_in"}
    POST /api/v1/auth/logout
    GET  /api/v1/me
    GET  /api/v1/overview?window=24h   counters, traffic per minute, top agents / tools / users
    GET  /api/v1/audit-logs?agent=&user=&tool=&decision=&from=&to=&after_id=&before_id=&limit=
    GET  /api/v1/audit-logs/{id}
    GET  /api/v1/policies              roles, rules, users, defaults, and the version in force
    POST /api/v1/policies/check        {"role", "user", "tool", "arguments"} -> the decision
    GET  /api/v1/tools                 every tool the connectors offer

Everything here only reads. Changing the policy (the write side of FR-27) is in
``gateway.policy_api`` (D-016).
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field

from .admin import AdminCredentials, admin_auth
from .alerts import AlertLog
from .approval import ApprovalQueue, Status
from .audit import AuditLog
from .auth import Identity
from .policy import PolicyEngine
from .router import ToolRouter
from .sessions import LoginThrottled, SessionStore

WINDOWS = {"15m": timedelta(minutes=15), "1h": timedelta(hours=1), "24h": timedelta(hours=24),
           "7d": timedelta(days=7)}
BUCKETS = {"15m": 30, "1h": 60, "24h": 1800, "7d": 6 * 3600}


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class CheckIn(BaseModel):
    role: str = Field(max_length=64)
    user: str = Field(max_length=128)
    tool: str = Field(max_length=128)
    arguments: dict = Field(default_factory=dict)


def _utc(value: str | None) -> str | None:
    """A time filter in the audit log's own format (UTC, milliseconds), so it compares correctly as
    text whatever zone the client wrote it in; anything that is not a time is refused (pentest AD-07)."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, {"error": "invalid_time", "value": value[:40]}) from None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return _iso(dt)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds")


def dashboard_router(*, audit: AuditLog, approvals: ApprovalQueue, alerts: AlertLog, policy: PolicyEngine,
                     router: ToolRouter, admin: AdminCredentials | None, sessions: SessionStore,
                     version: str, screening: str, anomaly=None, policy_store=None) -> APIRouter:
    api = APIRouter(prefix="/api/v1", tags=["dashboard"])
    authenticated = admin_auth(admin, sessions)

    # ------------------------------------------------------------------ session
    @api.post("/auth/login")
    def login(body: LoginIn, response: Response) -> dict:
        if not sessions.enabled:
            raise HTTPException(503, {"error": "no_admin_accounts"})
        try:
            result = sessions.login(body.username, body.password)
        except LoginThrottled as exc:
            raise HTTPException(429, {"error": "too_many_attempts"},
                                headers={"Retry-After": str(int(exc.retry_after) + 1)}) from None
        if result is None:
            time.sleep(0.2)  # slow down guessing a little more
            raise HTTPException(401, {"error": "invalid_credentials"})
        token, session = result
        response.headers["Cache-Control"] = "no-store"
        return {"token": token, "username": session.username, "name": session.display_name,
                "expires_in": int(sessions._ttl)}

    @api.post("/auth/logout")
    def logout(authorization: str | None = Header(default=None)) -> dict:
        _, _, token = (authorization or "").partition(" ")
        return {"ok": sessions.logout(token.strip())}

    @api.get("/me")
    def me(name: str = Depends(authenticated)) -> dict:
        account = sessions.accounts.get(name)
        return {"username": name, "name": account.display_name if account else name,
                "kind": "session" if account else "token"}

    # ------------------------------------------------------------------ overview
    @api.get("/overview")
    def overview(window: str = "24h", _: str = Depends(authenticated)) -> dict:
        if window not in WINDOWS:
            raise HTTPException(422, {"error": "unknown_window", "allowed": list(WINDOWS)})
        since = _iso(datetime.now(timezone.utc) - WINDOWS[window])
        stats = audit.stats(since)
        pending = approvals.list(Status.PENDING)
        recent_alerts = alerts.list(limit=200)
        cutoff = (datetime.now(timezone.utc) - WINDOWS[window]).timestamp()
        in_window = [a for a in recent_alerts if a.created_at >= cutoff]
        return {
            "window": window,
            "version": version,
            "screening": screening,
            "connectors": router.connector_names,
            "tools": len(router.specs()),
            "stats": stats,
            "pending_approvals": len(pending),
            "alerts": len(in_window),
            "alerts_by_kind": {kind: sum(1 for a in in_window if a.kind == kind)
                               for kind in ("injection", "anomaly")},
            "anomaly": "off" if anomaly is None else "alert, suspend" if anomaly.suspend_enabled else "alert",
            "suspended": 0 if anomaly is None else len(anomaly.suspensions()),
            "timeline": audit.timeline(since, BUCKETS[window]),
            "bucket_s": BUCKETS[window],
        }

    # ------------------------------------------------------------------ audit log
    @api.get("/audit-logs")
    def audit_logs(agent: str | None = None, user: str | None = None, tool: str | None = None,
                   decision: str | None = None, from_: str | None = Query(default=None, alias="from"),
                   to: str | None = None, after_id: int | None = None, before_id: int | None = None,
                   limit: int = Query(default=100, ge=1, le=1000),
                   _: str = Depends(authenticated)) -> dict:
        rows = audit.query(agent=agent, user=user, tool=tool, decision=decision,
                           since=_utc(from_), until=_utc(to),
                           after_id=after_id, before_id=before_id, limit=limit)
        return {"records": rows, "last_id": rows[0]["id"] if rows else after_id}

    @api.get("/audit-logs/{record_id}")
    def audit_record(record_id: int, _: str = Depends(authenticated)) -> dict:
        row = audit.get(record_id)
        if row is None:
            raise HTTPException(404, {"error": "not_found"})
        return row

    # ------------------------------------------------------------------ policies
    @api.get("/policies")
    def policies(_: str = Depends(authenticated)) -> dict:
        def rule(r) -> dict:
            return {"tools": list(r.tools), "operations": sorted(r.operations) if r.operations else None,
                    "object_types": sorted(r.object_types) if r.object_types else None,
                    "max_records": r.max_records, "critical": r.critical}
        users = {u: list(rs) for u, rs in policy.users.items()}
        human = {r for rs in users.values() for r in rs}
        per_minute, burst = policy.default_rate
        return {
            "defaults": {"critical_operations": sorted(policy.critical_operations),
                         "rate_limit": {"per_minute": per_minute, "burst": burst}},
            "roles": [{"name": role.name, "description": role.description,
                       "kind": "human" if role.name in human else "agent",
                       "rate_limit": ({"per_minute": role.rate_limit[0], "burst": role.rate_limit[1]}
                                      if role.rate_limit else None),
                       "rules": [rule(r) for r in role.rules]} for role in policy.roles.values()],
            "users": users,
            "version": policy_store.current.to_dict() if policy_store is not None else None,
        }

    @api.post("/policies/check")
    def check(body: CheckIn, _: str = Depends(authenticated)) -> dict:
        try:
            _connector, spec = router.resolve(body.tool)
        except KeyError:
            raise HTTPException(404, {"error": "unknown_tool"}) from None
        identity = Identity(agent="agent:policy-check", user=body.user, role=body.role, token_id="check",
                            expires_at=0)
        d = policy.decide(identity, spec, body.arguments)
        return {"allowed": d.allowed, "critical": d.critical, "reason": d.reason,
                "max_records": d.max_records, "operation": spec.operation, "object_type": spec.object_type}

    @api.get("/tools")
    def tools(_: str = Depends(authenticated)) -> dict:
        return {"tools": [{"name": s.name, "description": s.description, "operation": s.operation,
                           "object_type": s.object_type, "connector": s.name.split(".", 1)[0]}
                          for s in router.specs()]}

    return api

