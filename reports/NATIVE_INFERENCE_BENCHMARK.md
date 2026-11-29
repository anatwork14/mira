# Native Inference Benchmark (D05, D06)

**Status:** **Docker-Qualified Reference Preserved; Native Sidecars Not Bundled**
- `llama-server` (`Qwen3.5-0.8B-Q4_0`) and `onnxruntime` (`multilingual-e5-small@614241f`, `FP32`) are not installed natively on host macOS and are not bundled inside `MIRA.app`.
- Docker reference metrics preserved: `mira-llm` `1.221 GiB`, `mira-embedding` `850.2 MiB` (`onnx_fp32`, `e5_status="ready"`).
- Packaged `MIRA.app` runs **Lite mode** (`167` knowledge records, exact/BM25/graph retrieval) with `0` Docker containers running.
