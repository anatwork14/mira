"""Interoperability adapters: JSONL, ExposureFinding, STIX 2.1, OpenTelemetry (K11).

Invariants:
- Public exports (STIX 2.1, JSONL) strictly exclude private and local-only knowledge.
- Privacy guard prevents secrets/credentials from ever being exported.
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Iterable

from mira.contracts import (
    ExposureFinding,
    PackVisibility,
    ResourceMetrics,
    SecurityEvent,
)
from mira.storage.telemetry import _validate_privacy_safe

SUPPORTED_STIX_TYPES = frozenset({"indicator", "vulnerability", "software", "relationship"})
_PRIVATE_VISIBILITIES = frozenset({PackVisibility.PRIVATE.value, PackVisibility.LOCAL_ONLY.value})


def export_events_jsonl(events: Iterable[SecurityEvent]) -> str:
    """Export sanitized SecurityEvent records as newline-delimited JSON."""
    lines: list[str] = []
    for ev in events:
        data = ev.model_dump(mode="json")
        _validate_privacy_safe(data)
        lines.append(json.dumps(data, sort_keys=True))
    return "\n".join(lines)


def export_exposure_findings(findings: Iterable[ExposureFinding]) -> dict[str, Any]:
    """Export structured ExposureFinding records."""
    items = []
    for f in findings:
        data = f.model_dump(mode="json")
        _validate_privacy_safe(data)
        items.append(data)
    return {"schema_version": 1, "count": len(items), "findings": items}


def export_stix_bundle(
    records: Iterable[dict[str, Any]],
    *,
    public_export: bool = True,
) -> dict[str, Any]:
    """Export supported knowledge records to a STIX 2.1 bundle.

    When public_export=True, private and local-only records are strictly excluded.
    """
    _VALID_VISIBILITIES = frozenset({v.value for v in PackVisibility})

    def _norm_vis(val: Any) -> str:
        if isinstance(val, PackVisibility):
            return val.value
        if isinstance(val, str):
            norm = val.strip().lower()
            if norm not in _VALID_VISIBILITIES:
                raise ValueError(f"Invalid visibility label: {val!r}")
            return norm
        raise ValueError(f"Invalid visibility label type: {val!r}")

    objects: list[dict[str, Any]] = []
    for rec in records:
        auth_vis = rec.get("_visibility")
        decl_vis = rec.get("visibility")
        if auth_vis is not None and decl_vis is not None and _norm_vis(auth_vis) != _norm_vis(decl_vis):
            raise ValueError(f"Conflicting visibility labels: _visibility={auth_vis!r} vs visibility={decl_vis!r}")
        # Apply most restrictive visibility; authoritative _visibility can never be weakened
        vis_candidates = [_norm_vis(v) for v in (auth_vis, decl_vis) if v is not None]
        if any(v in _PRIVATE_VISIBILITIES for v in vis_candidates):
            effective_vis = PackVisibility.LOCAL_ONLY.value if PackVisibility.LOCAL_ONLY.value in vis_candidates else PackVisibility.PRIVATE.value
        else:
            effective_vis = vis_candidates[0] if vis_candidates else PackVisibility.PUBLIC.value

        if public_export and effective_vis in _PRIVATE_VISIBILITIES:
            continue

        stix_type = str(rec.get("stix_type", "indicator")).lower()
        if stix_type not in SUPPORTED_STIX_TYPES:
            continue

        _validate_privacy_safe(rec)
        obj_id = rec.get("stix_id") or f"{stix_type}--{uuid.uuid5(uuid.NAMESPACE_URL, str(rec.get('entity_id', uuid.uuid4())))}"
        stix_obj: dict[str, Any] = {
            "type": stix_type,
            "spec_version": "2.1",
            "id": obj_id,
            "name": str(rec.get("entity_id", "unknown")),
            "description": str(rec.get("fact", rec.get("claim", ""))),
        }
        if stix_type == "indicator":
            stix_obj["pattern_type"] = "stix"
            stix_obj["pattern"] = str(rec.get("pattern", f"[domain-name:value = '{rec.get('entity_id', '')}']"))
        objects.append(stix_obj)

    return {
        "type": "bundle",
        "id": f"bundle--{uuid.uuid4()}",
        "spec_version": "2.1",
        "objects": objects,
    }


def import_stix_bundle(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    """Import supported STIX 2.1 objects from a bundle into normalized MIRA dicts."""
    if bundle.get("type") != "bundle" or not isinstance(bundle.get("objects"), list):
        raise ValueError("Invalid STIX 2.1 bundle")
    imported: list[dict[str, Any]] = []
    for obj in bundle["objects"]:
        if not isinstance(obj, dict):
            continue
        stix_type = str(obj.get("type", "")).lower()
        if stix_type not in SUPPORTED_STIX_TYPES:
            continue
        imported.append(
            {
                "stix_id": str(obj.get("id", "")),
                "stix_type": stix_type,
                "entity_id": str(obj.get("name", obj.get("id", ""))),
                "fact": str(obj.get("description", "")),
                "visibility": PackVisibility.PUBLIC.value,
            }
        )
    return imported


def export_otel_metrics(
    metrics: ResourceMetrics,
    *,
    service_name: str = "mira",
) -> dict[str, Any]:
    """Export ResourceMetrics as an OpenTelemetry-compatible JSON snapshot."""
    ts_ns = int(metrics.timestamp.timestamp() * 1_000_000_000)
    gauges = {
        "mira.flows.observed": metrics.observed_flows,
        "mira.requests.forwarded": metrics.forwarded_requests,
        "mira.requests.blocked": metrics.blocked_requests,
        "mira.responses.delivered": metrics.delivered_responses,
        "mira.responses.withheld": metrics.withheld_responses,
        "mira.decisions.warn": metrics.warn_count,
        "mira.latency.p50_ms": metrics.p50_latency_ms,
        "mira.latency.p95_ms": metrics.p95_latency_ms,
    }
    return {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": service_name}},
                    ]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "mira.telemetry", "version": "1.0.0"},
                        "metrics": [
                            {
                                "name": name,
                                "gauge": {
                                    "dataPoints": [
                                        {
                                            "timeUnixNano": str(ts_ns),
                                            "asDouble": float(val),
                                        }
                                    ]
                                },
                            }
                            for name, val in gauges.items()
                        ],
                    }
                ],
            }
        ]
    }
