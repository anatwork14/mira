# MIRA Personal Deployment Guide (macOS & Docker)

## 1. Validate Environment & Select Profile

```bash
.venv/bin/python -m mira.cli validate-env
.venv/bin/python -m mira.cli profile balanced   # options: lite | balanced | advanced
```

## 2. Explicit Proxy & User-Controlled CA Setup (macOS)

MIRA **never** auto-installs a root CA or modifies system-wide network settings. To inspect HTTPS explicitly in a shell session:

```bash
.venv/bin/python -m mira.cli ca-guide
export HTTP_PROXY=http://127.0.0.1:8080 HTTPS_PROXY=http://127.0.0.1:8080
```

## 3. Rollback & Shutdown

```bash
.venv/bin/python -m mira.cli rollback
unset HTTP_PROXY HTTPS_PROXY
docker compose -f docker/docker-compose.yml down
```
