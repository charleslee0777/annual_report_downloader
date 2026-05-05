"""URL helpers."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlparse, urlunparse, urlencode


def normalize_url(url: str) -> str:
    """Normalize a URL for stable de-duplication."""

    parsed = urlparse(url)
    query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)))
    normalized = parsed._replace(fragment="", query=query)
    return urlunparse(normalized)


def domain_from_url(url: str) -> str:
    """Extract the lowercase hostname from a URL."""

    return urlparse(url).netloc.lower()
