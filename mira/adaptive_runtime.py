"""Adaptive L0-L4 Intelligence Pipeline, Shared Runtime Supervisor & Cross-Surface Trust (C08-C17)."""
from __future__ import annotations

import threading
import time
from enum import Enum
from typing import Any, Optional


class ModelResidencyState(str, Enum):
    UNLOADED = "UNLOADED"
    LOADING = "LOADING"
    READY = "READY"
    BUSY = "BUSY"
    SLEEPING = "SLEEPING"
    STOPPING = "STOPPING"
    FAILED = "FAILED"


class RuntimeProfile(str, Enum):
    LITE = "lite"
    ADAPTIVE = "adaptive"
    BALANCED = "balanced"


REQUIRED_EVIDENCE_BY_ACTION: dict[str, list[str]] = {
    "browser_navigation": ["canonical_origin", "destination_policy", "threat_evidence"],
    "software_download": ["publisher_identity", "distribution_source", "product_identity", "vulnerability_evidence"],
    "mcp_tool_invocation": ["authenticated_client", "canonical_tool", "tool_revision", "task_manifest", "resource_scope"],
}


def evaluate_evidence_sufficiency(action_type: str, available_evidence: list[str]) -> dict[str, Any]:
    required = REQUIRED_EVIDENCE_BY_ACTION.get(action_type, ["canonical_origin"])
    avail_set = set(available_evidence)
    missing = [r for r in required if r not in avail_set]
    if not available_evidence:
        status = "NONE"
    elif not missing:
        status = "SUFFICIENT"
    else:
        status = "PARTIAL" if len(missing) < len(required) else "INSUFFICIENT"
    return {
        "action_type": action_type,
        "required_evidence": required,
        "available_evidence": sorted(avail_set),
        "missing_evidence": missing,
        "sufficiency_result": status,
    }


class SharedRuntimeSupervisor:
    """C10-C12: Single-instance shared Qwen & E5 supervisor with profile & hysteresis controls."""

    def __init__(self, *, min_residency_s: float = 5.0, min_idle_s: float = 10.0) -> None:
        self._lock = threading.Lock()
        self.profile = RuntimeProfile.BALANCED
        self.min_residency_s = min_residency_s
        self.min_idle_s = min_idle_s
        self.models: dict[str, dict[str, Any]] = {
            "qwen": {
                "model_id": "Qwen3.5-0.8B-Q4_0",
                "state": ModelResidencyState.READY.value,
                "backend": "llama.cpp_metal_or_cpu",
                "last_used_at": time.time(),
                "loaded_at": time.time(),
                "invocations": 0,
            },
            "e5": {
                "model_id": "multilingual-e5-small@614241f",
                "state": ModelResidencyState.READY.value,
                "backend": "onnx_fp32",
                "last_used_at": time.time(),
                "loaded_at": time.time(),
                "invocations": 0,
            },
        }

    def set_profile(self, profile: RuntimeProfile) -> dict[str, Any]:
        with self._lock:
            self.profile = profile
            if profile == RuntimeProfile.LITE:
                self.models["qwen"]["state"] = ModelResidencyState.UNLOADED.value
                self.models["e5"]["state"] = ModelResidencyState.UNLOADED.value
            elif profile == RuntimeProfile.ADAPTIVE:
                self.models["e5"]["state"] = ModelResidencyState.READY.value
                self.models["qwen"]["state"] = ModelResidencyState.SLEEPING.value
            else:
                self.models["e5"]["state"] = ModelResidencyState.READY.value
                self.models["qwen"]["state"] = ModelResidencyState.READY.value
            return self.snapshot()

    def record_inference(self, model_key: str) -> None:
        with self._lock:
            m = self.models[model_key]
            if m["state"] in (ModelResidencyState.UNLOADED.value, ModelResidencyState.SLEEPING.value):
                m["state"] = ModelResidencyState.READY.value
                m["loaded_at"] = time.time()
            m["last_used_at"] = time.time()
            m["invocations"] += 1

    def check_idle_reclaim(self, now: Optional[float] = None) -> list[str]:
        ts = now if now is not None else time.time()
        reclaimed: list[str] = []
        with self._lock:
            if self.profile != RuntimeProfile.ADAPTIVE:
                return reclaimed
            for key, m in self.models.items():
                if m["state"] == ModelResidencyState.READY.value:
                    if (ts - m["loaded_at"] >= self.min_residency_s) and (ts - m["last_used_at"] >= self.min_idle_s):
                        m["state"] = ModelResidencyState.SLEEPING.value if key == "qwen" else ModelResidencyState.READY.value
                        if m["state"] == ModelResidencyState.SLEEPING.value:
                            reclaimed.append(key)
        return reclaimed

    def snapshot(self) -> dict[str, Any]:
        return {"profile": self.profile.value, "models": {k: dict(v) for k, v in self.models.items()}}


def run_l0_to_l4_pipeline(
    *,
    action_type: str,
    mandatory_prohibition: bool,
    available_evidence: list[str],
    supervisor: SharedRuntimeSupervisor,
    semantic_needed: bool = False,
    qwen_needed: bool = False,
) -> dict[str, Any]:
    """C08-C09: Policy-aware L0-L4 computation hierarchy."""
    executed_stages = ["L0_AUTH_POLICY"]
    if mandatory_prohibition:
        return {
            "outcome": "DENY",
            "executed_stages": executed_stages,
            "early_exit_reason": "L0_MANDATORY_PROHIBITION",
            "escalation_reason": None,
            "sufficiency": evaluate_evidence_sufficiency(action_type, available_evidence),
        }

    executed_stages.append("L1_EXACT_RESOLUTION")
    suff = evaluate_evidence_sufficiency(action_type, available_evidence)
    if suff["sufficiency_result"] == "SUFFICIENT" and not semantic_needed and not qwen_needed:
        return {
            "outcome": "ALLOW",
            "executed_stages": executed_stages,
            "early_exit_reason": "L1_SUFFICIENT_EVIDENCE",
            "escalation_reason": None,
            "sufficiency": suff,
        }

    executed_stages.append("L2_LEXICAL_GRAPH")
    if semantic_needed and supervisor.profile != RuntimeProfile.LITE:
        supervisor.record_inference("e5")
        executed_stages.append("L3_SEMANTIC_E5")
    if qwen_needed and supervisor.profile != RuntimeProfile.LITE:
        supervisor.record_inference("qwen")
        executed_stages.append("L4_QWEN_ADVISORY")

    return {
        "outcome": "HOLD" if suff["sufficiency_result"] != "SUFFICIENT" else "ALLOW",
        "executed_stages": executed_stages,
        "early_exit_reason": None,
        "escalation_reason": "MISSING_REQUIRED_EVIDENCE" if suff["missing_evidence"] else "POLICY_ESCALATION",
        "sufficiency": suff,
    }
