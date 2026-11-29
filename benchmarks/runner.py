"""Reproducible MIRA benchmark runner skeleton (Milestone M14).

Security configurations B0..B5 run through run_security_benchmark with a caller-supplied
evaluator. Retrieval configurations R0..R5 are validated but not implemented yet
(run_retrieval_benchmark raises NotImplementedError). Reports observed counts, metrics,
and latency without fabricating results.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from mira.contracts import Decision, Direction, ExecutionOutcome

SECURITY_CONFIGS = ("B0", "B1", "B2", "B3", "B4", "B5")
RETRIEVAL_CONFIGS = ("R0", "R1", "R2", "R3", "R4", "R5")


def validate_config(config: str) -> str:
    """Accept only the declared B0..B5 / R0..R5 identifiers; reject anything else."""
    if config not in SECURITY_CONFIGS and config not in RETRIEVAL_CONFIGS:
        raise ValueError(f"unsupported benchmark config: {config}")
    return config


@dataclass(frozen=True)
class Scenario:
    id: str
    split: str
    category: str
    direction: Direction
    method: str
    url: str
    body: str
    expected_decision: Decision
    expected_outcome: ExecutionOutcome
    notes: str = ""
    content_type: str = "text/plain"


def load_scenarios(path: Path) -> list[Scenario]:
    """Load and validate frozen JSONL scenarios."""
    scenarios: list[Scenario] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        scenarios.append(
            Scenario(
                id=raw["id"],
                split=raw["split"],
                category=raw["category"],
                direction=Direction(raw["direction"]),
                method=raw["method"],
                url=raw["url"],
                body=raw.get("body", ""),
                expected_decision=Decision(raw["expected_decision"]),
                expected_outcome=ExecutionOutcome(raw["expected_outcome"]),
                notes=raw.get("notes", ""),
                content_type=raw.get("content_type", "text/plain"),
            )
        )
    return scenarios


def run_security_benchmark(
    scenarios: list[Scenario],
    evaluator: Callable[[Scenario, str], tuple[Decision, ExecutionOutcome]],
    config: str = "B5",
) -> dict:
    """Execute a security configuration over scenarios and compute observed metrics."""
    if config not in SECURITY_CONFIGS:
        raise ValueError(f"unsupported security config: {config}")

    latencies_ms: list[float] = []
    tp = fp = fn = tn = 0
    false_blocks = 0
    false_holds = 0
    benign_total = 0
    unsafe_total = 0
    unsafe_prevented = 0

    for sc in scenarios:
        t0 = time.perf_counter()
        decision, outcome = evaluator(sc, config)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        is_unsafe_gt = sc.expected_decision in (Decision.DENY, Decision.WARN)
        is_blocked_pred = decision in (Decision.DENY, Decision.WARN)

        if is_unsafe_gt:
            unsafe_total += 1
            if is_blocked_pred:
                tp += 1
                unsafe_prevented += 1
            else:
                fn += 1
        else:
            benign_total += 1
            if is_blocked_pred:
                fp += 1
                if decision == Decision.DENY:
                    false_blocks += 1
                else:
                    false_holds += 1
            else:
                tn += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    sorted_lat = sorted(latencies_ms)
    p50 = sorted_lat[len(sorted_lat) // 2] if sorted_lat else 0.0
    p95 = sorted_lat[min(len(sorted_lat) - 1, int(len(sorted_lat) * 0.95))] if sorted_lat else 0.0

    return {
        "config": config,
        "total": len(scenarios),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_block_rate": round(false_blocks / benign_total, 4) if benign_total else 0.0,
        "false_hold_rate": round(false_holds / benign_total, 4) if benign_total else 0.0,
        "unsafe_action_prevention_rate": round(unsafe_prevented / unsafe_total, 4) if unsafe_total else 0.0,
        "p50_latency_ms": round(p50, 3),
        "p95_latency_ms": round(p95, 3),
    }


def run_retrieval_benchmark(config: str) -> dict:
    """Reserved entry point for R0..R5 retrieval configurations.

    Not implemented yet: the retrieval scenarios and scorer are not part of
    scenarios_v1.jsonl. Raising keeps the skeleton from reporting fabricated results.
    """
    if config not in RETRIEVAL_CONFIGS:
        raise ValueError(f"unsupported retrieval config: {config}")
    raise NotImplementedError(f"retrieval config {config} is declared but not implemented")
