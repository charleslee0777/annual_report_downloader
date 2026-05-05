import logging

import annual_report_crawler.discovery as discovery_module
from annual_report_crawler.discovery import ReportDiscovery
from annual_report_crawler.http import PoliteHttpClient
from annual_report_crawler.models import CompanySourceConfig, LinkCandidate, SourceDefinition


def test_candidate_allowed_respects_known_domains() -> None:
    discovery = ReportDiscovery(
        http_client=PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0.0),
        logger=logging.getLogger("test_discovery"),
    )
    allowed = LinkCandidate(
        ticker="ABC",
        year=2024,
        url="https://cdn.example.com/report-2024.pdf",
        title="Annual Report 2024",
        source_url="https://example.com/reports",
    )
    blocked = LinkCandidate(
        ticker="ABC",
        year=2024,
        url="https://cdnjs.cloudflare.com/library.js",
        title="Annual Report 2024",
        source_url="https://example.com/reports",
    )

    assert discovery._candidate_allowed(allowed, ("example.com",)) is True
    assert discovery._candidate_allowed(blocked, ("example.com",)) is False


def test_candidate_allowed_rejects_login_redirects() -> None:
    discovery = ReportDiscovery(
        http_client=PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0.0),
        logger=logging.getLogger("test_discovery_login"),
    )
    candidate = LinkCandidate(
        ticker="ABC",
        year=2024,
        url="https://example.com/login?returnurl=%2Freports%2Fannual-report-2024",
        title="Annual Report 2024",
        source_url="https://example.com/reports",
    )

    assert discovery._candidate_allowed(candidate, ("example.com",)) is False


def test_discovery_skips_pre_listing_year(monkeypatch) -> None:
    discovery = ReportDiscovery(
        http_client=PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0.0),
        logger=logging.getLogger("test_discovery_pre_listing"),
    )
    config = CompanySourceConfig(
        ticker="ABC",
        listing_start_year=2026,
        preferred_source_family="credible_public_fallback",
    )
    monkeypatch.setattr(discovery_module, "get_company_source_config", lambda ticker: config)

    result = discovery.discover("ABC", 2024)

    assert result.status == "skipped"
    assert result.reason == "pre_listing_year"
    assert result.candidates == []


class _FakeAdapter:
    def __init__(self, adapter_name: str, sources: tuple[SourceDefinition, ...], candidates: list[LinkCandidate]) -> None:
        self.adapter_name = adapter_name
        self._sources = sources
        self._candidates = candidates

    def get_sources(self, config: CompanySourceConfig) -> tuple[SourceDefinition, ...]:
        return self._sources

    def discover(self, config: CompanySourceConfig, year: int) -> tuple[list[LinkCandidate], int, int]:
        return self._candidates, 0, len(self._sources)


def test_bank_ir_discovery_skips_fallback_when_primary_candidates_exist(monkeypatch) -> None:
    discovery = ReportDiscovery(
        http_client=PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0.0),
        logger=logging.getLogger("test_discovery_bank_skip_fallback"),
    )
    config = CompanySourceConfig(
        ticker="ABC",
        preferred_source_family="bank_ir",
        known_domains=("example.com",),
    )
    primary_candidate = LinkCandidate(
        ticker="ABC",
        year=2023,
        url="https://example.com/reports/annual-report-2023.pdf",
        title="Annual Report 2023",
        source_url="https://example.com/reports",
        source_family="bank_ir",
        candidate_kind="direct_pdf",
    )
    fallback_candidate = LinkCandidate(
        ticker="ABC",
        year=2023,
        url="https://example.com/fallback/annual-report-shell",
        title="Annual report shell",
        source_url="https://example.com/fallback",
        source_family="credible_public_fallback",
    )
    monkeypatch.setattr(discovery_module, "get_company_source_config", lambda ticker: config)
    discovery.adapters = (
        _FakeAdapter(
            "bank_ir",
            (SourceDefinition(url="https://example.com/reports", source_type="official_ir", label="Reports"),),
            [primary_candidate],
        ),
        _FakeAdapter(
            "credible_public_fallback",
            (SourceDefinition(url="https://example.com/fallback", source_type="credible_fallback", label="Fallback"),),
            [fallback_candidate],
        ),
    )
    discovery._adapter_order = {adapter.adapter_name: index for index, adapter in enumerate(discovery.adapters)}

    result = discovery.discover("ABC", 2023)

    assert len(result.candidates) == 1
    assert result.candidates[0].url == primary_candidate.url
    assert result.sources_tried == 1


def test_bank_ir_discovery_uses_fallback_when_primary_has_no_candidates(monkeypatch) -> None:
    discovery = ReportDiscovery(
        http_client=PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0.0),
        logger=logging.getLogger("test_discovery_bank_use_fallback"),
    )
    config = CompanySourceConfig(
        ticker="ABC",
        preferred_source_family="bank_ir",
        known_domains=("example.com",),
    )
    fallback_candidate = LinkCandidate(
        ticker="ABC",
        year=2023,
        url="https://example.com/fallback/annual-report-2023.pdf",
        title="Annual Report 2023",
        source_url="https://example.com/fallback",
        source_family="credible_public_fallback",
        candidate_kind="direct_pdf",
    )
    monkeypatch.setattr(discovery_module, "get_company_source_config", lambda ticker: config)
    discovery.adapters = (
        _FakeAdapter(
            "bank_ir",
            (SourceDefinition(url="https://example.com/reports", source_type="official_ir", label="Reports"),),
            [],
        ),
        _FakeAdapter(
            "credible_public_fallback",
            (SourceDefinition(url="https://example.com/fallback", source_type="credible_fallback", label="Fallback"),),
            [fallback_candidate],
        ),
    )
    discovery._adapter_order = {adapter.adapter_name: index for index, adapter in enumerate(discovery.adapters)}

    result = discovery.discover("ABC", 2023)

    assert len(result.candidates) == 1
    assert result.candidates[0].url == fallback_candidate.url
    assert result.sources_tried == 2
