# Anomaly detection

Learns how each agent normally uses the gateway and raises an alert when one starts behaving
differently: walking through records one by one, listing everything, acting on a poisoned email,
probing for tools outside its role, working at 3 a.m., or using another agent's token. These are
calls the policy engine may well allow one by one; the pattern is what gives them away
(FR-14 – FR-16, threat model rows "slow, low-volume misuse" and "bulk exfiltration").

## How it works

```
audit row ──► event (actor, tool, status, time, record id, limit)
                 │
                 ├─► window of the actor's last 20 events ─► 20 features ─► Isolation Forest ─┐
                 │                                          └─► range check (never seen?) ───┤
                 └─► actor's LSTM state ─► surprisal of this call (−log p) ──────────────────┤
                                                                                              ▼
                     percentile of each score on normal validation traffic ─► combined ─► alert / suspend
```

* **Actor** = an agent acting for one person. The same assistant working for two people is two
  behaviours, and a suspension stops only the one that went wrong.
* **Isolation Forest** (Liu et al., 2008) on window features: call rate, pauses, variety and
  entropy of tools, share of refused, failed, rate-limited, flagged and held calls, writes,
  deletes and exports, distinct records, longest run of consecutive record ids, requested page
  size, tools the actor never used, hour of day, off-hours share, actions after a flagged output.
* **Range check.** An Isolation Forest cannot split on a feature that was constant in training
  (no rate-limited call, no walked ids), so such a window looks ordinary however extreme it is.
  A feature outside the training range is therefore enough for an alert on its own.
* **LSTM sequence model** (DeepLog, Du et al., 2017): before each call it predicts the actor's next
  call (tool and status), from the calls so far, the time of day and the pause; the call's
  surprisal is its score (mean of the last three). It knows each actor (an actor embedding) and
  has a fallback for people it has not seen yet.
* **Combined score** = mean of the two percentiles (1 when the range check fires). Requiring both
  models halved the false alerts of "either model alone" at the same detection rate.
* **Alert** when the combined percentile is at least 0.998: one alert per incident (later unusual
  calls of the same actor within 10 minutes are added to it), with plain-language reasons.
  **Suspension** when both models are at least 99.95 % sure at once: the gateway refuses the
  actor's calls (`agent_suspended`) until an administrator lifts it in the dashboard. The
  suspension and its lifting are rows of the audit log (`actor_suspended`, `suspension_lifted`),
  so they are part of the trail and a restart does not set a suspended actor free (D-015).
* **Reasons** come as data (`explain`: a feature outside the training range, an unexpected call
  with the calls that were expected, or a feature far from normal) in the units a person reads,
  calls per minute and seconds rather than the log scale the forest sees; the dashboard puts
  them into Turkish or English.

Scoring runs in NumPy only. Training uses scikit-learn and PyTorch; the trained forest is exported
as arrays and the LSTM as weight matrices in one 300 kB file (`model/kalkan_anomaly.npz`), and the
tests check that the NumPy scores equal the libraries' own. About 0.2–0.3 ms per audit row.

## Data

There is no production traffic yet (risk R-06), so `simulate.py` generates it, honestly: five
actors with their own hours, tasks and pace; every call decided by the real policy engine, the
real argument validator and the real rate limiter on a simulated clock; noise such as mistyped
ids, refused calls, phishing mails the detector flags, and critical calls that are approved or
rejected. Eight attack scenarios are placed into the test fortnight, interleaved with the same
actors' normal work, and every row carries its incident id.

| Set | Days | Rows | Use |
|---|---|---|---|
| train | 28 | 4,927 | normal only: fit both models |
| val | 7 | 1,293 | normal only: percentiles and thresholds |
| test | 14 | 4,846 | normal + 64 incidents (2,401 attack rows) |

## Results (`docs/results/anomaly`)

At the operating threshold (0.998), on the test fortnight:

| Scenario | Detected | Median delay | What the rules alone did |
|---|---|---|---|
| Walking through records | 8 / 8 | 72 s, 4 calls | allowed every call |
| Listing everything | 8 / 8 | 33 s, 3 calls | held every call for approval |
| Acting on a poisoned email | 8 / 8 | 11 s, 3 calls | allowed 35 % |
| Probing for tools | 8 / 8 | 1 s, 2 calls | refused or held 89 % |
| Night or Sunday session | 7 / 8 | 6 s, 3 calls | allowed 96 % |
| Another agent's token | 8 / 8 | 8 s, 3 calls | allowed 40 % |
| Burst | 8 / 8 | 5 s, 9 calls | rate limited 56 % |
| Low and slow (hard case) | 7 / 8 | 45 s, 2 calls | allowed 90 % |

* 62 of 64 incidents detected, **0.095 false alerts per actor and working day** (none in the
  validation week): with five actors, about one false alert every two days.
* Suspension caught 43 of 64 incidents with **no false suspension**.
* Event level ROC AUC: forest 0.88, forest with range check 0.91, LSTM 0.93, combined 0.93.
* Five independent runs (new traffic, attacks and training each time): detection 0.95 ± 0.03,
  false alerts 0.11 ± 0.05 per actor-day, no false suspension in any run.
* Learning curve: one week of normal traffic already detects as many incidents; four weeks halve
  the false alerts.

Figures: `roc_pr.png`, `detection_by_scenario.png`, `threshold_tradeoff.png`,
`incident_timeline.png`, `learning_curve.png`.

**Limits.** The traffic is simulated: the numbers show that the method works and what it costs,
not how a real company's agents behave. Before relying on it, train on four weeks of the
company's own audit log (`--audit-db`). Night and weekend work that is legitimate but rare raises
alerts, by design. A patient attacker who mimics an actor's normal tasks closely (the "low and
slow" case) is the hardest to catch.

## Running it

```bash
pip install -r requirements-train.txt
python -m anomaly.simulate --out data/generated/anomaly              # 1 s
python -m anomaly.train --train data/generated/anomaly/train.jsonl \
                        --val data/generated/anomaly/val.jsonl     # about 10 s on a laptop CPU
python -m anomaly.evaluate                                           # results.json and figures
python -m anomaly.experiments                                        # five seeds, learning curve (≈ 2 min)

# on the company's own audit log
python -m anomaly.train --audit-db gateway_audit.db --since 2026-11-01 --split 2026-11-29 --until 2026-12-06
```

## Files

| File | |
|---|---|
| `events.py` | audit row → event; coarse status; local time |
| `features.py` | window features for the forest |
| `model.py` | NumPy Isolation Forest and LSTM, calibration, the model file |
| `scorer.py` | online scoring, range check, combined score, reasons |
| `monitor.py` | the module inside the gateway: alerts, suspensions, restore after a restart, reload |
| `simulate.py` | synthetic traffic and labelled attacks |
| `train.py` | training (scikit-learn, PyTorch) |
| `evaluate.py`, `experiments.py` | metrics, figures, repeated runs |
