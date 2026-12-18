"""Anomaly models (FR-14, FR-16): events, features, the NumPy models against their training
libraries, scoring, and the simulator."""

from pathlib import Path

import numpy as np
import pytest
from anomaly.events import Event, from_row, is_scored, status_of
from anomaly.features import FEATURES, WINDOW, vector
from anomaly.model import BOS, Bundle, Sequence
from anomaly.scorer import Scorer

MODEL = Path(__file__).resolve().parents[1] / "anomaly" / "model" / "kalkan_anomaly.npz"


def _row(**kw):
    base = {"ts": "2026-12-14T07:30:00.000+00:00", "agent": "agent:sales-assistant",
            "on_behalf_of": "user:ayse.demir", "tool": "erp.get_order", "params": {"order_id": "S-1042"},
            "decision": "allow", "outcome": "ok", "detector": None}
    return {**base, **kw}


def _event(i: int, **kw) -> Event:
    base = dict(t=1_800_000_000 + i * 5.0, actor="a|u", agent="a", user="u", tool="erp.get_order",
                status="ok", operation="read", object_id=None, limit=None, hour=11.0, weekday=1)
    return Event(**{**base, **kw})


# ------------------------------------------------------------------ events
@pytest.mark.parametrize(("decision", "outcome", "detector", "status"), [
    ("allow", "ok", None, "ok"),
    ("allow", "sanitized", "flagged:1/2", "flagged"),
    ("allow", "tool_error", None, "error"),
    ("deny", "tool_not_allowed", None, "denied"),
    ("deny", "rate_limited", None, "limited"),
    ("deny", "invalid_params", None, "invalid"),
    ("deny", "token_expired", None, "unauth"),
    ("critical", "pending:apr_1", None, "held"),
    ("approved", "ok", None, "approved"),
    ("rejected", "approval_rejected", None, "rejected"),
])
def test_status_of(decision, outcome, detector, status):
    assert status_of(decision, outcome, detector) == status


def test_from_row_reads_local_time_and_the_record():
    e = from_row(_row(params={"order_id": "S-1042", "limit": 20}))
    assert e.hour == pytest.approx(10.5)  # 07:30 UTC is 10:30 in Türkiye
    assert e.weekday == 0  # 14.12.2026 is a Monday
    assert (e.object_id, e.object_number, e.limit) == ("S-1042", 1042, 20)
    assert e.key == "erp.get_order:ok" and e.actor == "agent:sales-assistant|user:ayse.demir"


def test_people_and_failed_logins_are_not_scored():
    assert is_scored(_row())
    assert not is_scored(_row(agent="unauthenticated"))
    assert not is_scored(_row(agent="admin:numan", decision="approve"))
    assert not is_scored(_row(decision="deny", outcome="agent_suspended"))


# ------------------------------------------------------------------ features
def test_walking_through_ids_shows_in_id_run():
    walk = [_event(i, object_id=f"S-{1000 + i}") for i in range(WINDOW)]
    rand = [_event(i, object_id=f"S-{1000 + (i * 37) % 300}") for i in range(WINDOW)]
    i = FEATURES.index("id_run")
    assert vector(walk)[i] == 1.0
    assert vector(rand)[i] <= 0.1


def test_novel_tools_count_against_the_actors_profile():
    events = [_event(0), _event(1, tool="sf.delete_contact", operation="delete")]
    x = vector(events, known_tools={"erp.get_order"})
    assert x[FEATURES.index("novel_tool_ratio")] == 0.5
    assert x[FEATURES.index("sensitive_ratio")] == 0.5


# ------------------------------------------------------------------ models: NumPy equals the libraries
def test_forest_scores_equal_scikit_learn():
    sklearn = pytest.importorskip("sklearn.ensemble")
    from anomaly.model import Forest
    rng = np.random.default_rng(1)
    X = rng.normal(size=(600, 6)).astype(np.float32)
    model = sklearn.IsolationForest(n_estimators=50, random_state=0).fit(X)
    forest = Forest.from_sklearn(model)
    probe = np.vstack([X[:50], rng.normal(3, 1, size=(10, 6)).astype(np.float32)])
    assert np.allclose(forest.scores(probe), -model.score_samples(probe), atol=1e-6)


def test_lstm_step_equals_pytorch():
    torch = pytest.importorskip("torch")
    from anomaly.model import N_CONT, LSTMWeights
    torch.manual_seed(0)
    V, A, E, F, H = 12, 4, 6, 3, 10
    emb, aemb = torch.nn.Embedding(V, E), torch.nn.Embedding(A, F)
    lstm, out = torch.nn.LSTM(E + F + N_CONT, H, batch_first=True), torch.nn.Linear(H, V)
    syms = [BOS, 5, 7, 3, 9, 4]
    cont = torch.randn(1, len(syms), N_CONT)
    with torch.no_grad():
        who = aemb(torch.tensor([2]))[:, None].expand(1, len(syms), F)
        x = torch.cat([emb(torch.tensor([syms])), who, cont], -1)
        expected = torch.log_softmax(out(lstm(x)[0]), -1)[0].numpy()
    n = lambda t: t.detach().numpy()  # noqa: E731
    w = LSTMWeights(n(emb.weight), n(aemb.weight), n(lstm.weight_ih_l0), n(lstm.weight_hh_l0),
                    n(lstm.bias_ih_l0 + lstm.bias_hh_l0), n(out.weight), n(out.bias))
    seq = Sequence(w, [f"k{i}" for i in range(V)], ["<unknown>", "a", "b", "c"])
    h, c = np.zeros(H, np.float32), np.zeros(H, np.float32)
    for t, s in enumerate(syms):
        h, c, logp = seq.step(h, c, s, 2, cont[0, t].numpy())
        assert np.allclose(logp, expected[t], atol=1e-5)


@pytest.fixture(scope="module")
def bundle():
    if not MODEL.is_file():
        pytest.skip("no trained model (python -m anomaly.train)")
    return Bundle.load(MODEL)


def test_bundle_round_trip(bundle, tmp_path):
    bundle.save(tmp_path / "copy.npz")
    copy = Bundle.load(tmp_path / "copy.npz")
    a, b = Scorer(bundle), Scorer(copy)
    for i in range(10):
        e = from_row(_row(ts=f"2026-12-14T08:{i:02d}:00.000+00:00", params={"order_id": f"S-{1040 + i}"}))
        sa, sb = a.observe(e), b.observe(e)
        assert (sa.forest, sa.sequence) == pytest.approx((sb.forest, sb.sequence))


def test_a_value_never_seen_in_training_is_enough_for_an_alert(bundle):
    scorer = Scorer(bundle)
    score = None
    for i in range(12):  # a rate-limited burst: limited_ratio was always 0 in training
        row = _row(ts=f"2026-12-14T08:00:{i:02d}.000+00:00", tool="erp.get_stock", params={"sku": "P-201"},
                   decision="deny", outcome="rate_limited")
        score = scorer.observe(from_row(row))
    assert any(name == "limited_ratio" for name, *_ in score.unseen)
    assert score.combined == 1.0
    assert any("never seen in training" in r for r in score.reasons(scorer.normal, from_row(_row())))


def test_ordinary_work_stays_below_the_threshold(bundle):
    scorer = Scorer(bundle)
    calls = [("erp.list_orders", {"customer_id": "C-120", "limit": 10}),
             ("erp.get_order", {"order_id": "S-1100"}), ("erp.get_order", {"order_id": "S-1210"}),
             ("erp.get_stock", {"sku": "P-230"})]
    for i, (tool, params) in enumerate(calls):
        score = scorer.observe(from_row(_row(ts=f"2026-12-14T08:00:{i * 4:02d}.000+00:00", tool=tool,
                                             params=params)))
        assert score.combined < 0.998, (tool, score)


# ------------------------------------------------------------------ simulator
def test_simulation_is_reproducible_and_decided_by_the_real_policy():
    from anomaly.simulate import simulate
    a, _ = simulate(3, seed=5)
    b, _ = simulate(3, seed=5)
    assert a == b
    intern = [r for r in a if r["on_behalf_of"] == "user:elif.sahin" and r["tool"] == "erp.get_order"]
    assert all(r["decision"] == "deny" and r["outcome"] == "user_not_permitted" for r in intern)


def test_attacks_are_labelled():
    from anomaly.simulate import SCENARIOS, simulate
    rows, incidents = simulate(7, seed=9, attack_days=range(7), incidents_per_kind=1)
    assert {i["kind"] for i in incidents} == set(SCENARIOS)
    labelled = {r["incident"] for r in rows if r["incident"]}
    assert labelled == {i["id"] for i in incidents}


def test_shown_values_are_in_peoples_units():
    import math

    from anomaly.scorer import reason_line, shown
    assert shown("rate_per_min", math.log1p(12.0)) == 12.0
    assert shown("denied_ratio", 0.5) == 0.5
    assert "never seen in training" in reason_line({"kind": "unseen", "feature": "id_run", "value": 0.9,
                                                    "min": 0.0, "max": 0.1})
