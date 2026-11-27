# MIRA Enterprise Pilot Deployment Guide

1. **Prerequisites:** Python 3.11+ venv, Docker Compose (`mira-proxy`, `mira-llm`, `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`), and local `Qwen3.5-0.8B` + `multilingual-e5-small` weights in `models/`.
2. **Start Controlled Stack:** `docker compose -f docker/docker-compose.yml up -d`
3. **Access Hubs:**
   - Personal Intelligence Hub: `http://127.0.0.1:8088/`
   - Enterprise Intelligence Hub: `http://127.0.0.1:8088/enterprise`
4. **Qualification:** Run `PYTHONPATH=. .venv/bin/python docker/qualify_9.py` (`5/5` pilot checks).
5. **Boundaries:** Never deploy onto a corporate network without explicit organizational authorization; never auto-install root CAs or bypass TLS pinning.
