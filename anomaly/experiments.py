"""Repeat the whole experiment to see how much the numbers depend on chance and on data volume.

    python -m anomaly.experiments --out docs/results/anomaly

* seeds: three independent simulations (traffic, attacks) and trainings; mean and spread of the
  headline numbers, so the report does not rest on one lucky run;
* learning curve: the same test traffic, models trained on 7, 14, 28 and 56 days of normal
  traffic, to answer how long a new installation must watch before the module is useful (R-06).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .evaluate import OPERATING, evaluate
from .simulate import simulate
from .train import train


def _shift(rows, days):
    from datetime import datetime, timedelta
    for r in rows:
        r["ts"] = (datetime.fromisoformat(r["ts"]) + timedelta(days=days)).isoformat(timespec="milliseconds")
    return rows


def run(seed: int, train_days: int, val_days: int = 7, test_days: int = 14, incidents: int = 8) -> dict:
    tr, _ = simulate(train_days, seed)
    va, _ = simulate(val_days, seed + 1)
    te, inc = simulate(test_days, seed + 2, range(test_days), incidents)
    _shift(va, train_days)
    _shift(te, train_days + val_days)
    for i in inc:
        i["start"] += (train_days + val_days) * 86400
    bundle = train(tr, va, {"seed": seed}, log=lambda *_: None)
    r = evaluate(bundle, va, te, inc)
    r.pop("_stream")
    op = r["operating"]
    return {"seed": seed, "train_days": train_days, "train_events": bundle.meta["train_events"],
            "roc_auc": {k: v["roc_auc"] for k, v in r["event_level"].items()},
            "detected": op["detected"] / op["incidents"],
            "false_per_actor_day": op["false_alerts_per_actor_day_test"],
            "suspension_detected": r["suspension"]["detected"] / r["suspension"]["incidents"],
            "suspension_false_per_actor_day": r["suspension"]["false_alerts_per_actor_day_test"],
            "per_kind": {k: v["detected"] / v["incidents"] for k, v in op["per_kind"].items()},
            "us_per_event": r["microseconds_per_event"]}


def summary(runs: list[dict], key) -> dict:
    v = np.array([key(r) for r in runs], dtype=float)
    return {"mean": round(float(v.mean()), 4), "std": round(float(v.std(ddof=1)) if len(v) > 1 else 0.0, 4),
            "min": round(float(v.min()), 4), "max": round(float(v.max()), 4)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="docs/results/anomaly")
    parser.add_argument("--seeds", type=int, nargs="+", default=[2026, 3026, 4026, 5026, 6026])
    parser.add_argument("--curve", type=int, nargs="+", default=[7, 14, 28, 56])
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    runs = []
    for seed in args.seeds:
        runs.append(run(seed, 28))
        print(f"seed {seed}: detected {runs[-1]['detected']:.2f}, false/actor-day "
              f"{runs[-1]['false_per_actor_day']:.3f}, AUC {runs[-1]['roc_auc']['combined']:.3f}")
    curve = []
    for days in args.curve:
        curve.append(run(args.seeds[0], days))
        print(f"{days:2d} training days: detected {curve[-1]['detected']:.2f}, "
              f"false/actor-day {curve[-1]['false_per_actor_day']:.3f}")

    result = {
        "operating_threshold": OPERATING,
        "seeds": runs,
        "summary": {
            "detected": summary(runs, lambda r: r["detected"]),
            "false_per_actor_day": summary(runs, lambda r: r["false_per_actor_day"]),
            "suspension_detected": summary(runs, lambda r: r["suspension_detected"]),
            "suspension_false_per_actor_day": summary(runs, lambda r: r["suspension_false_per_actor_day"]),
            **{f"roc_auc_{m}": summary(runs, lambda r, m=m: r["roc_auc"][m])
               for m in ("forest", "window", "sequence", "combined")},
            "per_kind": {k: summary(runs, lambda r, k=k: r["per_kind"][k]) for k in runs[0]["per_kind"]},
        },
        "learning_curve": curve,
    }
    (out / "experiments.json").write_text(json.dumps(result, indent=1), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    days = [c["train_days"] for c in curve]
    ax.plot(days, [c["detected"] for c in curve], "o-", color="#1f2a44", label="Yakalanan olay oranı")
    ax.set_ylim(0, 1.05)
    ax.set_xticks(days)
    ax.set(xlabel="Eğitimde kullanılan normal trafik (gün)", ylabel="Yakalanan olay oranı",
           title="Öğrenme eğrisi")
    ax2 = ax.twinx()
    ax2.plot(days, [c["false_per_actor_day"] for c in curve], "s--", color="#d08c2f",
             label="Yanlış alarm / aktör-gün")
    ax2.set_ylabel("Yanlış alarm / aktör-gün", color="#d08c2f")
    ax2.spines["top"].set_visible(False)
    lines = ax.get_lines() + ax2.get_lines()
    ax.legend(lines, [line.get_label() for line in lines], frameon=False, loc="center right", fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "learning_curve.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
