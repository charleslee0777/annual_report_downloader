"""HTML parsing for report links."""

from __future__ import annotations

import json
import re
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from annual_report_crawler.models import LinkCandidate
from annual_report_crawler.utils.text import (
    contains_annual_report_keyword,
    contains_excluded_keyword,
    extract_report_years,
    extract_years,
)


TARGET_ATTRIBUTES = ("href", "data-src", "data-link", "data-href")
TITLE_ATTRIBUTES = ("title", "data-name", "download", "aria-label", "alt")
PDF_URL_PATTERN = re.compile(r"""(?P<url>(?:https?://|/|[A-Za-z0-9_.~/-]+/)[^\s"'<>]+?\.pdf(?:\?[^\s"'<>]*)?)""", re.I)
EXCLUDED_URL_MARKERS = ("/wp-json/oembed/", "mime-type=text%2fcss", "mime-type=text%2fjavascript")
EXCLUDED_URL_SUFFIXES = (
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".gif",
    ".svg",
    ".xml",
    ".css",
    ".js",
    ".ico",
    ".json",
    ".webmanifest",
    ".map",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
)


def _resolve_candidate_url(source_url: str, raw_url: str) -> str:
    """Resolve relative URLs while handling path-like values from embedded JSON."""

    stripped = raw_url.strip()
    if stripped.lower() in {"undefined", "null", "none"}:
        return "#"
    if stripped.lower().startswith(("mailto:", "tel:", "javascript:")):
        return "#"
    if stripped.startswith(("http://", "https://", "//", "/", "#")):
        return _normalize_candidate_url(urljoin(source_url, stripped))
    if "/" in stripped and "." not in stripped.split("/", maxsplit=1)[0]:
        return _normalize_candidate_url(urljoin(source_url, f"/{stripped}"))
    return _normalize_candidate_url(urljoin(source_url, stripped))


def _normalize_candidate_url(candidate_url: str) -> str:
    """Normalize candidate URL path noise produced by CMS-relative links."""

    parts = urlsplit(candidate_url)
    segments: list[str] = []
    for segment in parts.path.split("/"):
        if segments and segment and segment == segments[-1]:
            continue
        segments.append(segment)
    normalized_path = "/".join(segments)
    if parts.path.startswith("/") and not normalized_path.startswith("/"):
        normalized_path = f"/{normalized_path}"
    return urlunsplit((parts.scheme, parts.netloc, normalized_path, parts.query, parts.fragment))


def _build_candidate(
    *,
    raw_url: str,
    title: str,
    context: str,
    source_url: str,
    ticker: str,
    year: int,
    company_name: str,
    source_type: str,
    discovered_from: str,
    domain_priority: int,
    source_family: str,
    crawl_depth: int,
) -> LinkCandidate | None:
    full_url = _resolve_candidate_url(source_url, raw_url)
    if full_url == "#":
        return None
    lowered_url = full_url.lower()
    if "/undefined" in lowered_url:
        return None
    if any(marker in lowered_url for marker in EXCLUDED_URL_MARKERS):
        return None
    if any(lowered_url.endswith(suffix) for suffix in EXCLUDED_URL_SUFFIXES):
        return None
    if lowered_url.rstrip("/") in {source_url.lower().rstrip("/"), urljoin(source_url, "/").lower().rstrip("/")}:
        return None
    combined = f"{title} {full_url} {context}"
    title_and_url = f"{title} {full_url}"
    title_url_years = extract_years(title_and_url)
    report_years = extract_report_years(title_and_url)
    filename_report_years = extract_report_years(f"{title} {full_url.rsplit('/', maxsplit=1)[-1]}")
    if len(report_years) > 1 and filename_report_years == {year}:
        report_years = filename_report_years

    if contains_excluded_keyword(combined):
        return None
    if len(report_years) > 1:
        return None
    if report_years and year not in report_years:
        return None
    if not report_years and len(title_url_years) > 1:
        return None
    if not report_years and title_url_years and year not in title_url_years:
        return None

    has_report_signal = (
        contains_annual_report_keyword(title)
        or contains_annual_report_keyword(full_url)
        or contains_annual_report_keyword(context)
    )
    is_pdf_year_candidate = ".pdf" in full_url.lower() and str(year) in combined
    if not has_report_signal and not is_pdf_year_candidate:
        return None
    if ".pdf" not in lowered_url and not (
        contains_annual_report_keyword(title)
        or contains_annual_report_keyword(full_url)
    ):
        return None

    score = 0
    if contains_annual_report_keyword(title):
        score += 5
    if contains_annual_report_keyword(full_url):
        score += 4
    if contains_annual_report_keyword(context):
        score += 3
    if ".pdf" in full_url.lower():
        score += 6
    if str(year) in title_and_url:
        score += 3
    elif str(year) in combined:
        score += 1
    score += domain_priority
    if score <= 0:
        return None

    candidate_kind = "direct_pdf" if ".pdf" in full_url.lower() else "detail_page"
    year_confidence = "strong" if report_years or str(year) in title_and_url else "weak"
    return LinkCandidate(
        ticker=ticker,
        year=year,
        url=full_url,
        title=title or full_url.rsplit("/", maxsplit=1)[-1],
        source_url=source_url,
        company_name=company_name,
        context=context,
        score=score,
        source_type=source_type,
        discovered_from=discovered_from,
        domain_priority=domain_priority,
        candidate_kind=candidate_kind,
        source_family=source_family or source_type,
        crawl_depth=crawl_depth,
        year_confidence=year_confidence,
        content_type_hint="application/pdf" if candidate_kind == "direct_pdf" else "text/html",
        final_url=full_url,
    )


def _walk_embedded_items(node: object, inherited_title: str = "") -> list[tuple[str, str, str]]:
    """Extract `(url, title, context)` tuples from embedded JSON structures."""

    results: list[tuple[str, str, str]] = []
    if isinstance(node, str):
        stripped = node.strip()
        if stripped.startswith(("{", "[")):
            try:
                return _walk_embedded_items(json.loads(stripped), inherited_title)
            except json.JSONDecodeError:
                return []
        return []

    if isinstance(node, list):
        for item in node:
            results.extend(_walk_embedded_items(item, inherited_title))
        return results

    if not isinstance(node, dict):
        return results

    current_title = str(
        node.get("title")
        or node.get("name")
        or node.get("label")
        or node.get("slug")
        or inherited_title
    )
    context = " ".join(
        str(node.get(key, ""))
        for key in ("title", "name", "slug", "short_description", "description")
        if node.get(key)
    ).strip()

    for key in TARGET_ATTRIBUTES + ("path", "url", "seo_path"):
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            results.append((value, current_title, context))

    for value in node.values():
        results.extend(_walk_embedded_items(value, current_title))
    return results


def _extract_pdf_urls_from_text(html: str) -> list[tuple[str, str, str]]:
    """Extract bare PDF URLs embedded in scripts, inline JSON, or text nodes."""

    results: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for match in PDF_URL_PATTERN.finditer(html):
        raw_url = match.group("url").strip()
        if raw_url in seen:
            continue
        seen.add(raw_url)
        start = max(0, match.start() - 120)
        end = min(len(html), match.end() + 120)
        context = BeautifulSoup(html[start:end], "lxml").get_text(" ", strip=True)
        title = raw_url.rsplit("/", maxsplit=1)[-1]
        results.append((raw_url, title, context))
    return results


def extract_report_links(
    html: str,
    source_url: str,
    ticker: str,
    year: int,
    company_name: str = "",
    source_type: str = "",
    discovered_from: str = "",
    domain_priority: int = 0,
    source_family: str = "",
    crawl_depth: int = 0,
) -> list[LinkCandidate]:
    """Extract likely annual report links from an HTML page."""

    soup = BeautifulSoup(html, "lxml")
    candidates: list[LinkCandidate] = []
    page_title = soup.title.get_text(" ", strip=True) if soup.title else ""
    page_heading = ""
    heading = soup.find(["h1", "h2"])
    if heading is not None:
        page_heading = heading.get_text(" ", strip=True)
    page_context = " ".join(part for part in [page_title, page_heading] if part).strip()

    raw_items: list[tuple[str, str, str]] = []
    for element in soup.find_all(True):
        targets = [str(element.get(attribute, "")).strip() for attribute in TARGET_ATTRIBUTES]
        targets = [
            target
            for target in targets
            if target and not target.lower().startswith(("javascript:", "mailto:", "tel:"))
        ]
        if not targets:
            continue
        title = " ".join(element.stripped_strings).strip()
        if not title:
            title = next(
                (str(element.get(attribute, "")).strip() for attribute in TITLE_ATTRIBUTES if element.get(attribute)),
                "",
            )
        previous = element.previous_sibling.strip() if isinstance(element.previous_sibling, str) else ""
        following = element.next_sibling.strip() if isinstance(element.next_sibling, str) else ""
        weak_link_label = not title or any(
            keyword in title.lower() for keyword in ("download", "read more", "xem ngay", "tai bao cao")
        )
        context = " ".join(
            part
            for part in [
                title,
                previous,
                following,
                str(element.get("class", "")),
                page_context if weak_link_label or any(".pdf" in target.lower() for target in targets) else "",
            ]
            if part
        ).strip()
        for target in targets:
            raw_items.append((target, title, context))

    for script in soup.find_all("script"):
        payload = script.string or script.get_text(" ", strip=True)
        if not payload:
            continue
        payload = payload.strip()
        if not payload.startswith(("{", "[")):
            continue
        try:
            raw_items.extend(_walk_embedded_items(json.loads(payload)))
        except json.JSONDecodeError:
            continue

    raw_items.extend(_extract_pdf_urls_from_text(html))

    for raw_url, title, context in raw_items:
        candidate = _build_candidate(
            raw_url=raw_url,
            title=title,
            context=context,
            source_url=source_url,
            ticker=ticker,
            year=year,
            company_name=company_name,
            source_type=source_type,
            discovered_from=discovered_from,
            domain_priority=domain_priority,
            source_family=source_family,
            crawl_depth=crawl_depth,
        )
        if candidate is not None:
            candidates.append(candidate)

    deduped: dict[str, LinkCandidate] = {}
    for candidate in candidates:
        current = deduped.get(candidate.url)
        if current is None or candidate.score > current.score:
            deduped[candidate.url] = candidate

    return sorted(deduped.values(), key=lambda item: item.score, reverse=True)
