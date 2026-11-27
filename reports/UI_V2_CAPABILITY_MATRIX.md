# MIRA Intelligence Hub 2.0 — Capability & Traceability Matrix (UI00)

| Feature | Implementation | API | Data Source | UI Component | Permission | Test |
|---|---|---|---|---|---|---|
| Security Overview | `mira/runtime.py` + `app.py` | `GET /api/overview`, `/api/activity` | `TelemetryStore` + `KnowledgeStore` | `OverviewPage.tsx` (ECharts) | Read | `test_dashboard.py`, `test_hub_v2.py` |
| Live Activity & SSE | `app.py` | `GET /api/activity`, `/api/activity/stream`, `/api/events/{id}` | `TelemetryStore.security_events` | `ActivityPage.tsx` + `DetailDrawer` | Read (sanitized) | `test_hub_v2.py` |
| Trust & Software Explorer | `live_bootstrap.py`, `catalog.py` | `GET /api/trust`, `/api/software` | `ReviewedSoftwareCatalog` (130) + `KnowledgeStore` | `TrustSoftwarePage.tsx` | Read | `test_live_bootstrap.py` |
| Knowledge Graph | `app.py` | `GET /api/knowledge/graph` | `KnowledgeStore.edge` + `evidence` | `KnowledgeGraphPage.tsx` (Cytoscape) | Read (bounded <=60) | `test_hub_v2.py` |
| Temporal Explorer | `runtime.py`, `observation_graph.py` | `GET /api/temporal/graph` | `ObservationGraph` SQLite | `TemporalTracePage.tsx` | Read | `test_hub_v2.py` |
| Request Trace Waterfall | `router.py`, `telemetry.py` | `GET /api/traces`, `/api/traces/{id}` | `TelemetryStore.request_traces` | `TemporalTracePage.tsx` | Read | `test_hub_v2.py` |
| Structured Log Explorer | `router.py`, `telemetry.py` | `GET /api/logs`, `/api/logs/stream` | `TelemetryStore.structured_logs` | `DevOpsLogsPage.tsx` | Read (allowlisted) | `test_hub_v2.py` |
| AI & Runtime Metrics | `runtime.py` | `GET /api/metrics/{runtime,models,retrieval}` | `TelemetryStore` + `KnowledgeStore` | `DevOpsLogsPage.tsx` | Read | `test_hub_v2.py` |
| Intelligence Lab | `app.py`, `PolicyEngine`, `compute_trust` | `POST /api/knowledge/search`, `/api/lab/trust-calc`, `/api/lab/assess`, `/api/simulator/run` | `KnowledgeStore` + `PolicyEngine` | `LabInboxPage.tsx` | Read-only / Sandbox | `test_hub_v2.py` |
| Security Inbox | `mira/dashboard/inbox.py` | `GET /api/inbox`, `POST /api/inbox/{id}/review`, `/api/feedback` | `TelemetryStore` + `SecurityFeedbackStore` | `LabInboxPage.tsx` | Review / Admin | `test_dashboard.py` |
| Agents & Admin | `runtime.py`, `TaskLifecycleManager` | `GET /api/agents`, `/api/tasks`, `POST /api/tasks/{id}/revoke` | `agent_auth.db`, `task_manifest.db` | `AgentsAdminPage.tsx` | `X-MIRA-Admin-Token` | `test_dashboard.py` |
