# MIRA Architecture (MVP)

MIRA is structured into five logical planes implemented as modular Python packages and Docker services (not distributed microservices):

1. **Data Plane (`mira/proxy/`):** `mitmproxy` forward proxy addon + URL/scope normalizer + bounded body inspector + deterministic policy enforcer + security receipt emitter. Enforces `ALLOW` / `WARN` / `DENY` independently on both request and response directions.
2. **Intelligence Plane (`mira/ai/`):** Local `llama.cpp` (`llama-server`) running quantized `Qwen/Qwen3.5-0.8B` (non-thinking, constrained JSON) + versioned prompt registry + Dynamic Trust Score engine. Advisory only; never grants permissions.
3. **Knowledge & Memory Plane (`mira/retrieval.py`, `mira/embedding.py`, `mira/knowledge/`):** SQLite WAL + FTS5 BM25 + local `intfloat/multilingual-e5-small` dense vectors + RRF + bounded 1-2 hop directed GraphRAG + versioned knowledge ingestion/revocation.
4. **Product & Control Plane (`mira/dashboard/`):** FastAPI + lightweight responsive HTML/JS/CSS dashboard bound to `127.0.0.1` serving Overview, Digital Trust Passport, Security Events, Knowledge Intelligence, and Settings/System Health.
5. **Infrastructure Plane (`docker/`, `mira/storage/`):** Docker Compose with isolated `client_net`, `target_net`, and `control_net`; SQLite WAL operational telemetry (zero raw bodies/credentials/cookies/Authorization headers); resource governor.

All cross-plane data flows use the frozen Pydantic contracts in `mira/contracts.py`.
