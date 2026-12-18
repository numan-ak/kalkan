"""The two anomaly models at run time, in plain NumPy (FR-15, FR-16).

Training needs scikit-learn and PyTorch (``anomaly/train.py``); scoring needs neither. The trained
Isolation Forest is exported as arrays (the nodes of every tree) and the LSTM as its weight
matrices, both in one ``.npz`` file. The gateway image therefore gains NumPy only, and a test
checks that the NumPy scores equal scikit-learn's and PyTorch's own.

* ``Forest`` scores a window's feature vector: the shorter the average path that isolates it in
  the random trees, the more unusual it is (Liu et al., 2008).
* ``Sequence`` reads an actor's events one by one, like DeepLog (Du et al., 2017): before each
  event it predicts a distribution over the next event's symbol (tool and status); the event's
  score is its surprisal, −log p. Its memory is a hidden state per actor, so scoring one event
  costs one LSTM step, whatever the length of the history.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .events import Event

PAD, BOS, UNK = 0, 1, 2
SPECIALS = ("<pad>", "<bos>", "<unk>")


def _c(n: np.ndarray | float) -> np.ndarray:
    """Average path length of an unsuccessful search in a binary tree of n points (Liu et al. eq. 1)."""
    n = np.asarray(n, dtype=np.float64)
    out = np.zeros_like(n)
    big = n > 2
    out[big] = 2 * (np.log(n[big] - 1) + np.euler_gamma) - 2 * (n[big] - 1) / n[big]
    out[n == 2] = 1.0
    return out


class Forest:
    """Isolation Forest inference from exported scikit-learn trees."""

    def __init__(self, left, right, feature, threshold, size, max_samples: int):
        # all trees padded to the same node count: shape (trees, nodes)
        self.left, self.right = left, right
        self.feature, self.threshold = feature, threshold
        self.leaf_depth_bonus = _c(size).astype(np.float32)
        self.norm = float(_c(np.array([max_samples]))[0])
        self.trees = left.shape[0]
        self._rows = np.arange(self.trees)

    @classmethod
    def from_sklearn(cls, model) -> "Forest":
        trees = [e.tree_ for e in model.estimators_]
        nodes = max(t.node_count for t in trees)
        def pad(attr, fill, dtype):
            out = np.full((len(trees), nodes), fill, dtype=dtype)
            for i, t in enumerate(trees):
                out[i, : t.node_count] = getattr(t, attr)
            return out
        # scikit-learn's trees use only a subset of features each (max_features=1.0 keeps all)
        feature = pad("feature", -2, np.int32)
        for i, (t, feats) in enumerate(zip(trees, model.estimators_features_, strict=True)):
            inner = t.feature[: t.node_count] >= 0
            feature[i, : t.node_count][inner] = np.asarray(feats)[t.feature[: t.node_count][inner]]
        return cls(pad("children_left", -1, np.int32), pad("children_right", -1, np.int32), feature,
                   pad("threshold", 0.0, np.float64), pad("n_node_samples", 1, np.float64),
                   int(model.max_samples_))

    def score(self, x: np.ndarray) -> float:
        """Anomaly score in (0, 1]: about 0.5 for ordinary points, near 1 for isolated ones."""
        node = np.zeros(self.trees, dtype=np.int64)
        depth = np.zeros(self.trees, dtype=np.float64)
        rows = self._rows
        while True:
            feat = self.feature[rows, node]
            inner = feat >= 0
            if not inner.any():
                break
            go_left = x[np.where(inner, feat, 0)] <= self.threshold[rows, node]
            nxt = np.where(go_left, self.left[rows, node], self.right[rows, node])
            node = np.where(inner, nxt, node)
            depth += inner
        path = depth + self.leaf_depth_bonus[rows, node]
        return float(2.0 ** (-path.mean() / self.norm))

    def scores(self, X: np.ndarray) -> np.ndarray:
        return np.array([self.score(x) for x in X], dtype=np.float32)


def continuous(e: Event, gap_s: float | None) -> np.ndarray:
    """Time features of an event for the sequence model."""
    angle = 2 * math.pi * e.hour / 24
    gap = 0.0 if gap_s is None else math.log1p(max(gap_s, 0.0)) / 8
    return np.array([gap, math.sin(angle), math.cos(angle), 1.0 if e.weekday >= 5 else 0.0,
                     1.0 if gap_s is None else 0.0], dtype=np.float32)


N_CONT = 5


@dataclass
class LSTMWeights:
    emb: np.ndarray  # (V, E) symbols
    actor_emb: np.ndarray  # (A, F) actors; row 0 = an actor not seen in training
    w_ih: np.ndarray  # (4H, E + F + N_CONT), gate order i, f, g, o (PyTorch)
    w_hh: np.ndarray  # (4H, H)
    b: np.ndarray  # (4H,) = b_ih + b_hh
    w_out: np.ndarray  # (V, H)
    b_out: np.ndarray  # (V,)


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


class Sequence:
    """Next-event model: one LSTM step per event, state kept per actor by the caller."""

    def __init__(self, weights: LSTMWeights, vocab: list[str], actors: list[str]):
        self.w = weights
        self.vocab = vocab
        self.actors = actors  # actors[0] = "<unknown>"
        self.index = {k: i for i, k in enumerate(vocab)}
        self.actor_index = {a: i for i, a in enumerate(actors)}
        self.hidden = weights.w_hh.shape[1]

    def initial(self, actor: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(h, c, log-probabilities of the first event) for a new session of this actor."""
        h = np.zeros(self.hidden, dtype=np.float32)
        c = np.zeros(self.hidden, dtype=np.float32)
        return self.step(h, c, BOS, actor, np.zeros(N_CONT, dtype=np.float32))

    def symbol(self, key: str) -> int:
        return self.index.get(key, UNK)

    def actor(self, actor: str) -> int:
        return self.actor_index.get(actor, 0)

    def step(self, h, c, symbol: int, actor: int, cont: np.ndarray):
        w = self.w
        x = np.concatenate([w.emb[symbol], w.actor_emb[actor], cont])
        z = w.w_ih @ x + w.w_hh @ h + w.b
        H = self.hidden
        i, f, g, o = _sigmoid(z[:H]), _sigmoid(z[H:2 * H]), np.tanh(z[2 * H:3 * H]), _sigmoid(z[3 * H:])
        c = f * c + i * g
        h = o * np.tanh(c)
        logits = w.w_out @ h + w.b_out
        logits = logits - logits.max()
        logp = logits - np.log(np.exp(logits).sum())
        return h.astype(np.float32), c.astype(np.float32), logp

    def top(self, logp: np.ndarray, k: int = 3) -> list[tuple[str, float]]:
        order = np.argsort(-logp)
        return [(self.vocab[i], float(np.exp(logp[i]))) for i in order if i >= 3][:k]


class Calibration:
    """Empirical distribution of a score on normal validation traffic: score → percentile (0–1)."""

    def __init__(self, sorted_scores: np.ndarray):
        self.sorted = np.asarray(sorted_scores, dtype=np.float64)

    @classmethod
    def fit(cls, scores: np.ndarray, points: int = 4001) -> "Calibration":
        q = np.quantile(np.asarray(scores, dtype=np.float64), np.linspace(0, 1, points))
        return cls(q)

    def __call__(self, score: float) -> float:
        return float(np.searchsorted(self.sorted, score, side="right") / len(self.sorted))


@dataclass
class Bundle:
    forest: Forest
    sequence: Sequence
    cal_if: Calibration
    cal_seq: Calibration
    profiles: dict[str, list[str]]  # actor -> tools seen in training
    meta: dict

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        w = self.sequence.w
        f = self.forest
        meta = {**self.meta, "vocab": self.sequence.vocab, "actors": self.sequence.actors,
                "profiles": self.profiles}
        np.savez_compressed(
            path, if_left=f.left.astype(np.int16), if_right=f.right.astype(np.int16),
            if_feature=f.feature.astype(np.int8), if_threshold=f.threshold.astype(np.float64),
            if_bonus=f.leaf_depth_bonus.astype(np.float32), if_norm=np.array([f.norm]),
            emb=w.emb, actor_emb=w.actor_emb, w_ih=w.w_ih, w_hh=w.w_hh, b=w.b, w_out=w.w_out, b_out=w.b_out,
            cal_if=self.cal_if.sorted, cal_seq=self.cal_seq.sorted,
            meta=np.frombuffer(json.dumps(meta).encode("utf-8"), dtype=np.uint8))

    @classmethod
    def load(cls, path: str | Path) -> "Bundle":
        z = np.load(path, allow_pickle=False)
        meta = json.loads(bytes(z["meta"]).decode("utf-8"))
        forest = Forest.__new__(Forest)
        forest.left, forest.right = z["if_left"].astype(np.int64), z["if_right"].astype(np.int64)
        forest.feature = z["if_feature"].astype(np.int64)
        forest.threshold = z["if_threshold"].astype(np.float64)
        forest.leaf_depth_bonus = z["if_bonus"].astype(np.float64)
        forest.norm = float(z["if_norm"][0])
        forest.trees = forest.left.shape[0]
        forest._rows = np.arange(forest.trees)
        weights = LSTMWeights(*(z[k].astype(np.float32)
                                for k in ("emb", "actor_emb", "w_ih", "w_hh", "b", "w_out", "b_out")))
        return cls(forest, Sequence(weights, meta.pop("vocab"), meta.pop("actors")), Calibration(z["cal_if"]),
                   Calibration(z["cal_seq"]), meta.pop("profiles"), meta)
