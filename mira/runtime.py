"""End-to-end MIRA Runtime wiring (Milestone M37).

Connects KnowledgeStore, KnowledgeIngestor, SecurityClassifier (local llama-server),
TelemetryStore (SQLite WAL), AdaptiveSecurityRouter, and DashboardState so the
dashboard and proxy share real persistent state without any mocks or fixture encoders.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from mira.ai.classifier import SecurityClassifier
from mira.ai.trust import compute_trust
from mira.contracts import ResourceMetrics, SecurityEvent, TrustProfile
from mira.dashboard.app import DashboardState, create_app
from mira.knowledge.ingestor import KnowledgeIngestor, synthetic_fixtures
from mira.policy.engine import PolicyConfig, PolicyEngine
from mira.retrieval import KnowledgeStore
from mira.router import AdaptiveSecurityRouter
from mira.storage.telemetry import TelemetryStore


def create_live_dashboard_app(
    *,
    telemetry_db_path: Optional[str] = None,
    knowledge_db_path: Optional[str] = None,
    e5_model_path: Optional[str] = None,
    e5_revision: str = "614241f622f53c4eeff9890bdc4f31cfecc418b3",
    llm_endpoint: Optional[str] = None,
    model_version: str = "Qwen3.5-0.8B-Q4_0",
):
    """Build a FastAPI dashboard app backed by live SQLite telemetry and knowledge stores."""
    tel_path = telemetry_db_path or os.environ.get("MIRA_TELEMETRY_DB", "/var/lib/mira/telemetry.db")
    kb_path = knowledge_db_path or os.environ.get("MIRA_KNOWLEDGE_DB", "/var/lib/mira/knowledge.db")
    auth_db_path = os.environ.get("MIRA_AGENT_AUTH_DB", str(Path(tel_path).parent / "agent_auth.db"))
    manifest_db_path = os.environ.get("MIRA_TASK_MANIFEST_DB", str(Path(tel_path).parent / "task_manifest.db"))
    manifest_secret = os.environ.get("MIRA_MANIFEST_SECRET", "mira-lab-manifest-secret")
    llm_url = llm_endpoint or os.environ.get("MIRA_LLM_ENDPOINT", "http://127.0.0.1:8080")

    Path(tel_path).parent.mkdir(parents=True, exist_ok=True)
    Path(kb_path).parent.mkdir(parents=True, exist_ok=True)

    embedder = None
    if e5_model_path and Path(e5_model_path).is_dir():
        from mira.embedding import LocalE5

        embedder = LocalE5(e5_model_path, revision=e5_revision)

    # Seed curated synthetic fixtures if knowledge DB is brand new
    kb = KnowledgeStore(kb_path, embedder=embedder)
    rev = kb.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
    if rev == 0:
        ingestor = KnowledgeIngestor(kb)
        import time

        for rec in synthetic_fixtures(int(time.time())):
            ingestor.ingest(rec, reviewed=True)
    kb.close()

    def _get_metrics() -> ResourceMetrics:
        if not Path(tel_path).exists():
            return ResourceMetrics()
        t = TelemetryStore(tel_path)
        try:
            return t.get_metrics()
        finally:
            t.close()

    def _get_events(limit: int = 100) -> list[SecurityEvent]:
        if not Path(tel_path).exists():
            return []
        t = TelemetryStore(tel_path)
        try:
            return t.list_events(limit=limit)
        finally:
            t.close()

    def _get_trust_profiles() -> list[TrustProfile]:
        if not Path(tel_path).exists():
            return []
        t = TelemetryStore(tel_path)
        try:
            events = t.list_events(limit=200)
        finally:
            t.close()
        hosts = sorted({ev.canonical_host for ev in events})
        return [compute_trust(f"https://{h}", []) for h in hosts]

    def _get_settings() -> dict:
        db_bytes = Path(tel_path).stat().st_size if Path(tel_path).exists() else 0
        kb_bytes = Path(kb_path).stat().st_size if Path(kb_path).exists() else 0
        return {
            "proxy_bind": "127.0.0.1:8080",
            "dashboard_bind": "127.0.0.1:8088",
            "llm_endpoint": llm_url,
            "model_name": "Qwen/Qwen3.5-0.8B",
            "model_revision": "1c0b5292de5ccd62235595d1557c0d70d46c3d9d",
            "model_variant": model_version,
            "e5_revision": e5_revision,
            "prompt_version": "security-v1",
            "policy_version": "0.1.0",
            "telemetry_db_bytes": db_bytes,
            "knowledge_db_bytes": kb_bytes,
            "supported_boundaries": ["HTTP/1.1", "HTTPS (demo CA)"],
            "unsupported_boundaries": ["QUIC/HTTP3", "Pinned TLS", "Non-HTTP TCP/UDP", "Streaming SSE (>cap)"],
        }

    def _get_agents() -> list[dict]:
        if not Path(auth_db_path).exists():
            return []
        import sqlite3

        conn = sqlite3.connect(auth_db_path)
        try:
            rows = conn.execute(
                "SELECT principal_json FROM agent_principals"
            ).fetchall()
            import json

            return [json.loads(r[0]) for r in rows]
        except Exception:
            return []
        finally:
            conn.close()

    def _get_tasks() -> list[dict]:
        if not Path(manifest_db_path).exists():
            return []
        import sqlite3

        conn = sqlite3.connect(manifest_db_path)
        try:
            rows = conn.execute(
                "SELECT manifest_json FROM task_manifests"
            ).fetchall()
            import json

            return [json.loads(r[0]) for r in rows]
        except Exception:
            return []
        finally:
            conn.close()

    def _revoke_task(task_id: str, reason: str) -> dict:
        from mira.contracts import TaskLifecycleState
        from mira.policy.task_manifest import TaskLifecycleManager

        if not Path(manifest_db_path).exists():
            return {"found": False, "task_id": task_id}
        mgr = TaskLifecycleManager(manifest_db_path, signing_secret=manifest_secret)
        try:
            existing = mgr.get_manifest(task_id)
            if existing is None:
                return {"found": False, "task_id": task_id}
            updated = mgr.transition_state(task_id, TaskLifecycleState.REVOKED)
            return {"found": True, "task_id": task_id, "state": updated.state.value}
        finally:
            mgr.close()

    state = DashboardState(
        knowledge_db_path=kb_path,
        get_metrics=_get_metrics,
        get_events=_get_events,
        get_trust_profiles=_get_trust_profiles,
        get_agents=_get_agents,
        get_tasks=_get_tasks,
        revoke_task=_revoke_task,
        get_settings=_get_settings,
    )
    return create_app(state)
