# Hosted demo (D-023)

The project site's "Run it on the real gateway" button calls a gateway running on Railway. Two
services from this repository, no secrets:

| Service | Dockerfile | Variables |
|---|---|---|
| `detector` | `deploy/railway/detector/Dockerfile` | none (listens on `PORT`, 8000) |
| `gateway` | `deploy/railway/gateway/Dockerfile` | `GATEWAY_DETECTOR_URL=http://detector.railway.internal:8000`, `GATEWAY_LIVE_DEMO_ORIGINS=https://numanak.com,https://numan-ak.github.io` |

In each service set `RAILWAY_DOCKERFILE_PATH` to its Dockerfile, give the gateway a public domain and
put that address in the site's `<meta name="kalkan-live">` (web/site/index.html).

The detector here is Gözcü's first stage only (the TF-IDF + SVM weights the web demo runs); the full
service with its MiniLM second stage needs about 1.5 GB and runs from the companion repository. Visitors
get a ten-minute, read-only token (`web-visitor` in config/policies.toml); with `GATEWAY_LIVE_DEMO`
unset none of this exists. Keys made at start-up die with the process, so a restart signs everyone out.
