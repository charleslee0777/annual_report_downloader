"""Discovery orchestration across configured source adapters."""

from __future__ import annotations

import logging

from annual_report_crawler.browser import PlaywrightBrowserClient
from annual_report_crawler.http import PoliteHttpClient
from annual_report_crawler.models import CompanySourceConfig, DiscoveryResult, LinkCandidate
from annual_report_crawler.source_adapters import (
    BankIrAdapter,
    CrediblePublicFallbackAdapter,
    DisclosureAttachmentAdapter,
    ExchangeDisclosureAdapter,
    MicrositeAnnualReportAdapter,
    StaticPdfCdnAdapter,
    VingroupIrAdapter,
)
from annual_report_crawler.source_registry import get_company_source_config
from annual_report_crawler.utils.urls import domain_from_url, normalize_url


class ReportDiscovery:
    """Discover report URLs by crawling configured official sources first."""

    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool = True,
        max_discovery_depth: int = 2,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        self.http_client = http_client
        self.logger = logger
        self.headless = headless
        self.adapters = (
            BankIrAdapter(
                http_client=http_client,
                logger=logger,
                headless=headless,
                max_discovery_depth=max_discovery_depth,
                browser_client=browser_client,
            ),
            VingroupIrAdapter(
                http_client=http_client,
                logger=logger,
                headless=headless,
                max_discovery_depth=max_discovery_depth,
                browser_client=browser_client,
            ),
            DisclosureAttachmentAdapter(
                http_client=http_client,
                logger=logger,
                headless=headless,
                max_discovery_depth=max_discovery_depth,
                browser_client=browser_client,
            ),
            MicrositeAnnualReportAdapter(
                http_client=http_client,
                logger=logger,
                headless=headless,
                max_discovery_depth=max_discovery_depth,
                browser_client=browser_client,
            ),
            StaticPdfCdnAdapter(
                http_client=http_client,
                logger=logger,
                headless=headless,
                max_discovery_depth=max_discovery_depth,
                browser_client=browser_client,
            ),
            ExchangeDisclosureAdapter(
                http_client=http_client,
                logger=logger,
                headless=headless,
                max_discovery_depth=max_discovery_depth,
                browser_client=browser_client,
            ),
            CrediblePublicFallbackAdapter(
                http_client=http_client,
                logger=logger,
                headless=headless,
                max_discovery_depth=max_discovery_depth,
                browser_client=browser_client,
            ),
        )
        self._adapter_order = {adapter.adapter_name: index for index, adapter in enumerate(self.adapters)}

    def _discover_with_adapters(
        self,
        config: CompanySourceConfig,
        year: int,
        adapters: list[object],
    ) -> tuple[list[LinkCandidate], int, int, int]:
        """Run discovery across a specific adapter subset."""

        discovered: list[LinkCandidate] = []
        sources_tried = 0
        year_mismatched_sources = 0
        year_eligible_sources = 0
        for adapter in adapters:
            sources = adapter.get_sources(config)
            if adapter.adapter_name == "exchange_disclosure" and not config.allow_exchange_fallback:
                continue
            sources_tried += len(sources)
            adapter_candidates, adapter_year_mismatches, adapter_eligible_sources = adapter.discover(config, year)
            discovered.extend(adapter_candidates)
            year_mismatched_sources += adapter_year_mismatches
            year_eligible_sources += adapter_eligible_sources
        return discovered, sources_tried, year_mismatched_sources, year_eligible_sources

    def _dedupe_candidates(
        self,
        candidates: list[LinkCandidate],
        known_domains: tuple[str, ...],
    ) -> list[LinkCandidate]:
        """Filter and dedupe discovered candidates."""

        deduped: dict[str, LinkCandidate] = {}
        for candidate in candidates:
            if not self._candidate_allowed(candidate, known_domains):
                self.logger.info(
                    "ticker=%s year=%s stage=discovery candidate=%s reason=domain_filtered",
                    candidate.ticker,
                    candidate.year,
                    candidate.url,
                )
                continue
            key = normalize_url(candidate.url)
            current = deduped.get(key)
            if current is None or candidate.score > current.score:
                deduped[key] = candidate
        return sorted(deduped.values(), key=lambda item: item.score, reverse=True)

    def _ordered_adapters(self, preferred_source_family: str) -> list[object]:
        adapters = list(self.adapters)
        if not preferred_source_family:
            return adapters
        return sorted(
            adapters,
            key=lambda adapter: (
                0 if adapter.adapter_name == preferred_source_family else 1,
                self._adapter_order[adapter.adapter_name],
            ),
        )

    def discover(self, ticker: str, year: int) -> DiscoveryResult:
        """Return likely report links for a ticker and year."""

        config = get_company_source_config(ticker)
        if config is None:
            self.logger.warning(
                "ticker=%s year=%s stage=discovery reason=unmapped_source",
                ticker,
                year,
            )
            return DiscoveryResult(candidates=[], status="unmapped_source", reason="unmapped_source")
        if config.listing_start_year is not None and year < config.listing_start_year:
            self.logger.info(
                "ticker=%s year=%s stage=discovery reason=pre_listing_year listing_start_year=%s",
                ticker,
                year,
                config.listing_start_year,
            )
            return DiscoveryResult(candidates=[], status="skipped", reason="pre_listing_year")

        ordered_adapters = self._ordered_adapters(config.preferred_source_family)
        final_candidates: list[LinkCandidate] = []
        if config.preferred_source_family == "bank_ir":
            primary_adapters = [
                adapter for adapter in ordered_adapters if adapter.adapter_name != "credible_public_fallback"
            ]
            fallback_adapters = [
                adapter for adapter in ordered_adapters if adapter.adapter_name == "credible_public_fallback"
            ]
            discovered, sources_tried, year_mismatched_sources, year_eligible_sources = self._discover_with_adapters(
                config,
                year,
                primary_adapters,
            )
            final_candidates = self._dedupe_candidates(discovered, config.known_domains)
            if final_candidates:
                self.logger.info(
                    "ticker=%s year=%s stage=discovery reason=fallback_skipped primary_candidates=%s",
                    ticker,
                    year,
                    len(final_candidates),
                )
            elif fallback_adapters:
                fallback_discovered, fallback_sources_tried, fallback_year_mismatches, fallback_eligible_sources = (
                    self._discover_with_adapters(config, year, fallback_adapters)
                )
                discovered.extend(fallback_discovered)
                sources_tried += fallback_sources_tried
                year_mismatched_sources += fallback_year_mismatches
                year_eligible_sources += fallback_eligible_sources
                final_candidates = self._dedupe_candidates(discovered, config.known_domains)
        else:
            discovered, sources_tried, year_mismatched_sources, year_eligible_sources = self._discover_with_adapters(
                config,
                year,
                ordered_adapters,
            )
            final_candidates = self._dedupe_candidates(discovered, config.known_domains)

        if sources_tried == 0:
            self.logger.warning(
                "ticker=%s year=%s stage=discovery reason=no_source_configured",
                ticker,
                year,
            )
            return DiscoveryResult(candidates=[], status="no_candidate", reason="no_source_configured")
        self.logger.info(
            "ticker=%s year=%s stage=discovery sources_tried=%s unique_candidates=%s year_mismatched_sources=%s year_eligible_sources=%s",
            ticker,
            year,
            sources_tried,
            len(final_candidates),
            year_mismatched_sources,
            year_eligible_sources,
        )
        if final_candidates:
            return DiscoveryResult(
                candidates=final_candidates,
                status="ok",
                reason="",
                sources_tried=sources_tried,
                year_mismatched_sources=year_mismatched_sources,
                year_eligible_sources=year_eligible_sources,
            )
        if year_mismatched_sources > 0 and year_eligible_sources == 0:
            return DiscoveryResult(
                candidates=[],
                status="skipped",
                reason="no_year_aligned_source",
                sources_tried=sources_tried,
                year_mismatched_sources=year_mismatched_sources,
                year_eligible_sources=year_eligible_sources,
            )
        return DiscoveryResult(
            candidates=[],
            status="no_candidate",
            reason="no_candidate",
            sources_tried=sources_tried,
            year_mismatched_sources=year_mismatched_sources,
            year_eligible_sources=year_eligible_sources,
        )

    def _candidate_allowed(self, candidate: LinkCandidate, known_domains: tuple[str, ...]) -> bool:
        """Return True when the candidate stays within configured trusted domains."""

        lowered_url = candidate.url.lower()
        if "/login" in lowered_url or "returnurl=" in lowered_url:
            return False
        candidate_domain = domain_from_url(candidate.url)
        if not candidate_domain:
            return False
        if not known_domains:
            return True
        return any(
            candidate_domain == domain.lower() or candidate_domain.endswith(f".{domain.lower()}")
            for domain in known_domains
        )
