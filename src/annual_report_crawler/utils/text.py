"""Text normalization and keyword helpers."""

from __future__ import annotations

import re
import unicodedata

from annual_report_crawler.constants import ANNUAL_REPORT_KEYWORDS, EXCLUDED_KEYWORDS


def normalize_text(value: str) -> str:
    """Normalize text for matching Vietnamese and English keywords."""

    ascii_value = (
        unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    )
    lowered = ascii_value.lower()
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def contains_annual_report_keyword(value: str) -> bool:
    """Return True when the text likely refers to an annual report."""

    normalized = normalize_text(value)
    if any(normalize_text(keyword) in normalized for keyword in ANNUAL_REPORT_KEYWORDS):
        return True
    return bool(
        re.search(r"\bar\s*20\d{2}\b", normalized)
        or re.search(r"\bar\s*\d{2}\b", normalized)
    )


def contains_excluded_keyword(value: str) -> bool:
    """Return True when the text likely points to an irrelevant document."""

    normalized = normalize_text(value)
    return any(normalize_text(keyword) in normalized for keyword in EXCLUDED_KEYWORDS)


def detect_language(value: str) -> str:
    """Detect a rough language hint from the content."""

    normalized = normalize_text(value)
    if "bao cao thuong nien" in normalized:
        return "vi"
    if "annual report" in normalized:
        return "en"
    return "unknown"


def extract_years(value: str) -> set[int]:
    """Extract year-like tokens from a string."""

    return {int(match) for match in re.findall(r"\b20\d{2}\b", value)}


def extract_report_years(value: str) -> set[int]:
    """Extract years directly associated with annual report phrases."""

    normalized = normalize_text(value)
    report_years: set[int] = set()
    for phrase in ("annual report", "bao cao thuong nien", "bctn"):
        for match in re.finditer(re.escape(phrase), normalized):
            before = normalized[max(0, match.start() - 24) : match.start()]
            after = normalized[match.end() : match.end() + 32]
            after_years = re.findall(r"\b20\d{2}\b", after)
            if after_years:
                report_years.update(int(year) for year in after_years)
                continue
            before_years = re.findall(r"\b20\d{2}\b", before)
            report_years.update(int(year) for year in before_years)
    for match in re.finditer(r"\bar\s*(20\d{2})\b", normalized):
        report_years.add(int(match.group(1)))
    for match in re.finditer(r"\bbctn\s*(20\d{2})\b", normalized):
        report_years.add(int(match.group(1)))
    return report_years
