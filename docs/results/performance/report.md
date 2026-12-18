# Performance and load test

Run 2026-12-17T13:39:28+00:00 · sqlite · Python 3.13.18 · 2 CPUs, 7.8 GB · `python -m perf`. gateway: one uvicorn process; load generator: another process on the same machine.

## Results against the requirements

SQLite below; the same run with PostgreSQL behind the gateway: [postgresql/report.md](postgresql/report.md) (overhead 4.3 ms with one agent, 6.3 ms with 50; 50 sessions p95 18 ms, no error).

| Requirement | Target | Measured | |
|---|---|---|---|
| NFR-01 overhead per call | mean < 100 ms | 2.73 ms with one agent, 4.63 ms with 50 (p95 7.77 ms) | met |
| NFR-02 concurrent sessions | ≥ 50, stable | 50 sessions: 44.9 calls/s, p95 15.45 ms, 0 errors; up to 200 sessions without an error | met |

## 1. Overhead (NFR-01)

The same mock systems, called through the gateway and through a bare MCP endpoint that does nothing but call them (`perf/direct.py`), under the same load and HTTP stack. Screening is off here, because the requirement excludes the detector's time; it is on in sections 3 and 4.

| Load | Direct p50 / p95 | Gateway p50 / p95 | Overhead mean / p50 / p95 |
|---|---|---|---|
| 1 session, back to back | 1.61 / 2.06 ms | 4.25 / 5.63 ms | 2.73 / 2.64 / 3.57 ms |
| 50 sessions, 1 s apart | 2.51 / 3.46 ms | 6.63 / 11.23 ms | 4.63 / 4.12 / 7.77 ms |

Without screening one gateway process served at most 292.7 calls/s (94.8 % of a core).

## 2. Where the time goes

Each step on its own, in one process ([stages.png](stages.png)); the rest of a call's time is HTTP, JSON and the web framework.

| Step | mean | p95 |
|---|---|---|
| verify token (EdDSA signature) | 0.175 ms | 0.227 ms |
| policy decision | 0.003 ms | 0.003 ms |
| argument schema | 0.001 ms | 0.001 ms |
| rate limiter | 0.000 ms | 0.000 ms |
| connector (mock ERP) | 0.000 ms | 0.000 ms |
| masking of the parameters | 0.002 ms | 0.002 ms |
| audit check before the call | 0.001 ms | 0.001 ms |
| audit write | 0.169 ms | 0.307 ms |
| audit write + anomaly scoring | 0.846 ms | 1.292 ms |

## 3. Concurrent sessions (NFR-02)

Each session is one agent with its own token and connection; it calls a tool from an assistant's mix (mostly reads, screened e-mail, 5 % calls its policy refuses) and waits about a second (exponential) before the next. Screening by the stand-in detector in its own process ([sessions.png](sessions.png)).

| Sessions | calls/s | p50 | p95 | p99 | errors | gateway CPU | memory |
|---|---|---|---|---|---|---|---|
| 1 | 0.9 | 8.95 ms | 13.38 ms | 16.69 ms | 0 | 0.7 % | 99.3 MB |
| 10 | 9.2 | 8.66 ms | 12.83 ms | 19.52 ms | 0 | 4.7 % | 100.5 MB |
| 25 | 22.4 | 8.57 ms | 12.96 ms | 17.05 ms | 0 | 10.7 % | 101.5 MB |
| 50 | 44.9 | 9.03 ms | 15.45 ms | 20.82 ms | 0 | 21.3 % | 103.7 MB |
| 100 | 89.6 | 10.43 ms | 26.4 ms | 41.39 ms | 0 | 40.6 % | 106.7 MB |
| 200 | 170.4 | 27.47 ms | 109.44 ms | 150.92 ms | 0 | 68.9 % | 116.2 MB |

Errors count transport failures and 5xx answers; refusals by the policy are answers, not errors.

## 4. Saturation

Sessions that never pause: the most one gateway process serves, with screening.

| Sessions | calls/s | p50 | p95 | gateway CPU |
|---|---|---|---|---|
| 1 | 162.9 | 6.1 ms | 8.42 ms | 60.2 % |
| 4 | 231.1 | 16.87 ms | 25.79 ms | 92.1 % |
| 16 | 217.1 | 73.24 ms | 95.78 ms | 92.8 % |
| 50 | 203.5 | 239.25 ms | 282.99 ms | 92.5 % |

The ceiling is about 231.1 calls/s per process, reached when one core is busy; beyond it calls queue and latency grows, but none fails. At one call per second per agent that is in the order of 250 active agents per process.

## 5. Soak

50 sessions for 4 minutes ([soak.png](soak.png)): latency and memory per quarter of the run.

| From | calls | p50 | p95 | errors | memory |
|---|---|---|---|---|---|
| 0 min | 2966 | 9.16 ms | 16.74 ms | 0 | 119.2 MB |
| 1 min | 2922 | 8.8 ms | 15.55 ms | 0 | 118.5 MB |
| 2 min | 2926 | 8.78 ms | 15.45 ms | 0 | 118.6 MB |
| 3 min | 3015 | 9.15 ms | 16.3 ms | 0 | 118.7 MB |

## Limits of this test

* One machine with 2 CPUs ran the gateway, the stand-in detector and the load generator together. At 200 sessions the gateway used 68.9 % of a core while the generator and the detector took the rest, so the rise of the tail latency there is partly the test's own; on a machine of its own the gateway has more room.
* One gateway process. The rate limiter, the calls that wait for an approval and the anomaly module's view of each agent live in that process; running several processes behind a load balancer needs each agent sent to the same process (sticky sessions) or that state moved to a shared store. The database is already shared (D-016).
* The connected systems are mocks that answer at once, so the figures are the gateway's own; a real ERP or Salesforce adds its own time, which the gateway does not change.

