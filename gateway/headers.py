"""Browser hardening on every response (OWASP ASVS 14.4; ZAP baseline, D-017).

Every response: no MIME sniffing, no referrer, readable by this origin only, no browser features.
The dashboard page: may load and call nothing but this origin (no inline script or style), may not
be framed, and runs isolated from other sites' windows. The admin API is never cached.

A pure ASGI middleware that adds the headers to the response's start message: Starlette's
``BaseHTTPMiddleware`` (``@app.middleware("http")``) wraps every request and response in extra
objects and tasks, which the performance test showed as a measurable share of each call (D-018).
"""

from __future__ import annotations

from starlette.datastructures import MutableHeaders

EVERYWHERE = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}
DASHBOARD = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; font-src 'self'; object-src 'none'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'self'"),
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Embedder-Policy": "require-corp",
}
API = {"Cache-Control": "no-store"}


class SecurityHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        extra = dict(EVERYWHERE)
        if path.startswith("/dashboard"):
            extra.update(DASHBOARD)
        if path.startswith("/api/"):
            extra.update(API)

        async def with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in extra.items():
                    headers[name] = value
            await send(message)

        await self.app(scope, receive, with_headers)
