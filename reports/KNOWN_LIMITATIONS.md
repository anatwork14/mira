# MIRA Known Limitations (MVP v0.1)

1. **Docker Daemon Not Running During Session:** `docker/docker-compose.yml`, `docker/target/server.py`, and `docker/ca/generate_demo_ca.sh` are implemented and syntax-checked, but live multi-container Docker Compose execution was not run because the host Docker daemon was stopped.
2. **Local Model Weights Not Downloaded:** `mira/ai/classifier.py` and `mira/embedding.py` are implemented and unit-tested against strict schemas/fixtures, but live `Qwen/Qwen3.5-0.8B` (`llama-server`) and `intfloat/multilingual-e5-small` weights were not downloaded in this session.
3. **Host `mitmproxy` Runtime:** `MiraProxyAddon` is implemented and thoroughly unit-tested with mock `mitmproxy` flows; live `mitmdump` container interception awaits Docker Compose startup.
4. **Heuristic Trust Score:** Dynamic Trust Score is an uncalibrated evidence-weighted heuristic, never a probability of safety or an authorization grant.
5. **Post-MVP Scope Deferred:** Phase 6 (Temporal Observation Graph, `M19–M20`) is intentionally deferred until after MVP gates.
6. **Sub-agent `haiku` (`wB:p4`):** `Claude Code` in `wB:p4` was logged out (`/login` required), so `M14` (`benchmarks/`) was completed by Hydrogen.
