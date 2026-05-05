"""Helpers for year applicability of configured sources."""

from __future__ import annotations

from urllib.parse import urlparse

from annual_report_crawler.models import CompanySourceConfig, SourceDefinition


def source_path_looks_like_downloadable_document(source_url: str) -> bool:
    """Return True when the source URL path looks like a direct document download."""

    lowered_path = urlparse(source_url).path.lower()
    return (
        lowered_path.endswith(".pdf")
        or lowered_path.endswith(".zip")
        or "/modules/cms/web/downloadfile/" in lowered_path
        or "/api/content-file/public/file/view/" in lowered_path
    )


def source_matches_year(source: SourceDefinition, year: int) -> bool:
    """Return True when a configured source should be considered for the target year."""

    if source.year_agnostic:
        return True
    if source.source_year is not None:
        return source.source_year == year
    if source.year_start is not None and year < source.year_start:
        return False
    if source.year_end is not None and year > source.year_end:
        return False
    return True


def source_is_year_eligible(source: SourceDefinition, year: int) -> bool:
    """Return True when a source should remain in discovery for the target year."""

    return source_matches_year(source, year)


def config_has_year_eligible_source(
    config: CompanySourceConfig,
    year: int,
    *,
    include_fallback: bool = False,
) -> bool:
    """Return True when the config contains at least one source applicable to the target year."""

    sources = list(config.official_sources)
    if config.allow_exchange_fallback:
        sources.extend(config.exchange_sources)
    if include_fallback:
        sources.extend(config.fallback_sources)
    return any(source_is_year_eligible(source, year) for source in sources)
