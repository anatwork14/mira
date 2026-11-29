"""Download-aware proxy feature extraction (Phase 6A — Milestone U05).

Rules:
- Distinguishes declared metadata (filename, URL, package registry path) from
  verified identity/integrity.
- Returns "UNKNOWN" when product or version cannot be established reliably.
- Computes bounded SHA-256 for inspected artifacts without ever executing them.
- Sanitizes redirect chains (never preserves credentials or sensitive query values).
"""
from __future__ import annotations

import hashlib
import posixpath
import re
from typing import Any, Iterable, Optional
from urllib.parse import unquote, urlsplit

from mira.contracts import DownloadFeatures
from mira.proxy.normalizer import canonicalize_url

DEFAULT_MAX_HASH_BYTES = 16 * 1024 * 1024  # 16 MiB bounded hashing cap

_DOWNLOAD_MIME_PREFIXES = (
    "application/octet-stream",
    "application/x-msdownload",
    "application/x-dosexec",
    "application/x-msi",
    "application/x-apple-diskimage",
    "application/vnd.debian.binary-package",
    "application/x-rpm",
    "application/vnd.android.package-archive",
    "application/zip",
    "application/gzip",
    "application/x-gzip",
    "application/x-tar",
    "application/x-xz",
    "application/java-archive",
)

_DOWNLOAD_EXTENSIONS = (
    ".exe",
    ".msi",
    ".dmg",
    ".pkg",
    ".deb",
    ".rpm",
    ".apk",
    ".whl",
    ".tar.gz",
    ".tgz",
    ".tar.xz",
    ".zip",
    ".jar",
    ".appimage",
    ".sh",
    ".ps1",
)

_CD_FILENAME_STAR_RE = re.compile(r"filename\*\s*=\s*(?:[A-Za-z0-9_-]+''?)([^;]+)", re.IGNORECASE)
_CD_FILENAME_RE = re.compile(r'filename\s*=\s*"?([^";]+)"?', re.IGNORECASE)

# Pattern: <product>-<version>.<ext> (e.g. curl-8.7.1.tar.gz, my_pkg-1.2.3-py3-none-any.whl)
_FILENAME_PROD_VER_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9._-]{1,63}?)[-_]v?(\d+\.\d+(?:\.\d+)?)(?:[-._].*)?$"
)


def _get_header(headers: Any, name: str) -> str:
    if not headers:
        return ""
    if hasattr(headers, "get"):
        v = headers.get(name)
        if v is not None:
            return str(v)
        v = headers.get(name.lower())
        if v is not None:
            return str(v)
    if isinstance(headers, dict):
        target = name.lower()
        for k, v in headers.items():
            if str(k).lower() == target:
                return str(v)
    return ""


def _parse_content_disposition_filename(cd: str) -> str:
    if not cd:
        return ""
    m = _CD_FILENAME_STAR_RE.search(cd)
    raw = unquote(m.group(1).strip()) if m else ""
    if not raw:
        m2 = _CD_FILENAME_RE.search(cd)
        raw = m2.group(1).strip() if m2 else ""
    if not raw:
        return ""
    # Strip any directory traversal components
    return posixpath.basename(raw.replace("\\", "/")).strip()


def _has_download_extension(filename: str) -> bool:
    fl = filename.lower()
    return any(fl.endswith(ext) for ext in _DOWNLOAD_EXTENSIONS)


def _extract_registry_metadata(host: str, path: str, filename: str) -> tuple[str, str, str, str]:
    """Return (ecosystem, declared_product, declared_version, purl) from known registry URLs."""
    h = host.lower()
    # PyPI / pythonhosted wheels & sdists
    if h in {"files.pythonhosted.org", "pypi.org"}:
        m = _FILENAME_PROD_VER_RE.match(filename)
        if m:
            prod, ver = m.group(1), m.group(2)
            return "pypi", prod, ver, f"pkg:pypi/{prod.lower()}@{ver}"
        return "pypi", "UNKNOWN", "UNKNOWN", ""

    # npm registry tarballs: /<pkg>/-/<pkg>-<ver>.tgz or /@scope/<pkg>/-/<pkg>-<ver>.tgz
    if h == "registry.npmjs.org":
        m = _FILENAME_PROD_VER_RE.match(filename)
        if m:
            prod, ver = m.group(1), m.group(2)
            return "npm", prod, ver, f"pkg:npm/{prod.lower()}@{ver}"
        return "npm", "UNKNOWN", "UNKNOWN", ""

    # Maven Central: /maven2/<group>/<artifact>/<version>/<artifact>-<version>.jar
    if h in {"repo1.maven.org", "repo.maven.apache.org"}:
        parts = [p for p in path.split("/") if p]
        if len(parts) >= 4 and parts[0] == "maven2":
            ver = parts[-2]
            artifact = parts[-3]
            group = ".".join(parts[1:-3])
            if re.match(r"^\d+\.\d+", ver):
                return "maven", artifact, ver, f"pkg:maven/{group}/{artifact}@{ver}"
        return "maven", "UNKNOWN", "UNKNOWN", ""

    # GitHub Releases: /<owner>/<repo>/releases/download/<tag>/<asset>
    if h == "github.com":
        parts = [p for p in path.split("/") if p]
        if len(parts) >= 6 and parts[2] == "releases" and parts[3] == "download":
            owner, repo, tag = parts[0], parts[1], parts[4].lstrip("v")
            ver = tag if re.match(r"^\d+\.\d+", tag) else "UNKNOWN"
            purl = f"pkg:github/{owner.lower()}/{repo.lower()}@{ver}" if ver != "UNKNOWN" else ""
            return "github", repo, ver, purl

    return "", "UNKNOWN", "UNKNOWN", ""


def extract_download_features(
    url: str,
    *,
    headers: Optional[dict[str, Any]] = None,
    redirect_chain: Optional[Iterable[str]] = None,
    body_bytes: bytes = b"",
    max_hash_bytes: int = DEFAULT_MAX_HASH_BYTES,
) -> DownloadFeatures:
    """Extract sanitized DownloadFeatures from an HTTP(S) flow.

    Never executes artifacts; hashes only when 0 < len(body_bytes) <= max_hash_bytes.
    """
    norm = canonicalize_url(url)
    raw_path = urlsplit(url).path or "/"

    mime_raw = _get_header(headers, "Content-Type")
    mime_type = mime_raw.split(";", 1)[0].strip().lower()
    cd = _get_header(headers, "Content-Disposition")

    filename = _parse_content_disposition_filename(cd)
    if not filename:
        base = posixpath.basename(raw_path.rstrip("/"))
        if "." in base:
            filename = unquote(base)

    # Sanitize redirect chain (strip credentials and sensitive query values)
    sanitized_redirects: list[str] = []
    for hop in redirect_chain or ():
        try:
            hop_norm = canonicalize_url(hop)
            sanitized_redirects.append(f"{hop_norm.canonical_origin}{hop_norm.path_summary}")
        except ValueError:
            continue

    ecosystem, decl_prod, decl_ver, purl = _extract_registry_metadata(
        norm.canonical_host, raw_path, filename
    )

    # Fallback: parse declared product/version from filename if not already resolved
    if decl_prod == "UNKNOWN" and filename and _has_download_extension(filename):
        m = _FILENAME_PROD_VER_RE.match(filename)
        if m:
            decl_prod, decl_ver = m.group(1), m.group(2)

    is_download = bool(
        "attachment" in cd.lower()
        or any(mime_type.startswith(p) for p in _DOWNLOAD_MIME_PREFIXES)
        or (filename and _has_download_extension(filename))
        or bool(ecosystem)
    )

    artifact_sha256: Optional[str] = None
    if is_download and body_bytes and len(body_bytes) <= max_hash_bytes:
        artifact_sha256 = hashlib.sha256(body_bytes).hexdigest()

    return DownloadFeatures(
        is_download=is_download,
        filename=filename,
        mime_type=mime_type,
        content_disposition=cd,
        redirect_chain=sanitized_redirects,
        declared_product=decl_prod if is_download else "",
        declared_version=decl_ver if is_download else "",
        artifact_sha256=artifact_sha256,
        package_ecosystem=ecosystem,
        purl=purl,
    )
