"""The stand-in detection service in a process of its own: python -m perf.detector

The real detector is a separate service (Gözcü); running the stand-in inside the gateway's process
would make the two share one CPU and the measurement would charge the detector's work to the
gateway. Prints READY <url> and serves until stdin closes.
"""

import sys

from pentest.harness import Detector, Server, free_port


def main() -> None:
    server = Server(Detector().app, free_port()).start()
    print(f"READY http://127.0.0.1:{server.port}", flush=True)
    try:
        sys.stdin.read()
    finally:
        server.stop()


if __name__ == "__main__":
    main()
