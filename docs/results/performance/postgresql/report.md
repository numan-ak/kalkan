# Performance and load test

Run 2026-12-17T13:51:13+00:00 · postgresql · Python 3.13.18 · 2 CPUs, 7.8 GB · `python -m perf`. gateway: one uvicorn process; load generator: another process on the same machine.

## Results against the requirements

| Requirement | Target | Measured | |
|---|---|---|---|
| NFR-01 overhead per call | mean < 100 ms | 4.26 ms with one agent, 6.25 ms with 50 (p95 9.57 ms) | met |
| NFR-02 concurrent sessions | ≥ 50, stable | 50 sessions: 44.7 calls/s, p95 18.1 ms, 0 errors; up to 200 sessions without an error | met |

## 1. Overhead (NFR-01)

The same mock systems, called through the gateway and through a bare MCP endpoint that does nothing but call them (`perf/direct.py`), under the same load and HTTP stack. Screening is off here, because the requirement excludes the detector's time; it is on in sections 3 and 4.

| Load | Direct p50 / p95 | Gateway p50 / p95 | Overhead mean / p50 / p95 |
|---|---|---|---|
| 1 session, back to back | 1.58 / 2.06 ms | 5.64 / 8.04 ms | 4.26 / 4.06 / 5.98 ms |
| 50 sessions, 1 s apart | 2.6 / 3.67 ms | 8.36 / 13.24 ms | 6.25 / 5.76 / 9.57 ms |

Without screening one gateway process served at most 253.5 calls/s (85.7 % of a core).

## 2. Where the time goes

Each step on its own, in one process ([stages.png](stages.png)); the rest of a call's time is HTTP, JSON and the web framework.

| Step | mean | p95 |
|---|---|---|
| verify token (EdDSA signature) | 0.190 ms | 0.261 ms |
| policy decision | 0.003 ms | 0.003 ms |
| argument schema | 0.001 ms | 0.001 ms |
| rate limiter | 0.000 ms | 0.000 ms |
| connector (mock ERP) | 0.000 ms | 0.001 ms |
| masking of the parameters | 0.002 ms | 0.002 ms |
| audit check before the call | 0.083 ms | 0.113 ms |
| audit write | 0.482 ms | 0.859 ms |
| audit write + anomaly scoring | 1.298 ms | 1.620 ms |

## 3. Concurrent sessions (NFR-02)

Each session is one agent with its own token and connection; it calls a tool from an assistant's mix (mostly reads, screened e-mail, 5 % calls its policy refuses) and waits about a second (exponential) before the next. Screening by the stand-in detector in its own process ([sessions.png](sessions.png)).

| Sessions | calls/s | p50 | p95 | p99 | errors | gateway CPU | memory |
|---|---|---|---|---|---|---|---|
| 1 | 0.9 | 10.04 ms | 12.57 ms | 14.14 ms | 0 | 0.7 % | 107.4 MB |
| 10 | 9.2 | 9.56 ms | 13.19 ms | 18.39 ms | 0 | 4.8 % | 108.4 MB |
| 25 | 22.4 | 9.88 ms | 13.78 ms | 16.06 ms | 0 | 11.2 % | 109.4 MB |
| 50 | 44.7 | 10.34 ms | 18.1 ms | 23.26 ms | 0 | 21.6 % | 110.9 MB |
| 100 | 89.4 | 12.55 ms | 31.18 ms | 49.18 ms | 0 | 41.0 % | 113.8 MB |
| 200 | 153.2 | 110.76 ms | 296.3 ms | 327.52 ms | 0 | 69.6 % | 123.3 MB |

Errors count transport failures and 5xx answers; refusals by the policy are answers, not errors.

## 4. Saturation

Sessions that never pause: the most one gateway process serves, with screening.

| Sessions | calls/s | p50 | p95 | gateway CPU |
|---|---|---|---|---|
| 1 | 126.9 | 7.7 ms | 11.17 ms | 54.2 % |
| 4 | 193.8 | 20.11 ms | 29.08 ms | 82.8 % |
| 16 | 194.6 | 81.31 ms | 102.98 ms | 84.7 % |
| 50 | 172.9 | 286.4 ms | 335.37 ms | 83.0 % |

The ceiling is about 194.6 calls/s per process, reached when one core is busy; beyond it calls queue and latency grows, but none fails. At one call per second per agent that is in the order of 200 active agents per process.

## 5. Soak

50 sessions for 4 minutes ([soak.png](soak.png)): latency and memory per quarter of the run.

| From | calls | p50 | p95 | errors | memory |
|---|---|---|---|---|---|
| 0 min | 2959 | 10.97 ms | 21.15 ms | 0 | 125.1 MB |
| 1 min | 2920 | 10.6 ms | 19.65 ms | 0 | 124.3 MB |
| 2 min | 2913 | 10.76 ms | 19.77 ms | 0 | 124.4 MB |
| 3 min | 3005 | 11.09 ms | 21.33 ms | 0 | 124.5 MB |

## Limits of this test

* The PostgreSQL server ran on the same CPUs as well, which is why the tail at 200 sessions rises more than with SQLite.
* One machine with 2 CPUs ran the gateway, the stand-in detector and the load generator together. At 200 sessions the gateway used 69.6 % of a core while the generator and the detector took the rest, so the rise of the tail latency there is partly the test's own; on a machine of its own the gateway has more room.
* One gateway process. The rate limiter, the calls that wait for an approval and the anomaly module's view of each agent live in that process; running several processes behind a load balancer needs each agent sent to the same process (sticky sessions) or that state moved to a shared store. The database is already shared (D-016).
* The connected systems are mocks that answer at once, so the figures are the gateway's own; a real ERP or Salesforce adds its own time, which the gateway does not change.

