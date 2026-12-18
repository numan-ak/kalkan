"""Admin API for changing the policy (FR-27 write side, D-016).

    GET  /api/v1/policies/source                    the policy in force: TOML text and version
    POST /api/v1/policies/preview                   {"source"} -> valid?, the error, what changes
    POST /api/v1/policies                           {"source", "note", "base_version"} -> saved, in force
    GET  /api/v1/policies/versions                  the history, newest first
    GET  /api/v1/policies/versions/{id}             one version with its text
    POST /api/v1/policies/versions/{id}/restore     {"note", "base_version"} -> saved again as the newest

A saved change applies to the next call (``LivePolicy``), is written to the audit log as
``policy_changed`` under the administrator's name, and stays in the history for good.
"""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .admin import AdminCredentials, admin_auth
from .audit import AuditLog, AuditRecord
from .policy import PolicyEngine, PolicyError
from .policy_store import MAX_SOURCE, PolicyStore, VersionConflict, impact
from .router import ToolRouter
from .sessions import SessionStore

_LINE = re.compile(r"line (\d+)")


class SourceIn(BaseModel):
    source: str = Field(max_length=MAX_SOURCE)


class SaveIn(SourceIn):
    note: str | None = Field(default=None, max_length=500)
    base_version: int


class RestoreIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)
    base_version: int


def _error(exc: PolicyError) -> dict:
    """The parser's message, and the line it names when it names one (for the editor)."""
    text = str(exc)
    match = _LINE.search(text)
    return {"error": "invalid_policy", "message": text, "line": int(match.group(1)) if match else None}


def policy_router(store: PolicyStore | None, router: ToolRouter, audit: AuditLog,
                  admin: AdminCredentials | None, sessions: SessionStore | None = None) -> APIRouter:
    api = APIRouter(prefix="/api/v1/policies", tags=["policies"])
    authenticated = admin_auth(admin, sessions)

    def need_store() -> PolicyStore:
        if store is None:
            raise HTTPException(409, {"error": "policy_not_editable"})
        return store

    def check(source: str) -> PolicyEngine:
        try:
            return PolicyEngine.from_toml(source)
        except PolicyError as exc:
            raise HTTPException(422, _error(exc)) from None

    def saved(name: str, version, previous: int, changes: dict, restored_from: int | None = None) -> dict:
        audit.append(AuditRecord(
            agent=f"admin:{name}", on_behalf_of=None, tool=None,
            params={"version": version.id, "based_on": previous, "restored_from": restored_from,
                    "note": version.note, "sha256": version.sha256, "changed": changes["changed"],
                    "wider": changes["wider"], "narrower": changes["narrower"]},
            decision="allow", outcome="policy_changed", latency_ms=0.0))
        return {"version": version.to_dict(), "impact": changes}

    @api.get("/source")
    def source(_: str = Depends(authenticated)) -> dict:
        current = need_store().current
        return {"version": current.to_dict(), "source": current.source}

    @api.post("/preview")
    def preview(body: SourceIn, _: str = Depends(authenticated)) -> dict:
        s = need_store()
        try:
            engine = PolicyEngine.from_toml(body.source)
        except PolicyError as exc:
            return {"valid": False, **_error(exc)}
        return {"valid": True, "impact": impact(s.engine, engine, router.specs())}

    @api.post("")
    def save(body: SaveIn, name: str = Depends(authenticated)) -> dict:
        s = need_store()
        check(body.source)
        old = s.engine
        try:
            version, engine = s.save(body.source, f"admin:{name}", body.note, body.base_version)
        except VersionConflict as exc:
            raise HTTPException(409, {"error": "version_conflict", "current": exc.current}) from None
        return saved(name, version, body.base_version, impact(old, engine, router.specs()))

    @api.get("/versions")
    def versions(_: str = Depends(authenticated)) -> dict:
        s = need_store()
        return {"current": s.current.id, "versions": [v.to_dict() for v in s.versions()]}

    @api.get("/versions/{version_id}")
    def version(version_id: int, _: str = Depends(authenticated)) -> dict:
        v = need_store().version(version_id)
        if v is None:
            raise HTTPException(404, {"error": "not_found"})
        return {"version": v.to_dict(), "source": v.source}

    @api.post("/versions/{version_id}/restore")
    def restore(version_id: int, body: RestoreIn, name: str = Depends(authenticated)) -> dict:
        s = need_store()
        v = s.version(version_id)
        if v is None:
            raise HTTPException(404, {"error": "not_found"})
        check(v.source)  # every stored version parsed when it was saved; the parser may have changed
        old = s.engine
        note = body.note or f"restored version {version_id}"
        try:
            new, engine = s.save(v.source, f"admin:{name}", note, body.base_version)
        except VersionConflict as exc:
            raise HTTPException(409, {"error": "version_conflict", "current": exc.current}) from None
        changes = impact(old, engine, router.specs())
        return saved(name, new, body.base_version, changes, restored_from=version_id)

    return api
