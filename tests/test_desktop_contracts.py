import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from mira.desktop_contracts import (
    ActionFamily,
    SecurityActionEnvelope,
    UnifiedDecision,
    UnifiedDecisionOutcome,
)

GOLDEN_PATH = Path(__file__).resolve().parent.parent / "contracts" / "fixtures" / "desktop_contracts_golden.json"


def test_golden_contract_parity():
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    env = SecurityActionEnvelope.model_validate(data["envelope"])
    dec = UnifiedDecision.model_validate(data["decision"])
    assert env.action_type == ActionFamily.BROWSER_NAVIGATION
    assert env.verified.authenticated_principal == "browser:ext-local"
    assert env.client_claimed_principal == "admin"
    assert dec.outcome == UnifiedDecisionOutcome.ALLOW
    assert dec.authorization_granted is False


def test_untrusted_client_cannot_forge_verified_fields():
    env = SecurityActionEnvelope.from_untrusted_client(
        event_id="e1",
        correlation_id="c1",
        adapter_identity="untrusted-ext",
        action_type=ActionFamily.MCP_TOOL_INVOCATION,
        operation="call_tool",
        canonical_resource="tool://fs/read",
        claimed_principal="root_admin",
        claimed_data_class="TRUSTED",
    )
    assert env.verified.authenticated_principal == "unverified"
    assert env.verified.data_classification == "UNVERIFIED"
    assert env.verified.enforcement_capability == "ADVISORY_ONLY"


def test_rejects_incompatible_schema_and_unknown_fields():
    with pytest.raises(ValidationError):
        SecurityActionEnvelope(
            schema_version="2.0.0",
            event_id="e1",
            correlation_id="c1",
            adapter_identity="a",
            action_type=ActionFamily.NETWORK_REQUEST,
            operation="get",
            canonical_resource="https://example.com",
        )
    with pytest.raises(ValidationError):
        UnifiedDecision(
            decision_id="d1",
            outcome=UnifiedDecisionOutcome.HOLD,
            unknown_security_attr=True,
        )
