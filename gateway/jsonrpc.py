"""JSON-RPC 2.0 messages and the gateway's error codes.

Standard codes come from the JSON-RPC 2.0 specification. The gateway's own codes sit in the
range the specification leaves to applications (-32000 to -32099) and are listed in
docs/analysis/api_design.md, section 1.4.
"""

from typing import Any

# JSON-RPC 2.0 standard errors
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

# Gateway errors (api_design.md §1.4)
UNAUTHENTICATED = -32001
FORBIDDEN = -32003
APPROVAL_FAILED = -32004
RATE_LIMITED = -32029
UPSTREAM_ERROR = -32050


class JsonRpcError(Exception):
    """An error that is sent back to the agent as a JSON-RPC error object.

    `message` is short and never contains internal detail (FR-04); `reason` is a stable,
    machine-readable word the agent can act on.
    """

    def __init__(self, code: int, message: str, reason: str | None = None,
                 http_status: int = 200, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.reason = reason
        self.http_status = http_status  # 429 for rate limits, 200 for other JSON-RPC errors
        self.headers = headers or {}


def result(request_id: Any, payload: dict) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": payload}


def error(request_id: Any, code: int, message: str, reason: str | None = None) -> dict:
    body: dict[str, Any] = {"code": code, "message": message}
    if reason:
        body["data"] = {"reason": reason}
    return {"jsonrpc": "2.0", "id": request_id, "error": body}
