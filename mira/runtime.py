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
from mira.knowledge.live_bootstrap import (
    bootstrap_operational_knowledge,
    list_catalog_passports,
    query_trust_evidence,
    try_init_local_e5,
)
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
    feedback_db_path = os.environ.get("MIRA_FEEDBACK_DB", str(Path(tel_path).parent / "feedback.db"))
    sources_db_path = os.environ.get("MIRA_SOURCES_DB", str(Path(tel_path).parent / "sources.db"))
    packs_state_path = os.environ.get("MIRA_PACKS_STATE", str(Path(tel_path).parent / "packs_state.json"))
    exposures_path = os.environ.get("MIRA_EXPOSURES_PATH", str(Path(tel_path).parent / "exposures.json"))
    admin_token = os.environ.get("MIRA_ADMIN_TOKEN") or None
    manifest_secret = os.environ.get("MIRA_MANIFEST_SECRET", "mira-lab-manifest-secret")
    llm_url = llm_endpoint or os.environ.get("MIRA_LLM_ENDPOINT", "http://127.0.0.1:8080")

    Path(tel_path).parent.mkdir(parents=True, exist_ok=True)
    Path(kb_path).parent.mkdir(parents=True, exist_ok=True)

    embedder = try_init_local_e5(e5_model_path, revision=e5_revision)

    # Idempotently bootstrap reviewed software catalog + curated synthetic fixtures
    kb = KnowledgeStore(kb_path, embedder=embedder)
    bootstrap_operational_knowledge(kb)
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
        if not Path(kb_path).exists():
            return [compute_trust(f"https://{h}", []) for h in hosts]
        store = KnowledgeStore(kb_path)
        try:
            rev_row = store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()
            kv = int(rev_row[0]) if rev_row else 0
            return [
                compute_trust(
                    f"https://{h}",
                    query_trust_evidence(store, f"https://{h}"),
                    knowledge_version=kv,
                )
                for h in hosts
            ]
        finally:
            store.close()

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

    def _get_knowledge_sources() -> list[dict]:
        from mira.knowledge.sources import KnowledgeSourceRegistry

        reg = KnowledgeSourceRegistry(sources_db_path)
        try:
            return [s.model_dump(mode="json") for s in reg.list()]
        except Exception:
            return []
        finally:
            reg.close()

    def _get_knowledge_packs() -> list[dict]:
        import json

        p = Path(packs_state_path)
        if not p.exists():
            return []
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return []

    def _revoke_pack(pack_id: str, version: Optional[str], reason: str) -> dict:
        import json

        p = Path(packs_state_path)
        packs = _get_knowledge_packs()
        updated = False
        for item in packs:
            if item.get("pack_id") == pack_id and (version is None or item.get("version") == version):
                item["status"] = "REVOKED"
                item["revoked_reason"] = reason
                updated = True
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(packs, indent=2), encoding="utf-8")
        return {"pack_id": pack_id, "version": version, "status": "REVOKED" if updated else "NOT_FOUND", "reason": reason}

    def _get_exposures() -> list[dict]:
        import json

        p = Path(exposures_path)
        if not p.exists():
            return []
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return []

    def _get_knowledge_health() -> dict:
        if not Path(kb_path).exists():
            return {"knowledge_revision": 0, "e5_status": "ready" if embedder is not None else "unavailable"}
        store = KnowledgeStore(kb_path)
        try:
            rev_row = store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()
            ent_cnt = store.db.execute("SELECT COUNT(*) FROM entity").fetchone()[0]
            rel_cnt = store.db.execute("SELECT COUNT(*) FROM edge").fetchone()[0]
            ev_cnt = store.db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
            emb_cnt = store.db.execute("SELECT COUNT(*) FROM evidence WHERE vector IS NOT NULL").fetchone()[0]
            revoked_cnt = store.db.execute("SELECT COUNT(*) FROM revoked_evidence").fetchone()[0]
            return {
                "knowledge_revision": rev_row[0] if rev_row else 0,
                "entity_count": ent_cnt,
                "relationship_count": rel_cnt,
                "active_evidence_count": ev_cnt,
                "embedded_evidence_count": emb_cnt,
                "revoked_evidence_count": revoked_cnt,
                "e5_status": "ready" if embedder is not None else "unavailable",
                "embedding_backend": getattr(embedder, "_backend", None) if embedder is not None else None,
                "model_revision": embedder.model_id if embedder is not None else None,
                "database_size_bytes": Path(kb_path).stat().st_size,
            }
        except Exception:
            return {"knowledge_revision": 0, "e5_status": "unavailable"}
        finally:
            store.close()

    def _get_feedback() -> list[dict]:
        from mira.knowledge.feedback import SecurityFeedbackStore

        if not Path(feedback_db_path).exists():
            return []
        st_fb = SecurityFeedbackStore(feedback_db_path)
        try:
            return [f.model_dump(mode="json") for f in st_fb.list_feedback()]
        finally:
            st_fb.close()

    def _submit_feedback(data: dict) -> dict:
        from mira.contracts import FeedbackType
        from mira.knowledge.feedback import SecurityFeedbackStore

        st_fb = SecurityFeedbackStore(feedback_db_path)
        try:
            fb = st_fb.submit(
                feedback_type=FeedbackType(data["feedback_type"]),
                target_scope=data["target_scope"],
                reason=data["reason"],
                entity_id=data.get("entity_id", ""),
                submitted_by=data.get("submitted_by", "operator"),
            )
            return fb.model_dump(mode="json")
        finally:
            st_fb.close()

    def _review_feedback(feedback_id: str, data: dict) -> dict:
        from mira.contracts import FeedbackState
        from mira.knowledge.feedback import SecurityFeedbackStore

        st_fb = SecurityFeedbackStore(feedback_db_path)
        try:
            fb = st_fb.review(
                feedback_id,
                reviewer=data["reviewer"],
                decision=FeedbackState(data["decision"]),
                review_reason=data.get("review_reason", ""),
            )
            if fb is None:
                return {"found": False, "feedback_id": feedback_id}
            return {"found": True, **fb.model_dump(mode="json")}
        finally:
            st_fb.close()

    state = DashboardState(
        knowledge_store=KnowledgeStore(kb_path, embedder=embedder),
        knowledge_db_path=kb_path,
        admin_token=admin_token,
        get_metrics=_get_metrics,
        get_events=_get_events,
        get_trust_profiles=_get_trust_profiles,
        get_software_passports=list_catalog_passports,
        get_agents=_get_agents,
        get_tasks=_get_tasks,
        revoke_task=_revoke_task,
        get_knowledge_sources=_get_knowledge_sources,
        get_knowledge_packs=_get_knowledge_packs,
        revoke_pack=_revoke_pack,
        get_exposures=_get_exposures,
        get_knowledge_health=_get_knowledge_health,
        get_feedback=_get_feedback,
        submit_feedback=_submit_feedback,
        review_feedback=_review_feedback,
        get_settings=_get_settings,
    )
    return create_app(state)
