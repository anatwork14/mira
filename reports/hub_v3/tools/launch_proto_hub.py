#!/usr/bin/env python3
"""Prototype hub for Hub V3 (UI03). Real backend code, synthetic data only.
- Copies the lab's real telemetry/knowledge/agent/task DBs out of the running `mira-dashboard` container (docker cp) so Inbox/Activity/Agents/Tasks show real lab history.
- Governance store is file-backed (MIRA_GOVERNANCE_DB) and seeded through the REAL GovernanceStore.request_approval / decide_approval, because the lab dashboard keeps governance in memory (:memory:) and can never hold approvals.
- Admin token is a local demo value (MIRA_ADMIN_TOKEN); approvals/tasks mutations need it exactly like production.
Usage: PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<worktree> <python with deps> launch_proto_hub.py [--port 8090] [--data-dir DIR] [--reseed]
"""
import argparse, os, shutil, subprocess, sys, time
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8090); ap.add_argument("--data-dir", default="/private/tmp/mira-hubv3-proto-data"); ap.add_argument("--reseed", action="store_true"); a = ap.parse_args()
D = Path(a.data_dir); ADMIN = "proto-demo-admin-token"
def seed():
    shutil.rmtree(D, ignore_errors=True); D.mkdir(parents=True)
    for f in ["telemetry.db","knowledge.db","agent_auth.db","task_manifest.db","feedback.db","budgets.db","observation_graph.db","sources.db"]:
        subprocess.run(["docker","cp",f"mira-dashboard:/var/lib/mira/{f}",str(D/f)],check=False,capture_output=True)
    from mira.governance import GovernanceStore
    g = GovernanceStore(str(D/"governance.db")); T = 6*3600
    base = dict(principal_id="agent-live", task_id="task-gw-1", tool_revision="1.0.0", destination="docs.local", expected_side_effect="none (read-only)", applicable_policy="approval-required: internal data read", evidence_ids=[], ttl_seconds=T)
    g.request_approval(tool_id="docs.read_file", arguments={"path":"/handbook.md"}, resource_scope="doc://public/handbook", data_classification="INTERNAL", **base)
    g.request_approval(tool_id="crm.export_contacts", arguments={"segment":"demo"}, resource_scope="crm://synthetic/contacts", data_classification="CONFIDENTIAL", **{**base,"destination":"crm.local","expected_side_effect":"writes a CSV file to the local disk"})
    g.request_approval(tool_id="secrets.read", arguments={"key":"payroll"}, resource_scope="doc://secret/payroll", data_classification="RESTRICTED", mandatory_prohibition=True, **{**base,"destination":"vault.local","applicable_policy":"mandatory prohibition: secrets are never released to agents"})
    ok = g.request_approval(tool_id="web.fetch", arguments={"url":"https://docs.local/ok"}, resource_scope="https://docs.local/ok", data_classification="PUBLIC", **base)
    g.decide_approval(ok["approval_id"], "APPROVE_ONCE")
    no = g.request_approval(tool_id="shell.run", arguments={"cmd":"ls"}, resource_scope="local://shell", data_classification="INTERNAL", **{**base,"destination":"localhost","expected_side_effect":"runs a local command"})
    g.decide_approval(no["approval_id"], "DENY"); g.close()
    print("seeded", D)
if a.reseed or not (D/"governance.db").exists(): seed()
os.environ.update({"MIRA_TELEMETRY_DB":str(D/"telemetry.db"),"MIRA_KNOWLEDGE_DB":str(D/"knowledge.db"),"MIRA_AGENT_AUTH_DB":str(D/"agent_auth.db"),"MIRA_TASK_MANIFEST_DB":str(D/"task_manifest.db"),
  "MIRA_FEEDBACK_DB":str(D/"feedback.db"),"MIRA_SOURCES_DB":str(D/"sources.db"),"MIRA_GOVERNANCE_DB":str(D/"governance.db"),"MIRA_ADMIN_TOKEN":ADMIN})
import uvicorn
from mira.runtime import create_live_dashboard_app
print(f"proto hub on http://127.0.0.1:{a.port}  (demo admin token for approvals/revocations: {ADMIN})", flush=True)
uvicorn.run(create_live_dashboard_app(), host="127.0.0.1", port=a.port, log_level="warning")
