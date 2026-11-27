# MIRA Operations & Recovery Guide

## 1. Health & Diagnostics

- Dashboard UI: `http://127.0.0.1:8088` (Personal Intelligence Hub — 6 workspaces: Home, Trust Explorer, Security Inbox, Software & Exposure, Agent Assurance, Settings & Knowledge).
- Health API: `GET /api/health` and `GET /api/knowledge/health`.
- Admin Mutations: Set `MIRA_ADMIN_TOKEN` and pass `X-MIRA-Admin-Token` for `/api/tasks/{id}/revoke`, `/api/knowledge/packs/revoke`, and `/api/feedback/{id}/review`.

## 2. Storage Lifecycle, Backup & Recovery

- Managed by `mira/storage/lifecycle.py` (`StorageLifecycleManager`).
- Backups use SQLite online backup; live restores run inside a single `BEGIN EXCLUSIVE` transaction via `ATTACH DATABASE` while preserving live revocation tombstones (`revoked_at`) and terminal task states.

## 3. Data Deletion & Rollback

- Profile rollback: `.venv/bin/python -m mira.cli rollback`
- Full lab teardown: `docker compose -f docker/docker-compose.yml down -v`
