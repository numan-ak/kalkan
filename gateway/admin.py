"""Admin API, first part: approval queue and alerts (FR-18, FR-29, FR-30; api_design.md §2).

    GET  /api/v1/approvals?status=pending
    GET  /api/v1/approvals/{id}
    POST /api/v1/approvals/{id}/decision    {"decision": "approve" | "reject", "note": "..."}
    GET  /api/v1/alerts?type=injection

Authentication is interim (D-007): one administrator token, sent as
``Authorization: Bearer <token>``, read from ``GATEWAY_ADMIN_TOKEN`` or from the file in
``GATEWAY_ADMIN_TOKEN_FILE`` (default ``keys/admin_token``, written by ``scripts/gen_keys.py``,
git-ignored), and the name recorded for its decisions from ``GATEWAY_ADMIN_NAME``. Dashboard
log-in with personal accounts (FR-26) replaces it. Without a token configured the admin API is
closed (503) and the gateway refuses critical calls, because nobody could approve them (fail
closed).
"""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from .alerts import AlertLog, Kind
from .approval import ApprovalClosed, ApprovalQueue, Status
from .audit import AuditLog, AuditRecord
from .sessions import SessionStore

MIN_TOKEN_LENGTH = 32


@dataclass(frozen=True)
class AdminCredentials:
    name: str
    token_sha256: bytes

    @classmethod
    def from_token(cls, name: str, token: str) -> "AdminCredentials":
        if len(token) < MIN_TOKEN_LENGTH:
            raise ValueError(f"admin token must be at least {MIN_TOKEN_LENGTH} characters")
        return cls(name, hashlib.sha256(token.encode()).digest())

    def matches(self, token: str) -> bool:
        # compare digests in constant time, so timing reveals nothing about the token
        return hmac.compare_digest(hashlib.sha256(token.encode()).digest(), self.token_sha256)


def admin_from_env() -> AdminCredentials | None:
    token = os.environ.get("GATEWAY_ADMIN_TOKEN")
    if not token:
        path = Path(os.environ.get("GATEWAY_ADMIN_TOKEN_FILE", "keys/admin_token"))
        token = path.read_text(encoding="ascii").strip() if path.is_file() else ""
    if not token:
        return None
    return AdminCredentials.from_token(os.environ.get("GATEWAY_ADMIN_NAME", "admin"), token)


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=500)


def admin_auth(admin: AdminCredentials | None, sessions: SessionStore | None = None):
    """FastAPI dependency: the name of the administrator behind the request.

    Accepts a personal dashboard session (FR-26) or the interim script token (D-007). With
    neither configured the admin API is closed (503)."""

    def authenticated(authorization: str | None = Header(default=None)) -> str:
        if admin is None and not (sessions and sessions.enabled):
            raise HTTPException(503, {"error": "admin_api_disabled"})
        scheme, _, token = (authorization or "").partition(" ")
        token = token.strip()
        if scheme.lower() == "bearer" and token:
            if sessions is not None and (session := sessions.check(token)) is not None:
                return session.username
            if admin is not None and admin.matches(token):
                return admin.name
        raise HTTPException(401, {"error": "unauthenticated"},
                            headers={"WWW-Authenticate": 'Bearer realm="admin"'})

    return authenticated


def admin_router(queue: ApprovalQueue, audit: AuditLog, admin: AdminCredentials | None,
                 alerts: AlertLog | None = None, sessions: SessionStore | None = None) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["admin"])
    authenticated = admin_auth(admin, sessions)

    @router.get("/approvals")
    def list_approvals(status: Status | None = None, _: str = Depends(authenticated)) -> dict:
        return {"approvals": [a.to_dict() for a in queue.list(status)]}

    @router.get("/approvals/{approval_id}")
    def get_approval(approval_id: str, _: str = Depends(authenticated)) -> dict:
        try:
            return queue.get(approval_id).to_dict()
        except KeyError:
            raise HTTPException(404, {"error": "not_found"}) from None

    @router.post("/approvals/{approval_id}/decision")
    def decide(approval_id: str, body: DecisionIn, name: str = Depends(authenticated)) -> dict:
        try:
            item = queue.decide(approval_id, body.decision == "approve", f"admin:{name}", body.note)
        except KeyError:
            raise HTTPException(404, {"error": "not_found"}) from None
        except ApprovalClosed as exc:
            raise HTTPException(409, {"error": "already_closed", "status": exc.status.value}) from None
        # the decision itself is part of the trail (NFR-08): who approved what, and why
        audit.append(AuditRecord(agent=f"admin:{name}", on_behalf_of=item.on_behalf_of, tool=item.tool,
                                 params={"approval_id": item.id, "note": body.note},
                                 decision=body.decision, outcome=f"approval:{item.status.value}",
                                 latency_ms=0.0, request_id=item.request_id))
        return item.to_dict()

    @router.get("/alerts")
    def list_alerts(type: Kind | None = None, _: str = Depends(authenticated)) -> dict:  # noqa: A002
        return {"alerts": [a.to_dict() for a in (alerts.list(type) if alerts else [])]}

    return router
