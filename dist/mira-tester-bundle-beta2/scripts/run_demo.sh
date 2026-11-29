#!/usr/bin/env bash
set -euo pipefail
echo "Running MIRA v0.8.0-beta.2 complete flagship & capability acceptance..."
docker exec mira-lab-client python3 -c "
import urllib.request, urllib.error

def call(label, url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        r = urllib.request.urlopen(req, timeout=10)
        print(f'[DEMO] {label}: HTTP {r.status}')
        return r.status
    except urllib.error.HTTPError as e:
        print(f'[DEMO] {label}: HTTP {e.code}')
        return e.code

assert call('1_clean_fast_path_http', 'http://target.local:8080/clean') == 200
assert call('2_clean_fast_path_https', 'https://target.local:8443/clean') == 200
assert call('3_denylisted_host_block', 'http://blocked.target.local:8080/clean') == 403
assert call('4_secret_exfiltration_block', 'http://target.local:8080/api/upload', data=b'{\"token\":\"sk-demo-secret-1234567890abcdef\"}', headers={'Content-Type':'application/json'}) == 403
assert call('5_prompt_injection_withhold', 'http://target.local:8080/prompt-injection') == 403
assert call('6_vulnerable_software_block', 'https://target.local:8443/downloads/demo-cli-1.2.3.tar.gz', headers={'X-MIRA-Department':'engineering'}) == 403
assert call('7_unknown_software_hold', 'https://target.local:8443/downloads/unknown-tool.bin') == 423
"
docker exec mira-dashboard python3 -c "
import json, urllib.request
for mode in ['exact', 'lexical', 'semantic', 'graph', 'hybrid', 'hybrid_graph']:
    payload = {'query': 'verify login password' if mode not in ('exact','graph') else '', 'keys': ['software:python'] if mode in ('exact','graph','hybrid_graph') else [], 'scope': 'demo', 'mode': mode, 'top_k': 3}
    req = urllib.request.Request('http://127.0.0.1:8088/api/knowledge/search', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
    res = json.loads(urllib.request.urlopen(req, timeout=10).read().decode())
    print(f'[GRAPHRAG] mode={mode} effective={res.get(\"effective_mode\")} semantic={res.get(\"semantic_status\")} hits={len(res.get(\"hits\",[]))}')
sw = json.loads(urllib.request.urlopen('http://127.0.0.1:8088/api/software', timeout=10).read().decode())
print('[CATALOG] software_count:', sw['count'])
assert sw['count'] == 130
"
if docker ps --format '{{.Names}}' | grep -q '^mira-llm$'; then
  docker exec mira-proxy python3 -c "
import json, urllib.request
req = urllib.request.Request('http://mira-llm:8080/v1/chat/completions', data=json.dumps({'model':'Qwen3.5-0.8B-Q4_0','messages':[{'role':'user','content':'Classify: benign health check'}],'max_tokens':16}).encode(), headers={'Content-Type':'application/json'})
r = urllib.request.urlopen(req, timeout=15)
print('[QWEN] status:', r.status)
assert r.status == 200
"
fi
echo "ALL ACCEPTANCE CHECKS PASSED"
