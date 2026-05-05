"""Validation helpers for candidate links and downloaded PDFs."""

from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader

from annual_report_crawler.models import LinkCandidate
from annual_report_crawler.utils.text import (
    contains_annual_report_keyword,
    contains_excluded_keyword,
    detect_language,
    extract_report_years,
    extract_years,
)


def is_candidate_annual_report(candidate: LinkCandidate) -> bool:
    """Validate a candidate before downloading."""

    combined = f"{candidate.title} {candidate.url} {candidate.context}"
    explicit_years = extract_years(f"{candidate.title} {candidate.url}")
    report_years = extract_report_years(f"{candidate.title} {candidate.url}")
    filename_report_years = extract_report_years(
        f"{candidate.title} {candidate.url.rsplit('/', maxsplit=1)[-1]}"
    )
    if len(report_years) > 1 and filename_report_years == {candidate.year}:
        report_years = filename_report_years
    if contains_excluded_keyword(combined):
        return False
    if len(report_years) > 1:
        return False
    if report_years and candidate.year not in report_years:
        return False
    if not report_years and len(explicit_years) > 1:
        return False
    if not report_years and explicit_years and candidate.year not in explicit_years:
        return False
    return (
        contains_annual_report_keyword(candidate.title)
        or contains_annual_report_keyword(candidate.url)
        or contains_annual_report_keyword(candidate.context)
    )


def has_strong_candidate_signal(candidate: LinkCandidate) -> bool:
    """Return True when the candidate is strong enough without PDF text extraction."""

    combined = f"{candidate.title} {candidate.url} {candidate.context}"
    explicit_years = extract_years(f"{candidate.title} {candidate.url}")
    report_years = extract_report_years(f"{candidate.title} {candidate.url}")
    filename_report_years = extract_report_years(
        f"{candidate.title} {candidate.url.rsplit('/', maxsplit=1)[-1]}"
    )
    if len(report_years) > 1 and filename_report_years == {candidate.year}:
        report_years = filename_report_years
    if contains_excluded_keyword(combined):
        return False
    if len(report_years) > 1:
        return False
    if report_years and candidate.year not in report_years:
        return False
    if not report_years and len(explicit_years) > 1:
        return False
    if not report_years and explicit_years and candidate.year not in explicit_years:
        return False
    return (
        contains_annual_report_keyword(candidate.title)
        or contains_annual_report_keyword(candidate.url)
        or contains_annual_report_keyword(candidate.context)
    )


def inspect_pdf_content(content: bytes) -> tuple[bool, str]:
    """Inspect the first pages of a PDF for annual report signals."""

    try:
        reader = PdfReader(BytesIO(content))
        first_pages_text = " ".join(
            page.extract_text() or "" for page in reader.pages[:3]
        )
    except Exception:
        return False, "unknown"

    if contains_excluded_keyword(first_pages_text):
        return False, detect_language(first_pages_text)
    return contains_annual_report_keyword(first_pages_text), detect_language(first_pages_text)
