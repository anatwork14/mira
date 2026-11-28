# F11 — Final Native Performance & Simultaneous Memory Characterization

Measured via `scripts/qualify_milestone_e1_perf.py` against `dist/native-e1/MIRA.app` with all MIRA processes co-running simultaneously (not summed independent peaks):

## Simultaneous Full-Application RSS (`Balanced` Profile)
| Process | RSS (MB) |
|---|---|
| `mira-embedding-sidecar` (ONNX E5) | `415.5 MB` |
| `llama-server` (Qwen3.5-0.8B Metal) | `709.3 MB` |
| `mira-core-sidecar` | `84.6 MB` |
| `mira-proxy-sidecar` | `103.9 MB` |
| `mira-daemon` | `4.0 MB` |
| `mira-desktop` (WebView shell) | `100.7 MB` |
| **Total Simultaneous Full RSS** | **1418.0 MB** |

## Memory Reclamation After Model Unload (`Lite` Profile)
- Remaining simultaneous RSS (`core + proxy + daemon + desktop`): **`293.2 MB`**
- **Actual Reclaimed Memory:** **`1124.8 MB`**

## Warm Latency (`25` `/api/lab/assess` requests)
- `p50`: **`6.43 ms`**
- `p95`: **`7.14 ms`**
- `p99`: **`7.52 ms`**
- `llama-server` Qwen3.5-0.8B Metal inference: **`345.0 ms`**
