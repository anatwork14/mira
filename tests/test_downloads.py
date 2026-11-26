"""Unit tests for download-aware proxy feature extraction (Phase 6A — Milestone U05)."""
from __future__ import annotations

import hashlib

from mira.proxy.downloads import extract_download_features


def test_extract_pypi_wheel_and_bounded_sha256() -> None:
    payload = b"wheel-binary-bytes-not-executed"
    feat = extract_download_features(
        "https://files.pythonhosted.org/packages/ab/cd/requests-2.32.3-py3-none-any.whl",
        headers={"Content-Type": "application/octet-stream"},
        redirect_chain=["https://user:secret@pypi.org/simple/requests/?token=abc123"],
        body_bytes=payload,
    )
    assert feat.is_download is True
    assert feat.filename == "requests-2.32.3-py3-none-any.whl"
    assert feat.package_ecosystem == "pypi"
    assert feat.declared_product == "requests"
    assert feat.declared_version == "2.32.3"
    assert feat.purl == "pkg:pypi/requests@2.32.3"
    assert feat.artifact_sha256 == hashlib.sha256(payload).hexdigest()
    # Redirect chain must strip credentials and query values
    assert len(feat.redirect_chain) == 1
    assert "secret" not in feat.redirect_chain[0]
    assert "abc123" not in feat.redirect_chain[0]


def test_extract_github_release_and_content_disposition_sanitization() -> None:
    feat = extract_download_features(
        "https://github.com/cli/cli/releases/download/v2.50.0/gh_2.50.0_macOS_arm64.zip",
        headers={
            "Content-Type": "application/zip",
            "Content-Disposition": 'attachment; filename="../../evil/gh_2.50.0_macOS_arm64.zip"',
        },
        body_bytes=b"zip-bytes",
    )
    assert feat.is_download is True
    assert feat.filename == "gh_2.50.0_macOS_arm64.zip"
    assert feat.package_ecosystem == "github"
    assert feat.declared_product == "cli"
    assert feat.declared_version == "2.50.0"
    assert feat.purl == "pkg:github/cli/cli@2.50.0"


def test_unknown_identity_and_oversized_hash_cap() -> None:
    feat = extract_download_features(
        "https://cdn.example.test/download/opaque-blob",
        headers={
            "Content-Type": "application/octet-stream",
            "Content-Disposition": "attachment; filename=installer.bin",
        },
        body_bytes=b"X" * 1024,
        max_hash_bytes=128,
    )
    assert feat.is_download is True
    assert feat.declared_product == "UNKNOWN"
    assert feat.declared_version == "UNKNOWN"
    assert feat.artifact_sha256 is None  # Exceeded bounded cap


def test_non_download_html_page() -> None:
    feat = extract_download_features(
        "https://docs.example.test/getting-started",
        headers={"Content-Type": "text/html; charset=utf-8"},
        body_bytes=b"<html>hello</html>",
    )
    assert feat.is_download is False
    assert feat.artifact_sha256 is None
    assert feat.declared_product == ""
