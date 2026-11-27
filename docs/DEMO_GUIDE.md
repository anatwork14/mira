# MIRA Flagship Product Demonstration Guide (R11)

## 1. Automated Reproducible Demo Script
```bash
PYTHONPATH=. .venv/bin/python scripts/run_flagship_demo.py
```

## 2. Three-Minute Product Demo
1. **Website & Data Security:** Clean HTTPS request allowed (`200`); outbound secret canary blocked (`403`) before upstream.
2. **Software Intelligence:** `demo-cli@1.2.3` blocked (`403`) due to `CVE-2026-9999`, recommending upgrade to `1.2.4`.
3. **Continuous Adaptation:** Evidence activation updates `demo-cli@1.2.3` without touching unrelated software or retraining `Qwen3.5-0.8B`; revocation clears it cleanly.
4. **AI Agent Security:** Authenticated agent allowed within `TaskManifest`, blocked out-of-scope, and blocked after revocation.
5. **Enterprise Governance:** Isolated tenant receipt signed with Ed25519 and verified.

## 3. Five-Minute Technical Demo (Live 5-Container Docker Stack)
Run the full live Docker qualification suite (`docker/qualify_9.py`, `qualify_8.py`, `qualify_7.py`, `qualify_6b.py`, `qualify_6a.py`, `qualify_live.py`) and inspect `http://127.0.0.1:8088/` and `http://127.0.0.1:8088/enterprise`.
