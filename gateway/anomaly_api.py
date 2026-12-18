"""Admin API for the anomaly module (FR-14 – FR-16, UC-06, UC-09).

    GET  /api/v1/anomaly                       model, thresholds, suspended actors
    POST /api/v1/anomaly/suspensions/lift      {"actor": "agent:…|user:…", "note": "…"}
    POST /api/v1/anomaly/reload                activate a newly trained model file

Anomaly alerts themselves are listed with the injection alerts (``GET /api/v1/alerts?type=anomaly``).
Training runs as a separate job (``python -m anomaly.train``), because it needs scikit-learn and
PyTorch, which the gateway does not carry (D-014); the reload endpoint then switches to the new
model without a restart.
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .admin import AdminCredentials, admin_auth
from .alerts import AlertLog
from .audit import AuditLog, AuditRecord
from .sessions import SessionStore


class LiftIn(BaseModel):
    actor: str = Field(min_length=3, max_length=200)
    note: str | None = Field(default=None, max_length=500)


def anomaly_router(monitor, audit: AuditLog, admin: AdminCredentials | None,
                   sessions: SessionStore | None = None, alerts: AlertLog | None = None) -> APIRouter:
    api = APIRouter(prefix="/api/v1/anomaly", tags=["anomaly"])
    authenticated = admin_auth(admin, sessions)

    def need_monitor():
        if monitor is None:
            raise HTTPException(404, {"error": "anomaly_module_off"})
        return monitor

    @api.get("")
    def status(_: str = Depends(authenticated)) -> dict:
        return {"enabled": False} if monitor is None else monitor.status()

    @api.post("/suspensions/lift")
    def lift(body: LiftIn, name: str = Depends(authenticated)) -> dict:
        lifted = need_monitor().lift(body.actor)
        if lifted is None:
            raise HTTPException(404, {"error": "not_suspended"})
        alert = alerts.get(lifted.alert_id) if alerts is not None else None
        if alert is not None:  # the alert shows who let the actor work again
            alert.details.update(lifted_by=f"admin:{name}", lifted_at=time.time(), lift_note=body.note)
            alerts.update(alert)
        # part of the trail (NFR-08): who let the actor work again, and why
        audit.append(AuditRecord(agent=lifted.agent, on_behalf_of=lifted.user, tool=None,
                                 params={"lifted_by": f"admin:{name}", "alert_id": lifted.alert_id,
                                         "note": body.note},
                                 decision="allow", outcome="suspension_lifted", latency_ms=0.0))
        return {"lifted": lifted.to_dict(), "by": f"admin:{name}"}

    @api.post("/reload")
    def reload(_: str = Depends(authenticated)) -> dict:
        try:
            return need_monitor().reload()
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(400, {"error": "model_not_loaded", "detail": type(exc).__name__}) from None

    return api
