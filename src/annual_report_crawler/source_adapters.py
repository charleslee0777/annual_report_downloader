"""Source adapters organized by website family."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from urllib.parse import urlparse

import requests

from annual_report_crawler.browser import PlaywrightBrowserClient, challenge_page_detected
from annual_report_crawler.http import PoliteHttpClient
from annual_report_crawler.models import CompanySourceConfig, LinkCandidate, SourceDefinition
from annual_report_crawler.parser import extract_report_links
from annual_report_crawler.source_years import source_is_year_eligible, source_matches_year, source_path_looks_like_downloadable_document
from annual_report_crawler.utils.text import contains_annual_report_keyword, extract_years
from annual_report_crawler.utils.urls import domain_from_url, normalize_url


@dataclass(slots=True)
class SourceAdapter:
    """Base source adapter."""

    adapter_name: str
    domain_priority: int
    http_client: PoliteHttpClient
    logger: logging.Logger
    headless: bool = True
    max_discovery_depth: int = 2
    family_name: str = ""
    allowed_source_types: tuple[str, ...] = ()
    browser_client: PlaywrightBrowserClient | None = None

    def get_sources(self, config: CompanySourceConfig) -> tuple[SourceDefinition, ...]:
        """Return sources supported by this family adapter."""

        all_sources = config.official_sources + config.exchange_sources + config.fallback_sources
        filtered: list[SourceDefinition] = []
        for source in all_sources:
            if self.allowed_source_types and source.source_type not in self.allowed_source_types:
                continue
            if self.family_name and source.source_family != self.family_name:
                continue
            filtered.append(source)
        return tuple(filtered)

    def discover(self, config: CompanySourceConfig, year: int) -> tuple[list[LinkCandidate], int, int]:
        """Discover report links from configured sources."""

        candidates: list[LinkCandidate] = []
        year_mismatch_count = 0
        eligible_source_count = 0
        sources = self.get_sources(config)
        if not sources:
            return candidates, year_mismatch_count, eligible_source_count

        for source in sources:
            if not self.http_client.can_fetch(source.url):
                self.logger.warning(
                    "ticker=%s year=%s stage=discovery source=%s reason=robots_blocked",
                    config.ticker,
                    year,
                    source.url,
                )
                continue

            if not source_matches_year(source, year):
                year_mismatch_count += 1
                self.logger.info(
                    "ticker=%s year=%s stage=discovery source=%s reason=source_year_mismatch",
                    config.ticker,
                    year,
                    source.url,
                )
                continue

            if source_path_looks_like_downloadable_document(source.url):
                eligible_source_count += 1
                discovered = [
                    LinkCandidate(
                        ticker=config.ticker,
                        year=year,
                        url=source.url,
                        title=source.label,
                        source_url=source.url,
                        company_name=config.company_name,
                        context=source.label,
                        score=20 + self.domain_priority,
                        source_type=source.source_type,
                        discovered_from=source.label,
                        domain_priority=self.domain_priority,
                        candidate_kind="direct_pdf",
                        source_family=source.source_family or self.adapter_name,
                        crawl_depth=0,
                        year_confidence="strong" if str(year) in source.url or str(year) in source.label else "weak",
                        content_type_hint="application/pdf",
                        final_url=source.url,
                    )
                ]
                self.logger.info(
                    "ticker=%s year=%s stage=discovery source=%s source_family=%s candidates=%s",
                    config.ticker,
                    year,
                    source.url,
                    source.source_family or self.adapter_name,
                    len(discovered),
                )
                candidates.extend(discovered)
                continue
            eligible_source_count += 1

            response, rendered_html = self._fetch_source_html(config, source, year)
            if response is None and rendered_html is None:
                continue

            if self._looks_like_pdf_source(source.url, response, rendered_html):
                discovered = [
                    LinkCandidate(
                        ticker=config.ticker,
                        year=year,
                        url=source.url,
                        title=source.label,
                        source_url=source.url,
                        company_name=config.company_name,
                        context=source.label,
                        score=5 + self.domain_priority,
                        source_type=source.source_type,
                        discovered_from=source.label,
                        domain_priority=self.domain_priority,
                        candidate_kind="direct_pdf",
                        source_family=source.source_family or self.adapter_name,
                        crawl_depth=0,
                        year_confidence="strong" if str(year) in source.url or str(year) in source.label else "weak",
                        content_type_hint="application/pdf",
                        final_url=(response.url if response is not None else source.url),
                    )
                ]
            else:
                discovered = extract_report_links(
                    html=rendered_html if rendered_html is not None else response.text,
                    source_url=response.url if response is not None else source.url,
                    ticker=config.ticker,
                    year=year,
                    company_name=config.company_name,
                    source_type=source.source_type,
                    discovered_from=source.label,
                    domain_priority=self.domain_priority,
                    source_family=source.source_family or self.adapter_name,
                    crawl_depth=0,
                )
                discovered.extend(self._discover_nested_candidates(discovered, year))
            discovered = self._refine_discovered_candidates(discovered, year)

            self.logger.info(
                "ticker=%s year=%s stage=discovery source=%s source_family=%s candidates=%s",
                config.ticker,
                year,
                source.url,
                source.source_family or self.adapter_name,
                len(discovered),
            )
            candidates.extend(discovered)

        return candidates, year_mismatch_count, eligible_source_count

    def _refine_discovered_candidates(
        self,
        candidates: list[LinkCandidate],
        year: int,
    ) -> list[LinkCandidate]:
        """Allow subclasses to prune or reprioritize discovered candidates."""

        return candidates

    def _looks_like_pdf_source(
        self,
        source_url: str,
        response: requests.Response | None,
        rendered_html: str | None,
    ) -> bool:
        """Return True when the source response is already a PDF document."""

        if source_path_looks_like_downloadable_document(source_url):
            return True
        if rendered_html is not None:
            return False
        if response is None:
            return False
        headers = getattr(response, "headers", {}) or {}
        content = getattr(response, "content", b"") or b""
        content_type = str(headers.get("content-type", "")).lower()
        return "application/pdf" in content_type or content.startswith(b"%PDF")

    def _fetch_source_html(
        self,
        config: CompanySourceConfig,
        source: SourceDefinition,
        year: int,
    ) -> tuple[requests.Response | None, str | None]:
        """Fetch source HTML with requests first, then browser when needed."""

        if source.requires_js:
            rendered = self._fetch_with_browser(config, source, year, "requires_js")
            return None, rendered

        try:
            response = self.http_client.get(source.url)
            response.raise_for_status()
        except requests.exceptions.SSLError as exc:
            rendered = None
            if not source_path_looks_like_downloadable_document(source.url):
                rendered = self._fetch_with_browser(config, source, year, "ssl_error")
            if rendered is not None:
                return None, rendered
            self.logger.warning(
                "ticker=%s year=%s stage=discovery source=%s reason=ssl_error detail=%s",
                config.ticker,
                year,
                source.url,
                exc,
            )
            return None, None
        except requests.RequestException as exc:
            self.logger.warning(
                "ticker=%s year=%s stage=discovery source=%s reason=http_error detail=%s",
                config.ticker,
                year,
                source.url,
                exc,
            )
            return None, None

        if not source_path_looks_like_downloadable_document(source.url) and challenge_page_detected(response.text):
            rendered = self._fetch_with_browser(config, source, year, "challenge_detected")
            if rendered is not None:
                return response, rendered
        return response, None

    def _fetch_with_browser(
        self,
        config: CompanySourceConfig,
        source: SourceDefinition,
        year: int,
        trigger_reason: str,
    ) -> str | None:
        """Fetch HTML with Playwright when the browser client is available."""

        if self.browser_client is None:
            self.logger.info(
                "ticker=%s year=%s stage=discovery source=%s reason=browser_unavailable trigger=%s",
                config.ticker,
                year,
                source.url,
                trigger_reason,
            )
            return None
        if not self.browser_client.is_available():
            self.logger.info(
                "ticker=%s year=%s stage=discovery source=%s reason=playwright_not_installed trigger=%s",
                config.ticker,
                year,
                source.url,
                trigger_reason,
            )
            return None
        try:
            result = self.browser_client.fetch_html(source.url)
        except Exception as exc:
            self.logger.warning(
                "ticker=%s year=%s stage=discovery source=%s reason=browser_error trigger=%s detail=%s",
                config.ticker,
                year,
                source.url,
                trigger_reason,
                exc,
            )
            return None
        self.logger.info(
            "ticker=%s year=%s stage=discovery source=%s reason=browser_rendered trigger=%s final_url=%s",
            config.ticker,
            year,
            source.url,
            trigger_reason,
            result.url,
        )
        return result.html

    def _discover_nested_candidates(
        self,
        seed_candidates: list[LinkCandidate],
        year: int,
    ) -> list[LinkCandidate]:
        """Follow annual-report landing pages with bounded depth."""

        nested_results: list[LinkCandidate] = []
        queue = [candidate for candidate in seed_candidates if candidate.candidate_kind != "direct_pdf"]
        seen: set[str] = set()

        while queue:
            candidate = queue.pop(0)
            if not self._should_follow_nested_candidate(candidate, year):
                continue
            normalized = normalize_url(candidate.url)
            if normalized in seen:
                continue
            seen.add(normalized)
            if not self.http_client.can_fetch(candidate.url):
                continue
            try:
                response = self.http_client.get(candidate.url)
                response.raise_for_status()
            except requests.exceptions.SSLError:
                continue
            except requests.RequestException:
                continue

            extracted = extract_report_links(
                html=response.text,
                source_url=response.url,
                ticker=candidate.ticker,
                year=year,
                company_name=candidate.company_name,
                source_type=candidate.source_type,
                discovered_from=candidate.discovered_from,
                domain_priority=candidate.domain_priority + 1,
                source_family=candidate.source_family or self.adapter_name,
                crawl_depth=candidate.crawl_depth + 1,
            )
            extracted = self._refine_nested_extracted_candidates(
                extracted,
                parent_candidate=candidate,
                year=year,
            )
            for item in extracted:
                item.final_url = response.url if item.candidate_kind != "direct_pdf" else item.url
                if self._should_enqueue_nested_candidate(item, year):
                    queue.append(item)
            nested_results.extend(extracted)
        return nested_results

    def _should_follow_nested_candidate(self, candidate: LinkCandidate, year: int) -> bool:
        """Return True when a candidate should be followed for nested discovery."""

        if candidate.crawl_depth >= self.max_discovery_depth:
            return False
        if not contains_annual_report_keyword(f"{candidate.title} {candidate.url} {candidate.context}"):
            return False
        if domain_from_url(candidate.url) != domain_from_url(candidate.source_url):
            return False
        return True

    def _should_enqueue_nested_candidate(self, candidate: LinkCandidate, year: int) -> bool:
        """Return True when an extracted candidate should remain in the nested queue."""

        return candidate.candidate_kind == "detail_page" and candidate.crawl_depth < self.max_discovery_depth

    def _refine_nested_extracted_candidates(
        self,
        candidates: list[LinkCandidate],
        *,
        parent_candidate: LinkCandidate,
        year: int,
    ) -> list[LinkCandidate]:
        """Allow subclasses to prune or reprioritize nested extraction results."""

        return candidates


class BankIrAdapter(SourceAdapter):
    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool,
        max_discovery_depth: int,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        super().__init__(
            adapter_name="bank_ir",
            family_name="bank_ir",
            allowed_source_types=("official_ir", "exchange"),
            domain_priority=3,
            http_client=http_client,
            logger=logger,
            headless=headless,
            max_discovery_depth=max_discovery_depth,
            browser_client=browser_client,
        )

    def _refine_discovered_candidates(
        self,
        candidates: list[LinkCandidate],
        year: int,
    ) -> list[LinkCandidate]:
        """Prefer year-aligned bank detail pages and concrete attachments over archive shells."""

        return self._filter_bank_candidates(candidates, year, prefer_direct_pdf=False)

    def _should_follow_nested_candidate(self, candidate: LinkCandidate, year: int) -> bool:
        """Only follow year-aligned bank detail pages inside the same bank domain."""

        if not super()._should_follow_nested_candidate(candidate, year):
            return False
        if candidate.candidate_kind != "detail_page":
            return False
        if not self._candidate_is_year_aligned(candidate, year):
            return False
        if self._is_bank_archive_shell(candidate):
            return False
        return True

    def _should_enqueue_nested_candidate(self, candidate: LinkCandidate, year: int) -> bool:
        """Avoid queueing generic bank archive shells repeatedly."""

        if not super()._should_enqueue_nested_candidate(candidate, year):
            return False
        if not self._candidate_is_year_aligned(candidate, year):
            return False
        if self._is_bank_archive_shell(candidate):
            return False
        return True

    def _refine_nested_extracted_candidates(
        self,
        candidates: list[LinkCandidate],
        *,
        parent_candidate: LinkCandidate,
        year: int,
    ) -> list[LinkCandidate]:
        """Prefer direct PDF attachments once a bank detail page is reached."""

        refined = self._filter_bank_candidates(candidates, year, prefer_direct_pdf=True)
        direct_pdfs = [candidate for candidate in refined if candidate.candidate_kind == "direct_pdf"]
        if direct_pdfs:
            return direct_pdfs
        return refined

    def _filter_bank_candidates(
        self,
        candidates: list[LinkCandidate],
        year: int,
        *,
        prefer_direct_pdf: bool,
    ) -> list[LinkCandidate]:
        """Drop generic archive shells when stronger same-year candidates exist."""

        if not candidates:
            return []

        direct_pdfs = [
            candidate
            for candidate in candidates
            if self._is_bank_report_pdf(candidate, year)
        ]
        if direct_pdfs:
            return direct_pdfs

        year_specific_details = [
            candidate
            for candidate in candidates
            if candidate.candidate_kind == "detail_page"
            and self._candidate_is_year_aligned(candidate, year)
            and not self._is_bank_archive_shell(candidate)
        ]
        if year_specific_details:
            refined = direct_pdfs + year_specific_details
            return sorted(refined, key=lambda item: item.score, reverse=True)

        refined = [
            candidate
            for candidate in candidates
            if self._is_bank_report_pdf(candidate, year)
            or not self._is_bank_archive_shell(candidate)
        ]
        return sorted(refined, key=lambda item: item.score, reverse=True)

    def _candidate_is_year_aligned(self, candidate: LinkCandidate, year: int) -> bool:
        """Return True when the candidate has a strong enough year signal for the target year."""

        if candidate.year_confidence == "strong":
            return True
        years = extract_years(f"{candidate.title} {candidate.url} {candidate.context}")
        return not years or year in years

    def _is_bank_archive_shell(self, candidate: LinkCandidate) -> bool:
        """Return True for bank archive/index pages that should not be treated as final candidates."""

        lowered_url = candidate.url.lower().rstrip("/")
        lowered_title = candidate.title.lower()
        lowered_context = candidate.context.lower()
        years = extract_years(f"{candidate.title} {candidate.url} {candidate.context}")
        if lowered_url.endswith((".pdf", ".zip")):
            return False
        if any(token in lowered_url for token in ("/bao-cao-thuong-nien/", "/annual-report/")):
            if not years:
                return True
            return False
        shell_keywords = ("annual reports", "bao cao thuong nien", "investor reports", "archive")
        if years:
            return False
        return any(keyword in lowered_title or keyword in lowered_context for keyword in shell_keywords)

    def _is_bank_report_pdf(self, candidate: LinkCandidate, year: int) -> bool:
        """Return True for direct PDFs with strong annual-report signal."""

        if candidate.candidate_kind != "direct_pdf":
            return False
        if not self._candidate_is_year_aligned(candidate, year):
            return False
        if contains_annual_report_keyword(f"{candidate.title} {candidate.url}"):
            return True
        return candidate.crawl_depth > 0 and contains_annual_report_keyword(candidate.context)


class VingroupIrAdapter(SourceAdapter):
    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool,
        max_discovery_depth: int,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        super().__init__(
            adapter_name="vingroup_ir",
            family_name="vingroup_ir",
            allowed_source_types=("official_ir", "exchange"),
            domain_priority=3,
            http_client=http_client,
            logger=logger,
            headless=headless,
            max_discovery_depth=max_discovery_depth,
            browser_client=browser_client,
        )


class DisclosureAttachmentAdapter(SourceAdapter):
    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool,
        max_discovery_depth: int,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        super().__init__(
            adapter_name="disclosure_attachment",
            family_name="disclosure_attachment",
            allowed_source_types=("official_ir", "exchange"),
            domain_priority=3,
            http_client=http_client,
            logger=logger,
            headless=headless,
            max_discovery_depth=max_discovery_depth,
            browser_client=browser_client,
        )

    def _should_follow_nested_candidate(self, candidate: LinkCandidate, year: int) -> bool:
        """Follow annual-report detail pages across trusted subdomains of the same site."""

        if candidate.crawl_depth >= self.max_discovery_depth:
            return False
        if not contains_annual_report_keyword(f"{candidate.title} {candidate.url} {candidate.context}"):
            return False
        candidate_domain = domain_from_url(candidate.url)
        source_domain = domain_from_url(candidate.source_url)
        if not candidate_domain or not source_domain:
            return False
        return self._same_site_domain(candidate_domain, source_domain)

    def _same_site_domain(self, candidate_domain: str, source_domain: str) -> bool:
        """Return True for exact domains or subdomains under the same root."""

        normalized_candidate = candidate_domain.lower().removeprefix("www.")
        normalized_source = source_domain.lower().removeprefix("www.")
        return (
            normalized_candidate == normalized_source
            or normalized_candidate.endswith(f".{normalized_source}")
            or normalized_source.endswith(f".{normalized_candidate}")
        )


class MicrositeAnnualReportAdapter(SourceAdapter):
    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool,
        max_discovery_depth: int,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        super().__init__(
            adapter_name="microsite_annual_report",
            family_name="microsite_annual_report",
            allowed_source_types=("official_ir",),
            domain_priority=3,
            http_client=http_client,
            logger=logger,
            headless=headless,
            max_discovery_depth=max_discovery_depth,
            browser_client=browser_client,
        )


class StaticPdfCdnAdapter(SourceAdapter):
    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool,
        max_discovery_depth: int,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        super().__init__(
            adapter_name="static_pdf_cdn",
            family_name="static_pdf_cdn",
            allowed_source_types=("official_ir", "exchange"),
            domain_priority=4,
            http_client=http_client,
            logger=logger,
            headless=headless,
            max_discovery_depth=max_discovery_depth,
            browser_client=browser_client,
        )


class ExchangeDisclosureAdapter(SourceAdapter):
    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool,
        max_discovery_depth: int,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        super().__init__(
            adapter_name="exchange_disclosure",
            family_name="exchange_disclosure",
            allowed_source_types=("exchange",),
            domain_priority=2,
            http_client=http_client,
            logger=logger,
            headless=headless,
            max_discovery_depth=max_discovery_depth,
            browser_client=browser_client,
        )


class CrediblePublicFallbackAdapter(SourceAdapter):
    def __init__(
        self,
        http_client: PoliteHttpClient,
        logger: logging.Logger,
        headless: bool,
        max_discovery_depth: int,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        super().__init__(
            adapter_name="credible_public_fallback",
            family_name="credible_public_fallback",
            allowed_source_types=("credible_fallback",),
            domain_priority=1,
            http_client=http_client,
            logger=logger,
            headless=headless,
            max_discovery_depth=max_discovery_depth,
            browser_client=browser_client,
        )

    def _refine_discovered_candidates(
        self,
        candidates: list[LinkCandidate],
        year: int,
    ) -> list[LinkCandidate]:
        """Drop generic fallback archive shells unless they carry a strong year signal."""

        refined: list[LinkCandidate] = []
        for candidate in candidates:
            if candidate.candidate_kind == "direct_pdf":
                refined.append(candidate)
                continue
            title_url = f"{candidate.title} {candidate.url}"
            if not contains_annual_report_keyword(title_url):
                continue
            years = extract_years(f"{title_url} {candidate.context}")
            if years and year not in years:
                continue
            if not years and candidate.year_confidence != "strong":
                continue
            refined.append(candidate)
        return sorted(refined, key=lambda item: item.score, reverse=True)
