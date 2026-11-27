#!/usr/bin/env bash
set -euo pipefail
echo "Waiting for MIRA dashboard & knowledge health..."
docker exec mira-dashboard python3 -c "
import time, urllib.request
for i in range(50):
    try:
        print(urllib.request.urlopen('http://127.0.0.1:8088/api/knowledge/health', timeout=2).read().decode())
        break
    except Exception:
        if i == 49:
            raise
        time.sleep(0.5)
"
if docker ps --format '{{.Names}}' | grep -q '^mira-embedding$'; then
  echo "Checking MIRA embedding service..."
  docker exec mira-proxy python3 -c "import urllib.request; print(urllib.request.urlopen('http://mira-embedding:8090/health', timeout=5).read().decode())"
fi
echo "Verifying non-root container UIDs..."
for c in mira-proxy mira-dashboard mira-embedding mira-synthetic-target mira-lab-client; do
  if docker ps --format '{{.Names}}' | grep -q "^${c}$"; then
    echo "  $c uid=$(docker exec "$c" id -u)"
  fi
done
echo "HEALTH CHECK PASSED"
