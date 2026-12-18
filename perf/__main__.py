"""python -m perf [--database-url postgresql://…] [--quick] [--out docs/results/performance]

1. Stages: each step of the pipeline in this process (perf.stages).
2. Sessions: the gateway in a process of its own (perf.server), and 1, 10, 25, 50, 100 and 200
   agent sessions that think about a second between calls (NFR-02).
3. Saturation: sessions that never pause, to find the most calls per second one gateway process
   serves.
4. Soak: 50 sessions for longer, to see whether latency or memory drift.

The gateway's CPU and memory are sampled every half second. Writes results.json, report.md and
charts.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

from .load import phase
from .report import write
from .stages import run as stages

ROOT = Path(__file__).resolve().parents[1]


class Sampler:
    """CPU (% of one core) and memory of the gateway process, every half second."""

    def __init__(self, pid: int):
        self.proc = psutil.Process(pid)
        self.samples: list[tuple[float, float, float]] = []
        self._stop = threading.Event()
        self.proc.cpu_percent(None)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        while not self._stop.wait(0.5):
            try:
                self.samples.append(
                    (time.perf_counter(), self.proc.cpu_percent(None), self.proc.memory_info().rss / 2**20)
                )
            except psutil.Error:
                return

    def window(self, start: float, end: float) -> dict:
        inside = [s for s in self.samples if start <= s[0] <= end]
        if not inside:
            return {"cpu_pct": None, "rss_mb": None}
        return {
            "cpu_pct": round(statistics.fmean(s[1] for s in inside), 1),
            "rss_mb": round(max(s[2] for s in inside), 1),
        }

    def stop(self) -> None:
        self._stop.set()


def pct(values: list[float], q: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * q))] if values else float("nan")


def summarise(calls, start: float, end: float, warmup: float) -> dict:
    measured = [c for c in calls if c.start >= start + warmup]
    seconds = end - (start + warmup)
    lat = [c.latency * 1000 for c in measured]
    out = {
        "calls": len(measured),
        "per_second": round(len(measured) / seconds, 1) if seconds > 0 else None,
        "errors": sum(1 for c in measured if c.outcome.startswith(("transport", "http_5"))),
        "outcomes": {},
        "latency_ms": {
            "mean": round(statistics.fmean(lat), 2) if lat else None,
            "p50": round(pct(lat, 0.50), 2),
            "p95": round(pct(lat, 0.95), 2),
            "p99": round(pct(lat, 0.99), 2),
            "max": round(max(lat), 2) if lat else None,
        },
        "by_kind": {},
    }
    for c in measured:
        out["outcomes"][c.outcome] = out["outcomes"].get(c.outcome, 0) + 1
    for kind in ("plain", "screened", "denied"):
        k = [c.latency * 1000 for c in measured if c.kind == kind]
        if k:
            out["by_kind"][kind] = {
                "calls": len(k),
                "p50": round(pct(k, 0.5), 2),
                "p95": round(pct(k, 0.95), 2),
            }
    return out


class Proc:
    """A server of the test in its own process; ``url`` once it printed READY."""

    def __init__(self, module: str, *args: str):
        self.p = subprocess.Popen(
            [sys.executable, "-m", module, *args],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
        line = self.p.stdout.readline().strip()
        if not line.startswith("READY "):
            self.p.kill()
            raise RuntimeError(f"{module} did not start: {line!r}")
        self.url = line.split(" ", 1)[1]
        self.pid = self.p.pid

    def stop(self) -> None:
        self.p.stdin.close()
        self.p.wait(timeout=30)


def measure(
    url: str, tokens, sessions: int, seconds: float, think_s: float, warmup: float, sampler: "Sampler | None"
) -> dict:
    calls, start, end = asyncio.run(phase(url, tokens, sessions, seconds, think_s=think_s))
    row = {"sessions": sessions, **summarise(calls, start, end, warmup)}
    if sampler is not None:
        row.update(sampler.window(start + warmup, end))
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--quick", action="store_true", help="short phases, no report (a smoke test)")
    parser.add_argument("--out", default="docs/results/performance")
    args = parser.parse_args()
    q = args.quick
    seconds, warmup = (6, 1) if q else (40, 5)

    results: dict = {
        "meta": {
            "when": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "database": "postgresql" if args.database_url else "sqlite",
            "python": platform.python_version(),
            "cpus": os.cpu_count(),
            "cpu_model": platform.processor() or platform.machine(),
            "memory_gb": round(psutil.virtual_memory().total / 2**30, 1),
            "note": "gateway: one uvicorn process; load generator: another process on the same machine",
        }
    }
    print("stages …", flush=True)
    results["stages"] = stages(args.database_url)
    db = args.database_url or "-"

    with tempfile.TemporaryDirectory(prefix="perf-") as tmp:
        tokens_path = str(Path(tmp) / "tokens.json")

        # 1. NFR-01: the gateway's own overhead, against a bare MCP endpoint, without screening
        results["overhead"] = []
        direct = Proc("perf.direct")
        bare = Proc("perf.server", tokens_path, db, "off")
        tokens = json.loads(Path(tokens_path).read_text())
        try:
            for label, sessions, think in (
                ("1 session, back to back", 1, 0.0),
                ("50 sessions, 1 s apart", 50, 1.0),
            ):
                rows = {}
                for name, proc in (("direct", direct), ("gateway", bare)):
                    rows[name] = measure(proc.url, tokens, sessions, seconds / 2, think, warmup, None)
                over = {
                    k: round(rows["gateway"]["latency_ms"][k] - rows["direct"]["latency_ms"][k], 2)
                    for k in ("mean", "p50", "p95")
                }
                results["overhead"].append(
                    {"load": label, "direct": rows["direct"], "gateway": rows["gateway"], "overhead_ms": over}
                )
                print(f"overhead, {label}: mean {over['mean']} ms, p95 {over['p95']} ms", flush=True)
            sampler = Sampler(bare.pid)
            sat = measure(bare.url, tokens, 16, seconds / 2, 0.0, warmup, sampler)
            sampler.stop()
            results["max_unscreened"] = sat
            print(f"most calls/s without screening: {sat['per_second']} (cpu {sat['cpu_pct']}%)", flush=True)
        finally:
            direct.stop()
            bare.stop()

        # 2. NFR-02 and the rest: with screening by a detector in its own process
        detector = Proc("perf.detector")
        gw = Proc("perf.server", tokens_path, db, detector.url)
        tokens = json.loads(Path(tokens_path).read_text())
        sampler = Sampler(gw.pid)
        try:
            results["sessions"] = []
            for n in [1, 10, 50] if q else [1, 10, 25, 50, 100, 200]:
                row = measure(gw.url, tokens, n, seconds, 1.0, warmup, sampler)
                results["sessions"].append(row)
                print(
                    f"sessions {n:4}: {row['per_second']:7} calls/s  p50 {row['latency_ms']['p50']:6} ms  "
                    f"p95 {row['latency_ms']['p95']:7} ms  errors {row['errors']}  cpu {row['cpu_pct']}%",
                    flush=True,
                )
            results["saturation"] = []
            for n in [4, 16] if q else [1, 4, 16, 50]:
                row = measure(gw.url, tokens, n, seconds / 2, 0.0, warmup, sampler)
                results["saturation"].append(row)
                print(
                    f"closed loop {n:3}: {row['per_second']:7} calls/s  p50 {row['latency_ms']['p50']:6} ms  "
                    f"p95 {row['latency_ms']['p95']:7} ms  cpu {row['cpu_pct']}%",
                    flush=True,
                )
            soak_s = 20 if q else 240
            calls, start, end = asyncio.run(phase(gw.url, tokens, 50, soak_s, think_s=1.0))
            quarters = []
            step = soak_s / 4
            for i in range(4):
                a, b = start + i * step, start + (i + 1) * step
                part = [c for c in calls if a <= c.start < b]
                quarters.append(
                    {"from_s": round(i * step), **summarise(part, a, b, 0), **sampler.window(a, b)}
                )
            results["soak"] = {"sessions": 50, "seconds": soak_s, "quarters": quarters}
            print("soak:", [(m["latency_ms"]["p95"], m["rss_mb"]) for m in quarters], flush=True)
        finally:
            sampler.stop()
            gw.stop()
            detector.stop()

    if not q:
        out = ROOT / args.out if not Path(args.out).is_absolute() else Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
        write(out, results)
        print(f"written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
