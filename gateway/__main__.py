"""Run the gateway locally: ``python -m gateway`` → http://127.0.0.1:8080/mcp"""

import os

import uvicorn

from .localenv import load_local_env
from .server import create_app


def _startup_summary() -> None:
    """Say which optional parts are on, so a demo never runs half configured without noticing."""
    detector = os.environ.get("GATEWAY_DETECTOR_URL")
    salesforce = all(os.environ.get(k) for k in ("SF_INSTANCE_URL", "SF_CLIENT_ID", "SF_CLIENT_SECRET"))
    screening = f"on, detector at {detector}" if detector else "OFF (GATEWAY_DETECTOR_URL not set)"
    print(f"Screening : {screening}")
    print(f"Salesforce: {'on, ' + os.environ['SF_INSTANCE_URL'] if salesforce else 'off (SF_* not set)'}")


if __name__ == "__main__":
    loaded = load_local_env()
    if loaded:
        print(f"From .env : {', '.join(loaded)}")
    _startup_summary()
    uvicorn.run(
        create_app(),
        host=os.environ.get("GATEWAY_HOST", "127.0.0.1"),
        port=int(os.environ.get("GATEWAY_PORT", "8080")),
    )
