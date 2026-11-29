#!/usr/bin/env bash
set -euo pipefail
MODELS_DIR="${MIRA_MODELS_DIR:-./models}"
echo "Verifying MIRA model artifacts in: $MODELS_DIR"
for f in \
  "$MODELS_DIR/qwen3.5-0.8b-gguf/Qwen3.5-0.8B-Q4_0.gguf" \
  "$MODELS_DIR/multilingual-e5-small/tokenizer.json" \
  "$MODELS_DIR/multilingual-e5-small-onnx/model.onnx"; do
  if [ ! -f "$f" ]; then
    echo "MISSING: $f"
    echo "Please place pre-downloaded model artifacts into $MODELS_DIR (see MODEL_MANIFEST.json)."
    exit 1
  fi
  echo "OK: $f ($(du -h "$f" | cut -f1))"
done
