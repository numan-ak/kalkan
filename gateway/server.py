"""The MCP endpoint: the single entry point for agents (pipeline steps 1 and 5).

Implements the server side of MCP's Streamable HTTP transport for the methods the gateway
needs: ``initialize``, ``ping``, ``tools/list`` and ``tools/call``. Every request is answered
with a single JSON response; server-to-agent streams (SSE) are added with the approval flow.

The JSON-RPC handling is written here rather than taken from the MCP SDK so that every
security step (authentication, policy, approval, screening, audit) sits in one visible place
between "request received" and "connector called" (decision D-005).

Pipeline steps in place: 1 receive, 2 authenticate (auth.py), 3 authorise (policy.py) and
rate limit (ratelimit.py), 5 route (router.py), audit.
Still to come: 4 approval (approval.py), 6 content screening (screening.py). Until approval
exists, critical calls are refused (fail closed).
"""

import json
import os
import time
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from connectors.base import (
    ArgumentError,
    ConnectorError,
    ToolExecutionError,
    validate_arguments,
)
from connectors.erp_mock import MockERPConnector

from . import __version__
from . import jsonrpc as rpc
from .audit import AuditLog, AuditRecord
from .auth import AuthError, Identity, TokenVerifier, bearer_token, load_public_key_from_env
from .policy import PolicyEngine, load_policy_from_env
from .ratelimit import RateLimiter
from .router import ToolRouter

#: Protocol versions this server speaks, newest first.
SUPPORTED_PROTOCOL_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26"]

#: recorded as the agent when a request fails authentication
UNAUTHENTICATED = "unauthenticated"


def _allowed_origins() -> set[str]:
    raw = os.environ.get("GATEWAY_ALLOWED_ORIGINS", "http://localhost,http://127.0.0.1")
    return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}


def create_app(
    router: ToolRouter | None = None,
    audit: AuditLog | None = None,
    verifier: TokenVerifier | None = None,
    policy: PolicyEngine | None = None,
    limiter: RateLimiter | None = None,
) -> FastAPI:
    router = router or ToolRouter([MockERPConnector()])
    verifier = verifier or TokenVerifier(load_public_key_from_env())
    policy = policy or load_policy_from_env()  # a missing or broken file stops start-up
    limiter = limiter or RateLimiter()
    audit = audit or AuditLog(os.environ.get("GATEWAY_AUDIT_DB", "gateway_audit.db"))
    allowed_origins = _allowed_origins()

    app = FastAPI(title="MCP Agent Gateway", version=__version__, docs_url=None, redoc_url=None)
    app.state.router = router
    app.state.audit = audit
    app.state.policy = policy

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

    def handle_tools_call(params: dict, request_id: Any, identity: Identity) -> dict:
        started = time.perf_counter()
        name = params.get("name")
        arguments = params.get("arguments", {})

        def log(outcome: str, decision: str = "allow", code: int | None = None) -> None:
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
            ))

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

        # Step 4: critical calls need an administrator's approval (FR-17, FR-18). The queue
        # comes with approval.py; until then they are refused rather than let through.
        if decision.critical:
            log(f"approval_unavailable:{decision.reason}", "critical", rpc.APPROVAL_FAILED)
            raise rpc.JsonRpcError(rpc.APPROVAL_FAILED, "Approval required", "approval_unavailable")

        # The tighter record limit applies even when the agent did not ask for one.
        if (decision.max_records is not None and "limit" not in arguments
                and "limit" in spec.input_schema.get("properties", {})):
            arguments = {**arguments, "limit": decision.max_records}

        try:
            output = connector.call(name, arguments)
        except ToolExecutionError as exc:
            log("tool_error")
            return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        except ConnectorError:
            log("upstream_error", code=rpc.UPSTREAM_ERROR)
            raise rpc.JsonRpcError(rpc.UPSTREAM_ERROR, "Upstream system error", "upstream_error") from None

        log("ok")
        return {
            "content": [{"type": "text", "text": json.dumps(output, ensure_ascii=False)}],
            "structuredContent": output,
            "isError": False,
        }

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
        except (json.JSONDecodeError, UnicodeDecodeError):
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
                payload = handle_tools_call(params, request_id, identity)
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
        return {"status": "ok", "version": __version__, "connectors": router.connector_names}

    return app
