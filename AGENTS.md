# AGENTS.md — MIRA for AI agents and CLI tools

MIRA (Measurable Intelligence for Risk & Assurance) is a local-first trust proxy. It inspects traffic from humans and AI agents, decides ALLOW / HOLD / DENY with evidence, and explains each decision. A small local model only advises; it never grants permissions. License: MIT.

> Status of this file: written from the repo's existing docs, the CI workflow and commands used while building Hub 3.0. A cold start from a fresh clone has **not** been re-run end to end. If a step fails, fix this file.

## Repo map
| Path | What |
|---|---|
| `mira/` | Python backend: proxy, policy, storage, dashboard API, agent governance, knowledge |
| `frontend/` | React + Vite + Tailwind web Hub (Hub 3.0 "Porcelain" UI is the default) |
| `extension/` | Browser extension (MV3) |
| `desktop/src-tauri/` | Tauri native desktop shell |
| `docker/` | 5-container lab (`docker-compose.yml`), demo CA script, qualification scripts |
| `scripts/` | Demo, CI check, model download, build scripts |
| `tests/`, `benchmarks/` | Python tests and benchmarks |
| `docs/`, `reports/` | Architecture, limitations, audits, Hub 3.0 design docs |

## Prerequisites
Python 3.11, Node.js + npm, Docker with Compose, `openssl`. Rust only if you build the native app or MCP gateway.

## Setup (backend, no models needed)
```bash
python3.11 -m venv .venv
.venv/bin/pip install pydantic cryptography fastapi uvicorn httpx pytest packaging   # same as CI
bash scripts/ci_check.sh          # fast deterministic check, no Docker, no model download
.venv/bin/python -m pytest tests/ -q
```

## Deploy the Docker lab
```bash
bash docker/ca/generate_demo_ca.sh                      # REQUIRED first: creates docker/ca/out (demo CA, never installed into the OS)
docker compose -f docker/docker-compose.yml up -d       # 5 containers
```
- The proxy fails to start without the CA step.
- Models are read from `./models` (git-ignored). Expected: `models/qwen3.5-0.8b-gguf/Qwen3.5-0.8B-Q4_0.gguf`, `models/multilingual-e5-small`, `models/multilingual-e5-small-onnx/model.onnx`. `scripts/download_models.py` exists but its output names were not confirmed to match these.
- Stop: `docker compose -f docker/docker-compose.yml down`.

## Use it
- Hub: http://127.0.0.1:8088/ (enterprise view: `/enterprise`). `?legacy=1` shows the old UI.
- Demo with real ALLOW / DENY decisions: `PYTHONPATH=. .venv/bin/python scripts/run_flagship_demo.py`
- Live qualification against the running lab: `PYTHONPATH=. .venv/bin/python docker/qualify_live.py`
- Profile / environment: `.venv/bin/python -m mira.cli validate-env`, `.venv/bin/python -m mira.cli profile balanced`

## Frontend
```bash
cd frontend
npm ci
npm run build          # tsc -b && vite build; output goes to mira/dashboard/static/dist (tracked)
npx vitest run         # frontend tests
MIRA_API_TARGET=http://127.0.0.1:8088 npx vite --port 5173   # dev server against the lab
```
Extension: `cd extension && npm ci && npm run build && npm test`, then load `extension/` unpacked in Chrome.

## Rules for agents
- Never commit `.env`, keys or credentials. Use synthetic data only.
- Do not weaken security semantics: the local model never grants permissions, checks fail closed, and the UI must not claim "safe" or hide enforcement limits.
- UI changes must call real backend routes. Do not add placeholder data without labelling it as a sample.
- Do not change the Tauri CSP or browser extension permissions without a security review.

## Known limitations
- The packaged native app cannot fetch most data because of the Tauri CSP (see `docs/HUB_V3_TAURI_CSP_SECURITY_REVIEW_PACKAGE.md`). The web Hub on the lab is the verified surface.
- Tool passports in the Hub are a labelled sample, and approvals only work on the demo hub.
- See `docs/LIMITATIONS.md` and `docs/COVERAGE_MATRIX.md` for unsupported traffic.

## Troubleshooting
- Proxy container restarts: run the CA step above, then `docker compose ... up -d` again.
- Port 8088 busy: stop other labs (`docker ps`) or use another `COMPOSE_PROJECT_NAME`.
- Missing models: Hub still starts but model-backed checks degrade; see the model paths above.
