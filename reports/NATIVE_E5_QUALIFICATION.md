# Native ONNX E5 Embedding Qualification (ND05 / ND14)

- **Artifact:** `dist/native-full/MIRA.app/Contents/Resources/sidecars/mira-embedding-sidecar/mira-embedding-sidecar`
- **Architecture:** `Mach-O 64-bit executable arm64` (PyInstaller 6.12.0 `--onedir`, `onnxruntime==1.20.1`, `tokenizers==0.21.1`)
- **Model:** `models/multilingual-e5-small-onnx/model.onnx` (`multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3`)

## Qualification Results (Docker Stopped, `PATH=/usr/bin:/bin`)
- `/health`: `200 OK`
  - `backend`: `onnx_fp32`
  - `dim`: `384`
  - `max_text_chars`: `2048`
  - `max_batch_size`: `32`
- Process RSS Memory: `382.8 MB`
- External Homebrew / `/usr/local` dylib dependencies: `0`
