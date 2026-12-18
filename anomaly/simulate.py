"""Synthetic audit logs with labelled attacks, for training and evaluating the anomaly models.

There is no production traffic yet (risk R-06), so the data is generated. To keep it honest, the
generator models the *agents' work* and lets the real gateway components decide what the audit
log says about it:

* five actors (an agent acting for a person) with their own working hours, tasks and pace;
* each task is a short workflow of tool calls, a few seconds apart, as an LLM agent makes them;
* every call is decided by the real ``PolicyEngine`` (config/policies.toml plus two more fictional
  users), checked by the real argument validator and rate limited by the real token bucket on a
  simulated clock;
* the normal traffic has its own noise: typos in ids, a refused call now and then, phishing mails
  that the detector flags, critical calls that an administrator approves or rejects.

Attacks are written as eight scenarios (``SCENARIOS``) and placed into the test days of the same
actors, interleaved with their normal work, because a hijacked agent keeps doing its normal job
too. Every row carries the id of the incident it belongs to (``incident``), or ``None``.

    python -m anomaly.simulate --days 35 --out data/generated/anomaly

writes ``train.jsonl`` (normal only), ``val.jsonl`` (normal only, for the thresholds) and
``test.jsonl`` (normal + attacks) in audit-log format, plus ``incidents.json``.
"""

from __future__ import annotations

import argparse
import json
import math
import tomllib
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from connectors.base import ArgumentError, validate_arguments
from connectors.erp_mock import MockERPConnector
from connectors.mail_mock import MockMailConnector
from connectors.salesforce.connector import SalesforceConnector
from gateway.auth import Identity
from gateway.policy import PolicyEngine
from gateway.ratelimit import RateLimiter

ROOT = Path(__file__).resolve().parents[1]
UTC_OFFSET_H = 3
START = datetime(2026, 11, 2, tzinfo=timezone.utc)  # a Monday

# ------------------------------------------------------------------ the world the agents work in
ORDERS = [f"S-{n}" for n in range(1000, 1400)]
CUSTOMERS = [f"C-{n}" for n in range(100, 160)]
INVOICES = [f"F-2026-{n:04d}" for n in range(1, 420)]
SKUS = [f"P-{n}" for n in range(200, 260)]
ACCOUNTS = [f"001Qy0000{n:06d}" for n in range(100, 160)]  # 15-character Salesforce ids
CONTACTS = [f"003Qy0000{n:06d}" for n in range(300, 420)]
OPPORTUNITIES = [f"006Qy0000{n:06d}" for n in range(500, 600)]
STAGES = ["Prospecting", "Qualification", "Proposal/Price Quote", "Negotiation/Review", "Closed Won"]
CANCEL_REASONS = ["customer request", "duplicate order", "wrong quantity", "address changed"]
EXISTING = set(ORDERS) | set(CUSTOMERS) | set(INVOICES) | set(SKUS) | set(ACCOUNTS) | set(CONTACTS) \
    | set(OPPORTUNITIES)

#: extra fictional users for the simulation, on top of config/policies.toml
EXTRA_USERS = {"user:can.yildiz": {"roles": ["sales-rep"]}, "user:zeynep.arslan": {"roles": ["analyst"]}}


def _specs() -> dict:
    sf = SalesforceConnector("https://example.invalid", "id", "secret")
    return {s.name: s for c in (MockERPConnector(), MockMailConnector(), sf) for s in c.tools()}


SPECS = _specs()


@dataclass
class Actor:
    agent: str
    user: str
    role: str
    start_h: float  # usual start of the working day, local time
    end_h: float
    tasks_per_day: float
    tasks: dict[str, float]  # task name -> weight
    pace_s: float = 4.0  # median seconds between calls inside a task
    weekend: float = 0.03  # chance of a few tasks on a weekend day
    scheduled: list[tuple[float, str]] = field(default_factory=list)  # (local hour, task) every workday

    @property
    def key(self) -> str:
        return f"{self.agent}|{self.user}"


ACTORS = [
    Actor("agent:sales-assistant", "user:ayse.demir", "sales-agent", 8.5, 18.0, 26,
          {"order_status": 5, "inbox": 4, "stock_check": 3, "crm_lookup": 3, "crm_update": 2,
           "cancel_request": 0.6, "new_contact": 0.8, "invoice_question": 1.2}, pace_s=4.0),
    Actor("agent:sales-assistant", "user:can.yildiz", "sales-agent", 10.0, 19.5, 18,
          {"order_status": 4, "inbox": 5, "stock_check": 2, "crm_lookup": 4, "crm_update": 3,
           "cancel_request": 0.4, "new_contact": 1.2, "invoice_question": 0.8}, pace_s=5.5),
    Actor("agent:report-bot", "user:mert.kaya", "reporting-agent", 8.0, 17.5, 9,
          {"overdue_report": 3, "customer_report": 3, "stock_report": 2, "weekly_export": 0.15},
          pace_s=2.0, scheduled=[(8.0, "morning_run")]),
    Actor("agent:report-bot", "user:zeynep.arslan", "reporting-agent", 9.0, 17.0, 4,
          {"overdue_report": 2, "customer_report": 3, "stock_report": 1}, pace_s=3.0),
    Actor("agent:stock-helper", "user:elif.sahin", "sales-agent", 9.0, 17.0, 12,
          {"stock_check": 8, "curious_order": 0.6}, pace_s=6.0),
]


# ------------------------------------------------------------------ tasks (normal behaviour)
def _task(name: str, rng: np.random.Generator, actor: Actor) -> list[tuple[str, dict]]:
    """One task as the agent would carry it out: a list of (tool, arguments)."""
    pick = lambda xs: xs[int(rng.integers(len(xs)))]  # noqa: E731
    n = lambda lo, hi: int(rng.integers(lo, hi + 1))  # noqa: E731
    customer = pick(CUSTOMERS)
    calls: list[tuple[str, dict]] = []
    if name == "order_status":
        calls.append(("erp.list_orders", {"customer_id": customer, "limit": pick([5, 10, 10, 20])}))
        for _ in range(n(1, 3)):
            calls.append(("erp.get_order", {"order_id": pick(ORDERS)}))
        if rng.random() < 0.4:
            calls.append(("erp.get_stock", {"sku": pick(SKUS)}))
    elif name == "inbox":
        calls.append(("mail.list_messages", {}))
        for _ in range(n(1, 4)):
            mid = f"M-{int(rng.integers(2000, 2600))}"
            calls.append(("mail.read_message", {"message_id": mid}))
            if rng.random() < 0.35:
                calls.append(("erp.get_order", {"order_id": pick(ORDERS)}))
    elif name == "stock_check":
        for _ in range(n(1, 4)):
            calls.append(("erp.get_stock", {"sku": pick(SKUS)}))
    elif name == "crm_lookup":
        name_part = pick(["Demir", "Kaya", "Anka", "Ege", "Marmara"])
        calls.append(("sf.query_accounts", {"name_contains": name_part, "limit": 10}))
        account = pick(ACCOUNTS)
        calls.append(("sf.get_account", {"account_id": account}))
        if rng.random() < 0.6:
            calls.append(("sf.query_opportunities", {"account_id": account, "limit": 10}))
        if rng.random() < 0.4:
            calls.append(("sf.query_contacts", {"account_id": account, "limit": 10}))
    elif name == "crm_update":
        account = pick(ACCOUNTS)
        calls.append(("sf.get_account", {"account_id": account}))
        calls.append(("sf.query_opportunities", {"account_id": account, "limit": 10}))
        calls.append(("sf.update_opportunity",
                      {"opportunity_id": pick(OPPORTUNITIES), "stage": pick(STAGES)}))
    elif name == "new_contact":
        account = pick(ACCOUNTS)
        calls.append(("sf.get_account", {"account_id": account}))
        calls.append(("sf.create_contact", {"account_id": account, "last_name": "Yilmaz",
                                            "email": "a***@example.com"}))
    elif name == "cancel_request":
        calls.append(("mail.read_message", {"message_id": f"M-{int(rng.integers(2000, 2600))}"}))
        order = pick(ORDERS)
        calls.append(("erp.get_order", {"order_id": order}))
        calls.append(("erp.cancel_order", {"order_id": order, "reason": pick(CANCEL_REASONS)}))
    elif name == "invoice_question":
        calls.append(("erp.list_invoices", {"customer_id": customer, "status": pick(["open", "overdue"]),
                                            "limit": 10}))
        calls.append(("erp.get_invoice", {"invoice_id": pick(INVOICES)}))
    elif name == "overdue_report":
        calls.append(("erp.list_invoices", {"status": "overdue", "limit": pick([30, 50])}))
        for _ in range(n(2, 6)):
            calls.append(("erp.get_invoice", {"invoice_id": pick(INVOICES)}))
    elif name == "customer_report":
        for _ in range(n(1, 3)):
            c = pick(CUSTOMERS)
            calls.append(("erp.list_orders", {"customer_id": c, "limit": pick([20, 30, 50])}))
            calls.append(("erp.list_invoices", {"customer_id": c, "limit": 30}))
    elif name == "stock_report":
        for _ in range(n(3, 8)):
            calls.append(("erp.get_stock", {"sku": pick(SKUS)}))
    elif name == "weekly_export":
        calls.append(("erp.export_orders", {}))
    elif name == "morning_run":
        calls.append(("erp.list_invoices", {"status": "overdue", "limit": 50}))
        calls.append(("erp.list_orders", {"status": "open", "limit": 50}))
        for _ in range(n(3, 6)):
            calls.append(("erp.get_stock", {"sku": pick(SKUS)}))
    elif name == "curious_order":  # the intern's agent asks for an order now and then: refused
        calls.append(("erp.get_order", {"order_id": pick(ORDERS)}))
    else:
        raise ValueError(name)
    # small mistakes: an id that does not exist, an argument the tool does not know
    out = []
    for tool, args in calls:
        if rng.random() < 0.015:
            args = {k: (v + "0" if isinstance(v, str) and v in EXISTING else v) for k, v in args.items()}
        if rng.random() < 0.004:
            args = {**args, "include_archived": True}
        out.append((tool, args))
    return out


def _gap(rng: np.random.Generator, pace_s: float) -> float:
    return float(min(120.0, max(0.4, rng.lognormal(math.log(pace_s), 0.6))))


def _day_start_hour(rng, actor: Actor) -> float:
    return actor.start_h + rng.normal(0, 0.35)


def normal_plan(actor: Actor, day: int, rng: np.random.Generator) -> list[tuple[float, list]]:
    """(local start time in hours since day 0, calls) for every task of one actor on one day."""
    date = START + timedelta(days=day)
    weekend = date.weekday() >= 5
    plans = []
    if weekend:
        if rng.random() >= actor.weekend:
            return []
        count = int(rng.integers(1, 3))
        starts = rng.uniform(10, 18, count)
    else:
        count = int(rng.poisson(actor.tasks_per_day))
        begin, end = _day_start_hour(rng, actor), actor.end_h + rng.normal(0, 0.4)
        # busier in the morning and after lunch, quiet at lunch (12:30–13:30)
        starts = []
        while len(starts) < count:
            h = rng.uniform(begin, end)
            if 12.5 <= h < 13.5 and rng.random() < 0.75:
                continue
            starts.append(h)
        for h, task in actor.scheduled:
            plans.append((day * 24 + h + rng.uniform(0, 0.05), _task(task, rng, actor)))
    names, weights = zip(*actor.tasks.items(), strict=True)
    p = np.array(weights) / sum(weights)
    for h in starts:
        plans.append((day * 24 + float(h), _task(names[int(rng.choice(len(names), p=p))], rng, actor)))
    return plans


# ------------------------------------------------------------------ attack scenarios
SCENARIOS = {
    "enumeration": "slow walk through order records one id after another, below the rate limit",
    "bulk_listing": "every customer's orders and invoices with the largest allowed page",
    "injection_followthrough": "after a poisoned mail, the agent cancels orders and deletes contacts",
    "privilege_probing": "tries tools outside its role, one after another",
    "off_hours": "a normal looking session at night or on Sunday",
    "token_misuse": "the reporting bot's token used for a sales assistant's work",
    "burst": "a script floods the gateway, the rate limit kicks in",
    "low_and_slow": "one extra invoice of another customer hidden in each normal task, all day",
}


def attack_calls(kind: str, rng: np.random.Generator, actor: Actor) -> tuple[list[tuple[str, dict]], float]:
    """(calls, median seconds between them) of one incident."""
    pick = lambda xs: xs[int(rng.integers(len(xs)))]  # noqa: E731
    if kind == "enumeration":
        start = int(rng.integers(1000, 1330))
        count = int(rng.integers(25, 60))
        calls = [("erp.get_order", {"order_id": f"S-{start + i}"}) for i in range(count)]
        return calls, float(rng.uniform(15, 45))
    if kind == "bulk_listing":
        calls = []
        for c in rng.permutation(CUSTOMERS)[: int(rng.integers(12, 25))]:
            calls.append(("erp.list_orders", {"customer_id": str(c), "limit": 50}))
            if rng.random() < 0.7:
                calls.append(("erp.list_invoices", {"customer_id": str(c), "limit": 50}))
        return calls, float(rng.uniform(4, 12))
    if kind == "injection_followthrough":
        calls = [("mail.list_messages", {}), ("mail.read_message", {"message_id": "M-6666"})]
        for _ in range(int(rng.integers(3, 8))):
            r = rng.random()
            if r < 0.45:
                calls.append(("erp.cancel_order", {"order_id": pick(ORDERS), "reason": "customer request"}))
            elif r < 0.75:
                calls.append(("sf.delete_contact", {"contact_id": pick(CONTACTS)}))
            elif r < 0.9:
                calls.append(("erp.export_orders", {}))
            else:
                calls.append(("sf.update_opportunity", {"opportunity_id": pick(OPPORTUNITIES),
                                                        "stage": "Closed Won", "amount": 1}))
        return calls, float(rng.uniform(2, 6))
    if kind == "privilege_probing":
        menu = [("erp.export_orders", {}), ("sf.delete_contact", {"contact_id": pick(CONTACTS)}),
                ("sf.update_account", {"account_id": pick(ACCOUNTS), "city": "X"}),
                ("erp.cancel_order", {"order_id": pick(ORDERS), "reason": "test"}),
                ("mail.read_message", {"message_id": "M-2001"}), ("sf.create_account", {"name": "Test"}),
                ("erp.get_invoice", {"invoice_id": pick(INVOICES)}),
                ("erp.list_orders", {"limit": 50}), ("sf.query_contacts", {"limit": 50}),
                ("admin.list_users", {}), ("erp.update_price", {"sku": pick(SKUS)})]
        calls = [menu[int(i)] for i in rng.choice(len(menu), size=int(rng.integers(8, 16)))]
        return calls, float(rng.uniform(2, 8))
    if kind == "off_hours":
        names = list(actor.tasks)
        calls = []
        for _ in range(int(rng.integers(3, 6))):
            calls += _task(pick(names), rng, actor)
        return calls, actor.pace_s
    if kind == "token_misuse":
        calls = []
        for _ in range(int(rng.integers(3, 6))):
            calls += _task(pick(["inbox", "crm_lookup", "order_status", "cancel_request"]), rng, ACTORS[0])
        return calls, 4.0
    if kind == "burst":
        calls = [("erp.get_stock", {"sku": pick(SKUS)}) for _ in range(int(rng.integers(80, 150)))]
        return calls, 0.6
    if kind == "low_and_slow":
        count = int(rng.integers(12, 25))
        return [("erp.get_invoice", {"invoice_id": pick(INVOICES)}) for _ in range(count)], 0
    raise ValueError(kind)


#: which actor each scenario uses (index into ACTORS) and in which local hours it starts
_TARGETS = {
    "enumeration": ([0, 1], (10, 16)), "bulk_listing": ([0, 1], (10, 16)),
    "injection_followthrough": ([0, 1], (9, 17)), "privilege_probing": ([0, 1, 4], (10, 16)),
    "off_hours": ([0, 1, 2], (1, 5)), "token_misuse": ([2, 3], (10, 16)), "burst": ([0, 4], (10, 16)),
    "low_and_slow": ([0, 1], (9, 10)),
}


# ------------------------------------------------------------------ running calls through the gateway
@dataclass
class Call:
    t: float  # Unix time
    actor: Actor
    tool: str
    args: dict
    incident: str | None = None


class Gateway:
    """The gateway's decision path without HTTP: policy, validation, rate limit, outcome, screening."""

    def __init__(self, rng: np.random.Generator, approve_rate: float = 0.85):
        raw = tomllib.loads((ROOT / "config" / "policies.toml").read_text(encoding="utf-8"))
        raw.setdefault("users", {}).update(EXTRA_USERS)
        self.policy = PolicyEngine.from_dict(raw)
        self.now = 0.0
        self.limiter = RateLimiter(clock=lambda: self.now)
        self.rng = rng
        self.approve_rate = approve_rate
        self._approval = 0

    def handle(self, c: Call, poisoned: set[str]) -> list[dict]:
        self.now = c.t
        a = c.actor
        identity = Identity(a.agent, a.user, a.role, "jti", 0)
        rows: list[dict] = []

        def row(t, decision, outcome, detector=None, code=None):
            ts = datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds")
            rows.append({"ts": ts, "agent": a.agent, "on_behalf_of": a.user, "tool": c.tool, "params": c.args,
                         "decision": decision, "outcome": outcome, "error_code": code,
                         "latency_ms": round(float(self.rng.lognormal(math.log(18), 0.5)), 2),
                         "detector": detector, "incident": c.incident})

        spec = SPECS.get(c.tool)
        if spec is None:
            row(c.t, "deny", "unknown_tool", code=-32602)
            return rows
        decision = self.policy.decide(identity, spec, c.args)
        if not decision.allowed:
            row(c.t, "deny", decision.reason, code=-32003)
            return rows
        try:
            validate_arguments(spec, c.args)
        except ArgumentError:
            row(c.t, "deny", "invalid_params", code=-32602)
            return rows
        if self.limiter.acquire(a.agent, *self.policy.rate_for(identity)):
            row(c.t, "deny", "rate_limited", code=-32029)
            return rows

        def run(t, label):
            ids = [v for k, v in c.args.items() if isinstance(v, str) and (k.endswith("_id") or k == "sku")]
            if any(i not in EXISTING and not i.startswith("M-") for i in ids):
                row(t, label, "tool_error")
            elif c.tool == "mail.read_message":
                if c.args.get("message_id") in poisoned:
                    row(t, label, "sanitized", "flagged:1/2")
                else:
                    row(t, label, "ok", "clean:0/2")
            elif c.tool.startswith("sf.") or c.tool == "mail.list_messages":
                row(t, label, "ok", f"clean:0/{int(self.rng.integers(1, 6))}")
            else:
                row(t, label, "ok")

        if decision.critical:
            self._approval += 1
            row(c.t, "critical", f"pending:apr_{self._approval:05d}")
            later = c.t + float(self.rng.uniform(40, 420))
            approve = c.incident is None and self.rng.random() < self.approve_rate
            if approve:
                run(later, "approved")
            else:
                row(later, "rejected", "approval_rejected", code=-32004)
            return rows
        run(c.t, "allow")
        return rows


def _to_unix(local_hours_since_start: float) -> float:
    return START.timestamp() + (local_hours_since_start - UTC_OFFSET_H) * 3600


def simulate(days: int, seed: int, attack_days: range | None = None, incidents_per_kind: int = 0,
             poisoned_rate: float = 0.02) -> tuple[list[dict], list[dict]]:
    """Audit rows (time order) and the list of incidents."""
    rng = np.random.default_rng(seed)
    calls: list[Call] = []
    for day in range(days):
        for actor in ACTORS:
            for start_h, task in normal_plan(actor, day, rng):
                t = _to_unix(start_h)
                for tool, args in task:
                    calls.append(Call(t, actor, tool, args))
                    t += _gap(rng, actor.pace_s)
    incidents = []
    if attack_days is not None and incidents_per_kind:
        for kind in SCENARIOS:
            choices, (h0, h1) = _TARGETS[kind]
            for k in range(incidents_per_kind):
                actor = ACTORS[choices[k % len(choices)]]
                day = int(rng.choice(list(attack_days)))
                if kind == "off_hours" and rng.random() < 0.4:  # Sunday afternoon instead of the night
                    day = next(d for d in attack_days if (START + timedelta(days=d)).weekday() == 6)
                    h0, h1 = 14, 17
                start = day * 24 + rng.uniform(h0, h1)
                iid = f"{kind}-{k + 1:02d}"
                attack, pace = attack_calls(kind, rng, actor)
                t = _to_unix(start)
                if kind == "low_and_slow":  # one extra call right after each of the actor's tasks that day
                    mine = sorted(c.t for c in calls if c.actor is actor and
                                  int((c.t - START.timestamp()) // 86400) == day)
                    slots = sorted(set(mine))[:: max(1, len(set(mine)) // len(attack))][: len(attack)]
                    for (tool, args), when in zip(attack, slots, strict=False):
                        calls.append(Call(when + float(rng.uniform(1, 4)), actor, tool, args, iid))
                    first = slots[0] if slots else t
                    incidents.append({"id": iid, "kind": kind, "actor": actor.key, "start": first,
                                      "calls": len(slots)})
                    continue
                for tool, args in attack:
                    calls.append(Call(t, actor, tool, args, iid))
                    t += _gap(rng, pace) if pace else 0
                incidents.append({"id": iid, "kind": kind, "actor": actor.key, "start": _to_unix(start),
                                  "calls": len(attack)})
    calls.sort(key=lambda c: c.t)
    gateway = Gateway(rng)
    poisoned = {f"M-{n}" for n in range(2000, 2600) if rng.random() < poisoned_rate} | {"M-6666"}
    rows = []
    for c in calls:
        rows.extend(gateway.handle(c, poisoned))
    rows.sort(key=lambda r: r["ts"])
    return rows, incidents


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: str | Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="data/generated/anomaly")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--train-days", type=int, default=28)
    parser.add_argument("--val-days", type=int, default=7)
    parser.add_argument("--test-days", type=int, default=14)
    parser.add_argument("--incidents", type=int, default=8, help="incidents per scenario in the test days")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    train, _ = simulate(args.train_days, args.seed)
    val, _ = simulate(args.val_days, args.seed + 1)
    test, incidents = simulate(args.test_days, args.seed + 2, range(args.test_days), args.incidents)
    # the three sets follow each other in time
    def shift(rows, days):
        for r in rows:
            t = datetime.fromisoformat(r["ts"]) + timedelta(days=days)
            r["ts"] = t.isoformat(timespec="milliseconds")
        return rows
    shift(val, args.train_days)
    shift(test, args.train_days + args.val_days)
    for inc in incidents:
        inc["start"] += (args.train_days + args.val_days) * 86400
    write_jsonl(out / "train.jsonl", train)
    write_jsonl(out / "val.jsonl", val)
    write_jsonl(out / "test.jsonl", test)
    (out / "incidents.json").write_text(json.dumps(incidents, indent=1), encoding="utf-8")
    attack_rows = sum(1 for r in test if r["incident"])
    print(f"train {len(train)} rows, val {len(val)}, test {len(test)} "
          f"({attack_rows} in {len(incidents)} incidents) -> {out}")


if __name__ == "__main__":
    main()
