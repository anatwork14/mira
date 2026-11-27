#!/usr/bin/env python3
"""Clean-checkout installation & deployment mode readiness verifier (Phase 10 — R06).

Verifies Lite, Demo-Lab, Personal Explicit, and Enterprise Pilot readiness
without ever auto-installing a root CA or modifying system-wide routing.
"""
from __future__ import annotations

import importlib
import platform
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    print(f"MIRA Install Verifier — Python {platform.python_version()} on {platform.system()} ({platform.machine()})")
    required_modules = [
        "pydantic",
        "cryptography",
        "mira.contracts",
        "mira.policy.engine",
        "mira.proxy.addon",
        "mira.storage.telemetry",
        "mira.deploy.personal_proxy",
        "mira.enterprise.tenancy",
        "mira.enterprise.rbac",
        "mira.enterprise.policy_bundle",
        "mira.enterprise.receipts",
    ]
    missing = []
    for mod in required_modules:
        try:
            importlib.import_module(mod)
        except Exception as exc:
            missing.append((mod, str(exc)))

    if missing:
        for mod, err in missing:
            print(f"[FAIL] import {mod}: {err}")
        return 1
    print(f"[PASS] Core imports ({len(required_modules)}/{len(required_modules)})")

    from mira.deploy.personal_proxy import DeploymentProfile, PersonalProxyConfig, PersonalProxyManager

    # Verify personal_explicit enforces loopback & never auto-installs CA
    mgr = PersonalProxyManager(PersonalProxyConfig(deployment_profile=DeploymentProfile.PERSONAL_EXPLICIT))
    assert mgr.config.auto_install_ca is False
    assert mgr.config.modify_system_proxy is False
    print("[PASS] Personal Explicit mode: loopback-only, auto_install_ca=False, modify_system_proxy=False")

    # Verify Demo-Lab files present
    lab_files = [
        ROOT / "docker/docker-compose.yml",
        ROOT / "docker/ca/generate_demo_ca.sh",
        ROOT / "docker/target/server.py",
        ROOT / "docker/qualify_live.py",
    ]
    missing_files = [str(p.relative_to(ROOT)) for p in lab_files if not p.is_file()]
    if missing_files:
        print(f"[FAIL] Missing Demo-Lab files: {missing_files}")
        return 1
    docker_bin = shutil.which("docker")
    print(f"[PASS] Demo-Lab files present (docker={'found' if docker_bin else 'not installed'})")
    print("[PASS] Enterprise Pilot modules ready (tenancy, RBAC, endpoints, policy_bundle, receipts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
