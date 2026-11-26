"""Mitmproxy script entrypoint — wires AdaptiveSecurityRouter with local Qwen3.5-0.8B."""
from __future__ import annotations

import os
from pathlib import Path

from mira.ai.classifier import SecurityClassifier
from mira.policy.engine import PolicyConfig, PolicyEngine
from mira.proxy.addon import MiraProxyAddon, ProxyConfig
from mira.retrieval import KnowledgeStore
from mira.router import AdaptiveSecurityRouter
from mira.storage.telemetry import TelemetryStore


def _build_m37_addon() -> MiraProxyAddon:
    denylist_raw = os.environ.get("MIRA_DENYLIST_HOSTS", "")
    denylisted = {h.strip() for h in denylist_raw.split(",") if h.strip()}
    max_bytes = int(os.environ.get("MIRA_MAX_INSPECT_BYTES", "65536"))
    tel_path = os.environ.get("MIRA_TELEMETRY_DB", "/var/lib/mira/telemetry.db")
    kb_path = os.environ.get("MIRA_KNOWLEDGE_DB", "/var/lib/mira/knowledge.db")
    llm_endpoint = os.environ.get("MIRA_LLM_ENDPOINT", "http://mira-llm:8080")
    model_version = os.environ.get("MIRA_MODEL_VERSION", "Qwen3.5-0.8B-Q4_0")

    Path(tel_path).parent.mkdir(parents=True, exist_ok=True)
    Path(kb_path).parent.mkdir(parents=True, exist_ok=True)

    policy = PolicyEngine(PolicyConfig(denylisted_hosts=denylisted))
    telemetry = TelemetryStore(tel_path)
    knowledge = KnowledgeStore(kb_path)
    classifier = SecurityClassifier(
        endpoint=llm_endpoint,
        model_version=model_version,
        timeout=5,
        allowed_hosts=("mira-llm",),
    )
    router = AdaptiveSecurityRouter(
        policy_engine=policy,
        knowledge_store=knowledge,
        classifier=classifier,
        telemetry_store=telemetry,
    )
    return MiraProxyAddon(
        policy_engine=policy,
        telemetry=telemetry,
        config=ProxyConfig(max_inspect_bytes=max_bytes),
        router=router,
    )


addons = [_build_m37_addon()]
