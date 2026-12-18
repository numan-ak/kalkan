"""Summarise the online usability study (web/study): python scripts/usability_report.py

Reads the sessions from the sheet's CSV export (docs/usability/responses.csv, its last column holds
each session as JSON) and from downloaded session files (docs/usability/sessions/*.json, for
participants whose sending failed). Leaves out repeated codes, test rows, sessions that fail the
attention item and sessions under five minutes. Writes docs/usability/report.md and results.json.
The raw answers are not committed (.gitignore): they hold free text.
"""

import csv
import json
import statistics
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "docs" / "usability"
TASKS = {
    "G1": "Read the overview",
    "G2": "Decide on an approval",
    "G3": "Find an injection alert",
    "G4": "Investigate and lift a suspension",
    "G5": "Change a permission",
    "G6": "Restore the previous policy",
}
MIN_SECONDS = 300


def sus(answers: list[int]) -> float:
    """Odd items are positive (score - 1), even items negative (5 - score); the sum times 2.5."""
    return 2.5 * sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))


def load() -> tuple[list[dict], dict]:
    sessions, notes = [], {}
    csv.field_size_limit(sys.maxsize)
    sheet = DIR / "responses.csv"
    if sheet.is_file():
        for row in csv.DictReader(sheet.open(encoding="utf-8")):
            try:
                s = json.loads(row["json"])
            except (KeyError, json.JSONDecodeError):
                continue
            notes[s.get("participant")] = (row.get("note") or "").strip().lower()
            sessions.append(s)
    for f in sorted((DIR / "sessions").glob("*.json")) if (DIR / "sessions").is_dir() else []:
        sessions.append(json.loads(f.read_text(encoding="utf-8")))
    return sessions, notes


def keep(sessions: list[dict], notes: dict) -> tuple[list[dict], dict]:
    out, dropped, seen = (
        [],
        {"duplicate": 0, "test": 0, "attention": 0, "too_fast": 0, "unfinished": 0},
        set(),
    )
    for s in sessions:
        p = s.get("participant")
        if p in seen:
            dropped["duplicate"] += 1
        elif notes.get(p, "") in ("test", "duplicate"):
            dropped["test" if notes[p] == "test" else "duplicate"] += 1
        elif len(s.get("tasks", [])) < len(TASKS) or s.get("sus_score") is None:
            dropped["unfinished"] += 1
        elif not (s.get("attention") or {}).get("passed"):
            dropped["attention"] += 1
        elif (s.get("total_seconds") or 0) < MIN_SECONDS:
            dropped["too_fast"] += 1
        else:
            out.append(s)
        seen.add(p)
    return out, dropped


def summarise(sessions: list[dict]) -> dict:
    tasks = {}
    for tid in TASKS:
        rs = [t for s in sessions for t in s["tasks"] if t["id"] == tid]
        tasks[tid] = {
            "n": len(rs),
            "correct": sum(t["correct"] for t in rs),
            "gave_up": sum(t["status"] == "gave_up" for t in rs),
            "said_done_but_wrong": sum(t["status"] == "done" and not t["correct"] for t in rs),
            "median_seconds": statistics.median([t["seconds"] for t in rs]) if rs else None,
            "mean_seq": round(statistics.mean([t["seq"] for t in rs]), 2) if rs else None,
            "median_pages": statistics.median([len({p for _, p in t["pages"]}) for t in rs]) if rs else None,
        }
    scores = [s["sus_score"] for s in sessions]
    mean = lambda xs: round(statistics.mean(xs), 2) if xs else None  # noqa: E731
    sd = lambda xs: round(statistics.stdev(xs), 2) if len(xs) > 1 else None  # noqa: E731
    return {
        "participants": len(sessions),
        "tasks": tasks,
        "sus": {
            "mean": mean(scores),
            "sd": sd(scores),
            "min": min(scores, default=None),
            "max": max(scores, default=None),
        },
        "ueq": {k: mean([s["ueq_scores"][k] for s in sessions]) for k in ("pragmatic", "hedonic", "overall")},
        "trust": {
            "mean": mean([s["trust_score"] for s in sessions]),
            "sd": sd([s["trust_score"] for s in sessions]),
        },
        "enough_info": {
            k: sum((s.get("open") or {}).get("enough_info") == k for s in sessions)
            for k in ("Evet", "Kısmen", "Hayır")
        },
        "roles": {
            r: sum(s["profile"].get("role") == r for s in sessions)
            for r in sorted({s["profile"].get("role") for s in sessions})
        },
    }


def write(summary: dict, dropped: dict, sessions: list[dict]) -> str:
    S, T = summary, summary["tasks"]
    lines = [
        "# Usability test: results",
        "",
        f"{S['participants']} participants kept; left out: "
        + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in dropped.items())
        + ".",
        "",
        "Roles: " + ", ".join(f"{r} ({n})" for r, n in S["roles"].items()) + ".",
        "",
        "| Task | Done right | Gave up | Said done, was not | Median time (s) | Median pages | SEQ 1 to 7 |",
        "|---|---|---|---|---|---|---|",
    ]
    for tid, name in TASKS.items():
        x = T[tid]
        lines.append(
            f"| {tid} {name} | {x['correct']}/{x['n']} | {x['gave_up']} | {x['said_done_but_wrong']} | "
            f"{x['median_seconds']} | {x['median_pages']} | {x['mean_seq']} |"
        )
    lines += [
        "",
        f"SUS: mean **{S['sus']['mean']}** (sd {S['sus']['sd']}, "
        f"range {S['sus']['min']} to {S['sus']['max']}); 68 is the usual average.",
        f"UEQ-S (-3 to +3): pragmatic {S['ueq']['pragmatic']}, hedonic {S['ueq']['hedonic']}, "
        f"overall {S['ueq']['overall']}.",
        f"Trust (1 to 7): {S['trust']['mean']} (sd {S['trust']['sd']}).",
        "Enough information to decide on an approval: "
        + ", ".join(f"{k} {v}" for k, v in S["enough_info"].items())
        + ".",
        "",
        "## Open answers",
        "",
    ]
    for s in sessions:
        o = s.get("open") or {}
        for key, label in (("hardest", "hardest"), ("change", "would change"), ("liked", "liked")):
            if o.get(key):
                lines.append(f"- {s['participant']} ({s['profile'].get('role')}), {label}: {o[key]!r}")
    return "\n".join(lines) + "\n"


def main() -> None:
    sessions, notes = load()
    kept, dropped = keep(sessions, notes)
    summary = summarise(kept)
    (DIR / "results.json").write_text(
        json.dumps({"dropped": dropped, **summary}, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    text = write(summary, dropped, kept)
    (DIR / "report.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
