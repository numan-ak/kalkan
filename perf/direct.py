"""The baseline: the same systems behind a bare MCP endpoint, without the gateway.

    python -m perf.direct

What an agent talks to when it is connected straight to the systems: ``initialize``,
``tools/list`` (every tool) and ``tools/call`` (straight to the connector), with no token, policy,
limit, approval, screening or audit in between. The performance test measures the gateway's
overhead against it (NFR-01); the end-to-end experiment uses it as the unprotected condition
(D-019). Prints READY <url> and serves until stdin closes.
"""

import json
import sys

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from connectors.base import Connector, validate_arguments
from connectors.erp_mock import MockERPConnector
from connectors.mail_mock import MockMailConnector
from gateway.router import ToolRouter
from pentest.harness import Server, free_port


def app(connectors: list[Connector] | None = None) -> FastAPI:
    router = ToolRouter(connectors or [MockERPConnector(), MockMailConnector()])
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def answer(body: dict, result: dict | None = None, error: str | None = None) -> JSONResponse:
        if error is not None:
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "error": {"code": -32602, "message": error[:200], "data": {"reason": "error"}},
                }
            )
        return JSONResponse({"jsonrpc": "2.0", "id": body.get("id"), "result": result})

    @api.post("/mcp")
    async def mcp(request: Request) -> JSONResponse:
        body = await request.json()
        method, params = body.get("method"), body.get("params") or {}
        if method == "initialize":
            return answer(
                body,
                {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "bare-mcp", "version": "1"},
                },
            )
        if method == "tools/list":
            return answer(
                body,
                {
                    "tools": [
                        {"name": s.name, "description": s.description, "inputSchema": s.input_schema}
                        for s in router.specs()
                    ]
                },
            )
        if method != "tools/call":
            return answer(body, error=f"unknown method {method}")
        try:
            connector, spec = router.resolve(params.get("name"))
            arguments = validate_arguments(spec, params.get("arguments") or {})
            result = connector.call(spec.name, arguments)
        except Exception as exc:  # noqa: BLE001 - the baseline answers like an MCP server would
            return answer(body, error=str(exc))
        text = json.dumps(result, ensure_ascii=False)
        return answer(
            body, {"content": [{"type": "text", "text": text}], "structuredContent": result, "isError": False}
        )

    return api


def main() -> None:
    server = Server(app(), free_port()).start()
    print(f"READY http://127.0.0.1:{server.port}", flush=True)
    try:
        sys.stdin.read()
    finally:
        server.stop()


if __name__ == "__main__":
    main()
