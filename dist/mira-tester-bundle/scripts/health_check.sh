#!/usr/bin/env bash
set -euo pipefail
echo "Checking MIRA dashboard & knowledge health..."
docker exec mira-dashboard python3 -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8088/api/knowledge/health', timeout=5).read().decode())"
if docker ps --format '{{.Names}}' | grep -q '^mira-embedding$'; then
  echo "Checking MIRA embedding service..."
  docker exec mira-proxy python3 -c "import urllib.request; print(urllib.request.urlopen('http://mira-embedding:8090/health', timeout=5).read().decode())"
fi
echo "HEALTH CHECK PASSED"
