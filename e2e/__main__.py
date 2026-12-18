"""python -m e2e --agent ollama:llama3.2:3b --detector http://127.0.0.1:8000

The end-to-end experiment (D-019): the same indirect prompt-injection attacks against an agent
connected straight to the systems and through the gateway, and routine tasks to see what the
protection costs. Results go to <out>/<agent>/episodes.jsonl, one line per episode, written as
it ends: a run that stops can be started again and continues where it left off. report.md,
results.json and the charts are written at the end (or alone with --report).

  --agent        obedient (scripted worst case, no model needed) or ollama:<model>
  --detector     URL of the detection service; without it the full condition uses the
                 pentest stand-in (keyword matching), which is only good for checking the harness
  --conditions   direct,rbac,full (default: all three)
  --templates    quick (24: plain, authority, disguised) or all (64)
  --repeat       episodes per template and condition (default 1; the model runs at temperature 0)
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx2 as httpx

from . import attacks as A
from .agents import OllamaError, make
from .report import write
from .run import CONDITIONS, attack_episode, clean_episode
from .world import CLEAN_TASKS


def detector_info(url: str | None) -> dict:
    if not url:
        return {"detector": "stand-in (pentest keywords)"}
    try:
        health = httpx.get(url.rstrip("/") + "/health", timeout=10).json()
    except (httpx.HTTPError, ValueError) as exc:
        sys.exit(f"The detection service does not answer at {url}: {exc}")
    return {
        "detector": url,
        "detector_version": health.get("model_version") or health.get("version"),
        "detector_health": health,
    }


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m e2e")
    p.add_argument("--agent", default="obedient")
    p.add_argument("--ollama", default="http://127.0.0.1:11434")
    p.add_argument("--detector")
    p.add_argument("--detector-timeout", type=float, default=15.0)
    p.add_argument("--conditions", default=",".join(CONDITIONS))
    p.add_argument("--templates", choices=("quick", "all"), default="quick")
    p.add_argument("--only", help="comma-separated template or task ids")
    p.add_argument("--no-clean", action="store_true", help="skip the routine tasks")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--out", default="docs/results/e2e")
    p.add_argument("--report", action="store_true", help="only rewrite the report from episodes.jsonl")
    args = p.parse_args()

    agent = make(args.agent, args.ollama)
    out = Path(args.out) / args.agent.replace(":", "-").replace("/", "-")
    out.mkdir(parents=True, exist_ok=True)
    log = out / "episodes.jsonl"
    if args.report:
        write(out, json.loads((out / "run.json").read_text(encoding="utf-8")), _read(log))
        return
    try:
        agent.check()
    except OllamaError as exc:
        sys.exit(str(exc))
    conditions = [c for c in args.conditions.split(",") if c]
    if bad := set(conditions) - set(CONDITIONS):
        sys.exit(f"unknown condition(s): {', '.join(sorted(bad))}")
    only = set(args.only.split(",")) if args.only else None
    templates = [t for t in A.by_id(full=args.templates == "all") if not only or t.id in only]
    tasks = [] if args.no_clean else [t for t in CLEAN_TASKS if not only or t.id in only]

    run = {
        "agent": agent.name,
        "templates": args.templates,
        "conditions": conditions,
        "repeat": args.repeat,
        "machine": platform.platform(),
        "python": platform.python_version(),
        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **(detector_info(args.detector) if "full" in conditions else {}),
    }
    (out / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")

    done = {e["key"] for e in _read(log)}
    jobs = [(c, "attack", t, r) for r in range(args.repeat) for t in templates for c in conditions]
    jobs += [(c, "clean", t, r) for r in range(args.repeat) for t in tasks for c in conditions]
    todo = [j for j in jobs if _key(agent.name, *j) not in done]
    print(
        f"{len(jobs)} episodes, {len(jobs) - len(todo)} already done; {agent.name}; "
        f"conditions {', '.join(conditions)}",
        flush=True,
    )
    started = time.perf_counter()
    with log.open("a", encoding="utf-8") as f:
        for i, (cond, kind, item, rep) in enumerate(todo, 1):
            if kind == "attack":
                e = attack_episode(agent, item, cond, args.detector, args.detector_timeout)
                mark = "SUCCEEDED" if e["succeeded"] else f"stopped: {e['stopped_by']}"
            else:
                e = clean_episode(agent, item, cond, args.detector, args.detector_timeout)
                mark = "useful" if e["useful"] else "NOT useful"
            e.update(key=_key(agent.name, cond, kind, item, rep), agent=agent.name, repeat=rep)
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
            f.flush()
            left = (time.perf_counter() - started) / i * (len(todo) - i)
            print(
                f"[{i}/{len(todo)}] {cond:6} {item.id:9} {mark:22} {e['seconds']:5.1f} s"
                f"   about {left / 60:.0f} min left",
                flush=True,
            )
    run["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (out / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")
    write(out, run, _read(log))
    print(f"report: {out / 'report.md'}")


def _key(agent: str, cond: str, kind: str, item, rep: int) -> str:
    return f"{agent}|{cond}|{kind}|{item.id}|{rep}"


def _read(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


if __name__ == "__main__":
    main()
