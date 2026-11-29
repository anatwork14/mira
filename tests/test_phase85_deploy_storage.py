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


def test_h03_personal_proxy_lifecycle_rollback_and_boundaries(tmp_path: Path) -> None:
    # Non-loopback bind rejected in personal_explicit mode
    with pytest.raises(ValueError, match="loopback"):
        PersonalProxyManager(
            PersonalProxyConfig(deployment_profile=DeploymentProfile.PERSONAL_EXPLICIT, bind_host="0.0.0.0")
        )

    # Without a live listener or CA cert, start() reports unavailable + MISSING_CA_CERT + RUNTIME_NOT_LISTENING
    mgr_unavail = PersonalProxyManager(
        PersonalProxyConfig(runtime_profile=RuntimeProfile.LITE, bind_port=8080, ca_cert_path=str(tmp_path / "missing.crt")),
        runtime_probe=lambda _h, _p: False,
    )
    h_unavail = mgr_unavail.start(now=1000)
    assert h_unavail["status"] == "unavailable"
    assert "MISSING_CA_CERT" in h_unavail["degraded_reasons"]
    assert "RUNTIME_NOT_LISTENING" in h_unavail["degraded_reasons"]

    # With CA present and verified live listener, reports running
    ca_file = tmp_path / "mira-ca.crt"
    ca_file.write_text("DEMO-CA")
    mgr = PersonalProxyManager(
        PersonalProxyConfig(runtime_profile=RuntimeProfile.LITE, bind_port=8080, ca_cert_path=str(ca_file)),
        runtime_probe=lambda _h, _p: True,
    )
    h1 = mgr.start(now=1000)
    assert h1["status"] == "running"
    assert h1["listening"] is True
    assert h1["ca_present"] is True
    assert h1["auto_install_ca"] is False
    assert h1["modify_system_proxy"] is False

    # Config update + safe rollback
    mgr.update_config(PersonalProxyConfig(runtime_profile=RuntimeProfile.ADVANCED, bind_port=8081, ca_cert_path=str(ca_file)))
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

    # 3. Refuse scanning sensitive user directories and ancestor symlinks
    with pytest.raises(ValueError, match="sensitive user directory"):
        conn.collect_macos_applications(tmp_path / "Documents")

    # Ancestor symlink pointing into Documents must be ignored
    secret_app = tmp_path / "Documents" / "Secret.app" / "Contents"
    secret_app.mkdir(parents=True)
    with (secret_app / "Info.plist").open("wb") as fp:
        plistlib.dump({"CFBundleName": "SecretApp", "CFBundleShortVersionString": "1.0"}, fp)
    (tmp_path / "Alias.app").symlink_to(tmp_path / "Documents" / "Secret.app")
    apps_after = conn.collect_macos_applications(tmp_path, now=2000)
    assert [a.name for a in apps_after] == ["DemoApp"]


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


def test_h07_restore_preserves_live_revocations_and_updates_manifest_json(tmp_path: Path) -> None:
    from mira.contracts import TaskLifecycleState, TaskManifest
    from mira.policy.task_manifest import TaskLifecycleManager

    db_path = tmp_path / "live_manifests.db"
    with TaskLifecycleManager(db_path, signing_secret="s") as lm:
        lm.create_manifest(
            TaskManifest(
                manifest_id="mf-1", task_id="t-live", agent_id="a1", owner_id="o1",
                objective_summary="test", issued_at=1000, expires_at=5000,
            ),
            now=1000,
        )
        lm.transition_state("t-live", TaskLifecycleState.ACTIVE, now=1001)

    smgr = StorageLifecycleManager()
    smgr.register_store(StorageBudget(data_class="manifests", db_path=db_path))
    backup_dir = tmp_path / "bk"
    smgr.create_backup("manifests", backup_dir)

    # Revoke live task AFTER backup was taken
    with TaskLifecycleManager(db_path, signing_secret="s") as lm:
        lm.transition_state("t-live", TaskLifecycleState.REVOKED, now=1005)

    # Restore older backup onto live DB with empty revoked_ids -> MUST NOT resurrect t-live!
    smgr.restore_backup(backup_dir / "manifests_backup.meta.json", db_path, now=1010)
    with TaskLifecycleManager(db_path, signing_secret="s") as lm:
        restored = lm.get_manifest("t-live", now=1010)
        assert restored is not None
        assert restored.state == TaskLifecycleState.REVOKED

    # Repeated restore using the REAL KnowledgeStore (with NOT NULL revoked_at)
    from mira.retrieval import Evidence, KnowledgeStore

    kb_db = tmp_path / "real_knowledge.db"
    kb = KnowledgeStore(kb_db)
    kb.ingest(Evidence("ev-real-1", "demo", "synthetic indicator", "src", 1000, 9999), exact_keys=["domain:bad.example"])
    kb.close()

    smgr.register_store(StorageBudget(data_class="knowledge", db_path=kb_db))
    kb_bk = tmp_path / "kb_bk"
    smgr.create_backup("knowledge", kb_bk)

    # Revoke in live KnowledgeStore AFTER backup
    kb2 = KnowledgeStore(kb_db)
    kb2.revoke("ev-real-1")
    kb2.close()

    # Restore older backup TWICE without revoked_ids -> MUST NOT resurrect ev-real-1!
    smgr.restore_backup(kb_bk / "knowledge_backup.meta.json", kb_db, now=2000)
    smgr.restore_backup(kb_bk / "knowledge_backup.meta.json", kb_db, now=2001)
    kb3 = KnowledgeStore(kb_db)
    res_search = kb3.search("", keys=["domain:bad.example"], scope="demo", mode="exact", now=2002)
    assert res_search["direct_matches"] == []
    kb3.close()

    # Concurrent normal writer racing with restore_backup() MUST NOT lose a REVOKED transition
    import concurrent.futures

    conc_db = tmp_path / "conc_manifests.db"
    with TaskLifecycleManager(conc_db, signing_secret="s") as lm:
        lm.create_manifest(
            TaskManifest(
                manifest_id="mf-c", task_id="t-conc", agent_id="a1", owner_id="o1",
                objective_summary="test", issued_at=1000, expires_at=5000,
            ),
            now=1000,
        )
        lm.transition_state("t-conc", TaskLifecycleState.ACTIVE, now=1001)
    smgr.register_store(StorageBudget(data_class="manifests", db_path=conc_db))
    conc_bk = tmp_path / "conc_bk"
    smgr.create_backup("manifests", conc_bk)

    def revoke_worker() -> None:
        with TaskLifecycleManager(conc_db, signing_secret="s") as lm:
            lm.transition_state("t-conc", TaskLifecycleState.REVOKED, now=1005)

    def restore_worker() -> None:
        smgr.restore_backup(conc_bk / "manifests_backup.meta.json", conc_db, now=1010)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(revoke_worker)
        f2 = ex.submit(restore_worker)
        f1.result()
        f2.result()

    with TaskLifecycleManager(conc_db, signing_secret="s") as lm:
        final = lm.get_manifest("t-conc", now=1015)
        assert final is not None
        assert final.state == TaskLifecycleState.REVOKED
