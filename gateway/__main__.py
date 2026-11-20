"""Run the gateway locally: ``python -m gateway`` → http://127.0.0.1:8080/mcp"""

import os

import uvicorn

from .server import create_app

if __name__ == "__main__":
    uvicorn.run(
        create_app(),
        host=os.environ.get("GATEWAY_HOST", "127.0.0.1"),
        port=int(os.environ.get("GATEWAY_PORT", "8080")),
    )
