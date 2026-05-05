"""Dataclasses used by the crawler."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(slots=True)
class LinkCandidate:
    """A discovered report link candidate."""

    ticker: str
    year: int
    url: str
    title: str
    source_url: str
    company_name: str = ""
    context: str = ""
    score: int = 0
    source_type: str = ""
    discovered_from: str = ""
    domain_priority: int = 0
    candidate_kind: str = "detail_page"
    source_family: str = ""
    crawl_depth: int = 0
    year_confidence: str = "weak"
    content_type_hint: str = ""
    final_url: str = ""


@dataclass(slots=True)
class ReportRecord:
    """A row written into the metadata CSV."""

    ticker: str
    company_name: str
    year: int
    source_url: str
    document_title: str
    file_path: str
    file_size: int
    sha256: str
    download_status: str
    http_status: int
    detected_language: str
    created_at: str

    def to_dict(self) -> dict[str, object]:
        """Convert the record to a serializable dictionary."""

        return asdict(self)


@dataclass(slots=True)
class CrawlOutcome:
    """Outcome for a ticker-year crawl attempt."""

    ticker: str
    year: int
    status: str
    reason: str = ""
    source_family: str = ""
    source_url: str = ""
    attempted_candidates: int = 0
    candidates_found: int = 0
    downloaded_file: str = ""
    document_title: str = ""
    http_status: int = 0
    stage: str = "completed"

    def to_dict(self) -> dict[str, Any]:
        """Convert the outcome to a serializable dictionary."""

        return asdict(self)


@dataclass(slots=True)
class DiscoveryResult:
    """Discovery output with candidates plus diagnostics."""

    candidates: list[LinkCandidate]
    status: str = "ok"
    reason: str = ""
    sources_tried: int = 0
    year_mismatched_sources: int = 0
    year_eligible_sources: int = 0


@dataclass(slots=True)
class SourceDefinition:
    """A configured source page or direct document endpoint."""

    url: str
    source_type: str
    label: str
    requires_js: bool = False
    source_family: str = ""
    source_year: int | None = None
    year_start: int | None = None
    year_end: int | None = None
    year_agnostic: bool = False


@dataclass(slots=True)
class CompanySourceConfig:
    """Source registry entry for a ticker."""

    ticker: str
    company_name: str = ""
    exchange: str = ""
    registry_status: str = "verified"
    source_confidence: str = "needs_review"
    listing_start_year: int | None = None
    preferred_source_family: str = ""
    known_domains: tuple[str, ...] = ()
    allow_exchange_fallback: bool = True
    official_sources: tuple[SourceDefinition, ...] = ()
    exchange_sources: tuple[SourceDefinition, ...] = ()
    fallback_sources: tuple[SourceDefinition, ...] = ()


@dataclass(slots=True)
class RunStateRecord:
    """Checkpoint state for a ticker/year/source-family/stage."""

    ticker: str
    year: int
    source_family: str
    stage: str
    status: str
    reason: str = ""
    source_url: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert the state record to a serializable dictionary."""

        return asdict(self)
