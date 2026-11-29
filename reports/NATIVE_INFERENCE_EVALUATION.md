# Native Inference Evaluation (C13)

**Qualified Host:** Apple Silicon macOS (`aarch64-apple-darwin`)  
**Preserved Reference Models:** `Qwen3.5-0.8B-Q4_0` (`llama.cpp` server) & `multilingual-e5-small@614241f` (`ONNX FP32`, `384`-dim)

- Preserved exact model revisions, tokenization, and embedding normalization (`onnx_fp32` backend verified in Docker `mira-embedding` at `850.2 MiB` RAM).
- Windows (`CUDA`, `Vulkan`, `DirectML`) and standalone native macOS `llama-server` / CoreML EP bundling remain **unqualified** in Milestone C and deferred to Milestone D native packaging (`D49–D53`).
