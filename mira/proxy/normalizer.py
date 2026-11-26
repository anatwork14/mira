"""Strict URL, host, and scope normalization for MIRA (Milestone M03).

Rules:
- Never use naive substring matching for host/domain/scope checks.
- Always strip embedded credentials (user:pass@host) and query parameter values.
- Normalize IDNA hostnames, trailing dots, case, and default ports.
"""
from __future__ import annotations

import ipaddress
import posixpath
import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlsplit

_DEFAULT_PORTS: dict[str, int] = {
    "http": 80,
    "https": 443,
    "ws": 80,
    "wss": 443,
}

_SENSITIVE_QUERY_KEYS = frozenset(
    {
        "token",
        "access_token",
        "api_key",
        "apikey",
        "key",
        "secret",
        "password",
        "passwd",
        "pwd",
        "auth",
        "authorization",
        "session",
        "session_id",
        "sig",
        "signature",
        "code",
        "credential",
        "jwt",
    }
)

_HOSTNAME_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


@dataclass(frozen=True)
class NormalizedURL:
    """Strictly parsed and sanitized URL components."""

    scheme: str
    canonical_host: str
    port: int
    canonical_origin: str
    path_summary: str
    exact_keys: tuple[str, ...]
    had_embedded_credentials: bool = False


def canonicalize_host(raw_host: str) -> str:
    """Normalize a hostname or IP address to canonical lowercase ASCII form.

    Raises ValueError if the host is empty or structurally invalid.
    """
    if not raw_host or not isinstance(raw_host, str):
        raise ValueError("Host must be a non-empty string")

    host = raw_host.strip()
    # Strip IPv6 brackets if present
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]

    # Check if IP address (IPv4 or IPv6)
    try:
        ip = ipaddress.ip_address(host)
        return ip.compressed
    except ValueError:
        pass

    # Strip trailing FQDN dot
    host = host.rstrip(".")
    if not host:
        raise ValueError("Host cannot be empty after stripping trailing dots")

    # Reject whitespace, slashes, '@', or control chars
    if any(ch in host for ch in (" ", "\t", "\r", "\n", "/", "\\", "@", ":")):
        raise ValueError(f"Invalid characters in host: {raw_host!r}")

    # IDNA normalize (handles Unicode/punycode)
    try:
        ascii_host = host.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError(f"Invalid IDNA host: {raw_host!r}") from exc

    labels = ascii_host.split(".")
    for label in labels:
        if not label or not _HOSTNAME_LABEL_RE.match(label):
            raise ValueError(f"Invalid hostname label {label!r} in {raw_host!r}")

    return ascii_host


def sanitize_path(raw_path: str, raw_query: str = "") -> str:
    """Return a normalized path with all query parameter values stripped."""
    path = raw_path or "/"
    if not path.startswith("/"):
        path = "/" + path
    # Normalize dot segments without losing leading slash
    normalized = posixpath.normpath(path)
    if not normalized.startswith("/"):
        normalized = "/" + normalized
    if path.endswith("/") and not normalized.endswith("/"):
        normalized += "/"

    if not raw_query:
        return normalized

    keys: list[str] = []
    seen: set[str] = set()
    for k, _ in parse_qsl(raw_query, keep_blank_values=True):
        kl = k.strip().lower()
        if not kl or kl in seen:
            continue
        seen.add(kl)
        if kl in _SENSITIVE_QUERY_KEYS:
            keys.append(f"{kl}=[REDACTED]")
        else:
            keys.append(f"{kl}=<val>")

    if not keys:
        return normalized
    return f"{normalized}?{'&'.join(sorted(keys))}"


def host_matches_scope(host: str, scope: str) -> bool:
    """Strict domain/IP boundary check. Never uses naive substring matching.

    Supported scope formats:
    - Exact host: "api.example.com" (matches "api.example.com" and subdomains like "v1.api.example.com")
    - Wildcard subdomain: "*.example.com" (matches "a.example.com" and "a.b.example.com", NOT "example.com")
    - Exact IP: "127.0.0.1" or "::1"
    - Universal wildcard: "*"
    """
    if not host or not scope:
        return False

    s = scope.strip().lower()
    if s == "*":
        return True

    try:
        norm_host = canonicalize_host(host)
    except ValueError:
        return False

    # Wildcard subdomain pattern "*.example.com"
    if s.startswith("*."):
        base = s[2:]
        try:
            norm_base = canonicalize_host(base)
        except ValueError:
            return False
        # Do not allow IP wildcarding
        try:
            ipaddress.ip_address(norm_base)
            return False
        except ValueError:
            pass
        return norm_host.endswith("." + norm_base)

    try:
        norm_scope = canonicalize_host(s)
    except ValueError:
        return False

    # Exact IP match only (no subdomain suffix matching for IPs)
    try:
        ipaddress.ip_address(norm_scope)
        return norm_host == norm_scope
    except ValueError:
        pass

    return norm_host == norm_scope or norm_host.endswith("." + norm_scope)


def canonicalize_url(raw_url: str) -> NormalizedURL:
    """Strictly parse and normalize an HTTP(S)/WS(S) URL.

    Raises ValueError on malformed URLs or missing scheme/host.
    """
    if not raw_url or not isinstance(raw_url, str):
        raise ValueError("URL must be a non-empty string")

    parts = urlsplit(raw_url.strip())
    scheme = parts.scheme.lower()
    if scheme not in _DEFAULT_PORTS:
        raise ValueError(f"Unsupported or missing URL scheme: {scheme!r}")

    if not parts.hostname:
        raise ValueError(f"Missing hostname in URL: {raw_url!r}")

    had_creds = bool(parts.username or parts.password)
    host = canonicalize_host(parts.hostname)

    try:
        port = parts.port if parts.port is not None else _DEFAULT_PORTS[scheme]
    except ValueError as exc:
        raise ValueError(f"Invalid port in URL: {raw_url!r}") from exc

    if not (1 <= port <= 65535):
        raise ValueError(f"Port out of range: {port}")

    # Format IPv6 literal with brackets in origin
    host_for_origin = f"[{host}]" if ":" in host else host
    default_port = _DEFAULT_PORTS[scheme]
    if port == default_port:
        canonical_origin = f"{scheme}://{host_for_origin}"
    else:
        canonical_origin = f"{scheme}://{host_for_origin}:{port}"

    path_summary = sanitize_path(parts.path, parts.query)

    exact_keys = [f"domain:{host}", f"origin:{canonical_origin}"]
    # Add parent registrable-like suffix key if multi-label domain
    if ":" not in host:
        try:
            ipaddress.ip_address(host)
        except ValueError:
            labels = host.split(".")
            if len(labels) >= 2:
                exact_keys.append(f"domain:{'.'.join(labels[-2:])}")

    return NormalizedURL(
        scheme=scheme,
        canonical_host=host,
        port=port,
        canonical_origin=canonical_origin,
        path_summary=path_summary,
        exact_keys=tuple(dict.fromkeys(exact_keys)),
        had_embedded_credentials=had_creds,
    )
