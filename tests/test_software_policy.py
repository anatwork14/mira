"""Unit tests for context-aware software policy engine (Phase 6A — Milestone U08)."""
from __future__ import annotations

import hashlib

from mira.contracts import (
    Decision,
    DownloadFeatures,
    EntityResolutionResult,
    TrustProfile,
    TrustStatus,
    VulnerabilityAssessment,
    VulnerabilityStatus,
)
from mira.policy.software import (
    SoftwareContext,
    SoftwarePolicyConfig,
    SoftwarePolicyEngine,
)

_GOOD_HASH = hashlib.sha256(b"verified-artifact").hexdigest()
_BAD_HASH = hashlib.sha256(b"tampered-artifact").hexdigest()


def _base_inputs():
    dl = DownloadFeatures(
        is_download=True,
        filename="python-3.12.4.pkg",
        mime_type="application/octet-stream",
        declared_product="python",
        declared_version="3.12.4",
        artifact_sha256=_GOOD_HASH,
    )
    ent = EntityResolutionResult(
        canonical_host="www.python.org",
        software_id="python",
        software_name="Python",
        resolved_version="3.12.4",
        publisher="Python Software Foundation",
        official_source=True,
        identity_verified=True,
        resolution_method="exact",
        evidence_ids=["EV-ENT-1"],
    )
    vuln = VulnerabilityAssessment(
        software_id="python",
        version="3.12.4",
        status=VulnerabilityStatus.CONFIRMED_NOT_AFFECTED,
        in_kev=False,
        evidence_ids=["EV-VULN-1"],
    )
    dom_trust = TrustProfile(
        scope="https://www.python.org",
        trust_score=95.0,
        evidence_coverage=1.0,
        status=TrustStatus.HIGHER_OBSERVED_TRUST,
    )
    sw_trust = TrustProfile(
        scope="software:python@3.12.4",
        trust_score=92.0,
        evidence_coverage=1.0,
        status=TrustStatus.HIGHER_OBSERVED_TRUST,
    )
    return dl, ent, vuln, dom_trust, sw_trust


def test_authorized_clean_download_and_strict_dimension_separation() -> None:
    dl, ent, vuln, dom_trust, sw_trust = _base_inputs()
    engine = SoftwarePolicyEngine(
        SoftwarePolicyConfig(
            allowed_publishers={"Python Software Foundation"},
            department_allowed_software={"engineering": {"python"}},
            allowed_os_by_software={"python": {"macos", "linux"}},
            approved_version_ranges={"python": ("3.11.0", "3.12.9")},
        )
    )
    ctx = SoftwareContext(department="engineering", target_os="macos", action="download", expected_sha256=_GOOD_HASH)
    breakdown, decision = engine.evaluate(
        download=dl,
        entity=ent,
        vulnerability=vuln,
        domain_trust=dom_trust,
        software_version_trust=sw_trust,
        context=ctx,
    )
    assert decision.decision == Decision.ALLOW
    assert breakdown.action_authorized is True
    assert breakdown.artifact_integrity == "VERIFIED"
    # Dimensions preserved separately (never averaged)
    assert breakdown.domain_trust.trust_score == 95.0
    assert breakdown.software_version_trust.trust_score == 92.0


def test_high_trust_cannot_bypass_kev_hash_mismatch_dept_os_version_or_unofficial() -> None:
    dl, ent, vuln, dom_trust, sw_trust = _base_inputs()
    engine = SoftwarePolicyEngine(
        SoftwarePolicyConfig(
            department_allowed_software={"finance": {"excel"}},
            allowed_os_by_software={"python": {"linux"}},
            approved_version_ranges={"python": ("3.11.0", "3.11.9")},
        )
    )

    # 1. Hash mismatch -> DENY
    b1, d1 = engine.evaluate(
        download=dl,
        entity=ent,
        vulnerability=vuln,
        domain_trust=dom_trust,
        software_version_trust=sw_trust,
        context=SoftwareContext(department="engineering", target_os="linux", expected_sha256=_BAD_HASH),
    )
    assert d1.decision == Decision.DENY
    assert b1.artifact_integrity == "MISMATCH"
    assert "DENY_ARTIFACT_HASH_MISMATCH" in d1.reason_codes

    # 2. KEV vulnerability -> DENY even with 95 domain trust
    kev_vuln = vuln.model_copy(update={"in_kev": True, "status": VulnerabilityStatus.CONFIRMED_AFFECTED})
    _, d2 = engine.evaluate(
        download=dl,
        entity=ent,
        vulnerability=kev_vuln,
        domain_trust=dom_trust,
        software_version_trust=sw_trust,
        context=SoftwareContext(department="engineering", target_os="linux", expected_sha256=_GOOD_HASH),
    )
    assert d2.decision == Decision.DENY
    assert "DENY_KNOWN_EXPLOITED_VULNERABILITY" in d2.reason_codes

    # 3. Department, OS, and version range violations -> DENY
    _, d3 = engine.evaluate(
        download=dl,
        entity=ent,
        vulnerability=vuln,
        domain_trust=dom_trust,
        software_version_trust=sw_trust,
        context=SoftwareContext(department="finance", target_os="windows", expected_sha256=_GOOD_HASH),
    )
    assert d3.decision == Decision.DENY
    assert "DENY_DEPARTMENT_NOT_ELIGIBLE" in d3.reason_codes
    assert "DENY_OS_NOT_ALLOWED" in d3.reason_codes
    assert "DENY_VERSION_OUT_OF_APPROVED_RANGE" in d3.reason_codes

    # 4. Unofficial source -> DENY
    unofficial_ent = ent.model_copy(update={"official_source": False})
    _, d4 = engine.evaluate(
        download=dl,
        entity=unofficial_ent,
        vulnerability=vuln,
        domain_trust=dom_trust,
        software_version_trust=sw_trust,
        context=SoftwareContext(department="engineering", target_os="linux", expected_sha256=_GOOD_HASH),
    )
    assert d4.decision == Decision.DENY
    assert "DENY_UNOFFICIAL_SOURCE" in d4.reason_codes


def test_unknown_software_missing_install_approval_and_unverified_artifact_hold_warn() -> None:
    dl, ent, vuln, dom_trust, sw_trust = _base_inputs()
    engine = SoftwarePolicyEngine()

    # Unknown software + missing artifact hash + install without ticket -> WARN (holds)
    unk_ent = ent.model_copy(update={"software_id": None, "software_name": "UNKNOWN", "identity_verified": False})
    unk_vuln = vuln.model_copy(update={"status": VulnerabilityStatus.UNKNOWN_VERSION})
    breakdown, decision = engine.evaluate(
        download=dl,
        entity=unk_ent,
        vulnerability=unk_vuln,
        domain_trust=dom_trust,
        software_version_trust=sw_trust,
        context=SoftwareContext(action="install", approved_install_ticket=None, expected_sha256=None),
    )
    assert decision.decision == Decision.WARN
    assert decision.requires_hold is True
    assert decision.effective_blocks_flow() is True
    assert breakdown.action_authorized is False
    assert breakdown.artifact_integrity == "UNVERIFIED"
    assert "WARN_UNKNOWN_SOFTWARE" in decision.reason_codes
    assert "WARN_INSTALL_APPROVAL_REQUIRED" in decision.reason_codes
    assert "WARN_ARTIFACT_UNVERIFIED" in decision.reason_codes
