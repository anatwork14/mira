#!/usr/bin/env bash
# Fast deterministic CI check (Phase 10 — R09).
# Requires NO large model downloads and NO live Docker daemon.
set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ -x "/Users/teobun/Desktop/workspace/projects/mira/.venv/bin/python" ] && [ "${PYTHON_BIN}" = "python3" ]; then
  PYTHON_BIN="/Users/teobun/Desktop/workspace/projects/mira/.venv/bin/python"
fi

echo "=== 1. Python syntax check (py_compile) ==="
find mira tests scripts -name '*.py' -print0 | xargs -0 "${PYTHON_BIN}" -m py_compile

echo "=== 2. Shell script syntax check ==="
bash -n docker/ca/generate_demo_ca.sh
bash -n scripts/ci_check.sh

echo "=== 3. Clean-checkout install readiness check ==="
"${PYTHON_BIN}" scripts/verify_install.py

echo "=== 4. Full deterministic pytest suite ==="
"${PYTHON_BIN}" -m pytest -q

echo "=== CI CHECK PASSED ==="
