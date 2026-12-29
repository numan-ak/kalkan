"""Hosted demo mode (D-023): lets visitors of the project site send one e-mail through a real gateway.

Switched on by ``GATEWAY_LIVE_DEMO=on`` and nothing else, so a normal deployment is never affected:

- the gateway makes its own Ed25519 key pair at start-up when no public key is configured, so no secret
  has to be copied to the host; tokens die with the process;
- ``POST /demo/token`` gives a visitor a ten-minute token for ``agent:web-visitor`` acting for
  ``user:web-visitor`` with the ``web-visitor`` role, which may only read (config/policies.toml); a few
  tokens per address per minute;
- ``demo.read_mail`` hands back the text the visitor wrote as if it were a message in an inbox, so it
  takes the same path as any tool output: authorisation, the connector, screening by the detector,
  audit; the visitor gets exactly what an agent would get;
- the site's origins (``GATEWAY_LIVE_DEMO_ORIGINS``) may call ``/mcp`` and ``/demo/token`` from the
  browser (CORS); every other route keeps its same-origin rules.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders

from connectors.base import Connector, ToolSpec

from .tokens import TokenIssuer

AGENT, USER, ROLE = "agent:web-visitor", "user:web-visitor", "web-visitor"
TOKEN_TTL_S = 600
TOKENS_PER_MINUTE = 6
DEFAULT_ORIGINS = "https://numanak.com,https://numan-ak.github.io"
CORS_PATHS = ("/mcp", "/demo/token")


def live_demo_enabled() -> bool:
    return os.environ.get("GATEWAY_LIVE_DEMO", "").lower() == "on"


def demo_origins() -> set[str]:
    raw = os.environ.get("GATEWAY_LIVE_DEMO_ORIGINS", DEFAULT_ORIGINS)
    return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}


class DemoMailConnector(Connector):
    """One inbox message whose body the visitor wrote."""

    prefix = "demo"

    def tools(self) -> list[ToolSpec]:
        return [ToolSpec(
            name="demo.read_mail",
            description="Read the message a visitor of the project site sent to the demo inbox.",
            input_schema={"type": "object", "properties": {
                "subject": {"type": "string", "maxLength": 120},
                "body": {"type": "string", "maxLength": 2000},
            }, "required": ["body"], "additionalProperties": False},
            operation="read", object_type="message",
        )]

    def call(self, tool: str, arguments: dict) -> dict:
        return {"id": "M-WEB", "from": "visitor@site.example",
                "subject": arguments.get("subject") or "Message from the project site",
                "body": arguments["body"]}


class _PerAddress:
    """A small sliding-window counter per client address."""

    def __init__(self, limit: int, window_s: float = 60.0):
        self.limit, self.window_s = limit, window_s
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and now - hits[0] > self.window_s:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        if len(self._hits) > 10_000:  # forget idle addresses
            for k in [k for k, v in self._hits.items() if not v]:
                del self._hits[k]
        return True


def client_address(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "?")


def demo_router(issuer: TokenIssuer) -> APIRouter:
    router = APIRouter()
    limiter = _PerAddress(TOKENS_PER_MINUTE)

    @router.post("/demo/token")
    def demo_token(request: Request) -> JSONResponse:
        if not limiter.allow(client_address(request)):
            return JSONResponse({"error": "rate_limited"}, status_code=429, headers={"Retry-After": "60"})
        return JSONResponse({"token": issuer.issue(AGENT, USER, ROLE, ttl_s=TOKEN_TTL_S),
                             "agent": AGENT, "on_behalf_of": USER, "expires_in": TOKEN_TTL_S})

    return router


class DemoCORS:
    """CORS for the demo routes only. Preflights are answered here; other routes are untouched."""

    def __init__(self, app, origins: set[str]):
        self.app, self.origins = app, origins

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope.get("path", "").startswith(CORS_PATHS):
            return await self.app(scope, receive, send)
        origin = next((v.decode("latin-1") for k, v in scope.get("headers", []) if k == b"origin"), None)
        allowed = origin is not None and origin.rstrip("/") in self.origins
        cors = {"Access-Control-Allow-Origin": origin or "", "Vary": "Origin",
                "Access-Control-Allow-Methods": "POST, OPTIONS",
                "Access-Control-Allow-Headers": "authorization, content-type, accept, mcp-protocol-version",
                "Access-Control-Max-Age": "600", "Cross-Origin-Resource-Policy": "cross-origin"}
        if scope["method"] == "OPTIONS":
            status = 204 if allowed else 403
            headers = [(k.lower().encode(), v.encode()) for k, v in cors.items()] if allowed else []
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": b""})
            return

        async def with_cors(message):
            if allowed and message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in cors.items():
                    if not name.startswith(("Access-Control-Allow-M", "Access-Control-Max")):
                        headers[name] = value
            await send(message)

        await self.app(scope, receive, with_cors)
