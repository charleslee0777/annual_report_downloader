"""File-related helper functions."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path


def sanitize_filename(value: str, default: str = "report") -> str:
    """Sanitize a filename fragment for safe local storage."""

    stripped = value.strip()
    if not stripped:
        return default
    if stripped.lower().endswith(".pdf"):
        stripped = stripped[:-4].rstrip()
    sanitized = re.sub(r"[<>:\"/\\\\|?*\x00-\x1f]", "_", stripped)
    sanitized = re.sub(r"\s+", "_", sanitized)
    sanitized = sanitized.strip("._")
    return sanitized or default


def build_standard_report_filename(ticker: str, year: int, sequence: int = 1) -> str:
    """Return the normalized report filename stem for one ticker/year."""

    normalized_ticker = sanitize_filename(ticker.upper(), default="TICKER")
    if sequence <= 1:
        return f"{normalized_ticker}_{year}"
    return f"{normalized_ticker}_{year}_{sequence}"


def sha256_bytes(content: bytes) -> str:
    """Compute the SHA256 hash for bytes."""

    return hashlib.sha256(content).hexdigest()


def file_sha256(path: Path) -> str:
    """Compute the SHA256 hash for a file."""

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()
