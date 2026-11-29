# MIRA Maintainer Acceptance Quickstart (F05)

Execute these verified commands personally from `/Users/teobun/Desktop/workspace/projects/mira` (`feat/mira-10-release`).

## 1. Environment Validation & Profile Selection
```bash
.venv/bin/python -m mira.cli validate-env
.venv/bin/python -m mira.cli profile balanced
PYTHONPATH=. .venv/bin/python scripts/verify_install.py
```

## 2. Model Verification
```bash
ls -lh models/qwen3.5-0.8b-gguf/ models/multilingual-e5-small/
```

## 3. Start Docker Lab & Check Health
```bash
docker compose -f docker/docker-compose.yml up -d
docker ps --format "table {{.Names}}\t{{.Status}}"
docker exec mira-dashboard python3 -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8088/api/health').read().decode())"
```

## 4. Open Dashboards
- **Personal Intelligence Hub:** `http://127.0.0.1:8088/`
- **Enterprise Intelligence Hub:** `http://127.0.0.1:8088/enterprise`

## 5. Explicit Proxy & User-Controlled CA Setup (Never Auto-Installed)
```bash
.venv/bin/python -m mira.cli ca-guide
# Terminal explicit proxy (for authorized local testing):
export HTTP_PROXY=http://127.0.0.1:8080 HTTPS_PROXY=http://127.0.0.1:8080
```
For browser testing, configure browser-only proxy `127.0.0.1:8080` (do not alter system-wide routing without authorization).

## 6. Synthetic Software Whitelist Import & Flagship Demo
```bash
PYTHONPATH=. .venv/bin/python scripts/run_flagship_demo.py
```

## 7. Run CI & Live Docker Qualification
```bash
bash scripts/ci_check.sh
PYTHONPATH=. .venv/bin/python docker/qualify_live.py
PYTHONPATH=. .venv/bin/python docker/qualify_9.py
```

## 8. Inspect Runtime Resources
```bash
docker stats --no-stream
```

## 9. Shutdown, Rollback & CA Removal
```bash
.venv/bin/python -m mira.cli rollback
unset HTTP_PROXY HTTPS_PROXY
docker compose -f docker/docker-compose.yml down
```
*(If you manually added the demo CA to macOS Keychain, remove it with `sudo security delete-certificate -c 'mitmproxy' /Library/Keychains/System.keychain`.)*
