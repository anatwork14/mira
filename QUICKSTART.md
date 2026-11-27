# MIRA Quickstart

## 1. Validate Environment & Select Profile
```bash
.venv/bin/python -m mira.cli validate-env
.venv/bin/python -m mira.cli profile balanced
```

## 2. Run Fast Unit & Integration Checks (No Model Download Required)
```bash
.venv/bin/python -m pytest tests/ -q
```

## 3. Start the Isolated 5-Container Docker Lab
```bash
docker compose -f docker/docker-compose.yml up -d
```

## 4. Open Dashboards
- **Personal Intelligence Hub:** `http://127.0.0.1:8088/`
- **Enterprise Intelligence Hub:** `http://127.0.0.1:8088/enterprise`

## 5. Run the Flagship Demo & Live Qualification
```bash
PYTHONPATH=. .venv/bin/python scripts/run_flagship_demo.py
PYTHONPATH=. .venv/bin/python docker/qualify_live.py
```
