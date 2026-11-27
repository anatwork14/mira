"""Tests for Phase 8.5 CLI/Onboarding (H10) and Consolidated Personal Intelligence Hub (H09)."""
from fastapi.testclient import TestClient

from mira.cli import ca_setup_guide, rollback_profile, select_profile, validate_environment
from mira.dashboard.app import DashboardState, create_app


def test_cli_profiles_rollback_and_ca_guide(tmp_path):
    env = validate_environment()
    assert "python_version" in env
    assert env["ready_for_lite"] is True

    p1 = select_profile("balanced", tmp_path)
    assert p1["profile"] == "balanced"
    assert p1["llm_enabled"] is True

    p2 = select_profile("lite", tmp_path)
    assert p2["profile"] == "lite"
    assert p2["llm_enabled"] is False
    assert len(p2["disabled_capabilities"]) >= 1

    rb = rollback_profile(tmp_path)
    assert rb["rolled_back"] is True
    assert rb["active"]["profile"] == "balanced"

    ca = ca_setup_guide()
    assert ca["auto_installed"] is False
    assert "security add-trusted-cert" in ca["macos_install_cmd"]
    assert "delete-certificate" in ca["macos_remove_cmd"]


def test_h09_personal_hub_six_workspaces():
    client = TestClient(create_app(DashboardState()))
    html = client.get("/").text
    for label in [
        "Home",
        "Trust Explorer",
        "Security Inbox",
        "Software &amp; Exposure",
        "Agent Assurance",
        "Settings &amp; Knowledge",
    ]:
        assert label in html
