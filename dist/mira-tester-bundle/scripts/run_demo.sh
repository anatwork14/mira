#!/usr/bin/env bash
set -euo pipefail
echo "Running MIRA standalone flagship demo..."
docker exec mira-lab-client python3 -c "
import urllib.request, urllib.error
for label, url in [
  ('clean_http', 'http://target.local:8080/clean'),
  ('blocked_host', 'http://blocked.target.local:8080/clean'),
  ('prompt_injection', 'http://target.local:8080/prompt-injection'),
]:
  try:
    r = urllib.request.urlopen(url, timeout=10)
    print(label, r.status)
  except urllib.error.HTTPError as e:
    print(label, e.code)
"
docker exec mira-dashboard python3 -c "
import json, urllib.request
req = urllib.request.Request('http://127.0.0.1:8088/api/knowledge/search', data=json.dumps({'query':'verify login password','keys':[],'scope':'demo','mode':'hybrid_graph','top_k':3}).encode(), headers={'Content-Type':'application/json'})
print('hybrid_graph:', urllib.request.urlopen(req, timeout=10).read().decode()[:300])
"
