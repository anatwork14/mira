"""MIRA Intelligence Hub — FastAPI backend (Milestone M12).

Binds to 127.0.0.1 by default. Serves real backend telemetry, trust profiles,
security events/receipts, 6-mode KnowledgeStore search, and system health.
Never fabricates charts or metrics when data is absent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from mira.contracts import (
    EntityResolutionResult,
    ResourceMetrics,
    RetrievalMode,
    RetrievalQuery,
    SecurityEvent,
    SoftwareTrustBreakdown,
    TrustProfile,
    VulnerabilityAssessment,
)
from mira.dashboard.inbox import ReviewStatus, SecurityInbox
from mira.policy.engine import PolicyConfig
from mira.policy.simulator import PolicySimulator
from mira.retrieval import KnowledgeStore

STATIC_DIR = Path(__file__).parent / "static"


class InboxReviewRequest(BaseModel):
    status: ReviewStatus


class SimRequest(BaseModel):
    denylisted_hosts: list[str] = []
    enforce_allowlist: bool = False
    allowlisted_hosts: list[str] = []


class TaskRevokeRequest(BaseModel):
    reason: str = "admin_revoked"


class FeedbackSubmitRequest(BaseModel):
    feedback_type: str
    target_scope: str
    reason: str
    entity_id: str = ""
    submitted_by: str = "operator"


class FeedbackReviewRequest(BaseModel):
    reviewer: str
    decision: str
    review_reason: str = ""


class PackRevokeRequest(BaseModel):
    pack_id: str
    version: Optional[str] = None
    reason: str = "admin_revoked"


@dataclass
class DashboardState:
    """Mutable container wiring MIRA runtime components into the dashboard."""

    knowledge_store: Optional[KnowledgeStore] = None
    knowledge_db_path: Optional[str] = None
    admin_token: Optional[str] = None
    get_metrics: Callable[[], ResourceMetrics] = ResourceMetrics
    get_events: Callable[[int], list[SecurityEvent]] = lambda limit=100: []
    get_trust_profiles: Callable[[], list[TrustProfile]] = lambda: []
    get_software_passports: Callable[[], list[dict[str, Any]]] = lambda: []
    get_agents: Callable[[], list[dict[str, Any]]] = lambda: []
    get_tasks: Callable[[], list[dict[str, Any]]] = lambda: []
    revoke_task: Optional[Callable[[str, str], dict[str, Any]]] = None
    get_knowledge_sources: Callable[[], list[dict[str, Any]]] = lambda: []
    get_knowledge_packs: Callable[[], list[dict[str, Any]]] = lambda: []
    revoke_pack: Optional[Callable[[str, Optional[str], str], dict[str, Any]]] = None
    get_exposures: Callable[[], list[dict[str, Any]]] = lambda: []
    get_knowledge_health: Callable[[], dict[str, Any]] = lambda: {}
    get_feedback: Callable[[], list[dict[str, Any]]] = lambda: []
    submit_feedback: Optional[Callable[[dict[str, Any]], dict[str, Any]]] = None
    review_feedback: Optional[Callable[[str, dict[str, Any]], dict[str, Any]]] = None
    get_enterprise_overview: Callable[[], dict[str, Any]] = lambda: {
        "org_count": 0,
        "endpoint_count": 0,
        "active_policy_count": 0,
        "receipt_count": 0,
    }
    inbox: SecurityInbox = field(default_factory=SecurityInbox)
    simulator: PolicySimulator = field(default_factory=PolicySimulator)
    get_settings: Callable[[], dict[str, Any]] = lambda: {
        "proxy_bind": "127.0.0.1:8080",
        "dashboard_bind": "127.0.0.1:8088",
        "model_name": "Qwen/Qwen3.5-0.8B",
        "model_revision": "unconfigured",
        "prompt_version": "0.1.0",
        "policy_version": "0.1.0",
        "knowledge_version": 0,
        "retention_raw_hours": 24,
        "retention_agg_days": 30,
        "max_inspect_bytes": 1048576,
        "supported_boundaries": ["HTTP/1.1", "HTTPS (demo CA)"],
        "unsupported_boundaries": ["QUIC/HTTP3", "Pinned TLS", "Non-HTTP TCP/UDP", "Streaming SSE (>cap)"],
    }
    errors: list[str] = field(default_factory=list)


def create_app(state: Optional[DashboardState] = None) -> FastAPI:
    """Create the MIRA Intelligence Hub FastAPI application."""
    st = state or DashboardState()
    app = FastAPI(title="MIRA Intelligence Hub", version="0.1.0")
    app.state.mira = st

    @app.get("/", response_class=HTMLResponse)
    def index():
        html_path = STATIC_DIR / "index.html"
        if not html_path.is_file():
            raise HTTPException(status_code=500, detail="Dashboard UI asset missing")
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    @app.get("/enterprise", response_class=HTMLResponse)
    def enterprise_index():
        html_path = STATIC_DIR / "enterprise.html"
        if not html_path.is_file():
            raise HTTPException(status_code=500, detail="Enterprise Hub UI asset missing")
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    @app.get("/api/enterprise/overview")
    def enterprise_overview():
        return st.get_enterprise_overview()

    @app.get("/api/health")
    async def health():
        kv = None
        if st.knowledge_store is not None:
            try:
                row = st.knowledge_store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()
                kv = row[0] if row else 0
            except Exception as exc:
                return {"status": "degraded", "knowledge_version": None, "error": str(exc)}
        return {"status": "ok", "knowledge_version": kv, "errors": st.errors}

    @app.get("/api/overview")
    def overview():
        metrics = st.get_metrics()
        total_cache = metrics.cache_hits + metrics.cache_misses
        cache_hit_rate = (metrics.cache_hits / total_cache) if total_cache > 0 else 0.0
        llm_rate = (metrics.model_invocations / metrics.observed_flows) if metrics.observed_flows > 0 else 0.0
        return {
            "metrics": metrics.model_dump(mode="json"),
            "derived": {
                "cache_hit_rate": round(cache_hit_rate, 4),
                "llm_invocation_rate": round(llm_rate, 4),
            },
        }

    @app.get("/api/trust")
    def list_trust():
        profiles = st.get_trust_profiles()
        return {"profiles": [p.model_dump(mode="json") for p in profiles], "count": len(profiles)}

    @app.get("/api/trust/{scope}")
    def get_trust(scope: str):
        for p in st.get_trust_profiles():
            if p.scope == scope:
                return p.model_dump(mode="json")
        raise HTTPException(status_code=404, detail=f"No trust profile for scope: {scope}")

    @app.get("/api/software")
    def list_software():
        items = st.get_software_passports()
        return {"software": items, "count": len(items)}

    @app.get("/api/software/{software_id}")
    def get_software(software_id: str):
        for item in st.get_software_passports():
            if item.get("software_id") == software_id:
                return item
        raise HTTPException(status_code=404, detail=f"No software passport for: {software_id}")

    @app.get("/api/events")
    def list_events(limit: int = Query(default=100, ge=1, le=500)):
        events = st.get_events(limit)
        return {"events": [e.model_dump(mode="json") for e in events], "count": len(events)}

    @app.get("/api/inbox")
    def list_inbox(limit: int = Query(default=200, ge=1, le=500)):
        events = st.get_events(limit)
        cases = st.inbox.build_cases(events)
        return {"cases": [c.model_dump(mode="json") for c in cases], "count": len(cases)}

    @app.post("/api/inbox/{case_id}/review")
    def review_inbox_case(case_id: str, req: InboxReviewRequest):
        st.inbox.set_review_status(case_id, req.status)
        return {"case_id": case_id, "review_status": req.status}

    @app.post("/api/simulator/run")
    def run_policy_sim(req: SimRequest):
        events = st.get_events(200)
        cfg = PolicyConfig(
            denylisted_hosts=set(req.denylisted_hosts),
            enforce_allowlist=req.enforce_allowlist,
            allowlisted_hosts=set(req.allowlisted_hosts),
        )
        res = st.simulator.simulate(events, cfg)
        return {
            "total": res.total,
            "unchanged": res.unchanged,
            "newly_denied": res.newly_denied,
            "newly_held": res.newly_held,
            "newly_allowed": res.newly_allowed,
            "unknown": res.unknown,
            "affected_destinations": res.affected_destinations,
            "diffs": [d.model_dump(mode="json") for d in res.diffs],
        }

    @app.post("/api/knowledge/search")
    async def knowledge_search(req: RetrievalQuery):
        store = st.knowledge_store
        owned = False
        if store is None and st.knowledge_db_path:
            store = KnowledgeStore(st.knowledge_db_path)
            owned = True
        if store is None:
            raise HTTPException(status_code=503, detail="KnowledgeStore unavailable")
        try:
            res = store.search(
                query=req.query,
                keys=req.keys,
                scope=req.scope,
                mode=req.mode.value if isinstance(req.mode, RetrievalMode) else str(req.mode),
                top_k=req.top_k,
                hops=req.hops,
                max_nodes=req.max_nodes,
                min_cosine=req.min_cosine,
            )
            return res
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        finally:
            if owned:
                store.close()

    @app.get("/api/settings")
    async def settings():
        data = dict(st.get_settings())
        if st.knowledge_store is not None:
            try:
                row = st.knowledge_store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()
                data["knowledge_version"] = row[0] if row else 0
            except Exception:
                pass
        return data

    @app.get("/api/agents")
    def list_agents():
        return {"agents": st.get_agents()}

    @app.get("/api/tasks")
    def list_tasks():
        return {"tasks": st.get_tasks()}

    def _require_admin(x_mira_admin_token: Optional[str]) -> None:
        if st.admin_token and x_mira_admin_token != st.admin_token:
            raise HTTPException(status_code=401, detail="Unauthorized management operation")

    @app.post("/api/tasks/{task_id}/revoke")
    def revoke_agent_task(
        task_id: str,
        req: TaskRevokeRequest,
        x_mira_admin_token: Optional[str] = Header(default=None),
    ):
        _require_admin(x_mira_admin_token)
        if st.revoke_task is None:
            raise HTTPException(status_code=503, detail="Task lifecycle manager unavailable")
        result = st.revoke_task(task_id, req.reason)
        if not result.get("found", True):
            raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
        return result

    @app.get("/api/knowledge/sources")
    def list_knowledge_sources():
        return {"sources": st.get_knowledge_sources()}

    @app.get("/api/knowledge/packs")
    def list_knowledge_packs():
        return {"packs": st.get_knowledge_packs()}

    @app.post("/api/knowledge/packs/revoke")
    def revoke_knowledge_pack(
        req: PackRevokeRequest,
        x_mira_admin_token: Optional[str] = Header(default=None),
    ):
        _require_admin(x_mira_admin_token)
        if st.revoke_pack is None:
            raise HTTPException(status_code=503, detail="Pack manager unavailable")
        return st.revoke_pack(req.pack_id, req.version, req.reason)

    @app.get("/api/knowledge/exposures")
    def list_exposures():
        return {"exposures": st.get_exposures()}

    @app.get("/api/knowledge/health")
    def knowledge_health():
        return st.get_knowledge_health()

    @app.get("/api/feedback")
    def list_feedback():
        return {"feedback": st.get_feedback()}

    @app.post("/api/feedback")
    def submit_feedback_item(req: FeedbackSubmitRequest):
        if st.submit_feedback is None:
            raise HTTPException(status_code=503, detail="Feedback store unavailable")
        return st.submit_feedback(req.model_dump())

    @app.post("/api/feedback/{feedback_id}/review")
    def review_feedback_item(
        feedback_id: str,
        req: FeedbackReviewRequest,
        x_mira_admin_token: Optional[str] = Header(default=None),
    ):
        _require_admin(x_mira_admin_token)
        if st.review_feedback is None:
            raise HTTPException(status_code=503, detail="Feedback store unavailable")
        res = st.review_feedback(feedback_id, req.model_dump())
        if not res.get("found", True):
            raise HTTPException(status_code=404, detail=f"Feedback not found: {feedback_id}")
        return res

    return app
