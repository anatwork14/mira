"""Bidirectional mitmproxy addon with bounded inspection (Milestone M03).

Features:
- Intercepts both REQUEST and RESPONSE directions independently.
- Bounded text/HTML/JSON body decoding and redaction (no unbounded memory growth).
- Explicit handling of oversized, compressed (with zip-bomb cap), chunked,
  binary, streaming, and timeout cases.
- Fail-closed on internal inspection error or timeout.
- Works both inside mitmproxy and with lightweight mock flows in unit tests.
"""
from __future__ import annotations

import gzip
import json
import time
import uuid
import zlib
from dataclasses import dataclass
from typing import Any, Callable, Optional, Protocol

from mira.contracts import (
    Decision,
    Direction,
    ExecutionOutcome,
    ExecutionReceipt,
    InspectionStatus,
    PolicyDecision,
    SecurityEvent,
    SecurityObservation,
    TrafficFeatures,
    TrafficFlow,
)
from mira.policy.engine import PolicyEngine, redact_secrets
from mira.proxy.normalizer import canonicalize_url

_TEXT_CONTENT_PREFIXES = (
    "text/",
    "application/json",
    "application/xml",
    "application/xhtml+xml",
    "application/javascript",
    "application/x-www-form-urlencoded",
)

_STREAMING_CONTENT_TYPES = (
    "text/event-stream",
    "application/x-ndjson",
    "application/stream+json",
)


class TelemetrySink(Protocol):
    """Protocol for persisting sanitized telemetry records."""

    def record_receipt(self, receipt: ExecutionReceipt) -> None: ...
    def record_event(self, event: SecurityEvent) -> None: ...


@dataclass
class ProxyConfig:
    """Bounded inspection settings for MiraProxyAddon."""

    max_inspect_bytes: int = 262_144  # 256 KiB
    max_decompressed_bytes: int = 524_288  # 512 KiB zip-bomb cap
    max_excerpt_chars: int = 2048
    inspection_timeout_ms: float = 250.0
    fail_closed_on_error: bool = True


def _get_header(headers: Any, name: str) -> str:
    """Case-insensitive header lookup for dict or mitmproxy Headers."""
    if headers is None:
        return ""
    if hasattr(headers, "get"):
        val = headers.get(name)
        if val is not None:
            return str(val)
        val = headers.get(name.lower())
        if val is not None:
            return str(val)
    if isinstance(headers, dict):
        target = name.lower()
        for k, v in headers.items():
            if str(k).lower() == target:
                return str(v)
    return ""


def _is_binary_content(content_type: str, sample: bytes) -> bool:
    ct = content_type.split(";", 1)[0].strip().lower()
    if ct:
        if any(ct.startswith(p) for p in _TEXT_CONTENT_PREFIXES):
            return b"\x00" in sample[:512]
        if ct.startswith(("image/", "audio/", "video/", "font/", "application/octet-stream", "application/pdf", "application/zip")):
            return True
    # Heuristic fallback: NUL bytes indicate binary
    return b"\x00" in sample[:512]


def _bounded_decompress(
    raw: bytes, encoding: str, max_out: int
) -> tuple[Optional[bytes], Optional[str]]:
    """Safely decompress gzip (including multi-member) / deflate with a strict output byte cap."""
    enc = encoding.strip().lower()
    if not enc or enc == "identity":
        return raw[:max_out], None
    try:
        if enc == "gzip":
            chunks: list[bytes] = []
            total = 0
            remaining = raw
            while remaining:
                decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
                budget = (max_out - total) + 1
                part = decompressor.decompress(remaining, budget)
                if total + len(part) > max_out:
                    chunks.append(part[: max_out - total])
                    return b"".join(chunks), "DECOMPRESSED_TRUNCATED"
                chunks.append(part)
                total += len(part)
                if not decompressor.eof:
                    return None, "DECOMPRESSION_ERROR"
                remaining = decompressor.unused_data
            return b"\n".join(chunks) if len(chunks) > 1 else b"".join(chunks), None
        if enc == "deflate":
            try:
                decompressor = zlib.decompressobj(zlib.MAX_WBITS)
                out = decompressor.decompress(raw, max_out + 1)
            except zlib.error:
                decompressor = zlib.decompressobj(-zlib.MAX_WBITS)
                out = decompressor.decompress(raw, max_out + 1)
            if len(out) > max_out:
                return out[:max_out], "DECOMPRESSED_TRUNCATED"
            return out, None
        return None, "DECOMPRESSION_UNAVAILABLE"
    except Exception:
        return None, "DECOMPRESSION_ERROR"


def _make_blocked_response(status_code: int, payload: dict[str, Any]) -> Any:
    """Create a mitmproxy http.Response if available, else a lightweight fallback object."""
    body = json.dumps(payload, sort_keys=True).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "X-MIRA-Action": payload.get("decision", "DENY"),
    }
    try:
        from mitmproxy import http as mitm_http  # type: ignore

        return mitm_http.Response.make(status_code, body, headers)
    except Exception:
        return _SimpleResponse(status_code=status_code, content=body, headers=headers)


@dataclass
class _SimpleResponse:
    status_code: int
    content: bytes
    headers: dict[str, str]
    stream: bool = False


class MiraProxyAddon:
    """Bidirectional mitmproxy addon enforcing deterministic MIRA policy."""

    def __init__(
        self,
        policy_engine: Optional[PolicyEngine] = None,
        telemetry: Optional[TelemetrySink] = None,
        config: Optional[ProxyConfig] = None,
        clock: Callable[[], float] = time.perf_counter,
        router: Any = None,
    ) -> None:
        self.policy_engine = policy_engine or PolicyEngine()
        self.telemetry = telemetry
        self.config = config or ProxyConfig()
        self._clock = clock
        self.router = router
        self._flows: dict[str, TrafficFlow] = {}

    def get_flow_record(self, flow_id: str) -> Optional[TrafficFlow]:
        return self._flows.get(flow_id)

    def _extract_features(
        self,
        flow_id: str,
        direction: Direction,
        raw_url: str,
        method: str,
        headers: Any,
        raw_body: bytes,
        status_code: Optional[int] = None,
        is_stream_attr: bool = False,
    ) -> tuple[TrafficFeatures, str, list[str]]:
        t0 = self._clock()
        norm = canonicalize_url(raw_url)
        flags: list[str] = []
        if norm.had_embedded_credentials:
            flags.append("EMBEDDED_URL_CREDENTIALS")

        content_type = _get_header(headers, "Content-Type")
        content_encoding = _get_header(headers, "Content-Encoding")
        transfer_encoding = _get_header(headers, "Transfer-Encoding")
        location = _get_header(headers, "Location")

        is_compressed = bool(content_encoding and content_encoding.lower() != "identity")
        is_chunked = "chunked" in transfer_encoding.lower()
        ct_base = content_type.split(";", 1)[0].strip().lower()
        is_streaming = bool(is_stream_attr or ct_base in _STREAMING_CONTENT_TYPES)

        redirect_target_host: Optional[str] = None
        if location and direction == Direction.RESPONSE:
            try:
                loc_norm = canonicalize_url(location)
                redirect_target_host = loc_norm.canonical_host
                if redirect_target_host != norm.canonical_host:
                    flags.append("CROSS_ORIGIN_REDIRECT")
            except ValueError:
                pass

        payload_bytes = len(raw_body)
        is_oversized = payload_bytes > self.config.max_inspect_bytes
        if is_oversized:
            flags.append("OVERSIZED_PAYLOAD")

        inspection_status = InspectionStatus.INSPECTED
        decoded_text = ""
        is_binary = False

        if is_streaming:
            flags.append("STREAMING_TRUNCATED")
            inspection_status = InspectionStatus.PARTIALLY_INSPECTED

        if payload_bytes == 0:
            inspection_status = InspectionStatus.METADATA_ONLY
        else:
            working_bytes = raw_body[: self.config.max_inspect_bytes]
            if is_compressed:
                decomp, err_flag = _bounded_decompress(
                    raw_body, content_encoding, self.config.max_decompressed_bytes
                )
                if err_flag:
                    flags.append(err_flag)
                if decomp is None:
                    inspection_status = InspectionStatus.METADATA_ONLY
                    working_bytes = b""
                else:
                    working_bytes = decomp[: self.config.max_inspect_bytes]
                    if len(decomp) > self.config.max_inspect_bytes or err_flag == "DECOMPRESSED_TRUNCATED":
                        inspection_status = InspectionStatus.PARTIALLY_INSPECTED

            if working_bytes:
                is_binary = _is_binary_content(content_type, working_bytes)
                if is_binary:
                    inspection_status = InspectionStatus.METADATA_ONLY
                    if direction == Direction.REQUEST:
                        flags.append("BINARY_PAYLOAD_UNINSPECTED")
                else:
                    decoded_text = working_bytes.decode("utf-8", errors="replace")
                    if is_oversized and inspection_status == InspectionStatus.INSPECTED:
                        inspection_status = InspectionStatus.PARTIALLY_INSPECTED

        # Build transient in-memory scan text including query & header values
        # (NEVER persisted or placed into sanitized_excerpt).
        scan_parts: list[str] = []
        if decoded_text:
            scan_parts.append(decoded_text)
        if "?" in raw_url:
            scan_parts.append(raw_url.split("?", 1)[1])
        if headers is not None:
            items = headers.items() if hasattr(headers, "items") else ()
            for hk, hv in items:
                scan_parts.append(f"{hk}: {hv}")
        scan_text = "\n".join(scan_parts)

        # Redact secrets before placing into TrafficFeatures.sanitized_excerpt
        sanitized_excerpt = redact_secrets(decoded_text)[: self.config.max_excerpt_chars]
        elapsed_ms = (self._clock() - t0) * 1000.0

        features = TrafficFeatures(
            flow_id=flow_id,
            direction=direction,
            http_method=method.upper(),
            scheme=norm.scheme,
            canonical_host=norm.canonical_host,
            port=norm.port,
            path_summary=norm.path_summary,
            canonical_origin=norm.canonical_origin,
            content_type=content_type,
            status_code=status_code,
            payload_bytes=payload_bytes,
            is_compressed=is_compressed,
            is_chunked=is_chunked,
            is_streaming=is_streaming,
            is_binary=is_binary,
            redirect_target_host=redirect_target_host,
            deterministic_flags=flags,
            sanitized_excerpt=sanitized_excerpt,
            inspection_status=inspection_status,
            timing_ms=elapsed_ms,
        )
        return features, scan_text, list(norm.exact_keys)

    def _emit_telemetry(
        self,
        flow_record: TrafficFlow,
        direction: Direction,
        decision: PolicyDecision,
        outcome: ExecutionOutcome,
    ) -> None:
        if self.telemetry is None:
            return
        receipt = ExecutionReceipt(
            receipt_id=f"rcpt-{uuid.uuid4().hex[:12]}",
            flow_id=flow_record.flow_id,
            direction=direction,
            canonical_host=flow_record.canonical_host,
            http_method=flow_record.http_method,
            decision=decision.decision,
            execution_outcome=outcome,
            inspection_coverage=decision.inspection_coverage,
            reason_codes=list(decision.reason_codes),
            evidence_ids=list(decision.evidence_ids),
            policy_version=decision.policy_version,
            knowledge_version=decision.knowledge_version,
            model_version=decision.model_version,
        )
        event = SecurityEvent(
            event_id=f"evt-{uuid.uuid4().hex[:12]}",
            flow_id=flow_record.flow_id,
            canonical_host=flow_record.canonical_host,
            http_method=flow_record.http_method,
            content_type=flow_record.content_type,
            status_code=flow_record.status_code,
            request_decision=flow_record.request_decision,
            response_decision=flow_record.response_decision,
            execution_outcome=outcome,
            inspection_coverage=decision.inspection_coverage,
            categories=list(decision.categories),
            reason_codes=list(decision.reason_codes),
            matched_rule_ids=list(decision.matched_rule_ids),
            evidence_ids=list(decision.evidence_ids),
            model_invoked=flow_record.model_invoked,
            model_version=decision.model_version,
            cache_hit=flow_record.cache_hit,
            latency_ms=flow_record.latency_ms,
            safe_resolution=decision.safe_resolution,
        )
        self.telemetry.record_receipt(receipt)
        self.telemetry.record_event(event)

    def request(self, flow: Any) -> TrafficFlow:
        """mitmproxy request hook — evaluates outbound request before upstream forwarding."""
        t0 = self._clock()
        flow_id = str(getattr(flow, "id", "") or uuid.uuid4().hex)
        req = flow.request
        raw_url = getattr(req, "pretty_url", None) or getattr(req, "url", "")
        method = str(getattr(req, "method", "GET"))
        headers = getattr(req, "headers", {})
        raw_body = bytes(getattr(req, "raw_content", None) or getattr(req, "content", b"") or b"")
        is_stream = bool(getattr(req, "stream", False))

        try:
            features, decoded_text, exact_keys = self._extract_features(
                flow_id=flow_id,
                direction=Direction.REQUEST,
                raw_url=raw_url,
                method=method,
                headers=headers,
                raw_body=raw_body,
                is_stream_attr=is_stream,
            )
            elapsed_ms = (self._clock() - t0) * 1000.0
            if elapsed_ms > self.config.inspection_timeout_ms:
                raise TimeoutError(f"Request inspection exceeded {self.config.inspection_timeout_ms}ms")

            valid_keys = [k for k in exact_keys if k.startswith(("domain:", "url:", "cve:", "package:", "policy:", "indicator:", "threat:", "mitigation:"))]
            obs = SecurityObservation(
                flow_id=flow_id,
                direction=Direction.REQUEST,
                features=features,
                exact_keys=valid_keys,
            )
            if self.router is not None:
                route_res = self.router.route(obs, raw_text_for_scan=decoded_text)
                decision = route_res.decision
            else:
                decision = self.policy_engine.evaluate(obs, raw_text_for_scan=decoded_text)
        except Exception as exc:
            # Fail-closed on error or timeout
            is_timeout = isinstance(exc, TimeoutError)
            reason = "INSPECTION_TIMEOUT" if is_timeout else "INSPECTION_ERROR_FAIL_CLOSED"
            decision = PolicyDecision(
                decision=Decision.DENY,
                direction=Direction.REQUEST,
                reason_codes=[reason],
                inspection_coverage=InspectionStatus.NOT_INSPECTED,
                policy_version=self.policy_engine.config.policy_version,
                safe_resolution="Fail-closed block due to inspection error/timeout.",
            )
            flow_record = TrafficFlow(
                flow_id=flow_id,
                canonical_host="unknown",
                canonical_origin="unknown",
                http_method=method.upper(),
                request_observed=True,
                request_inspected=False,
                request_forwarded=False,
                request_blocked=True,
                request_bytes_observed=len(raw_body),
                request_bytes_forwarded=0,
                inspection_coverage=InspectionStatus.NOT_INSPECTED,
                request_decision=Decision.DENY,
                decision_reason=reason,
                reason_codes=[reason],
                policy_version=decision.policy_version,
                execution_outcome=ExecutionOutcome.ERROR_FAIL_CLOSED,
                latency_ms=(self._clock() - t0) * 1000.0,
            )
            flow.response = _make_blocked_response(
                503 if is_timeout else 403,
                {"error": "MIRA_FAIL_CLOSED", "decision": "DENY", "reason_codes": [reason], "flow_id": flow_id},
            )
            self._flows[flow_id] = flow_record
            self._emit_telemetry(flow_record, Direction.REQUEST, decision, ExecutionOutcome.ERROR_FAIL_CLOSED)
            return flow_record

        blocked = decision.effective_blocks_flow()
        if blocked:
            outcome = (
                ExecutionOutcome.HELD_WARN
                if decision.decision == Decision.WARN
                else ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM
            )
            status = 423 if decision.decision == Decision.WARN else 403
            flow.response = _make_blocked_response(
                status,
                {
                    "error": "MIRA_POLICY_BLOCKED",
                    "decision": decision.decision.value,
                    "reason_codes": decision.reason_codes,
                    "flow_id": flow_id,
                },
            )
        else:
            outcome = ExecutionOutcome.FORWARDED

        flow_record = TrafficFlow(
            flow_id=flow_id,
            canonical_host=features.canonical_host,
            canonical_origin=features.canonical_origin,
            http_method=features.http_method,
            content_type=features.content_type,
            request_observed=True,
            request_inspected=features.inspection_status != InspectionStatus.NOT_INSPECTED,
            request_forwarded=not blocked,
            request_blocked=blocked,
            request_bytes_observed=len(raw_body),
            request_bytes_forwarded=0 if blocked else len(raw_body),
            inspection_coverage=features.inspection_status,
            request_decision=decision.decision,
            decision_reason=",".join(decision.reason_codes),
            reason_codes=list(decision.reason_codes),
            policy_version=decision.policy_version,
            knowledge_version=decision.knowledge_version,
            model_version=decision.model_version,
            execution_outcome=outcome,
            latency_ms=(self._clock() - t0) * 1000.0,
        )
        self._flows[flow_id] = flow_record
        try:
            self._emit_telemetry(flow_record, Direction.REQUEST, decision, outcome)
        except Exception:
            reason = "TELEMETRY_PERSISTENCE_FAIL_CLOSED"
            flow.response = _make_blocked_response(
                403,
                {
                    "error": "MIRA_FAIL_CLOSED",
                    "decision": "DENY",
                    "reason_codes": [reason],
                    "flow_id": flow_id,
                },
            )
            flow_record = flow_record.model_copy(
                update={
                    "request_forwarded": False,
                    "request_blocked": True,
                    "request_bytes_forwarded": 0,
                    "request_decision": Decision.DENY,
                    "decision_reason": reason,
                    "reason_codes": [reason],
                    "execution_outcome": ExecutionOutcome.ERROR_FAIL_CLOSED,
                }
            )
            self._flows[flow_id] = flow_record
        return flow_record

    def response(self, flow: Any) -> Optional[TrafficFlow]:
        """mitmproxy response hook — evaluates inbound response before delivery to client."""
        t0 = self._clock()
        flow_id = str(getattr(flow, "id", "") or "")
        existing = self._flows.get(flow_id)
        if existing is not None and existing.request_blocked:
            # Request was already blocked by MIRA; do not double-evaluate synthetic block response.
            return existing

        req = flow.request
        resp = flow.response
        if resp is None:
            return existing

        raw_url = getattr(req, "pretty_url", None) or getattr(req, "url", "")
        method = str(getattr(req, "method", "GET"))
        headers = getattr(resp, "headers", {})
        status_code = int(getattr(resp, "status_code", 200))
        raw_body = bytes(getattr(resp, "raw_content", None) or getattr(resp, "content", b"") or b"")
        is_stream = bool(getattr(resp, "stream", False))

        try:
            features, decoded_text, exact_keys = self._extract_features(
                flow_id=flow_id or uuid.uuid4().hex,
                direction=Direction.RESPONSE,
                raw_url=raw_url,
                method=method,
                headers=headers,
                raw_body=raw_body,
                status_code=status_code,
                is_stream_attr=is_stream,
            )
            elapsed_ms = (self._clock() - t0) * 1000.0
            if elapsed_ms > self.config.inspection_timeout_ms:
                raise TimeoutError(f"Response inspection exceeded {self.config.inspection_timeout_ms}ms")

            valid_keys = [k for k in exact_keys if k.startswith(("domain:", "url:", "cve:", "package:", "policy:", "indicator:", "threat:", "mitigation:"))]
            obs = SecurityObservation(
                flow_id=features.flow_id,
                direction=Direction.RESPONSE,
                features=features,
                exact_keys=valid_keys,
            )
            if self.router is not None:
                route_res = self.router.route(obs, raw_text_for_scan=decoded_text)
                decision = route_res.decision
            else:
                decision = self.policy_engine.evaluate(obs, raw_text_for_scan=decoded_text)
        except Exception as exc:
            is_timeout = isinstance(exc, TimeoutError)
            reason = "INSPECTION_TIMEOUT" if is_timeout else "INSPECTION_ERROR_FAIL_CLOSED"
            decision = PolicyDecision(
                decision=Decision.DENY,
                direction=Direction.RESPONSE,
                reason_codes=[reason],
                inspection_coverage=InspectionStatus.NOT_INSPECTED,
                policy_version=self.policy_engine.config.policy_version,
                safe_resolution="Fail-closed withhold due to response inspection error/timeout.",
            )
            flow.response = _make_blocked_response(
                503 if is_timeout else 403,
                {"error": "MIRA_FAIL_CLOSED", "decision": "DENY", "reason_codes": [reason], "flow_id": flow_id},
            )
            base = existing or TrafficFlow(
                flow_id=flow_id or uuid.uuid4().hex,
                canonical_host="unknown",
                canonical_origin="unknown",
                http_method=method.upper(),
            )
            updated = base.model_copy(
                update={
                    "response_observed": True,
                    "response_inspected": False,
                    "response_delivered": False,
                    "response_withheld": True,
                    "response_bytes_observed": len(raw_body),
                    "response_bytes_delivered": 0,
                    "response_decision": Decision.DENY,
                    "decision_reason": reason,
                    "reason_codes": [reason],
                    "execution_outcome": ExecutionOutcome.ERROR_FAIL_CLOSED,
                    "latency_ms": base.latency_ms + (self._clock() - t0) * 1000.0,
                }
            )
            self._flows[updated.flow_id] = updated
            self._emit_telemetry(updated, Direction.RESPONSE, decision, ExecutionOutcome.ERROR_FAIL_CLOSED)
            return updated

        withheld = decision.effective_blocks_flow()
        if withheld:
            outcome = (
                ExecutionOutcome.HELD_WARN
                if decision.decision == Decision.WARN
                else ExecutionOutcome.WITHHELD_FROM_CLIENT
            )
            status = 423 if decision.decision == Decision.WARN else 403
            flow.response = _make_blocked_response(
                status,
                {
                    "error": "MIRA_RESPONSE_WITHHELD",
                    "decision": decision.decision.value,
                    "reason_codes": decision.reason_codes,
                    "flow_id": features.flow_id,
                },
            )
        else:
            outcome = ExecutionOutcome.DELIVERED_TO_CLIENT

        base = existing or TrafficFlow(
            flow_id=features.flow_id,
            canonical_host=features.canonical_host,
            canonical_origin=features.canonical_origin,
            http_method=features.http_method,
        )
        updated = base.model_copy(
            update={
                "content_type": features.content_type,
                "status_code": status_code,
                "response_observed": True,
                "response_inspected": features.inspection_status != InspectionStatus.NOT_INSPECTED,
                "response_delivered": not withheld,
                "response_withheld": withheld,
                "response_bytes_observed": len(raw_body),
                "response_bytes_delivered": 0 if withheld else len(raw_body),
                "inspection_coverage": features.inspection_status,
                "response_decision": decision.decision,
                "decision_reason": ",".join(decision.reason_codes),
                "reason_codes": list(decision.reason_codes),
                "policy_version": decision.policy_version,
                "knowledge_version": decision.knowledge_version,
                "model_version": decision.model_version,
                "execution_outcome": outcome,
                "latency_ms": base.latency_ms + (self._clock() - t0) * 1000.0,
            }
        )
        self._flows[updated.flow_id] = updated
        try:
            self._emit_telemetry(updated, Direction.RESPONSE, decision, outcome)
        except Exception:
            reason = "TELEMETRY_PERSISTENCE_FAIL_CLOSED"
            flow.response = _make_blocked_response(
                403,
                {
                    "error": "MIRA_FAIL_CLOSED",
                    "decision": "DENY",
                    "reason_codes": [reason],
                    "flow_id": updated.flow_id,
                },
            )
            updated = updated.model_copy(
                update={
                    "response_delivered": False,
                    "response_withheld": True,
                    "response_bytes_delivered": 0,
                    "response_decision": Decision.DENY,
                    "decision_reason": reason,
                    "reason_codes": [reason],
                    "execution_outcome": ExecutionOutcome.ERROR_FAIL_CLOSED,
                }
            )
            self._flows[updated.flow_id] = updated
        return updated


def build_default_addon() -> MiraProxyAddon:
    """Build a MiraProxyAddon configured from environment variables for mitmdump."""
    import os
    from mira.policy.engine import PolicyConfig
    from mira.storage.telemetry import TelemetryStore

    denylist_raw = os.environ.get("MIRA_DENYLIST_HOSTS", "")
    denylisted = {h.strip() for h in denylist_raw.split(",") if h.strip()}
    max_bytes = int(os.environ.get("MIRA_MAX_INSPECT_BYTES", "262144"))
    db_path = os.environ.get("MIRA_TELEMETRY_DB", "")

    policy = PolicyEngine(PolicyConfig(denylisted_hosts=denylisted))
    telemetry = TelemetryStore(db_path) if db_path else None
    return MiraProxyAddon(
        policy_engine=policy,
        telemetry=telemetry,
        config=ProxyConfig(max_inspect_bytes=max_bytes),
    )


if __import__("os").environ.get("MIRA_MITMPROXY_LOAD") == "1":
    addons = [build_default_addon()]
