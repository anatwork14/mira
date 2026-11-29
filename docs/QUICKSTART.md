# MIRA Quickstart

## 1. Local Python Verification (No Docker Required)

```bash
git clone https://github.com/anatwork14/mira.git
cd mira
git checkout feat/mira-integration
python3 -m pytest tests/ benchmarks/test_live_qualification.py -v
python3 -m benchmarks.run_eval
```

## 2. Run MIRA Intelligence Hub Dashboard Locally

```bash
python3 -m uvicorn mira.runtime:create_live_dashboard_app --factory --host 127.0.0.1 --port 8088
```

Open `http://127.0.0.1:8088` in your browser.

## 3. Full 5-Service Isolated Docker Lab (Verified)

> **Order matters:** Generate the demo CA **before** starting containers so `mira-proxy`, `synthetic-target`, and `mira-client` mount the generated certificates cleanly. Never install `docker/ca/out/mira-demo-ca.crt` into your host OS trust store.

```bash
./docker/ca/generate_demo_ca.sh
docker compose -f docker/docker-compose.yml up -d --build
python3 docker/qualify_live.py
```

Dashboard is bound to `http://127.0.0.1:8088` only. `mira-llm` (`Qwen3.5-0.8B-Q4_0`) is internal to `control_net` with zero published host ports.
