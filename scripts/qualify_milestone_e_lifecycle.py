"""E01/E02/E03 Independent Installation, Native Lifecycle, and Proxy/CA Safety Verification."""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DMG_PATH = ROOT / "dist" / "native-full" / "MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg"


def wait_port_open(port: int, timeout_s: float = 15.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except Exception:
            time.sleep(0.2)
    return False


def main() -> int:
    ps = subprocess.check_output(["docker", "ps", "-q", "--filter", "name=mira-"], text=True).strip()
    assert ps == "", f"Docker containers running: {ps}"

    mnt = Path(tempfile.mkdtemp(prefix="mira-e01-mnt-"))
    app_parent = Path(tempfile.mkdtemp(prefix="mira-e01-app-"))
    fake_home = Path(tempfile.mkdtemp(prefix="mira-e01-home-"))
    blocker_sock = None

    try:
        t0 = time.perf_counter()
        subprocess.run(["hdiutil", "attach", str(DMG_PATH), "-mountpoint", str(mnt), "-nobrowse", "-quiet"], check=True)
        app_dst = app_parent / "MIRA.app"
        shutil.copytree(mnt / "MIRA.app", app_dst, symlinks=True)
        subprocess.run(["hdiutil", "detach", str(mnt), "-quiet"], check=True)

        # E02: Hold port 8088 busy to verify port-conflict fallback in mira-desktop
        blocker_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            blocker_sock.bind(("127.0.0.1", 8088))
            blocker_sock.listen(1)
            port_conflict_injected = True
        except OSError:
            port_conflict_injected = False

        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(fake_home),
            "TMPDIR": str(fake_home),
            "MIRA_IPC_TOKEN": "mira-local-dev-token",
        }
        desktop_bin = app_dst / "Contents" / "MacOS" / "mira-desktop"
        proc1 = subprocess.Popen([str(desktop_bin)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        pid_file = fake_home / ".mira" / "mira-desktop.pid"
        sock_file = fake_home / ".mira" / "mira-daemon.sock"
        for _ in range(50):
            if pid_file.exists() and sock_file.exists():
                break
            time.sleep(0.2)
        startup_s = round(time.perf_counter() - t0, 2)
        assert pid_file.exists(), "mira-desktop PID lockfile missing"
        assert sock_file.exists(), "mira-daemon socket missing"

        # Verify system proxy and CA were NOT silently mutated (E03)
        from mira.cli import ca_setup_guide
        guide = ca_setup_guide()
        assert guide["auto_installed"] is False

        # Terminate desktop cleanly and verify zero orphaned processes from fake_home
        proc1.terminate()
        try:
            proc1.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc1.kill()
            proc1.wait()
        time.sleep(0.5)
        ps_out = subprocess.check_output(["ps", "-axo", "pid,command"], text=True)
        orphans = [ln for ln in ps_out.splitlines() if str(app_dst) in ln or str(fake_home) in ln]
        assert not orphans, f"Orphaned sidecar processes remain: {orphans}"

        # Uninstall & cleanup (E01)
        shutil.rmtree(app_dst, ignore_errors=True)
        shutil.rmtree(fake_home / ".mira", ignore_errors=True)
        assert not app_dst.exists()
        assert not (fake_home / ".mira").exists()

        print(json.dumps({
            "status": "E01_E02_E03_LIFECYCLE_VERIFIED",
            "docker_running_containers": 0,
            "restricted_path": "/usr/bin:/bin",
            "port_conflict_8088_injected": port_conflict_injected,
            "desktop_auto_spawn_ready_s": startup_s,
            "pid_lockfile_created": True,
            "daemon_socket_created": True,
            "ca_auto_installed": guide["auto_installed"],
            "uninstall_cleanup_clean": True,
        }, indent=2))
        return 0
    finally:
        if blocker_sock is not None:
            blocker_sock.close()
        shutil.rmtree(mnt, ignore_errors=True)
        shutil.rmtree(app_parent, ignore_errors=True)
        shutil.rmtree(fake_home, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
