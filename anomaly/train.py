"""Train both anomaly models on normal traffic and save them as one bundle (FR-14, FR-16, UC-09).

    python -m anomaly.train --train data/generated/anomaly/train.jsonl \\
                            --val data/generated/anomaly/val.jsonl --out anomaly/model/kalkan_anomaly.npz
    python -m anomaly.train --audit-db gateway_audit.db --since 2026-11-01 --until 2026-12-01 ...

Only normal traffic is used: the models learn what each actor usually does, and anything far from
it is scored as unusual. The validation period (also normal) sets the percentiles that make the
two scores comparable and the alert threshold meaningful ("one alert in so many normal windows").

Needs scikit-learn and PyTorch (``requirements-train.txt``); the gateway only loads the result.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .events import Event, from_row, is_scored
from .features import FEATURES, SESSION_GAP_S, matrix, profiles_of
from .model import (BOS, N_CONT, PAD, SPECIALS, UNK, Bundle, Calibration, Forest, LSTMWeights, Sequence,
                    continuous)
from .scorer import Scorer

DEFAULTS = {"trees": 200, "max_samples": 256, "embedding": 24, "actor_embedding": 8, "hidden": 64,
            "unknown_actor_rate": 0.1, "epochs": 40, "lr": 3e-3,
            "batch": 32, "chunk": 120, "min_count": 2, "seed": 7}


def load_rows(path: str | None = None, audit_db: str | None = None, since: str | None = None,
              until: str | None = None) -> list[dict]:
    if path:
        from .simulate import read_jsonl
        rows = read_jsonl(path)
    else:
        db = sqlite3.connect(audit_db)
        db.row_factory = sqlite3.Row
        sql, args = "SELECT * FROM audit_logs WHERE 1=1", []
        if since:
            sql, args = sql + " AND ts >= ?", [*args, since]
        if until:
            sql, args = sql + " AND ts < ?", [*args, until]
        rows = [dict(r) for r in db.execute(sql + " ORDER BY id", args)]
    return sorted(rows, key=lambda r: r["ts"])


def to_events(rows: list[dict]) -> list[Event]:
    return [from_row(r) for r in rows if is_scored(r)]


def sessions(events: list[Event]) -> list[list[Event]]:
    """Per actor, split where the actor paused for more than SESSION_GAP_S."""
    by_actor: dict[str, list[list[Event]]] = {}
    for e in events:
        runs = by_actor.setdefault(e.actor, [])
        if not runs or e.t - runs[-1][-1].t > SESSION_GAP_S:
            runs.append([])
        runs[-1].append(e)
    return [s for runs in by_actor.values() for s in runs]


def vocabulary(events: list[Event], min_count: int) -> list[str]:
    counts: dict[str, int] = {}
    for e in events:
        counts[e.key] = counts.get(e.key, 0) + 1
    return [*SPECIALS, *sorted(k for k, c in counts.items() if c >= min_count)]


def _encode(session: list[Event], index: dict[str, int]):
    """Inputs (symbols, time features) and targets of one session, BOS first."""
    syms, conts, targets = [BOS], [np.zeros(N_CONT, np.float32)], []
    prev = None
    for e in session:
        s = index.get(e.key, UNK)
        targets.append(s)
        syms.append(s)
        conts.append(continuous(e, None if prev is None else e.t - prev))
        prev = e.t
    return syms[:-1], conts[:-1], targets


def train_forest(X: np.ndarray, cfg: dict):
    from sklearn.ensemble import IsolationForest
    model = IsolationForest(n_estimators=cfg["trees"], max_samples=min(cfg["max_samples"], len(X)),
                            random_state=cfg["seed"], n_jobs=1).fit(X)
    return model, Forest.from_sklearn(model)


def train_lstm(train: list[list[Event]], val: list[list[Event]], vocab: list[str], actors: list[str],
               cfg: dict, log=print):
    import torch
    from torch import nn

    torch.manual_seed(cfg["seed"])
    index = {k: i for i, k in enumerate(vocab)}
    actor_index = {a: i for i, a in enumerate(actors)}

    def chunks(sess):
        out = []
        for s in sess:
            syms, conts, tgts = _encode(s, index)
            a = actor_index.get(s[0].actor, 0)
            for i in range(0, len(tgts), cfg["chunk"]):
                out.append((syms[i:i + cfg["chunk"]], conts[i:i + cfg["chunk"]], tgts[i:i + cfg["chunk"]], a))
        return out

    def batch(items, hide=0.0):
        n = max(len(t) for _, _, t, _ in items)
        S = torch.full((len(items), n), PAD, dtype=torch.long)
        C = torch.zeros((len(items), n, N_CONT))
        T = torch.full((len(items), n), PAD, dtype=torch.long)
        # some sessions are shown as an unknown actor, so a new user still gets sensible predictions
        A = torch.tensor([0 if rng.random() < hide else a for *_, a in items], dtype=torch.long)
        for j, (s, c, t, _) in enumerate(items):
            S[j, : len(s)] = torch.tensor(s)
            C[j, : len(c)] = torch.tensor(np.stack(c))
            T[j, : len(t)] = torch.tensor(t)
        return S, C, T, A

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.emb = nn.Embedding(len(vocab), cfg["embedding"], padding_idx=PAD)
            self.actor_emb = nn.Embedding(len(actors), cfg["actor_embedding"])
            self.lstm = nn.LSTM(cfg["embedding"] + cfg["actor_embedding"] + N_CONT, cfg["hidden"],
                                batch_first=True)
            self.out = nn.Linear(cfg["hidden"], len(vocab))
            self.drop = nn.Dropout(0.1)

        def forward(self, s, a, c):
            who = self.actor_emb(a)[:, None, :].expand(-1, s.shape[1], -1)
            x = torch.cat([self.drop(self.emb(s)), who, c], dim=-1)
            h, _ = self.lstm(x)
            return self.out(h)

    rng = np.random.default_rng(cfg["seed"])
    tr, va = chunks(train), chunks(val)
    net = Net()
    opt = torch.optim.Adam(net.parameters(), lr=cfg["lr"])
    loss_fn = nn.CrossEntropyLoss(ignore_index=PAD)
    best, best_state, patience = float("inf"), None, 0
    for epoch in range(cfg["epochs"]):
        net.train()
        order = rng.permutation(len(tr))
        total = 0.0
        for i in range(0, len(order), cfg["batch"]):
            S, C, T, A = batch([tr[k] for k in order[i:i + cfg["batch"]]], cfg["unknown_actor_rate"])
            opt.zero_grad()
            loss = loss_fn(net(S, A, C).reshape(-1, len(vocab)), T.reshape(-1))
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            total += loss.item() * len(S)
        net.eval()
        with torch.no_grad():
            S, C, T, A = batch(va)
            v = loss_fn(net(S, A, C).reshape(-1, len(vocab)), T.reshape(-1)).item()
        log(f"  epoch {epoch + 1:2d}  train {total / len(tr):.3f}  val {v:.3f}")
        if v < best - 1e-3:
            best, patience = v, 0
            best_state = {k: t.detach().clone() for k, t in net.state_dict().items()}
        else:
            patience += 1
            if patience >= 5:
                break
    net.load_state_dict(best_state)
    sd = {k: t.numpy() for k, t in net.state_dict().items()}
    weights = LSTMWeights(sd["emb.weight"], sd["actor_emb.weight"], sd["lstm.weight_ih_l0"],
                          sd["lstm.weight_hh_l0"], sd["lstm.bias_ih_l0"] + sd["lstm.bias_hh_l0"],
                          sd["out.weight"], sd["out.bias"])
    return net, Sequence(weights, vocab, actors), best


def train(train_rows: list[dict], val_rows: list[dict], cfg: dict | None = None, log=print) -> Bundle:
    cfg = {**DEFAULTS, **(cfg or {})}
    started = time.time()
    tr_events, va_events = to_events(train_rows), to_events(val_rows)
    profiles = profiles_of(tr_events)
    X, _ = matrix(tr_events, profiles)
    log(f"forest: {len(X)} windows x {X.shape[1]} features")
    _, forest = train_forest(X, cfg)
    vocab = vocabulary(tr_events, cfg["min_count"])
    log(f"sequence model: {len(vocab) - len(SPECIALS)} symbols, {len(sessions(tr_events))} sessions")
    actors = ["<unknown>", *sorted(profiles)]
    _, sequence, val_loss = train_lstm(sessions(tr_events), sessions(va_events), vocab, actors, cfg, log)

    # percentiles on the normal validation period, scored exactly as the gateway will score
    bundle = Bundle(forest, sequence, Calibration(np.array([0.0, 1.0])), Calibration(np.array([0.0, 1.0])),
                    {k: sorted(v) for k, v in profiles.items()},
                    {"feature_range": {n: [float(X[:, i].min()), float(X[:, i].max())]
                                       for i, n in enumerate(FEATURES)}})
    scorer = Scorer(bundle)
    scores = [scorer.observe(e) for e in va_events]
    bundle.cal_if = Calibration.fit(np.array([s.forest for s in scores]))
    bundle.cal_seq = Calibration.fit(np.array([s.sequence for s in scores]))
    bundle.meta = {
        "version": 1,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "train_period": [train_rows[0]["ts"], train_rows[-1]["ts"]],
        "val_period": [val_rows[0]["ts"], val_rows[-1]["ts"]],
        "train_events": len(tr_events), "val_events": len(va_events), "actors": len(profiles),
        "features": list(FEATURES),
        "feature_normal": {n: [float(X[:, i].mean()), float(X[:, i].std())] for i, n in enumerate(FEATURES)},
        "feature_range": {n: [float(X[:, i].min()), float(X[:, i].max())] for i, n in enumerate(FEATURES)},
        "sequence_val_loss": round(val_loss, 4),
        "config": cfg, "seconds": round(time.time() - started, 1),
    }
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", help="JSON lines in audit-log format (anomaly.simulate)")
    parser.add_argument("--val")
    parser.add_argument("--audit-db", help="train from the gateway's audit database instead")
    parser.add_argument("--since")
    parser.add_argument("--split", help="ISO time: rows before it train, after it validate")
    parser.add_argument("--until")
    parser.add_argument("--out", default="anomaly/model/kalkan_anomaly.npz")
    parser.add_argument("--epochs", type=int, default=DEFAULTS["epochs"])
    args = parser.parse_args()
    if args.audit_db:
        rows = load_rows(audit_db=args.audit_db, since=args.since, until=args.until)
        tr = [r for r in rows if r["ts"] < args.split]
        va = [r for r in rows if r["ts"] >= args.split]
    else:
        tr, va = load_rows(args.train), load_rows(args.val)
    bundle = train(tr, va, {"epochs": args.epochs})
    bundle.save(args.out)
    size = Path(args.out).stat().st_size / 1024
    print(f"saved {args.out} ({size:.0f} kB) in {bundle.meta['seconds']} s")
    keys = ("train_events", "val_events", "actors", "sequence_val_loss")
    print(json.dumps({k: bundle.meta[k] for k in keys}))


if __name__ == "__main__":
    main()
