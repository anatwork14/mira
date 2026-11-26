# M35/M36 live qualification

Status: harness validated offline; actual Qwen/E5 qualification NOT VERIFIED.
Task MIRA-M35-M36-SOL-001, branch feat/mira-ai-knowledge, base cae8e768dc689d7570fb350ef93a62b71e9c315b.

Sandbox attempt to read public Hugging Face metadata failed once:
`URLError: <urlopen error [Errno 8] nodename nor servname provided, or not known>`.
No retry. Host `llama-server` and `sentence_transformers` are absent. No weights
were downloaded, dependencies installed, container started, or live metrics invented.

## Host commands (Hydrogen)

Execute from `/Users/teobun/Desktop/workspace/projects/mira-wt-ai`. All model
network operations happen explicitly in the downloader, never during inference.
No Hugging Face token is needed. Review the generated lock and preserve it with
reports. Resolve captures full upstream commit SHAs; downloads subsequently use
only those commits. GGUF/safetensors SHA256 is checked against upstream LFS metadata;
small Git files are checked against their pinned Git blob IDs, then SHA256-locked.
Offline verification checks every file's size and SHA256. The lock is provenance
from HTTPS upstream metadata, not a maintainer signature or independent attestation.

```sh
python3 -m venv .venv-live
.venv-live/bin/python -m pip install -r benchmarks/requirements-live.txt
mkdir -p reports/live
.venv-live/bin/python -m pip freeze > reports/live/pip-freeze.txt
.venv-live/bin/python scripts/download_models.py --resolve --lock reports/live/models.lock.json
.venv-live/bin/python scripts/download_models.py --download --lock reports/live/models.lock.json --root models
.venv-live/bin/python scripts/download_models.py --verify --lock reports/live/models.lock.json --root models
docker pull ghcr.io/ggml-org/llama.cpp:server
.venv-live/bin/python scripts/prepare_llm_env.py --lock reports/live/models.lock.json --models models --quantization Q4_K_M --output reports/live/q4.env
.venv-live/bin/python scripts/prepare_llm_env.py --lock reports/live/models.lock.json --models models --quantization Q8_0 --output reports/live/q8.env
.venv-live/bin/python -m benchmarks.qualify_qwen --lock reports/live/models.lock.json --models models --quantization Q4_K_M --compose docker/llm/compose.yml --env-file reports/live/q4.env --repeats 3 --output reports/live/m35-q4.json
```

The runner refuses an existing `mira-llm` container or occupied port; it never replaces
peers. It starts the fresh runtime, measures load-to-ready, runs synthetic cases,
and stops its own container. After inspecting the stopped Q4 container, Hydrogen
must remove **only that stopped qualification container** before the Q8 run:

```sh
docker inspect mira-llm > reports/live/q4-container-inspect.json
docker rm mira-llm
.venv-live/bin/python -m benchmarks.qualify_qwen --lock reports/live/models.lock.json --models models --quantization Q8_0 --compose docker/llm/compose.yml --env-file reports/live/q8.env --repeats 3 --output reports/live/m35-q8.json
docker inspect mira-llm > reports/live/q8-container-inspect.json
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv-live/bin/python -m benchmarks.qualify_retrieval --lock reports/live/models.lock.json --models models --k 5 --output reports/live/m36-k5.json
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv-live/bin/python -m benchmarks.qualify_retrieval --lock reports/live/models.lock.json --models models --k 3 --output reports/live/m36-k3.json
```

The image tag is used only to acquire a candidate; `prepare_llm_env.py` pins its
actual repository digest in both env files. Preserve these files and image inspect
outputs. Runtime flags follow upstream server documentation; actual compatibility
with the resolved image and GGUF remains a host gate. If the candidate lacks flags
or architecture support, preserve failure evidence and return the exact error;
do not silently switch models or drop constrained JSON. Docker CPU does not measure
macOS Metal acceleration. No existing proxy Compose file is changed.

For an already installed native llama-server, replace `--compose ... --env-file ...`
with `--native-server /absolute/path/to/llama-server`. It launches and terminates only
its own child. `--existing` leaves startup and server RAM null unless `--server-pid`
is supplied; caller must independently establish the running model identity.
Readiness polls only startup refusal/timeouts/HTTP 503; permission and DNS failures
abort without retries. Classification makes one request per case, never retries a
failed request. Outputs refuse to overwrite prior evidence.

## Measurement definitions and interpretation

M35 has 12 frozen synthetic cases, EN+VI, repeated with cache_prompt=false, seed=0,
temperature=0. Reports include model bytes/hash/revision, source hashes, environment,
first request and warm e2e, server-reported prefill/decode timings, structured schema
and citation validity, and separately labeled synthetic label correctness. Missing
timing fields stay null, never estimated. MEASURED means a live measurement completed,
not an independently approved accuracy/latency gate. No acceptance thresholds were
invented. JSON failure or missing required timing/load/RAM measurements exits nonzero; missing measurements are PARTIAL_MEASUREMENTS. Raw prompts/responses are not exported.

Load-to-ready includes startup/readiness overhead and OS-cached disk state; it is not
an uncached filesystem benchmark. Native RAM uses a 50ms sampled process-tree RSS
lower bound starting immediately after spawn. Docker uses Linux cgroup memory.peak
including file cache, with null if unavailable. These are distinct measurements.

M36 loads actual pre-downloaded LocalE5 (384-dimensional normalized embeddings,
query:/passage: prefixes, max sequence length 256). It indexes 20 synthetic documents
including temporal/scope/revocation negative controls, then scores 20 EN/VI queries
against frozen graded qrels, with and without exact keys. Measures model load,
indexing time, process-tree sampled peak RSS, DB+WAL bytes and per-query latency.

| Configuration | Method |
|---|---|
| R0 | exact |
| R1 | lexical FTS5/BM25 |
| R2 | semantic LocalE5 |
| R3 | lexical+dense RRF (hybrid) |
| R4 | graph |
| R5 | hybrid_graph, two hops |
| R5_hops_0 / R5_hops_1 | graph traversal hop ablations |
| R5_no_edges | remove graph edges, retain entity attachments, new knowledge version |

Every mode uses identical qrels, query scope, time, K and base evidence snapshot.
R3 vs R5 isolates adding graph expansion to the same hybrid query. Graph-only R4
cannot infer seeds for no-key paraphrases; empty rankings remain in denominators.
All mode rows report IDs, graph provenance, semantic status and truncation. Dense
unavailable/partial index, stale/revoked/cross-scope hits and invalid path provenance
fail qualification. Metrics include macro Recall@K, Precision@K (denominator K),
MRR@K and graded nDCG@K; report all/en/vi, plus graph-minus-hybrid deltas. No corpus
or parameter tuning occurs during scoring. Unit-test fixture encoders are explicitly
excluded from actual live reports.

Labels/qrels await independent review. This tiny corpus establishes live wiring and
reproducible measurements; it cannot establish security generalization, superiority,
production readiness or universal detection. The integration owner must review
reports and define/approve milestone gates separately.

## Local verification

`python3 -m pytest benchmarks/test_live_qualification.py -q`: 6 passed.
`python3 -m pytest -q`: 60 passed at implementation checkpoint.
`git diff --check`: clean. No live inference or download success is claimed.

## Primary implementation references

- https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md (HTTP schema, timings, runtime flags)
- https://huggingface.co/ggml-org/Qwen3.5-0.8B-GGUF (upstream GGUF repository)
- https://huggingface.co/intfloat/multilingual-e5-small (prefixes and encoder model card)

These references informed the harness. They do not substitute for a live run at the resolved image/model pins.
