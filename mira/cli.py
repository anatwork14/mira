"""MIRA Personal Product CLI & Profile Manager (Milestone H10).

Provides reproducible onboarding, environment validation, profile selection
(lite / balanced / advanced), health checks, explicit user-controlled CA setup/
removal guidance, config rollback, and scoped cleanup.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROFILES: dict[str, dict[str, Any]] = {
    "lite": {
        "profile": "lite",
        "llm_enabled": False,
        "embeddings_enabled": False,
        "retrieval_modes": ["EXACT", "LEXICAL", "GRAPH"],
        "agent_security": False,
        "temporal_intelligence": False,
        "disabled_capabilities": [
            "Qwen3.5-0.8B semantic inspection",
            "Dense E5 semantic similarity",
            "Temporal sequence correlation",
        ],
        "fail_closed_note": "Disabled mandatory inspection holds (WARN) or denies (DENY); never silently ALLOW.",
    },
    "balanced": {
        "profile": "balanced",
        "llm_enabled": True,
        "embeddings_enabled": True,
        "retrieval_modes": ["EXACT", "LEXICAL", "SEMANTIC", "HYBRID", "GRAPH", "HYBRID_GRAPHRAG"],
        "agent_security": False,
        "temporal_intelligence": True,
        "disabled_capabilities": [
            "Agent & MCP governance (enable in advanced profile)",
        ],
        "recommended_for": "Ordinary personal use",
        "fail_closed_note": "Mandatory policy and abstention holds remain active.",
    },
    "advanced": {
        "profile": "advanced",
        "llm_enabled": True,
        "embeddings_enabled": True,
        "retrieval_modes": ["EXACT", "LEXICAL", "SEMANTIC", "HYBRID", "GRAPH", "HYBRID_GRAPHRAG"],
        "agent_security": True,
        "temporal_intelligence": True,
        "disabled_capabilities": [],
        "fail_closed_note": "Full enforcement active across proxy, temporal, agent, and knowledge planes.",
    },
}


def validate_environment(project_root: Path | None = None) -> dict[str, Any]:
    root = project_root or Path.cwd()
    models_dir = root / "models"
    qwen_q4 = (models_dir / "Qwen3.5-0.8B-Q4_0.gguf").exists()
    e5_dir = (models_dir / "multilingual-e5-small").is_dir()
    return {
        "python_version": sys.version.split()[0],
        "sqlite_version": sqlite3.sqlite_version,
        "qwen_q4_present": qwen_q4,
        "e5_model_present": e5_dir,
        "docker_available": shutil.which("docker") is not None,
        "ready_for_lite": True,
        "ready_for_balanced": qwen_q4 and e5_dir,
    }


def select_profile(profile_name: str, config_dir: Path) -> dict[str, Any]:
    if profile_name not in PROFILES:
        raise ValueError(f"Unsupported profile: {profile_name}")
    config_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = config_dir / "profile.json"
    bak_path = config_dir / "profile.json.bak"
    if cfg_path.exists():
        bak_path.write_text(cfg_path.read_text(encoding="utf-8"), encoding="utf-8")
    payload = dict(PROFILES[profile_name])
    cfg_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def rollback_profile(config_dir: Path) -> dict[str, Any]:
    cfg_path = config_dir / "profile.json"
    bak_path = config_dir / "profile.json.bak"
    if not bak_path.exists():
        return {"rolled_back": False, "reason": "NO_BACKUP_FOUND"}
    cfg_path.write_text(bak_path.read_text(encoding="utf-8"), encoding="utf-8")
    return {"rolled_back": True, "active": json.loads(cfg_path.read_text(encoding="utf-8"))}


def ca_setup_guide(ca_cert_path: str = "docker/ca/mira-demo-ca.crt") -> dict[str, Any]:
    return {
        "auto_installed": False,
        "ca_cert_path": ca_cert_path,
        "macos_install_cmd": f"sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain {ca_cert_path}",
        "macos_remove_cmd": "sudo security delete-certificate -c 'mitmproxy' /Library/Keychains/System.keychain",
        "explicit_proxy_env": "export HTTP_PROXY=http://127.0.0.1:8080 HTTPS_PROXY=http://127.0.0.1:8080",
        "unset_proxy_env": "unset HTTP_PROXY HTTPS_PROXY",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mira", description="MIRA Personal Security Proxy CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate-env")
    p_prof = sub.add_parser("profile")
    p_prof.add_argument("name", choices=["lite", "balanced", "advanced"])
    p_prof.add_argument("--config-dir", default=os.environ.get("MIRA_CONFIG_DIR", ".mira"))
    p_rb = sub.add_parser("rollback")
    p_rb.add_argument("--config-dir", default=os.environ.get("MIRA_CONFIG_DIR", ".mira"))
    sub.add_parser("ca-guide")

    args = parser.parse_args(argv)
    if args.command == "validate-env":
        print(json.dumps(validate_environment(), indent=2))
    elif args.command == "profile":
        print(json.dumps(select_profile(args.name, Path(args.config_dir)), indent=2))
    elif args.command == "rollback":
        print(json.dumps(rollback_profile(Path(args.config_dir)), indent=2))
    elif args.command == "ca-guide":
        print(json.dumps(ca_setup_guide(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
