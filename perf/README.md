# Performance and load test

```bash
python -m perf                                    # SQLite; about 11 minutes; writes docs/results/performance/
python -m perf --database-url postgresql://…      # the same with PostgreSQL behind the gateway
python -m perf --quick                            # short phases, no report (a smoke test)
```

What it measures, against NFR-01 (mean overhead per call < 100 ms, detector and system time
excluded) and NFR-02 (stable with at least 50 concurrent agent sessions):

1. **Stages** ([`stages.py`](stages.py)): each step of a call on its own, in one process: token
   signature, policy decision, schema, rate limiter, connector, masking, audit check, audit write,
   anomaly scoring.
2. **Overhead**: the gateway without screening against a bare MCP endpoint over the same mock
   systems ([`direct.py`](direct.py)), with one agent back to back and with 50 agents.
3. **Sessions**: 1 to 200 agents, each with its own token and connection, calling a tool from an
   assistant's mix about once a second ([`load.py`](load.py)); screening on.
4. **Saturation**: agents that never pause, to find one process's ceiling.
5. **Soak**: 50 agents for four minutes; does latency or memory drift?

Every server runs in a process of its own ([`server.py`](server.py), [`detector.py`](detector.py),
[`direct.py`](direct.py)), so the load generator and the stand-in detector do not take the
gateway's CPU. The gateway's CPU and memory are sampled every half second.

Two settings differ from production, and why: the policy's rate limits are raised far above the
offered load (otherwise the test would measure the limiter, which pentest DS-01 tests), and the
anomaly module scores every call but does not suspend (random load from hundreds of agents is
unusual by design). Everything else is the gateway as `python -m gateway` builds it.

The numbers depend on the machine; the report states it. They were taken with the load generator
on the same machine as the gateway, which is conservative: the generator takes CPU too.
