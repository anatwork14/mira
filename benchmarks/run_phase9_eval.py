"""Phase 9 Enterprise Scalability & Resource Benchmark (E12)."""
from __future__ import annotations

import json
import resource
import subprocess
import tempfile
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mira.contracts import (
    Decision,
    EnterpriseRole,
    ExecutionOutcome,
    HierarchicalPolicyRecord,
    OrganizationSpec,
    PolicyScopeLevel,
    SignedPolicyBundle,
    VerifiableSecurityReceipt,
)
from mira.enterprise.catalog import ReviewedSoftwareCatalog
from mira.enterprise.endpoints import EndpointEnrollmentManager
from mira.enterprise.policy_bundle import PolicyBundleManager, _policies_digest
from mira.enterprise.private_kb import PrivateOrgKnowledgeManager
from mira.enterprise.rbac import EnterpriseAuthRBAC
from mira.enterprise.receipts import ReceiptLedger
from mira.enterprise.tenancy import TenantIsolationManager


def run_e12_endpoint_scale() -> dict:
    """Measure simulated 1, 5, 20, and 100 endpoint workloads with real SQLite + Ed25519."""
    tiers = [1, 5, 20, 100]
    results = {}
    now = int(time.time())
    for count in tiers:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tenancy = TenantIsolationManager(root / "tenants")
            tenancy.register_organization(OrganizationSpec(tenant_id="tenant-a", org_id="org-a", display_name="Org A", created_at=now))
            rbac = EnterpriseAuthRBAC()
            tok, sess = rbac.issue_session_token(principal_id="admin-1", role=EnterpriseRole.ORG_ADMIN, org_id="org-a", tenant_id="tenant-a", now=now)
            sess = rbac.verify_session_token(tok, now=now)

            _ = tenancy.tenant_db_path(actor_tenant_id="tenant-a", target_tenant_id="tenant-a", db_name="knowledge.db")
            ep_mgr = EndpointEnrollmentManager()
            priv = Ed25519PrivateKey.generate()
            pub = priv.public_key()
            pb_mgr = PolicyBundleManager(db_path=root / "bundles.db")
            pb_mgr.register_issuer("issuer-a", "k1", pub)
            raw_bundle = SignedPolicyBundle(
                bundle_id=f"bnd-{count}",
                org_id="org-a",
                tenant_id="tenant-a",
                issuer_id="issuer-a",
                key_id="k1",
                policy_version=1,
                created_at=now,
                expires_at=now + 3600,
                content_digest_sha256="",
                policies=[
                    HierarchicalPolicyRecord(
                        policy_id="pol-1",
                        org_id="org-a",
                        tenant_id="tenant-a",
                        scope_level=PolicyScopeLevel.ORGANIZATION,
                        denylisted_hosts=["bad.local"],
                        state="ACTIVE",
                        approved_by="admin-1",
                    )
                ],
            )
            raw_bundle = raw_bundle.model_copy(update={"content_digest_sha256": _policies_digest(raw_bundle)})
            bundle = PolicyBundleManager.sign_bundle(raw_bundle, priv)
            pb_mgr.verify_and_activate(bundle, expected_org_id="org-a", expected_tenant_id="tenant-a", now=now)
            ledger = ReceiptLedger(key_id="rkey-1", private_key=priv)
            ledger.register_public_key("rkey-1", pub)

            latencies_ms = []
            t_start = time.perf_counter()
            for i in range(count):
                t0 = time.perf_counter()
                dev_id = f"dev-{i:03d}"
                rbac.authorize(sess, "endpoint:enroll", now=now)
                ep_mgr.enroll(device_id=dev_id, org_id="org-a", tenant_id="tenant-a", dept_id="eng", now=now)
                ep_mgr.heartbeat(device_id=dev_id, org_id="org-a", tenant_id="tenant-a", policy_version="1", knowledge_revision=1, now=now)
                active_b = pb_mgr.get_active(org_id="org-a", tenant_id="tenant-a", now=now)
                assert active_b is not None
                rcpt = ledger.issue_receipt(
                    VerifiableSecurityReceipt(
                        receipt_id=f"rcpt-{i:03d}",
                        org_id="org-a",
                        tenant_id="tenant-a",
                        device_pseudonym=f"hash-{i:03d}",
                        timestamp=now,
                        action_category="http_request",
                        destination_scope="target.local",
                        policy_version="1",
                        decision=Decision.ALLOW,
                        execution_outcome=ExecutionOutcome.FORWARDED,
                    )
                )
                assert ledger.verify_receipt(rcpt)
                latencies_ms.append((time.perf_counter() - t0) * 1000)

            total_ms = (time.perf_counter() - t_start) * 1000
            latencies_ms.sort()
            p50 = latencies_ms[len(latencies_ms) // 2]
            p95 = latencies_ms[min(len(latencies_ms) - 1, int(len(latencies_ms) * 0.95))]
            p99 = latencies_ms[min(len(latencies_ms) - 1, int(len(latencies_ms) * 0.99))]
            db_bytes = sum(p.stat().st_size for p in root.rglob("*.db*"))
            results[str(count)] = {
                "simulated_endpoints": count,
                "total_ms": round(total_ms, 2),
                "p50_ms": round(p50, 3),
                "p95_ms": round(p95, 3),
                "p99_ms": round(p99, 3),
                "sqlite_bytes": db_bytes,
            }
            if hasattr(ep_mgr, "close"):
                ep_mgr.close()
            pb_mgr.close()
    return results


def capture_docker_stack_stats() -> list[dict]:
    res = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"],
        text=True,
        capture_output=True,
        check=False,
    )
    rows = []
    if res.returncode == 0:
        for line in res.stdout.strip().splitlines():
            parts = line.split("\t")
            if len(parts) == 4 and parts[0].startswith("mira-"):
                rows.append({"container": parts[0], "cpu": parts[1], "mem_usage": parts[2], "mem_pct": parts[3]})
    return rows


if __name__ == "__main__":
    now = int(time.time())
    cat = ReviewedSoftwareCatalog(observed_at=now, expires_at=now + 86400)
    out = {
        "e12_simulated_endpoints": run_e12_endpoint_scale(),
        "docker_stack_stats": capture_docker_stack_stats(),
        "catalog_coverage": cat.coverage_report(now=now),
        "benchmark_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    cat.close()
    out_path = Path("reports/phase9_eval_metrics.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
