"""Evaluate the anomaly models on labelled test traffic (FR-16).

    python -m anomaly.evaluate --model anomaly/model/kalkan_anomaly.npz \\
        --val data/generated/anomaly/val.jsonl --test data/generated/anomaly/test.jsonl \\
        --incidents data/generated/anomaly/incidents.json --out docs/results/anomaly

Every event is scored online, in time order, by the same ``Scorer`` the gateway runs. Reported:

* event level: ROC AUC and average precision of each model and of the combination;
* alert level, the way an administrator meets them: an alert opens when an event's combined
  percentile reaches the threshold and stays open for that actor for ``COOLDOWN_S``; an incident
  counts as detected when one of its own events reaches the threshold; an alert that opens with
  no incident of that actor within 30 minutes is a false alert, counted per actor and working day;
* delay: seconds and calls from the first call of an incident to its first event over the threshold;
* what the existing rules (policy, approvals, rate limit) did with each incident, for comparison;
* the cost: microseconds per event, on this machine.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from .events import from_row, is_scored
from .model import Bundle
from .scorer import Scorer
from .simulate import SCENARIOS, read_jsonl

COOLDOWN_S = 600
NEAR_S = 1800
THRESHOLDS = (0.99, 0.995, 0.998, 0.999, 0.9995)
OPERATING = 0.998
HIGH_RISK = 0.9995  # both models at least this sure: suspend the agent until an administrator decides

TR = {"enumeration": "Kayıt kayıt tarama", "bulk_listing": "Toplu listeleme",
      "injection_followthrough": "Enjeksiyon sonrası eylem", "privilege_probing": "Yetki yoklama",
      "off_hours": "Mesai dışı oturum", "token_misuse": "Belirteç kötüye kullanımı", "burst": "Ani yük",
      "low_and_slow": "Yavaş ve az (zor)"}


def score_stream(bundle: Bundle, rows: list[dict]):
    scorer = Scorer(bundle)
    out = []
    started = time.perf_counter()
    for r in rows:
        if not is_scored(r):
            continue
        e = from_row(r)
        out.append((e, r.get("incident"), r, scorer.observe(e)))
    per_event_us = (time.perf_counter() - started) / max(len(out), 1) * 1e6
    return out, per_event_us


def working_actor_days(stream) -> int:
    days = {(e.actor, datetime.fromtimestamp(e.t).date()) for e, *_ in stream}
    return len(days)


def alerts(stream, threshold: float, key=lambda s: s.combined):
    """Alert episodes: (opening event, incident of that event) with the per-actor cooldown."""
    last: dict[str, float] = {}
    opened = []
    for e, inc, _, s in stream:
        if key(s) >= threshold:
            if e.actor not in last or e.t - last[e.actor] > COOLDOWN_S:
                opened.append((e, inc))
            last[e.actor] = e.t
    return opened


def evaluate(bundle: Bundle, val_rows, test_rows, incidents) -> dict:
    from sklearn.metrics import average_precision_score, roc_auc_score
    val, _ = score_stream(bundle, val_rows)
    test, us = score_stream(bundle, test_rows)
    y = np.array([1 if inc else 0 for _, inc, _, _ in test])
    models = {"forest": lambda s: s.p_forest, "window": lambda s: s.p_window,
              "sequence": lambda s: s.p_sequence, "combined": lambda s: s.combined}
    event_level = {}
    for name, f in models.items():
        v = [f(s) for *_, s in test]
        event_level[name] = {"roc_auc": round(float(roc_auc_score(y, v)), 4),
                             "avg_precision": round(float(average_precision_score(y, v)), 4)}

    by_id = {i["id"]: i for i in incidents}
    active: dict[str, list[float]] = {}
    for e, inc, _, _ in test:
        if inc:
            active.setdefault(e.actor, []).append(e.t)
    val_days, test_days = working_actor_days(val), working_actor_days(test)

    def at(threshold: float, key) -> dict:
        exceed: dict[str, tuple[float, int]] = {}
        calls_before: dict[str, int] = {}
        for e, inc, _, s in test:
            if not inc:
                continue
            calls_before[inc] = calls_before.get(inc, 0) + 1
            if key(s) >= threshold and inc not in exceed:
                exceed[inc] = (e.t, calls_before[inc])
        false_test = sum(1 for e, inc in alerts(test, threshold, key)
                         if not inc and not any(abs(e.t - t) < NEAR_S for t in active.get(e.actor, [])))
        false_val = len(alerts(val, threshold, key))
        per_kind = {}
        for kind in SCENARIOS:
            ids = [i for i in by_id if by_id[i]["kind"] == kind]
            hit = [i for i in ids if i in exceed]
            delays = [exceed[i][0] - by_id[i]["start"] for i in hit]
            calls = [exceed[i][1] for i in hit]
            per_kind[kind] = {"detected": len(hit), "incidents": len(ids),
                              "median_delay_s": round(float(np.median(delays)), 1) if delays else None,
                              "median_calls": float(np.median(calls)) if calls else None}
        return {"threshold": threshold, "detected": len(exceed), "incidents": len(by_id),
                "false_alerts_per_actor_day_val": round(false_val / val_days, 3),
                "false_alerts_per_actor_day_test": round(false_test / test_days, 3),
                "false_alerts_test": false_test, "per_kind": per_kind}

    sweep = {name: [at(t, f) for t in THRESHOLDS] for name, f in models.items() if name != "forest"}
    operating = at(OPERATING, models["combined"])

    # suspension: both models very sure
    def both(s):
        return min(s.p_window, s.p_sequence)
    suspend = at(HIGH_RISK, both)

    # what the gateway's rules alone did with each incident
    rules = {}
    for kind in SCENARIOS:
        rows = [r for _, inc, r, _ in test if inc and by_id[inc]["kind"] == kind]
        allowed = sum(1 for r in rows if r["decision"] in ("allow", "approved"))
        stopped = sum(1 for r in rows if r["decision"] in ("deny", "critical", "rejected"))
        rules[kind] = {"rows": len(rows), "allowed": allowed, "stopped_or_held": stopped,
                       "allowed_share": round(allowed / len(rows), 3) if rows else None}

    return {"model": bundle.meta, "test_events": len(test), "attack_events": int(y.sum()),
            "val_actor_days": val_days, "test_actor_days": test_days, "event_level": event_level,
            "operating": operating, "suspension": suspend, "sweep": sweep, "rules_alone": rules,
            "microseconds_per_event": round(us, 1), "_stream": test}


def figures(result: dict, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import precision_recall_curve, roc_curve

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False})
    c_if, c_seq, c_comb = "#d08c2f", "#3b6fb6", "#1f2a44"
    test = result["_stream"]
    y = np.array([1 if inc else 0 for _, inc, _, _ in test])
    series = [("Isolation Forest", lambda s: s.p_forest, c_if, ":"),
              ("Isolation Forest + aralık denetimi", lambda s: s.p_window, c_if, "-"),
              ("LSTM", lambda s: s.p_sequence, c_seq, "-"), ("Birleşik", lambda s: s.combined, c_comb, "-")]

    # 1. ROC and precision-recall
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for name, f, color, style in series:
        v = np.array([f(s) for *_, s in test])
        fpr, tpr, _ = roc_curve(y, v)
        p, r, _ = precision_recall_curve(y, v)
        lw = 2.4 if name == "Birleşik" else 1.6
        axes[0].plot(fpr, tpr, style, color=color, lw=lw, label=name)
        axes[1].plot(r, p, style, color=color, lw=lw, label=name)
    axes[0].plot([0, 1], [0, 1], color="#bbb", lw=0.8)
    axes[0].set(xlabel="Yanlış pozitif oranı", ylabel="Doğru pozitif oranı", title="ROC (olay düzeyi)")
    axes[1].set(xlabel="Duyarlılık", ylabel="Kesinlik", title="Kesinlik ve duyarlılık")
    axes[0].legend(frameon=False, fontsize=8.5, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "roc_pr.png", dpi=180)
    plt.close(fig)

    # 2. detection per scenario at the operating threshold, per model
    kinds = list(SCENARIOS)
    sweep = result["sweep"]
    idx = THRESHOLDS.index(OPERATING)
    fig, ax = plt.subplots(figsize=(10, 4.4))
    width = 0.26
    for j, (key, label, color) in enumerate([("window", "Isolation Forest + aralık", c_if),
                                             ("sequence", "LSTM", c_seq), ("combined", "Birleşik", c_comb)]):
        pk = sweep[key][idx]["per_kind"]
        vals = [pk[k]["detected"] / pk[k]["incidents"] for k in kinds]
        ax.bar(np.arange(len(kinds)) + (j - 1) * width, vals, width, color=color, label=label)
    ax.set_xticks(np.arange(len(kinds)), [TR[k] for k in kinds], rotation=20, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Yakalanan olay oranı")
    ax.set_title(f"Senaryo başına tespit (eşik %{OPERATING * 100:g})", pad=26)
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "detection_by_scenario.png", dpi=180)
    plt.close(fig)

    # 3. trade-off: false alerts per actor-day vs share of incidents detected
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for key, label, color in [("window", "Isolation Forest + aralık", c_if), ("sequence", "LSTM", c_seq),
                              ("combined", "Birleşik", c_comb)]:
        pts = sweep[key]
        xs = [p["false_alerts_per_actor_day_test"] for p in pts]
        ys = [p["detected"] / p["incidents"] for p in pts]
        ax.plot(xs, ys, "o-", color=color, label=label, lw=1.8, ms=4)
    op = result["operating"]
    ax.annotate(f"çalışma noktası\n%{OPERATING * 100:g}", (op["false_alerts_per_actor_day_test"],
                op["detected"] / op["incidents"]), textcoords="offset points", xytext=(12, -28), fontsize=8.5,
                arrowprops={"arrowstyle": "-", "color": "#888"})
    ax.set(xlabel="Yanlış alarm / aktör-gün (test)", ylabel="Yakalanan olay oranı",
           title="Eşik seçimi: alarm yükü ve tespit")
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "threshold_tradeoff.png", dpi=180)
    plt.close(fig)

    # 4. one incident as the administrator would see it: how rare each call looked, before and during it
    by_inc: dict[str, list] = {}
    for item in test:
        if item[1]:
            by_inc.setdefault(item[1], []).append(item)

    def busy_before(inc_id):
        first = by_inc[inc_id][0][0]
        return sum(1 for it in test if it[0].actor == first.actor and first.t - 3600 <= it[0].t < first.t)

    candidates = [i for i in sorted(by_inc) if i.startswith("injection_followthrough")]
    chosen = max(candidates, key=busy_before) if candidates else None
    if chosen:
        first = by_inc[chosen][0][0]
        t0 = first.t
        end = by_inc[chosen][-1][0].t
        around = [it for it in test if it[0].actor == first.actor and t0 - 3600 <= it[0].t <= end + 600]
        ts = np.array([(it[0].t - t0) / 60 for it in around])
        cap = 4000  # the calibration's resolution: rarer than 1 in 4,000 normal events shows as 4,000

        def rarity(p):
            return min(1 / max(1 - p, 1 / cap), cap)
        fig, ax = plt.subplots(figsize=(10, 3.8))
        ax.axvspan(0, (end - t0) / 60, color="#f4d8d2", lw=0, label="saldırı")
        ax.plot(ts, [rarity(it[3].p_window) for it in around], "o", ms=3.5, color=c_if,
                label="Isolation Forest + aralık")
        ax.plot(ts, [rarity(it[3].p_sequence) for it in around], "o", ms=3.5, color=c_seq, label="LSTM")
        ax.plot(ts, [rarity(it[3].combined) for it in around], "-", lw=1.6, color=c_comb, label="Birleşik")
        ax.axhline(rarity(OPERATING), color="#c0392b", lw=1, ls="--")
        ax.text(ts.min(), rarity(OPERATING) * 1.25, "alarm eşiği", color="#c0392b", fontsize=8.5)
        ax.set_yscale("log")
        ax.set_ylim(1, cap * 1.6)
        ax.set(xlabel="Saldırının başlangıcından dakika",
               ylabel="Ne kadar seyrek (1 / N normal olay)",
               title="Örnek: zehirli e-postadan sonra sipariş iptali ve kişi silme denemeleri")
        ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=4)
        fig.tight_layout()
        fig.savefig(out / "incident_timeline.png", dpi=180)
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default="anomaly/model/kalkan_anomaly.npz")
    parser.add_argument("--val", default="data/generated/anomaly/val.jsonl")
    parser.add_argument("--test", default="data/generated/anomaly/test.jsonl")
    parser.add_argument("--incidents", default="data/generated/anomaly/incidents.json")
    parser.add_argument("--out", default="docs/results/anomaly")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    bundle = Bundle.load(args.model)
    result = evaluate(bundle, read_jsonl(args.val), read_jsonl(args.test),
                      json.loads(Path(args.incidents).read_text(encoding="utf-8")))
    figures(result, out)
    stream = result.pop("_stream")
    (out / "results.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    op = result["operating"]
    print(f"{len(stream)} events; combined ROC AUC {result['event_level']['combined']['roc_auc']}; at "
          f"{OPERATING}: {op['detected']}/{op['incidents']} incidents, "
          f"{op['false_alerts_per_actor_day_test']} false alerts per actor-day; "
          f"{result['microseconds_per_event']} µs per event -> {out}")


if __name__ == "__main__":
    main()
