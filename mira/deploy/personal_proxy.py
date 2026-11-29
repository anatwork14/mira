"""Personal Proxy & Deployment Profile Manager (Phase 8.5 — Milestone H03).

Invariants:
- Supports deployment profiles: docker_lab, personal_explicit, managed_reserved.
- Supports runtime profiles: lite, balanced, advanced.
- Enforces loopback-only bind (127.0.0.1 / ::1) for personal_explicit mode.
- NEVER auto-installs root CAs or modifies system-wide OS network settings;
  provides explicit user-controlled setup/removal commands only.
- Exposes explicit coverage matrix & degraded-state reporting (QUIC/HTTP3,
  pinned TLS, non-HTTP TCP/UDP, bypass traffic).
"""
from __future__ import annotations

import socket
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Literal, Optional


class DeploymentProfile(str, Enum):
    DOCKER_LAB = "docker_lab"
    PERSONAL_EXPLICIT = "personal_explicit"
    MANAGED_RESERVED = "managed_reserved"


class RuntimeProfile(str, Enum):
    LITE = "lite"
    BALANCED = "balanced"
    ADVANCED = "advanced"


_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


@dataclass(frozen=True)
class PersonalProxyConfig:
    """Explicit local HTTP/HTTPS proxy configuration."""

    deployment_profile: DeploymentProfile = DeploymentProfile.PERSONAL_EXPLICIT
    runtime_profile: RuntimeProfile = RuntimeProfile.BALANCED
    bind_host: str = "127.0.0.1"
    bind_port: int = 8080
    ca_cert_path: str = "~/.mira/certs/mira-local-ca.crt"
    auto_install_ca: Literal[False] = False
    modify_system_proxy: Literal[False] = False
    enable_llm: bool = True
    enable_temporal_graph: bool = False


def _tcp_probe(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


class PersonalProxyManager:
    """Manages local explicit proxy lifecycle, safe config rollback, and coverage reporting."""

    def __init__(
        self,
        config: Optional[PersonalProxyConfig] = None,
        *,
        runtime_probe: Optional[Callable[[str, int], bool]] = None,
    ) -> None:
        initial = config or PersonalProxyConfig()
        self._validate_config(initial)
        self._config = initial
        self._history: list[PersonalProxyConfig] = [initial]
        self._running = False
        self._started_at: Optional[int] = None
        self._restarts = 0
        self._degraded_reasons: list[str] = []
        self._runtime_probe = runtime_probe or _tcp_probe

    @staticmethod
    def _validate_config(cfg: PersonalProxyConfig) -> None:
        if cfg.auto_install_ca is not False:
            raise ValueError("MIRA must NEVER auto-install a root CA on the host OS")
        if cfg.modify_system_proxy is not False:
            raise ValueError("MIRA must NEVER modify system-wide OS proxy settings automatically")
        if cfg.deployment_profile == DeploymentProfile.PERSONAL_EXPLICIT:
            if cfg.bind_host not in _LOOPBACK_HOSTS:
                raise ValueError(f"personal_explicit mode requires loopback bind, got {cfg.bind_host!r}")
        if not (1024 <= cfg.bind_port <= 65535):
            raise ValueError(f"Invalid unprivileged proxy port: {cfg.bind_port}")

    @property
    def config(self) -> PersonalProxyConfig:
        return self._config

    def update_config(self, new_config: PersonalProxyConfig) -> PersonalProxyConfig:
        """Validate and apply a new config while preserving rollback history."""
        self._validate_config(new_config)
        self._history.append(new_config)
        self._config = new_config
        return self._config

    def rollback_config(self) -> PersonalProxyConfig:
        """Safely roll back to the previous validated configuration."""
        if len(self._history) <= 1:
            raise ValueError("No previous configuration available for rollback")
        self._history.pop()
        self._config = self._history[-1]
        return self._config

    def start(self, *, now: Optional[int] = None) -> dict[str, Any]:
        ts = int(time.time()) if now is None else int(now)
        if self._config.deployment_profile == DeploymentProfile.MANAGED_RESERVED:
            raise ValueError("managed_reserved profile is reserved for future enterprise deployment")
        self._running = True
        self._started_at = ts
        return self.health(now=ts)

    def stop(self) -> dict[str, Any]:
        self._running = False
        self._started_at = None
        return self.health()

    def restart(self, *, now: Optional[int] = None) -> dict[str, Any]:
        self.stop()
        self._restarts += 1
        return self.start(now=now)

    def set_degraded(self, reasons: list[str]) -> None:
        self._degraded_reasons = list(reasons)

    def health(self, *, now: Optional[int] = None) -> dict[str, Any]:
        ts = int(time.time()) if now is None else int(now)
        reasons = list(self._degraded_reasons)
        ca_exists = Path(self._config.ca_cert_path).expanduser().is_file()
        if not ca_exists and "MISSING_CA_CERT" not in reasons:
            reasons.append("MISSING_CA_CERT")
        listening = self._runtime_probe(self._config.bind_host, self._config.bind_port) if self._running else False
        if self._running and not listening and "RUNTIME_NOT_LISTENING" not in reasons:
            reasons.append("RUNTIME_NOT_LISTENING")

        if not self._running:
            status = "stopped"
        elif not listening:
            status = "unavailable"
        elif reasons:
            status = "degraded"
        else:
            status = "running"

        return {
            "status": status,
            "deployment_profile": self._config.deployment_profile.value,
            "runtime_profile": self._config.runtime_profile.value,
            "bind": f"{self._config.bind_host}:{self._config.bind_port}",
            "listening": listening,
            "ca_present": ca_exists,
            "restarts": self._restarts,
            "uptime_seconds": (ts - self._started_at) if (self._running and self._started_at is not None) else 0,
            "degraded_reasons": reasons,
            "auto_install_ca": False,
            "modify_system_proxy": False,
        }

    def ca_setup_commands(self) -> dict[str, str]:
        """Return explicit, user-controlled CA & client env commands (never auto-executed)."""
        ca = str(Path(self._config.ca_cert_path))
        proxy_url = f"http://{self._config.bind_host}:{self._config.bind_port}"
        return {
            "notice": "USER-CONTROLLED ONLY: MIRA never auto-installs root CAs or modifies OS proxy settings.",
            "shell_env": f"export HTTP_PROXY={proxy_url} HTTPS_PROXY={proxy_url} SSL_CERT_FILE={ca} REQUESTS_CA_BUNDLE={ca}",
            "curl_example": f"curl --proxy {proxy_url} --cacert {ca} https://example.com",
        }

    def ca_removal_commands(self) -> dict[str, str]:
        """Return explicit user-controlled CA cleanup commands."""
        ca = str(Path(self._config.ca_cert_path))
        return {
            "unset_env": "unset HTTP_PROXY HTTPS_PROXY SSL_CERT_FILE REQUESTS_CA_BUNDLE",
            "remove_local_ca": f"rm -f {ca}",
        }

    @staticmethod
    def coverage_matrix() -> dict[str, Any]:
        """Explicit visibility & enforcement coverage boundaries."""
        return {
            "supported": [
                "HTTP/1.1 explicit proxy traffic",
                "HTTPS explicit proxy traffic (user-configured local CA)",
                "Deterministic policy, secret scanning, and download metadata",
            ],
            "unsupported_or_degraded": [
                "QUIC/HTTP3 (UDP-based, bypasses HTTP/1.1 proxy)",
                "Pinned TLS certificates (client rejects local proxy CA)",
                "Non-HTTP raw TCP/UDP protocols",
                "Direct bypass traffic from apps ignoring HTTP_PROXY/HTTPS_PROXY",
            ],
        }
