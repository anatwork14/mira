"""Phase 8.5 tests for H03 PersonalProxyManager, H04 MacOSInventoryConnector, H07 StorageLifecycleManager, and H02 SecurityAudit."""
from __future__ import annotations

import plistlib
import sqlite3
from pathlib import Path

import pytest

from mira.audit.security_audit import run_security_audit
from mira.connectors.macos_inventory import MacOSInventoryConnector
from mira.deploy.personal_proxy import (
    DeploymentProfile,
    PersonalProxyConfig,
    PersonalProxyManager,
    RuntimeProfile,
)
from mira.storage.lifecycle import StorageBudget, StorageLifecycleManager


def test_h03_personal_proxy_lifecycle_rollback_and_boundaries() -> None:
    # Non-loopback bind rejected in personal_explicit mode
    with pytest.raises(ValueError, match="loopback"):
        PersonalProxyManager(
            PersonalProxyConfig(deployment_profile=DeploymentProfile.PERSONAL_EXPLICIT, bind_host="0.0.0.0")
        )

    mgr = PersonalProxyManager(PersonalProxyConfig(runtime_profile=RuntimeProfile.LITE, bind_port=8080))
    h1 = mgr.start(now=1000)
    assert h1["status"] == "running"
    assert h1["auto_install_ca"] is False
    assert h1["modify_system_proxy"] is False

    # Config update + safe rollback
    mgr.update_config(PersonalProxyConfig(runtime_profile=RuntimeProfile.ADVANCED, bind_port=8081))
    assert mgr.config.bind_port == 8081
    rolled = mgr.rollback_config()
    assert rolled.bind_port == 8080

    # Degraded state & coverage matrix
    mgr.set_degraded(["QUIC_BYPASS_DETECTED"])
    h2 = mgr.health(now=1010)
    assert h2["status"] == "degraded"
    assert h2["uptime_seconds"] == 10
    cov = mgr.coverage_matrix()
    assert any("QUIC" in item for item in cov["unsupported_or_degraded"])
    assert "USER-CONTROLLED ONLY" in mgr.ca_setup_commands()["notice"]

    # Restart & stop
    h3 = mgr.restart(now=1020)
    assert h3["restarts"] == 1
    assert mgr.stop()["status"] == "stopped"


def test_h04_macos_inventory_connector_readonly_and_privacy_safe(tmp_path: Path) -> None:
    conn = MacOSInventoryConnector(allowed_app_dirs=(tmp_path,))

    # 1. Collect Python packages from current venv (read-only)
    pkgs = conn.collect_python_packages(limit=10, now=2000)
    assert len(pkgs) > 0
    assert all(p.state == "installed" and p.ecosystem == "pypi" and p.purl.startswith("pkg:pypi/") for p in pkgs)

    # 2. Collect synthetic .app bundle Info.plist
    app_dir = tmp_path / "DemoApp.app" / "Contents"
    app_dir.mkdir(parents=True)
    with (app_dir / "Info.plist").open("wb") as fp:
        plistlib.dump(
            {
                "CFBundleName": "DemoApp",
                "CFBundleShortVersionString": "3.1.0",
                "CFBundleIdentifier": "com.demoorg.DemoApp",
            },
            fp,
        )
    apps = conn.collect_macos_applications(tmp_path, now=2000)
    assert len(apps) == 1
    assert apps[0].name == "DemoApp"
    assert apps[0].version == "3.1.0"
    assert apps[0].publisher == "demoorg"
    assert apps[0].state == "installed"

    # 3. Refuse scanning sensitive user directories
    with pytest.raises(ValueError, match="sensitive user directory"):
        conn.collect_macos_applications(tmp_path / "Documents")


def test_h07_storage_lifecycle_wal_checkpoint_and_safe_recovery(tmp_path: Path) -> None:
    db_path = tmp_path / "manifests.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(
        """
        CREATE TABLE task_manifests (
            task_id TEXT PRIMARY KEY,
            state TEXT NOT NULL,
            expires_at INTEGER NOT NULL
        );
        INSERT INTO task_manifests VALUES ('t-active', 'ACTIVE', 5000);
        INSERT INTO task_manifests VALUES ('t-expired', 'ACTIVE', 1000);
        INSERT INTO task_manifests VALUES ('t-revoked', 'ACTIVE', 5000);
        """
    )
    conn.commit()
    conn.close()

    mgr = StorageLifecycleManager()
    mgr.register_store(StorageBudget(data_class="manifests", db_path=db_path, max_db_bytes=10_000_000))
    health = mgr.inspect_store("manifests")
    assert health.journal_mode == "wal"
    assert health.over_db_budget is False

    cp = mgr.checkpoint_wal("manifests")
    assert cp["busy"] == 0

    backup_dir = tmp_path / "backups"
    meta = mgr.create_backup("manifests", backup_dir)
    assert meta["sha256"]

    # Restore backup with revoked_ids=('t-revoked',) at now=2000 -> never resurrects revoked or expired!
    restored_db = tmp_path / "restored.db"
    res = mgr.restore_backup(
        backup_dir / "manifests_backup.meta.json",
        restored_db,
        revoked_ids=("t-revoked",),
        now=2000,
    )
    assert res["restored"] is True
    assert res["purged_revoked_or_expired"] == 2

    check_conn = sqlite3.connect(str(restored_db))
    states = dict(check_conn.execute("SELECT task_id, state FROM task_manifests").fetchall())
    check_conn.close()
    assert states["t-active"] == "ACTIVE"
    assert states["t-expired"] == "EXPIRED"
    assert states["t-revoked"] == "REVOKED"


def test_h02_cross_phase_security_audit() -> None:
    report = run_security_audit()
    assert report.passed is True
    assert report.canary_leaks == 0
    assert len(report.checks) == 4
    assert all(c.passed for c in report.checks)
