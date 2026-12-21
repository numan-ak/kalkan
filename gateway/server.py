"""The MCP endpoint: the single entry point for agents (pipeline steps 1 and 5).

Implements the server side of MCP's Streamable HTTP transport for the methods the gateway
needs: ``initialize``, ``ping``, ``tools/list`` and ``tools/call``. Requests are answered with a
single JSON response, except a critical ``tools/call`` held for approval: that one is answered
with an SSE stream that carries progress notifications while the agent waits, then the result.

The JSON-RPC handling is written here rather than taken from the MCP SDK so that every
security step (authentication, policy, approval, screening, audit) sits in one visible place
between "request received" and "connector called" (decision D-005).

Pipeline steps: 1 receive, 2 authenticate (auth.py), 3 authorise (policy.py) and rate limit
(ratelimit.py), 4 approval (approval.py, admin.py), 5 route (router.py), 6 screen the output for
prompt injection (screening.py, alerts.py), 7 audit (audit.py).
"""

import json
import logging
import os
import time
from pathlib import Path
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from connectors.base import (
    ArgumentError,
    ConnectorError,
    ToolExecutionError,
    validate_arguments,
)
from connectors.erp_mock import MockERPConnector
from connectors.mail_mock import MockMailConnector
from connectors.salesforce import salesforce_from_env

from . import __version__
from . import jsonrpc as rpc
from .admin import AdminCredentials, admin_from_env, admin_router
from anomaly.monitor import AnomalyMonitor, monitor_from_env

from .alerts import AlertLog
from .anomaly_api import anomaly_router
from .approval import Approval, ApprovalQueue, Status, ttl_from_env
from .audit import AuditLog, AuditRecord
from .dashboard_api import dashboard_router
from .db import database_from_env
from .headers import SecurityHeaders
from .live_demo import DemoCORS, DemoMailConnector, demo_origins, demo_router, live_demo_enabled
from .limits import (BodyLimit, Bulkheads, ConnectorBusy, ConnectorTimeout, body_limit_from_env,
                     bulkheads_from_env)
from .auth import AuthError, Identity, TokenVerifier, bearer_token, load_public_key_from_env
from .policy import PolicyEngine
from .policy_api import policy_router
from .policy_store import LivePolicy, PolicyStore, store_from_env
from .ratelimit import RateLimiter
from .tokens import TokenIssuer, generate_key_pair
from .router import ToolRouter
from .screening import Finding, Screener, screener_from_env
from .sessions import SessionStore, accounts_from_env

#: Protocol versions this server speaks, newest first.
SUPPORTED_PROTOCOL_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26"]

#: recorded as the agent when a request fails authentication
UNAUTHENTICATED = "unauthenticated"

#: seconds between progress notifications while a call waits for approval
PROGRESS_INTERVAL_S = float(os.environ.get("GATEWAY_PROGRESS_INTERVAL_S", 5.0))

_DISABLED = object()  # create_app(admin=None) means "read the environment"


@dataclass
class Held:
    """A critical call filed for approval; `run` executes it once approved."""

    approval: Approval
    run: Callable[[str], dict]  # argument: the audit decision label ("approved")
    log: Callable[..., None]
    token_id: str


logger = logging.getLogger("gateway")


def _suspension_recorder(audit: AuditLog) -> Callable:
    """Writes each suspension to the audit log, so it is part of the trail (NFR-08) and survives a
    restart (D-014)."""
    def record(s) -> None:
        audit.append(AuditRecord(agent=s.agent, on_behalf_of=s.user, tool=None,
                                 params={"alert_id": s.alert_id, "reasons": s.reasons},
                                 decision="deny", outcome="actor_suspended", latency_ms=0.0))
    return record


def _allowed_origins() -> set[str]:
    raw = os.environ.get("GATEWAY_ALLOWED_ORIGINS", "http://localhost,http://127.0.0.1")
    return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}


def create_app(
    router: ToolRouter | None = None,
    audit: AuditLog | None = None,
    verifier: TokenVerifier | None = None,
    policy: PolicyEngine | PolicyStore | None = None,
    limiter: RateLimiter | None = None,
    approvals: ApprovalQueue | None = None,
    admin: AdminCredentials | None | object = _DISABLED,
    progress_interval_s: float = PROGRESS_INTERVAL_S,
    screener: Screener | None | object = _DISABLED,
    alerts: AlertLog | None = None,
    sessions: SessionStore | None = None,
    dashboard_dir: str | None = None,
    anomaly: AnomalyMonitor | None | object = _DISABLED,
    bulkheads: Bulkheads | None = None,
    max_body_bytes: int | None = None,
) -> FastAPI:
    live = live_demo_enabled()  # hosted demo for the project site (D-023)
    if router is None:  # Salesforce joins when SF_* is configured (connectors/salesforce/README.md)
        salesforce = salesforce_from_env()
        router = ToolRouter([MockERPConnector(), MockMailConnector(), *([salesforce] if salesforce else []),
                             *([DemoMailConnector()] if live else [])])
    demo_issuer = None
    if live and verifier is None and not (os.environ.get("GATEWAY_JWT_PUBLIC_KEY")
                                          or os.environ.get("GATEWAY_JWT_PUBLIC_KEY_FILE")
                                          or Path("keys/public.pem").is_file()):
        private_pem, public_pem = generate_key_pair()  # lives as long as the process; nothing to copy
        verifier, demo_issuer = TokenVerifier(public_pem), TokenIssuer(private_pem)
    elif live and Path("keys/private.pem").is_file():
        demo_issuer = TokenIssuer(Path("keys/private.pem").read_text(encoding="ascii"))
    verifier = verifier or TokenVerifier(load_public_key_from_env())
    limiter = limiter or RateLimiter()
    # one database for the audit log, alerts, approvals and policy versions (D-016)
    audit = audit or AuditLog(database_from_env())
    approvals = approvals if approvals is not None else ApprovalQueue(ttl_from_env(), db=audit.db)
    # the policy in force comes from the database; the file seeds it at the first start (D-016)
    if policy is None:
        policies = store_from_env(audit.db)  # a broken file stops start-up
    elif isinstance(policy, PolicyStore):
        policies = policy
    elif policy.source is not None:
        policies = PolicyStore(audit.db, policy.source, "create_app")
    else:  # an engine built in code: it decides, but cannot be edited
        policies = None
    policy = LivePolicy(policies) if policies is not None else policy
    for item in approvals.closed_at_start:  # held calls whose agent connection died with the restart
        audit.append(AuditRecord(agent=item.agent, on_behalf_of=item.on_behalf_of, tool=item.tool,
                                 params={"approval_id": item.id}, decision="cancelled",
                                 outcome="gateway_restarted", latency_ms=0.0, request_id=item.request_id))
    admin = admin_from_env() if admin is _DISABLED else admin
    screener = screener_from_env() if screener is _DISABLED else screener
    alerts = alerts if alerts is not None else AlertLog(audit.db)
    sessions = sessions or SessionStore(accounts_from_env())
    if anomaly is _DISABLED:  # FR-14 – FR-16: off when no trained model is present
        anomaly = monitor_from_env(alerts, {s.name: s.operation for s in router.specs()})
    if anomaly is not None:
        if anomaly.on_suspend is None:
            anomaly.on_suspend = _suspension_recorder(audit)
        restored = anomaly.restore(audit.by_outcome("actor_suspended", "suspension_lifted"))
        if restored:
            logger.warning("anomaly: %d actor(s) still suspended from before the restart", restored)
        audit.add_listener(anomaly.observe)
    allowed_origins = _allowed_origins() | (demo_origins() if live else set())

    # no published API description: it is documented in docs/analysis/api_design.md (pentest AD-06)
    app = FastAPI(title="MCP Agent Gateway", version=__version__, docs_url=None, redoc_url=None,
                  openapi_url=None)
    app.add_middleware(BodyLimit, max_bytes=max_body_bytes or body_limit_from_env())  # pentest PA-03
    bulkheads = bulkheads or bulkheads_from_env()  # pentest DS-02, DS-03

    @app.exception_handler(RecursionError)
    async def too_deep(_request: Request, _exc: RecursionError) -> JSONResponse:
        # JSON nested deeper than the parser can follow (pentest PA-04): a client error, not a crash
        return JSONResponse({"error": "too_deeply_nested"}, status_code=400)
    app.state.router = router
    app.state.audit = audit
    app.state.policy = policy
    app.state.policies = policies
    app.state.approvals = approvals
    app.state.alerts = alerts
    app.state.anomaly = anomaly
    app.include_router(admin_router(approvals, audit, admin, alerts, sessions))
    app.include_router(anomaly_router(anomaly, audit, admin, sessions, alerts))
    app.include_router(policy_router(policies, router, audit, admin, sessions))
    screening_label = "off" if screener is None else f"{screener.mode}, fail-{screener.failure}"
    app.include_router(dashboard_router(audit=audit, approvals=approvals, alerts=alerts, policy=policy,
                                        router=router, admin=admin, sessions=sessions,
                                        version=__version__, screening=screening_label, anomaly=anomaly,
                                        policy_store=policies))
    # the dashboard's built files (dashboard/dist), served at /dashboard when present
    dist = Path(dashboard_dir or os.environ.get("GATEWAY_DASHBOARD_DIR", "dashboard/dist"))
    if (dist / "index.html").is_file():
        app.mount("/dashboard", StaticFiles(directory=dist, html=True), name="dashboard")

    app.add_middleware(SecurityHeaders)  # browser hardening on every response (D-017, D-018)
    if live and demo_issuer is not None:
        app.include_router(demo_router(demo_issuer))
        app.add_middleware(DemoCORS, origins=demo_origins())  # outermost: the site may call /mcp

    # ------------------------------------------------------------------ helpers
    def json_response(body: dict, status: int = 200) -> JSONResponse:
        return JSONResponse(body, status_code=status)

    def origin_ok(request: Request) -> bool:
        """Reject browser requests from foreign sites (DNS rebinding protection, MCP spec)."""
        origin = request.headers.get("origin")
        if origin is None:  # non-browser clients send no Origin header
            return True
        origin = origin.rstrip("/")
        base = origin.rsplit(":", 1)[0] if origin.count(":") == 2 else origin
        return origin in allowed_origins or base in allowed_origins

    # ------------------------------------------------------------------ methods
    def handle_initialize(params: dict) -> dict:
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[0]
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "mcp-agent-gateway", "version": __version__},
            "instructions": "Enterprise tools behind a security gateway. Every call is "
                            "authorised and recorded.",
        }

    def handle_tools_list(_params: dict, identity: Identity) -> dict:
        # FR-02: an agent only sees what it could be allowed to call
        return {"tools": [spec.to_mcp() for spec in policy.visible_tools(identity, router.specs())]}

    def handle_tools_call(params: dict, request_id: Any, identity: Identity) -> dict | Held:
        started = time.perf_counter()
        name = params.get("name")
        arguments = params.get("arguments", {})

        def log(outcome: str, decision: str = "allow", code: int | None = None,
                detector: str | None = None) -> None:
            audit.append(AuditRecord(
                agent=identity.agent,
                on_behalf_of=identity.user,
                tool=name if isinstance(name, str) else None,
                params=arguments if isinstance(arguments, dict) else {"_raw": str(arguments)[:200]},
                decision=decision,
                outcome=outcome,
                error_code=code,
                latency_ms=round((time.perf_counter() - started) * 1000, 2),
                request_id=None if request_id is None else str(request_id),
                detector=detector,
            ))

        # An actor the anomaly module suspended is refused until an administrator lifts it (UC-06).
        if anomaly is not None and anomaly.is_suspended(identity.agent, identity.user):
            log("agent_suspended", "deny", rpc.FORBIDDEN)
            raise rpc.JsonRpcError(rpc.FORBIDDEN, "Forbidden", "agent_suspended")

        if not isinstance(name, str):
            log("invalid_params", "deny", rpc.INVALID_PARAMS)
            raise rpc.JsonRpcError(rpc.INVALID_PARAMS, "Invalid params", "missing_tool_name")
        try:
            connector, spec = router.resolve(name)
        except KeyError:
            log("unknown_tool", "deny", rpc.INVALID_PARAMS)
            raise rpc.JsonRpcError(rpc.INVALID_PARAMS, "Unknown tool", "unknown_tool") from None

        # Step 3a: authorise — agent role ∩ user roles (FR-07, FR-08, FR-09). This runs before
        # the arguments are checked, so an agent cannot learn the schema of a tool it may not
        # use from validation messages.
        decision = policy.decide(identity, spec, arguments if isinstance(arguments, dict) else {})
        if not decision.allowed:
            log(decision.reason, "deny", rpc.FORBIDDEN)
            raise rpc.JsonRpcError(rpc.FORBIDDEN, "Forbidden", decision.reason)

        try:
            validate_arguments(spec, arguments)
        except ArgumentError as exc:
            log("invalid_params", "deny", rpc.INVALID_PARAMS)
            raise rpc.JsonRpcError(rpc.INVALID_PARAMS, str(exc), "invalid_arguments") from None

        # Step 3b: rate limit per agent (FR-10).
        wait = limiter.acquire(identity.agent, *policy.rate_for(identity))
        if wait:
            log("rate_limited", "deny", rpc.RATE_LIMITED)
            raise rpc.JsonRpcError(rpc.RATE_LIMITED, "Too many requests", "rate_limited",
                                   http_status=429,
                                   headers={"Retry-After": RateLimiter.retry_after(wait)})

        # The tighter record limit applies even when the agent did not ask for one.
        if (decision.max_records is not None and "limit" not in arguments
                and "limit" in spec.input_schema.get("properties", {})):
            arguments = {**arguments, "limit": decision.max_records}

        def run(label: str = "allow") -> dict:
            """Step 5: call the connector and record the outcome."""
            # No call without its record (NFR-08): if the audit log cannot be written right now, the
            # call does not run, rather than run and leave no trace (pentest AL-05; fail closed).
            if not audit.writable():
                raise rpc.JsonRpcError(rpc.INTERNAL_ERROR, "Audit log unavailable", "audit_unavailable",
                                       http_status=503)
            try:
                output = bulkheads.call(connector, name, arguments)
            except ConnectorTimeout:
                log("upstream_timeout", label, rpc.UPSTREAM_ERROR)
                raise rpc.JsonRpcError(rpc.UPSTREAM_ERROR, "Upstream system did not answer in time",
                                       "upstream_timeout") from None
            except ConnectorBusy:
                log("connector_busy", label, rpc.UPSTREAM_ERROR)
                raise rpc.JsonRpcError(rpc.UPSTREAM_ERROR, "Upstream system busy", "connector_busy") from None
            except ToolExecutionError as exc:
                log("tool_error", label)
                return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
            except ConnectorError:
                log("upstream_error", label, rpc.UPSTREAM_ERROR)
                raise rpc.JsonRpcError(rpc.UPSTREAM_ERROR, "Upstream system error",
                                       "upstream_error") from None
            if screener is None:  # screening not configured (no GATEWAY_DETECTOR_URL)
                log("ok", label)
                return tool_result(output)

            # Step 6: free text in the output passes the injection detector (FR-11 – FR-13).
            def raise_alert(finding: Finding) -> str:
                return alerts.raise_alert(
                    "injection", agent=identity.agent, on_behalf_of=identity.user, tool=name,
                    request_id=None if request_id is None else str(request_id),
                    action="sanitized" if screener.mode == "sanitize" else "blocked",
                    details={"path": finding.path, "score": finding.score, "excerpt": finding.excerpt,
                             **({"evidence": finding.evidence} if finding.evidence else {})},
                ).id

            screening = screener.screen(spec, output, raise_alert)
            if screening.output is None:
                withheld = "detector_unavailable" if screening.status == "unavailable" else "blocked"
                log(withheld, label, detector=screening.audit_label)
                reason = ("the content could not be checked for prompt injection"
                          if screening.status == "unavailable"
                          else "the content contained a possible prompt injection")
                return {"content": [{"type": "text", "text": f"Withheld by mcp-agent-gateway: {reason}."}],
                        "isError": True}
            log("sanitized" if screening.findings else "ok", label, detector=screening.audit_label)
            return tool_result(screening.output)

        # Step 4: critical calls wait for an administrator (FR-17, FR-18). With nobody able to
        # approve (admin API not configured) they are refused rather than let through.
        if decision.critical:
            if admin is None and not sessions.enabled:
                log(f"approval_unavailable:{decision.reason}", "critical", rpc.APPROVAL_FAILED)
                raise rpc.JsonRpcError(rpc.APPROVAL_FAILED, "Approval required", "approval_unavailable")
            item = approvals.submit(agent=identity.agent, on_behalf_of=identity.user, role=identity.role,
                                    tool=name, operation=spec.operation, object_type=spec.object_type,
                                    params=arguments, reason=decision.reason,
                                    request_id=None if request_id is None else str(request_id))
            log(f"pending:{item.id}", "critical")
            return Held(item, run, log, identity.token_id)

        return run()

    def tool_result(output: dict) -> dict:
        return {
            "content": [{"type": "text", "text": json.dumps(output, ensure_ascii=False)}],
            "structuredContent": output,
            "isError": False,
        }

    async def finish_held(held: Held, request_id: Any) -> dict:
        """The JSON-RPC message that ends a held call, once its approval is closed."""
        item = held.approval
        if item.status is Status.APPROVED:
            if verifier.is_revoked(held.token_id):  # revoked while waiting
                held.log("token_revoked", "approved", rpc.UNAUTHENTICATED)
                return rpc.error(request_id, rpc.UNAUTHENTICATED, "Unauthenticated", "token_revoked")
            try:
                return rpc.result(request_id, await run_in_threadpool(held.run, "approved"))
            except rpc.JsonRpcError as exc:
                return rpc.error(request_id, exc.code, exc.message, exc.reason)
        reason = {Status.REJECTED: "approval_rejected", Status.EXPIRED: "approval_expired",
                  Status.CANCELLED: "approval_cancelled"}[item.status]
        held.log(reason, item.status.value, rpc.APPROVAL_FAILED)
        message = "Approval rejected" if item.status is Status.REJECTED else "Approval expired"
        return rpc.error(request_id, rpc.APPROVAL_FAILED, message, reason)

    def sse(message: dict) -> str:
        return f"event: message\ndata: {json.dumps(message, ensure_ascii=False)}\n\n"

    async def stream_held(held: Held, request_id: Any, progress_token: Any) -> AsyncIterator[str]:
        """Keep the agent informed while it waits (MCP progress notifications), then answer."""
        item = held.approval
        step = 0
        try:
            while await approvals.wait(item.id, progress_interval_s) is Status.PENDING:
                step += 1
                if progress_token is None:  # the agent asked for no progress: keep the line alive
                    yield ": awaiting approval\n\n"
                    continue
                yield sse({"jsonrpc": "2.0", "method": "notifications/progress",
                           "params": {"progressToken": progress_token, "progress": step,
                                      "message": f"awaiting approval {item.id}"}})
            yield sse(await finish_held(held, request_id))
        finally:
            # the agent hung up before a decision: withdraw the request so it cannot run later
            if approvals.cancel(item.id):
                held.log("approval_cancelled", "cancelled", rpc.APPROVAL_FAILED)

    # ------------------------------------------------------------------ routes
    @app.post("/mcp")
    async def mcp_endpoint(request: Request) -> Response:
        if not origin_ok(request):
            return json_response(rpc.error(None, rpc.INVALID_REQUEST, "Origin not allowed"), 403)

        header_version = request.headers.get("mcp-protocol-version")
        if header_version and header_version not in SUPPORTED_PROTOCOL_VERSIONS:
            return json_response(
                rpc.error(None, rpc.INVALID_REQUEST, "Unsupported protocol version"), 400)

        try:
            message = json.loads(await request.body())
        except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):  # RecursionError: pentest PA-04
            return json_response(rpc.error(None, rpc.PARSE_ERROR, "Parse error"), 400)

        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            # batches were removed from MCP in 2025-06-18
            return json_response(rpc.error(None, rpc.INVALID_REQUEST, "Invalid Request"), 400)

        # Step 2: authenticate every message, notifications included (zero trust, NFR-03).
        try:
            identity = verifier.verify(bearer_token(request.headers.get("authorization")))
        except AuthError as exc:
            params = message.get("params") if isinstance(message.get("params"), dict) else {}
            tool = params.get("name") if message.get("method") == "tools/call" else None
            audit.append(AuditRecord(
                agent=UNAUTHENTICATED,
                on_behalf_of=None,
                tool=tool if isinstance(tool, str) else None,
                params={"method": str(message.get("method"))[:64]},
                decision="deny",
                outcome=exc.reason,
                error_code=rpc.UNAUTHENTICATED,
                latency_ms=0.0,
                request_id=None if message.get("id") is None else str(message.get("id")),
            ))
            return JSONResponse(
                rpc.error(message.get("id"), rpc.UNAUTHENTICATED, "Unauthenticated", exc.reason),
                status_code=401,
                headers={"WWW-Authenticate": 'Bearer realm="mcp-agent-gateway", error="invalid_token"'},
            )

        # Notifications and responses from the client need no answer (202 Accepted).
        if "method" not in message or "id" not in message:
            return Response(status_code=202)

        request_id = message["id"]
        method = message["method"]
        params = message.get("params") or {}
        if not isinstance(params, dict):
            return json_response(rpc.error(request_id, rpc.INVALID_PARAMS, "Invalid params"))

        try:
            if method == "initialize":
                payload = handle_initialize(params)
            elif method == "ping":
                payload = {}
            elif method == "tools/list":
                payload = handle_tools_list(params, identity)
            elif method == "tools/call":
                # connector and detector calls block: keep them off the event loop
                payload = await run_in_threadpool(handle_tools_call, params, request_id, identity)
                if isinstance(payload, Held):
                    meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
                    if "text/event-stream" in request.headers.get("accept", ""):
                        return StreamingResponse(
                            stream_held(payload, request_id, meta.get("progressToken")),
                            media_type="text/event-stream",
                            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
                    # a client that cannot read streams simply waits for the final answer
                    while await approvals.wait(payload.approval.id, progress_interval_s) is Status.PENDING:
                        pass
                    return json_response(await finish_held(payload, request_id))
            else:
                raise rpc.JsonRpcError(rpc.METHOD_NOT_FOUND, "Method not found")
        except rpc.JsonRpcError as exc:
            return JSONResponse(rpc.error(request_id, exc.code, exc.message, exc.reason),
                                status_code=exc.http_status, headers=exc.headers)
        except Exception:  # never leak a stack trace to the agent (FR-04)
            return json_response(rpc.error(request_id, rpc.INTERNAL_ERROR, "Internal error"))

        return json_response(rpc.result(request_id, payload))

    @app.get("/mcp")
    async def mcp_stream_not_offered() -> Response:
        # A server may decline the optional GET stream with 405 (MCP Streamable HTTP).
        return Response(status_code=405, headers={"Allow": "POST"})

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "version": __version__, "connectors": router.connector_names,
                "screening": screening_label, "anomaly": "off" if anomaly is None else "on"}

    return app
