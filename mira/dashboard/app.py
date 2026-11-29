"""MIRA Intelligence Hub — FastAPI backend (Milestone M12).

Binds to 127.0.0.1 by default. Serves real backend telemetry, trust profiles,
security events/receipts, 6-mode KnowledgeStore search, and system health.
Never fabricates charts or metrics when data is absent.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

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


class LabTrustCalcRequest(BaseModel):
    scope: str = Field(..., min_length=1, max_length=256)
    evidence_ids: list[str] = Field(default_factory=list, max_length=20)


class LabAssessRequest(BaseModel):
    url: str = Field(default="https://example.com/", max_length=1024)
    http_method: str = Field(default="GET", max_length=16)
    direction: str = Field(default="REQUEST", max_length=16)
    body_text: str = Field(default="", max_length=4096)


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
    get_event: Optional[Callable[[str], Optional[SecurityEvent]]] = None
    get_trace: Optional[Callable[[str], Optional[dict[str, Any]]]] = None
    list_traces: Callable[[int], list[dict[str, Any]]] = lambda limit=50: []
    list_logs: Callable[..., list[dict[str, Any]]] = lambda **kwargs: []
    get_temporal_graph: Callable[[int], dict[str, Any]] = lambda limit=80: {"nodes": [], "edges": [], "stats": {}}
    get_runtime_metrics: Callable[[], dict[str, Any]] = lambda: {}
    get_model_metrics: Callable[[], dict[str, Any]] = lambda: {}
    get_retrieval_metrics: Callable[[], dict[str, Any]] = lambda: {}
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
    app = FastAPI(title="MIRA Intelligence Hub", version="0.8.0-beta.3")
    app.state.mira = st

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none';",
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    dist_dir = STATIC_DIR / "dist"
    if (dist_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="ui-assets")

    def _serve_spa(fallback_name: str) -> HTMLResponse:
        spa_index = dist_dir / "index.html"
        if spa_index.is_file():
            return HTMLResponse(spa_index.read_text(encoding="utf-8"))
        html_path = STATIC_DIR / fallback_name
        if not html_path.is_file():
            raise HTTPException(status_code=500, detail=f"UI asset missing: {fallback_name}")
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    @app.get("/", response_class=HTMLResponse)
    def index():
        return _serve_spa("index.html")

    @app.get("/enterprise", response_class=HTMLResponse)
    def enterprise_index():
        return _serve_spa("enterprise.html")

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
            mode_str = req.mode.value if isinstance(req.mode, RetrievalMode) else str(req.mode)
            res = store.search(
                query=req.query,
                keys=req.keys,
                scope=req.scope,
                mode=mode_str,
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

    @app.post("/api/knowledge/adaptive")
    async def knowledge_adaptive(req: RetrievalQuery):
        from mira.ai.adaptive_retrieval import AdaptiveRetriever

        store = st.knowledge_store
        owned = False
        if store is None and st.knowledge_db_path:
            store = KnowledgeStore(st.knowledge_db_path)
            owned = True
        if store is None:
            raise HTTPException(status_code=503, detail="KnowledgeStore unavailable")
        try:
            subject = req.keys[0] if req.keys else "domain:unknown.local"
            q_cls = "software_identity" if subject.startswith("software:") else "domain_reputation"
            out = AdaptiveRetriever(store).retrieve(req, query_class=q_cls, subject=subject)
            return {
                "hits": [h.model_dump(mode="json") for h in out.result.hits],
                "direct_matches": out.result.direct_matches,
                "requested_mode": "adaptive",
                "effective_mode": out.telemetry.selected_path,
                "semantic_status": out.result.semantic_status,
                "embedding_backend": getattr(store.embedder, "_backend", None) if store.embedder else None,
                "embedding_invoked": out.telemetry.semantic_invoked,
                "graph_expanded": out.telemetry.graph_count > 0,
                "sufficiency_status": out.sufficiency.status.value,
                "requires_hold": out.sufficiency.requires_hold,
                "degraded_reason": out.sufficiency.reason,
                "version": out.telemetry.knowledge_version,
            }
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

    @app.get("/api/activity")
    def list_activity(
        decision: Optional[str] = Query(default=None),
        direction: Optional[str] = Query(default=None),
        category: Optional[str] = Query(default=None),
        q: Optional[str] = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ):
        events = st.get_events(limit)
        items = []
        q_lower = (q or "").strip().lower()
        for ev in events:
            dumped = ev.model_dump(mode="json")
            eff_dec = dumped.get("response_decision") or dumped.get("request_decision") or ""
            if decision and eff_dec.upper() != decision.upper():
                continue
            if direction == "RESPONSE" and not dumped.get("response_decision"):
                continue
            if direction == "REQUEST" and dumped.get("response_decision"):
                continue
            if category and category.upper() not in [c.upper() for c in dumped.get("categories", [])]:
                continue
            if q_lower:
                hay = f"{dumped.get('canonical_host','')} {' '.join(dumped.get('reason_codes',[]))} {dumped.get('event_id','')}".lower()
                if q_lower not in hay:
                    continue
            items.append(dumped)
        return {"events": items, "count": len(items)}

    @app.get("/api/activity/stream")
    async def stream_activity(last_id: Optional[str] = Query(default=None), once: bool = Query(default=False)):
        async def event_gen():
            seen_id = last_id
            for _ in range(1 if once else 30):
                events = st.get_events(25)
                batch = []
                for ev in events:
                    if ev.event_id == seen_id:
                        break
                    batch.append(ev.model_dump(mode="json"))
                if batch:
                    seen_id = batch[0]["event_id"]
                    for item in reversed(batch):
                        yield f"id: {item['event_id']}\ndata: {json.dumps(item)}\n\n"
                else:
                    yield ": heartbeat\n\n"
                if once:
                    break
                await asyncio.sleep(1.0)

        return StreamingResponse(event_gen(), media_type="text/event-stream")

    @app.get("/api/events/{event_id}")
    def get_event_detail(event_id: str):
        ev = st.get_event(event_id) if st.get_event else None
        if ev is None:
            for item in st.get_events(200):
                if item.event_id == event_id:
                    ev = item
                    break
        if ev is None:
            raise HTTPException(status_code=404, detail=f"Event not found: {event_id}")
        trace = st.get_trace(ev.flow_id) if st.get_trace else None
        return {"event": ev.model_dump(mode="json"), "trace": trace}

    @app.get("/api/traces")
    def list_traces(limit: int = Query(default=50, ge=1, le=200)):
        traces = st.list_traces(limit)
        return {"traces": traces, "count": len(traces)}

    @app.get("/api/traces/{trace_or_flow_id}")
    def get_trace_detail(trace_or_flow_id: str):
        trace = st.get_trace(trace_or_flow_id) if st.get_trace else None
        if trace is None:
            raise HTTPException(status_code=404, detail=f"Trace not found: {trace_or_flow_id}")
        return trace

    @app.get("/api/logs")
    def list_logs(
        service: Optional[str] = Query(default=None),
        level: Optional[str] = Query(default=None),
        correlation_id: Optional[str] = Query(default=None),
        q: Optional[str] = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ):
        logs = st.list_logs(service=service, level=level, correlation_id=correlation_id, q=q, limit=limit)
        return {"logs": logs, "count": len(logs)}

    @app.get("/api/logs/stream")
    async def stream_logs(once: bool = Query(default=False)):
        async def log_gen():
            seen: set[str] = set()
            for _ in range(1 if once else 30):
                items = st.list_logs(limit=25)
                fresh = [x for x in reversed(items) if x["log_id"] not in seen]
                for item in fresh:
                    seen.add(item["log_id"])
                    yield f"id: {item['log_id']}\ndata: {json.dumps(item)}\n\n"
                if not fresh:
                    yield ": heartbeat\n\n"
                if once:
                    break
                await asyncio.sleep(1.0)

        return StreamingResponse(log_gen(), media_type="text/event-stream")

    @app.get("/api/metrics/runtime")
    def metrics_runtime():
        return st.get_runtime_metrics()

    @app.get("/api/metrics/models")
    def metrics_models():
        return st.get_model_metrics()

    @app.get("/api/metrics/retrieval")
    def metrics_retrieval():
        return st.get_retrieval_metrics()

    @app.get("/api/knowledge/graph")
    def knowledge_graph(
        node: Optional[str] = Query(default=None),
        q: Optional[str] = Query(default=None),
        max_nodes: int = Query(default=30, ge=1, le=60),
    ):
        store = st.knowledge_store
        owned = False
        if store is None and st.knowledge_db_path:
            store = KnowledgeStore(st.knowledge_db_path)
            owned = True
        if store is None:
            raise HTTPException(status_code=503, detail="KnowledgeStore unavailable")
        try:
            db = store.db
            rev = db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
            nodes: dict[str, dict[str, Any]] = {}
            edges: list[dict[str, Any]] = []
            seen_edges: set[tuple[str, str, str, str]] = set()

            def _add_node(nid: str, ev_id: Optional[str] = None, label: Optional[str] = None) -> None:
                if nid in nodes or len(nodes) >= max_nodes:
                    return
                kind = nid.split(":", 1)[0] if ":" in nid else "entity"
                nodes[nid] = {"id": nid, "kind": kind, "label": label or nid, "evidence_id": ev_id}

            if node:
                rows = db.execute(
                    "SELECT x.src, x.dst, x.relation, x.evidence_id, e.verified, e.source FROM edge x JOIN evidence e ON e.id = x.evidence_id WHERE x.src = ? OR x.dst = ? LIMIT 40",
                    (node, node),
                ).fetchall()
            elif q:
                like = f"%{q.strip()}%"
                rows = db.execute(
                    "SELECT x.src, x.dst, x.relation, x.evidence_id, e.verified, e.source FROM edge x JOIN evidence e ON e.id = x.evidence_id WHERE x.src LIKE ? OR x.dst LIKE ? LIMIT 40",
                    (like, like),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT x.src, x.dst, x.relation, x.evidence_id, e.verified, e.source FROM edge x JOIN evidence e ON e.id = x.evidence_id WHERE x.relation = 'OFFICIAL_SOURCE_FOR' OR x.src IN ('software:python','software:vscode','software:docker','software:firefox','software:git') LIMIT 30"
                ).fetchall()

            for r in rows:
                _add_node(r["src"], r["evidence_id"])
                _add_node(r["dst"], r["evidence_id"])
                ekey = (r["src"], r["dst"], r["relation"], r["evidence_id"])
                if r["src"] in nodes and r["dst"] in nodes and ekey not in seen_edges:
                    seen_edges.add(ekey)
                    edges.append(
                        {
                            "source": r["src"],
                            "target": r["dst"],
                            "relation": r["relation"],
                            "evidence_id": r["evidence_id"],
                            "verified": bool(r["verified"]),
                            "provenance": r["source"],
                        }
                    )
            return {"knowledge_version": int(rev), "nodes": list(nodes.values()), "edges": edges, "bounded_max_nodes": max_nodes}
        finally:
            if owned:
                store.close()

    @app.get("/api/temporal/graph")
    def temporal_graph(limit: int = Query(default=60, ge=1, le=200)):
        return st.get_temporal_graph(limit)

    @app.post("/api/lab/trust-calc")
    def lab_trust_calc(req: LabTrustCalcRequest):
        from mira.ai.trust import compute_trust
        from mira.knowledge.live_bootstrap import query_trust_evidence

        store = st.knowledge_store
        owned = False
        if store is None and st.knowledge_db_path:
            store = KnowledgeStore(st.knowledge_db_path)
            owned = True
        if store is None:
            return compute_trust(req.scope, []).model_dump(mode="json")
        try:
            kv = store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
            ev = query_trust_evidence(store, req.scope)
            return {
                "read_only": True,
                "profile": compute_trust(req.scope, ev, knowledge_version=int(kv)).model_dump(mode="json"),
                "matched_evidence": [e.model_dump(mode="json") for e in ev],
            }
        finally:
            if owned:
                store.close()

    @app.post("/api/lab/assess")
    def lab_assess(req: LabAssessRequest):
        from mira.ai.trust import compute_trust
        from mira.contracts import Direction, InspectionStatus, SecurityObservation, TrafficFeatures
        from mira.knowledge.live_bootstrap import query_hybrid_trust_evidence
        from mira.policy.engine import PolicyEngine, redact_secrets, sanitize_for_retrieval
        from mira.proxy.normalizer import canonicalize_url

        norm = canonicalize_url(req.url)
        direction = Direction.RESPONSE if req.direction.upper() == "RESPONSE" else Direction.REQUEST
        redacted = redact_secrets(req.body_text)
        retrieval_safe_text = sanitize_for_retrieval(req.body_text)
        feats = TrafficFeatures(
            flow_id="lab-sandbox",
            direction=direction,
            scheme=norm.scheme,
            port=norm.port,
            canonical_host=norm.canonical_host,
            canonical_origin=norm.canonical_origin,
            http_method=req.http_method.upper(),
            path_summary=norm.path_summary,
            inspection_status=InspectionStatus.INSPECTED,
            sanitized_excerpt=redacted[:512],
        )
        obs = SecurityObservation(
            flow_id="lab-sandbox",
            direction=direction,
            features=feats,
            exact_keys=[k for k in norm.exact_keys if k.startswith(("domain:", "url:"))],
        )

        store = st.knowledge_store
        owned = False
        if store is None and st.knowledge_db_path:
            store = KnowledgeStore(st.knowledge_db_path)
            owned = True
        ev_records: list[Any] = []
        ev_provenance: list[dict[str, Any]] = []
        kb_rev = 0
        try:
            if store is not None:
                ev_records, ev_provenance, kb_rev = query_hybrid_trust_evidence(
                    store, norm.canonical_origin or norm.canonical_host, retrieval_safe_text[:256]
                )
        finally:
            if owned and store is not None:
                store.close()

        trust_profile = compute_trust(norm.canonical_host, ev_records, knowledge_version=kb_rev) if ev_records else None
        ev_ids = [p["evidence_id"] for p in ev_provenance]
        dec = PolicyEngine().evaluate(
            obs,
            raw_text_for_scan=req.body_text,
            trust_profile=trust_profile,
            evidence_ids=ev_ids,
        )
        if dec.reason_codes and not ev_provenance:
            decision_basis = "policy_only"
        elif ev_provenance and (trust_profile is not None and trust_profile.status.value != "UNKNOWN"):
            decision_basis = "verified_evidence"
        elif ev_provenance:
            decision_basis = "uncertain_evidence"
        else:
            decision_basis = "policy_only"
        return {
            "sandbox": True,
            "network_dispatched": False,
            "retrieval_mode": "hybrid_graph" if st.knowledge_store or st.knowledge_db_path else "unavailable",
            "knowledge_revision": kb_rev,
            "decision_basis": decision_basis,
            "evidence_ids": dec.evidence_ids,
            "evidence_sources": ev_provenance,
            "trust_assessment": trust_profile.model_dump(mode="json") if trust_profile else None,
            "features": feats.model_dump(mode="json"),
            "decision": dec.model_dump(mode="json"),
        }

    import os
    from mira.adaptive_runtime import RuntimeProfile, SharedRuntimeSupervisor
    from mira.governance import GovernanceStore, ToolTrustPassport

    _supervisor = SharedRuntimeSupervisor()
    _gov_db = os.environ.get("MIRA_GOVERNANCE_DB", ":memory:")
    _gov = GovernanceStore(_gov_db)

    @app.get("/api/runtime/supervisor")
    def runtime_supervisor_get():
        return _supervisor.snapshot()

    @app.post("/api/runtime/profile")
    def runtime_supervisor_profile(req: dict[str, Any]):
        prof_raw = str(req.get("profile", "balanced")).lower()
        try:
            prof = RuntimeProfile(prof_raw)
        except ValueError:
            raise HTTPException(status_code=400, detail="Unsupported profile; use lite, adaptive, or balanced")
        return _supervisor.set_profile(prof)

    @app.get("/api/governance/approvals")
    def governance_approvals():
        return {"approvals": _gov.list_approvals()}

    @app.post("/api/governance/approvals/{approval_id}/decide")
    def governance_decide_approval(
        approval_id: str,
        req: dict[str, Any],
        x_mira_admin_token: Optional[str] = Header(default=None),
    ):
        _require_admin(x_mira_admin_token)
        decision = str(req.get("decision", ""))
        ok, code = _gov.decide_approval(approval_id, decision)
        if not ok:
            raise HTTPException(status_code=400, detail=code)
        return {"ok": True, "approval_id": approval_id, "status": code}

    @app.get("/api/governance/tool-passports")
    def governance_tool_passports():
        sample = ToolTrustPassport(
            publisher_provenance="verified:mira-lab",
            server_identity="synth",
            package_integrity="local-binary",
            tool_schema_integrity="sha256:verified",
            reviewed_capabilities=["read"],
            known_side_effects=["increments_synthetic_counter"],
            vulnerability_evidence=[],
            evidence_coverage="SUFFICIENT",
            task_authorization="task-gw-1",
            current_tool_revision="1.0.0",
        )
        return {"passports": [sample.model_dump(mode="json")]}

    return app
