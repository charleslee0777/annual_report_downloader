"""Data-driven source registry loader."""

from __future__ import annotations

import json
from pathlib import Path

from annual_report_crawler.config import DATA_DIR
from annual_report_crawler.models import CompanySourceConfig, SourceDefinition


SOURCE_REGISTRY_FILE = DATA_DIR / "source_registry.json"
_REGISTRY_CACHE: dict[str, object] = {
    "path": None,
    "mtime_ns": None,
    "data": None,
}


def _source_from_dict(payload: dict[str, object]) -> SourceDefinition:
    return SourceDefinition(
        url=str(payload["url"]),
        source_type=str(payload["source_type"]),
        label=str(payload["label"]),
        requires_js=bool(payload.get("requires_js", False)),
        source_family=str(payload.get("source_family", payload["source_type"])),
        source_year=int(payload["source_year"]) if payload.get("source_year") is not None else None,
        year_start=int(payload["year_start"]) if payload.get("year_start") is not None else None,
        year_end=int(payload["year_end"]) if payload.get("year_end") is not None else None,
        year_agnostic=bool(payload.get("year_agnostic", False)),
    )


def _infer_source_confidence(
    registry_status: str,
    official_sources: tuple[SourceDefinition, ...],
    exchange_sources: tuple[SourceDefinition, ...],
    fallback_sources: tuple[SourceDefinition, ...],
) -> str:
    """Infer an operational confidence bucket when the registry omits one."""

    if registry_status == "verified":
        return "verified"
    if official_sources or exchange_sources:
        return "seeded_official"
    if any(_source_is_direct_document(source) for source in fallback_sources):
        return "seeded_fallback_pdf"
    if fallback_sources:
        return "fallback_page_only"
    return "needs_review"


def _source_is_direct_document(source: SourceDefinition) -> bool:
    """Return True when a source points to a direct report-like document."""

    lowered = source.url.lower()
    return (
        ".pdf" in lowered
        or ".zip" in lowered
        or source.source_family == "static_pdf_cdn"
        or source.source_year is not None
    )


def _company_from_dict(ticker: str, payload: dict[str, object]) -> CompanySourceConfig:
    official_sources = tuple(
        _source_from_dict(item) for item in payload.get("official_sources", [])
    )
    exchange_sources = tuple(
        _source_from_dict(item) for item in payload.get("exchange_sources", [])
    )
    fallback_sources = tuple(
        _source_from_dict(item) for item in payload.get("fallback_sources", [])
    )
    registry_status = str(payload.get("registry_status", "verified"))
    source_confidence = str(payload.get("source_confidence", "")).strip() or _infer_source_confidence(
        registry_status=registry_status,
        official_sources=official_sources,
        exchange_sources=exchange_sources,
        fallback_sources=fallback_sources,
    )
    return CompanySourceConfig(
        ticker=ticker,
        company_name=str(payload.get("company_name", "")),
        exchange=str(payload.get("exchange", "")),
        registry_status=registry_status,
        source_confidence=source_confidence,
        listing_start_year=(
            int(payload["listing_start_year"])
            if payload.get("listing_start_year") is not None
            else None
        ),
        preferred_source_family=str(payload.get("preferred_source_family", "")),
        known_domains=tuple(str(domain) for domain in payload.get("known_domains", [])),
        allow_exchange_fallback=bool(payload.get("allow_exchange_fallback", True)),
        official_sources=official_sources,
        exchange_sources=exchange_sources,
        fallback_sources=fallback_sources,
    )


def _load_registry_from_disk(path: Path) -> dict[str, CompanySourceConfig]:
    """Load registry payload from disk without consulting cache."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        ticker.upper(): _company_from_dict(ticker.upper(), config)
        for ticker, config in payload.items()
    }


def load_source_registry(path: Path = SOURCE_REGISTRY_FILE) -> dict[str, CompanySourceConfig]:
    """Load the source registry from disk, reusing cache until the file changes."""

    resolved_path = path.resolve()
    stat = resolved_path.stat()
    mtime_ns = stat.st_mtime_ns
    cached_path = _REGISTRY_CACHE["path"]
    cached_mtime = _REGISTRY_CACHE["mtime_ns"]
    cached_data = _REGISTRY_CACHE["data"]
    if cached_path == resolved_path and cached_mtime == mtime_ns and isinstance(cached_data, dict):
        return cached_data

    data = _load_registry_from_disk(resolved_path)
    _REGISTRY_CACHE["path"] = resolved_path
    _REGISTRY_CACHE["mtime_ns"] = mtime_ns
    _REGISTRY_CACHE["data"] = data
    return data


def reload_source_registry(path: Path = SOURCE_REGISTRY_FILE) -> dict[str, CompanySourceConfig]:
    """Force a registry reload from disk and refresh the process cache."""

    resolved_path = path.resolve()
    data = _load_registry_from_disk(resolved_path)
    _REGISTRY_CACHE["path"] = resolved_path
    _REGISTRY_CACHE["mtime_ns"] = resolved_path.stat().st_mtime_ns
    _REGISTRY_CACHE["data"] = data
    return data


def get_company_source_config(ticker: str) -> CompanySourceConfig | None:
    """Return the configured source entry for a ticker, if available."""

    return load_source_registry().get(ticker.upper())


def iter_company_source_configs() -> tuple[CompanySourceConfig, ...]:
    """Return all configured ticker source entries."""

    return tuple(load_source_registry().values())
