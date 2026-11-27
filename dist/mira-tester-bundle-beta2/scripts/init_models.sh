#!/usr/bin/env bash
set -euo pipefail

MODELS_DIR="${MIRA_MODELS_DIR:-./models}"
DOWNLOAD_MODE="${1:-}"

QWEN_REL="qwen3.5-0.8b-gguf/Qwen3.5-0.8B-Q4_0.gguf"
QWEN_URL="https://huggingface.co/ggml-org/Qwen3.5-0.8B-GGUF/resolve/1c0b5292de5ccd62235595d1557c0d70d46c3d9d/Qwen3.5-0.8B-Q4_0.gguf"
QWEN_SHA="57d1997790d1744fba5b40a7317df71ea5e2acee28c47e78f0cce39c0703f8cf"

TOK_REL="multilingual-e5-small/tokenizer.json"
TOK_URL="https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3/tokenizer.json"
TOK_SHA="0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"

ONNX_REL="multilingual-e5-small-onnx/model.onnx"
ONNX_URL="https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3/onnx/model.onnx"
ONNX_SHA_LOCAL="cfff7d5cd60a8af4201e9b691a0335536eff2948c42090bf03f7de4f421ce91b"

sha256_file() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    shasum -a 256 "$1" | awk '{print $1}'
  fi
}

echo "Model Licenses:"
echo "  - Qwen3.5-0.8B (ggml-org/Qwen3.5-0.8B-GGUF @ 1c0b5292): Apache-2.0"
echo "  - multilingual-e5-small (intfloat/multilingual-e5-small @ 614241f6): MIT"

verify_or_fetch() {
  local rel="$1" url="$2" expected_sha="$3"
  local dest="$MODELS_DIR/$rel"
  mkdir -p "$(dirname "$dest")"
  if [ -f "$dest" ]; then
    local got
    got="$(sha256_file "$dest")"
    if [ "$got" = "$expected_sha" ] || [ -z "$expected_sha" ]; then
      echo "OK (reused): $dest (sha256=$got)"
      return 0
    fi
    echo "CHECKSUM MISMATCH on existing $dest (got=$got expected=$expected_sha)"
    if [ "$DOWNLOAD_MODE" != "--download" ]; then
      exit 1
    fi
  fi
  if [ "$DOWNLOAD_MODE" != "--download" ]; then
    echo "MISSING: $dest"
    echo "Run '$0 --download' to fetch from pinned Hugging Face revisions, or place verified files in $MODELS_DIR."
    exit 1
  fi
  echo "Downloading $url -> $dest (resumable)..."
  curl -fL -C - --retry 3 -o "$dest" "$url"
  local got
  got="$(sha256_file "$dest")"
  if [ -n "$expected_sha" ] && [ "$got" != "$expected_sha" ]; then
    echo "ERROR: Checksum verification failed for $dest (got=$got expected=$expected_sha)"
    exit 1
  fi
  echo "OK (verified): $dest (sha256=$got)"
}

verify_or_fetch "$QWEN_REL" "$QWEN_URL" "$QWEN_SHA"
verify_or_fetch "$TOK_REL" "$TOK_URL" "$TOK_SHA"
# Accept either locally exported ONNX or upstream pinned ONNX (sha256 checked on download if known)
if [ -f "$MODELS_DIR/$ONNX_REL" ] && [ "$(sha256_file "$MODELS_DIR/$ONNX_REL")" = "$ONNX_SHA_LOCAL" ]; then
  echo "OK (reused): $MODELS_DIR/$ONNX_REL (sha256=$ONNX_SHA_LOCAL)"
else
  verify_or_fetch "$ONNX_REL" "$ONNX_URL" ""
fi
