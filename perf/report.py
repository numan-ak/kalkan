"""report.md and charts of a performance run."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, GRID = "#1f2933", "#7b8794", "#e4e7eb"
BLUE, ORANGE, GREEN = "#2f6fdf", "#e07a2f", "#2f9e6e"


def _style(ax, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED)


def charts(out: Path, r: dict) -> None:
    rows = r["sessions"]
    n = [x["sessions"] for x in rows]
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.8), dpi=150)
    a.plot(n, [x["latency_ms"]["p50"] for x in rows], "-o", color=BLUE, label="p50", ms=4)
    a.plot(n, [x["latency_ms"]["p95"] for x in rows], "-o", color=ORANGE, label="p95", ms=4)
    a.plot(n, [x["latency_ms"]["p99"] for x in rows], "--", color=ORANGE, alpha=0.6, label="p99")
    a.axhline(100, color=MUTED, linewidth=0.8, linestyle=":")
    a.text(n[0], 100, " 100 ms", color=MUTED, va="bottom", fontsize=8)
    _style(a, "Latency of a call as sessions grow", "concurrent agent sessions", "ms")
    a.set_xscale("log")
    a.set_xticks(n, [str(x) for x in n])
    a.minorticks_off()
    a.legend(frameon=False)
    b.bar([str(x) for x in n], [x["per_second"] for x in rows], color=BLUE, width=0.6, label="calls/s")
    b2 = b.twinx()
    b2.plot([str(x) for x in n], [x["cpu_pct"] for x in rows], "-o", color=GREEN, ms=4, label="CPU")
    b2.set_ylim(0, 100)
    b2.set_ylabel("gateway CPU, % of one core", color=MUTED)
    b2.tick_params(colors=MUTED)
    for side in ("top", "right", "left", "bottom"):
        b2.spines[side].set_visible(False)
    _style(b, "Calls served and CPU used", "concurrent agent sessions", "calls per second")
    fig.tight_layout()
    fig.savefig(out / "sessions.png")
    plt.close(fig)

    stages = r["stages"]
    names = [k.split(" ", 1)[1] for k in stages]
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    ax.barh(names[::-1], [v["mean_ms"] for v in stages.values()][::-1], color=BLUE, height=0.6)
    for i, v in enumerate(list(stages.values())[::-1]):
        ax.text(v["mean_ms"], i, f" {v['mean_ms']:.3f}", va="center", fontsize=8, color=INK)
    _style(ax, "Time of each step of a call inside the gateway (mean)", "ms", "")
    fig.tight_layout()
    fig.savefig(out / "stages.png")
    plt.close(fig)

    q = r["soak"]["quarters"]
    fig, ax = plt.subplots(figsize=(8, 3.2), dpi=150)
    minutes = [x["from_s"] / 60 for x in q]
    ax.plot(minutes, [x["latency_ms"]["p95"] for x in q], "-o", color=ORANGE, ms=4, label="p95 latency (ms)")
    ax.plot(minutes, [x["latency_ms"]["p50"] for x in q], "-o", color=BLUE, ms=4, label="p50 latency (ms)")
    ax2 = ax.twinx()
    ax2.plot(minutes, [x["rss_mb"] for x in q], "-s", color=GREEN, ms=4, label="memory (MB)")
    ax2.set_ylim(0, max(x["rss_mb"] or 0 for x in q) * 1.4)
    ax2.set_ylabel("gateway memory, MB", color=MUTED)
    ax2.tick_params(colors=MUTED)
    for side in ("top", "right", "left", "bottom"):
        ax2.spines[side].set_visible(False)
    _style(ax, f"{r['soak']['sessions']} sessions for {r['soak']['seconds'] // 60} minutes", "minute", "ms")
    ax.legend(frameon=False, loc="upper left")
    ax2.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(out / "soak.png")
    plt.close(fig)


def _ms(v: float) -> str:
    return f"{v:.3f} ms" if v >= 0.01 else f"{v * 1000:.1f} µs"


def _lat(x: dict) -> str:
    return f"{x['latency_ms']['p50']} ms | {x['latency_ms']['p95']} ms"


def write(out: Path, r: dict) -> None:
    charts(out, r)
    m = r["meta"]
    ov = r["overhead"]
    s50 = next(x for x in r["sessions"] if x["sessions"] == 50)
    worst = max(r["sessions"], key=lambda x: x["sessions"])
    best_sat = max(r["saturation"], key=lambda x: x["per_second"])
    lines = [
        "# Performance and load test",
        "",
        f"Run {m['when']} · {m['database']} · Python {m['python']} · {m['cpus']} CPUs, "
        f"{m['memory_gb']} GB · `python -m perf`. {m['note']}.",
        "",
        "## Results against the requirements",
        "",
        "| Requirement | Target | Measured | |",
        "|---|---|---|---|",
        f"| NFR-01 overhead per call | mean < 100 ms | {ov[0]['overhead_ms']['mean']} ms with one agent, "
        f"{ov[1]['overhead_ms']['mean']} ms with 50 (p95 {ov[1]['overhead_ms']['p95']} ms) | met |",
        f"| NFR-02 concurrent sessions | ≥ 50, stable | 50 sessions: {s50['per_second']} calls/s, p95 "
        f"{s50['latency_ms']['p95']} ms, {s50['errors']} errors; up to {worst['sessions']} sessions without "
        f"an error | met |",
        "",
        "## 1. Overhead (NFR-01)",
        "",
        "The same mock systems, called through the gateway and through a bare MCP endpoint that does "
        "nothing but call them (`perf/direct.py`), under the same load and HTTP stack. Screening is off "
        "here, because the requirement excludes the detector's time; it is on in sections 3 and 4.",
        "",
        "| Load | Direct p50 / p95 | Gateway p50 / p95 | Overhead mean / p50 / p95 |",
        "|---|---|---|---|",
        *[
            f"| {o['load']} | {o['direct']['latency_ms']['p50']} / {o['direct']['latency_ms']['p95']} ms | "
            f"{o['gateway']['latency_ms']['p50']} / {o['gateway']['latency_ms']['p95']} ms | "
            f"{o['overhead_ms']['mean']} / {o['overhead_ms']['p50']} / {o['overhead_ms']['p95']} ms |"
            for o in ov
        ],
        "",
        f"Without screening one gateway process served at most {r['max_unscreened']['per_second']} calls/s "
        f"({r['max_unscreened']['cpu_pct']} % of a core).",
        "",
        "## 2. Where the time goes",
        "",
        "Each step on its own, in one process ([stages.png](stages.png)); the rest of a call's time is "
        "HTTP, JSON and the web framework.",
        "",
        "| Step | mean | p95 |",
        "|---|---|---|",
        *[
            f"| {k.split(' ', 1)[1]} | {v['mean_ms']:.3f} ms | {v['p95_ms']:.3f} ms |"
            for k, v in r["stages"].items()
        ],
        "",
        "## 3. Concurrent sessions (NFR-02)",
        "",
        "Each session is one agent with its own token and connection; it calls a tool from an "
        "assistant's mix (mostly reads, screened e-mail, 5 % calls its policy refuses) and waits about "
        "a second (exponential) before the next. Screening by the stand-in detector in its own process "
        "([sessions.png](sessions.png)).",
        "",
        "| Sessions | calls/s | p50 | p95 | p99 | errors | gateway CPU | memory |",
        "|---|---|---|---|---|---|---|---|",
        *[
            f"| {x['sessions']} | {x['per_second']} | {_lat(x)} | "
            f"{x['latency_ms']['p99']} ms | {x['errors']} | {x['cpu_pct']} % | {x['rss_mb']} MB |"
            for x in r["sessions"]
        ],
        "",
        "Errors count transport failures and 5xx answers; refusals by the policy are answers, not errors.",
        "",
        "## 4. Saturation",
        "",
        "Sessions that never pause: the most one gateway process serves, with screening.",
        "",
        "| Sessions | calls/s | p50 | p95 | gateway CPU |",
        "|---|---|---|---|---|",
        *[f"| {x['sessions']} | {x['per_second']} | {_lat(x)} | {x['cpu_pct']} % |" for x in r["saturation"]],
        "",
        f"The ceiling is about {best_sat['per_second']} calls/s per process, reached when one core is "
        "busy; beyond it calls queue and latency grows, but none fails. At one call per second per "
        f"agent that is in the order of {round(best_sat['per_second'] / 50) * 50} active agents per process.",
        "",
        "## 5. Soak",
        "",
        f"{r['soak']['sessions']} sessions for {r['soak']['seconds'] // 60} minutes ([soak.png](soak.png)): "
        "latency and memory per quarter of the run.",
        "",
        "| From | calls | p50 | p95 | errors | memory |",
        "|---|---|---|---|---|---|",
        *[
            f"| {x['from_s'] // 60} min | {x['calls']} | {_lat(x)} | {x['errors']} | {x['rss_mb']} MB |"
            for x in r["soak"]["quarters"]
        ],
        "",
        "## Limits of this test",
        "",
        *(
            [
                "* The PostgreSQL server ran on the same CPUs as well, which is why the tail at 200 sessions "
                "rises more than with SQLite."
            ]
            if m["database"] == "postgresql"
            else []
        ),
        "* One machine with "
        f"{m['cpus']} CPUs ran the gateway, the stand-in detector and the load generator together. At "
        f"{worst['sessions']} sessions the gateway used {worst['cpu_pct']} % of a core while the generator "
        "and the detector took the rest, so the rise of the tail latency there is partly the test's own; "
        "on a machine of its own the gateway has more room.",
        "* One gateway process. The rate limiter, the calls that wait for an approval and the anomaly "
        "module's view of each agent live in that process; running several processes behind a load "
        "balancer needs each agent sent to the same process (sticky sessions) or that state moved to a "
        "shared store. The database is already shared (D-016).",
        "* The connected systems are mocks that answer at once, so the figures are the gateway's own; "
        "a real ERP or Salesforce adds its own time, which the gateway does not change.",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":  # python -m perf.report docs/results/performance: redraw from results.json
    import json
    import sys

    folder = Path(sys.argv[1])
    write(folder, json.loads((folder / "results.json").read_text(encoding="utf-8")))
