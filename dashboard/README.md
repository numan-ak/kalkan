# Dashboard

The administrator dashboard of the gateway (FR-26 to FR-30, decisions D-013 and D-015): overview,
live traffic, approval queue, alerts (prompt injection and unusual behaviour), behaviour analysis
(suspended agents with lifting, the model in use and reloading it), audit log with filters and CSV
export, and the access policies with a permission checker, an editor that shows the impact of a
change before it is saved, and the version history with rollback (D-016). Turkish and English, dark and light,
works on a phone.

## Use it

The gateway serves the built files itself:

```bash
python scripts/gen_keys.py                 # once
python scripts/add_admin.py numan "Numan"  # once: your account (asks for a password)
python -m gateway                          # http://127.0.0.1:8080/dashboard/
python scripts/simulate_traffic.py         # optional: agents at work, so there is something to see
```

## Change it

```bash
cd dashboard
npm install
npm run dev          # http://localhost:5173/dashboard/, API proxied to the gateway on :8080
npm run build        # type check, then dist/ (committed: the gateway serves it without Node)
npm run build:demo   # dist-demo/: the same app against an in-browser simulation, for GitHub Pages
```

`src/api.ts` is the only place that talks to the gateway; `src/demo.ts` implements the same
interface in the browser and is loaded only by the demo build. The demo reads the gateway's own
`config/policies.toml` and checks edits the way `gateway/policy.py` does.
