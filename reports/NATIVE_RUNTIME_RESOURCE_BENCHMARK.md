# Native Runtime Resource Benchmark (ND14)

Measured during `scripts/qualify_milestone_d1_full.py` with Docker stopped (`0` containers) and `PATH=/usr/bin:/bin` on macOS Apple Silicon (Apple M3, ARM64):

| Component | Binary / Sidecar | RSS Memory (MB) |
|---|---|---|
| ONNX E5 Embedding | `mira-embedding-sidecar` | `382.8 MB` |
| Qwen3.5-0.8B Metal | `llama-server` | `647.7 MB` |
| Python Intelligence Core | `mira-core-sidecar` | `63.5 MB` |
| Native Proxy Guard | `mira-proxy-sidecar` | `57.8 MB` |
| Local IPC Daemon | `mira-daemon` | `3.3 MB` |
| **Total Active Runtime** | **All 5 core/sidecar processes** | **1155.1 MB** |

- Qwen3.5-0.8B Metal `/v1/chat/completions` round-trip in ND14: `216.9 ms`
- Bundle disk footprint (`dist/native-full/MIRA.app`): `441 MB`
- Compressed installer (`dist/native-full/MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg`): `196 MB`
