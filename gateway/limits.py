"""Limits that keep one bad request or one failing system from taking the gateway down (D-017).

* :class:`BodyLimit` refuses a request body larger than ``GATEWAY_MAX_BODY_BYTES`` (default 1 MiB)
  with 413, before the body is read into memory: by its Content-Length when it sends one, and by
  counting the bytes as they arrive when it does not (chunked upload).
* :class:`Bulkheads` runs each connector's calls in a small pool of its own
  (``GATEWAY_CONNECTOR_WORKERS``, default 8) and gives up waiting after
  ``GATEWAY_CONNECTOR_TIMEOUT_S`` (default 15 s). A system that stops answering can then hold at
  most its own few threads: further calls to it are refused at once as ``connector_busy`` instead
  of queuing, and calls to every other system go on as usual (the bulkhead pattern).

Found by the penetration test (PA-03, DS-02, DS-03): before, a 20 MB body was read and parsed, and
48 calls to a hanging system made an unrelated ERP call wait seven seconds.
"""

from __future__ import annotations

import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from connectors.base import Connector

DEFAULT_MAX_BODY = 1024 * 1024
DEFAULT_TIMEOUT_S = 15.0
DEFAULT_WORKERS = 8


class _TooLarge(Exception):
    pass


class BodyLimit:
    """Pure ASGI middleware: the body never reaches the application when it is too large."""

    def __init__(self, app, max_bytes: int = DEFAULT_MAX_BODY):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None:
            try:
                too_big = int(length) > self.max_bytes
            except ValueError:
                return await _answer(send, 400, "invalid_content_length")
            if too_big:
                return await _answer(send, 413, "body_too_large")

        received = 0
        started = False

        async def counted():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _TooLarge
            return message

        async def tracked(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counted, tracked)
        except _TooLarge:
            if not started:
                await _answer(send, 413, "body_too_large")


async def _answer(send, status: int, error: str) -> None:
    body = json.dumps({"error": error}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode()), (b"connection", b"close")]})
    await send({"type": "http.response.body", "body": body})


class ConnectorTimeout(Exception):
    """The system did not answer within the timeout."""


class ConnectorBusy(Exception):
    """Every slot of the system is taken by calls that have not ended (it is probably hanging)."""


class Bulkheads:
    def __init__(self, timeout_s: float = DEFAULT_TIMEOUT_S, workers: int = DEFAULT_WORKERS):
        self.timeout_s = timeout_s
        self.workers = workers
        self._pools: dict[str, tuple[ThreadPoolExecutor, threading.BoundedSemaphore]] = {}
        self._lock = threading.Lock()

    def _pool(self, prefix: str) -> tuple[ThreadPoolExecutor, threading.BoundedSemaphore]:
        with self._lock:
            if prefix not in self._pools:
                self._pools[prefix] = (
                    ThreadPoolExecutor(self.workers, thread_name_prefix=f"connector-{prefix}"),
                    threading.BoundedSemaphore(self.workers))
            return self._pools[prefix]

    def call(self, connector: Connector, tool: str, arguments: dict) -> dict:
        executor, slots = self._pool(connector.prefix)
        if not slots.acquire(blocking=False):
            raise ConnectorBusy(connector.prefix)
        try:
            future = executor.submit(connector.call, tool, arguments)
        except BaseException:
            slots.release()
            raise
        # the slot is free again only when the call has really ended, not when we stop waiting:
        # a hanging system keeps its threads, and is refused at once when all are taken
        future.add_done_callback(lambda _: slots.release())
        try:
            return future.result(timeout=self.timeout_s)
        except FutureTimeout:
            raise ConnectorTimeout(connector.prefix) from None

    def busy(self) -> dict[str, int]:
        """Calls in progress per connector (for the health check)."""
        with self._lock:
            return {p: self.workers - s._value for p, (_, s) in self._pools.items()}  # noqa: SLF001


def body_limit_from_env() -> int:
    return int(os.environ.get("GATEWAY_MAX_BODY_BYTES", DEFAULT_MAX_BODY))


def bulkheads_from_env() -> Bulkheads:
    return Bulkheads(float(os.environ.get("GATEWAY_CONNECTOR_TIMEOUT_S", DEFAULT_TIMEOUT_S)),
                     int(os.environ.get("GATEWAY_CONNECTOR_WORKERS", DEFAULT_WORKERS)))
