# MIRA Quickstart

## 1. Local Python Verification (No Docker Required)

```bash
git clone https://github.com/anatwork14/mira.git
cd mira
git checkout feat/mira-integration
python3 -m pytest tests/ -v
python3 -m benchmarks.run_eval
```

## 2. Run MIRA Intelligence Hub Dashboard Locally

```bash
python3 -m uvicorn mira.dashboard.app:create_app --factory --host 127.0.0.1 --port 8088
```

Open `http://127.0.0.1:8088` in your browser.

## 3. Isolated Docker Lab (Requires Running Docker Daemon)

```bash
./docker/ca/generate_demo_ca.sh
docker compose -f docker/docker-compose.yml up --build
```

> **Note:** Never install the demo CA into your host trust store automatically. Keep `mira-dashboard` bound to `127.0.0.1`.
