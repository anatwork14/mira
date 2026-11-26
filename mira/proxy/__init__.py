"""Bidirectional mitmproxy interception and strict URL/host normalization (Milestone M03)."""

from mira.proxy.addon import MiraProxyAddon, ProxyConfig
from mira.proxy.normalizer import (
    NormalizedURL,
    canonicalize_host,
    canonicalize_url,
    host_matches_scope,
    sanitize_path,
)

__all__ = [
    "MiraProxyAddon",
    "NormalizedURL",
    "ProxyConfig",
    "canonicalize_host",
    "canonicalize_url",
    "host_matches_scope",
    "sanitize_path",
]
