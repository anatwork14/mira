#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD_DIR="$ROOT/.build"
VENV_DIR="$BUILD_DIR/native-venv"
LLAMA_DIR="$BUILD_DIR/llama.cpp"

mkdir -p "$BUILD_DIR"

echo "=== 1. Creating isolated ARM64 Python 3.11 build environment ==="
if [ ! -d "$VENV_DIR" ]; then
  uv venv --python 3.11 "$VENV_DIR"
fi

echo "=== 2. Installing pinned Python packaging & runtime dependencies ==="
uv pip install --python "$VENV_DIR/bin/python" \
  "pyinstaller==6.12.0" \
  "mitmproxy>=11.0.0,<13.0.0" \
  "onnxruntime==1.20.1" \
  "tokenizers==0.21.1" \
  "numpy==2.2.3" \
  "fastapi==0.115.8" \
  "uvicorn==0.34.0" \
  "starlette==0.45.3" \
  "pydantic==2.10.6" \
  "pyyaml==6.0.4" \
  "httpx==0.28.1"

"$VENV_DIR/bin/python" -m pip freeze > "$BUILD_DIR/native-requirements.lock.txt" 2>/dev/null || \
  uv pip freeze --python "$VENV_DIR/bin/python" > "$BUILD_DIR/native-requirements.lock.txt"

echo "=== 3. Building pinned llama.cpp (llama-server with Metal, static libs, qwen35 support) ==="
LLAMA_COMMIT="8e23278"
if [ ! -x "$LLAMA_DIR/build/bin/llama-server" ]; then
  rm -rf "$LLAMA_DIR"
  git clone https://github.com/ggml-org/llama.cpp.git "$LLAMA_DIR"
  git -C "$LLAMA_DIR" checkout "$LLAMA_COMMIT"
  cmake -S "$LLAMA_DIR" -B "$LLAMA_DIR/build" \
    -DCMAKE_BUILD_TYPE=Release \
    -DGGML_METAL=ON \
    -DGGML_METAL_EMBED_LIBRARY=ON \
    -DLLAMA_CURL=OFF \
    -DLLAMA_OPENSSL=OFF \
    -DBUILD_SHARED_LIBS=OFF \
    -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_EXAMPLES=ON
  cmake --build "$LLAMA_DIR/build" --target llama-server -j"$(sysctl -n hw.ncpu)"
fi

file "$LLAMA_DIR/build/bin/llama-server"
"$VENV_DIR/bin/pyinstaller" --version
"$VENV_DIR/bin/mitmdump" --version | head -n 3
echo "=== ND01 BOOTSTRAP COMPLETE ==="
