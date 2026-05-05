"""Crawler orchestration."""

from __future__ import annotations

import logging
from io import BytesIO
from zipfile import ZipFile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from annual_report_crawler.browser import PlaywrightBrowserClient
from annual_report_crawler.config import DOWNLOADS_DIR
from annual_report_crawler.discovery import ReportDiscovery
from annual_report_crawler.http import PoliteHttpClient
from annual_report_crawler.metadata import CrawlResultWriter, MetadataWriter, RunStateWriter
from annual_report_crawler.models import CrawlOutcome, LinkCandidate, ReportRecord, RunStateRecord
from annual_report_crawler.source_registry import get_company_source_config
from annual_report_crawler.utils.files import build_standard_report_filename, sha256_bytes
from annual_report_crawler.validator import (
    has_strong_candidate_signal,
    inspect_pdf_content,
    is_candidate_annual_report,
)


class AnnualReportCrawler:
    """Download annual reports for a list of tickers and years."""

    def __init__(
        self,
        discovery: ReportDiscovery,
        metadata_writer: MetadataWriter,
        crawl_result_writer: CrawlResultWriter,
        run_state_writer: RunStateWriter,
        logger: logging.Logger,
        http_client: PoliteHttpClient,
        browser_client: PlaywrightBrowserClient | None = None,
    ) -> None:
        self.discovery = discovery
        self.metadata_writer = metadata_writer
        self.crawl_result_writer = crawl_result_writer
        self.run_state_writer = run_state_writer
        self.logger = logger
        self.http_client = http_client
        self.browser_client = browser_client

    def crawl(
        self,
        tickers: list[str],
        years: range,
        max_workers: int,
        resume: bool = False,
        retry_failed: bool = False,
        max_retries_per_ticker_year: int = 0,
    ) -> None:
        """Run the crawler across tickers and years."""

        outcomes: list[CrawlOutcome] = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(
                    self._crawl_ticker_year,
                    ticker,
                    year,
                    resume,
                    retry_failed,
                    max_retries_per_ticker_year,
                )
                for ticker in tickers
                for year in years
            ]
            for future in as_completed(futures):
                outcome = future.result()
                self.crawl_result_writer.append(outcome)
                outcomes.append(outcome)

        counts = Counter(outcome.status for outcome in outcomes)
        reasons = Counter(outcome.reason for outcome in outcomes if outcome.reason)
        source_families = Counter(outcome.source_family for outcome in outcomes if outcome.source_family)
        self.logger.info(
            "stage=summary total=%s downloaded=%s resumed=%s no_candidate=%s unmapped_source=%s failed=%s",
            len(outcomes),
            counts.get("downloaded", 0),
            counts.get("resumed", 0),
            counts.get("no_candidate", 0),
            counts.get("unmapped_source", 0),
            counts.get("failed", 0),
        )
        self.logger.info(
            "stage=summary_by_reason %s",
            ", ".join(f"{reason}:{count}" for reason, count in reasons.most_common()),
        )
        self.logger.info(
            "stage=summary_by_source_family %s",
            ", ".join(f"{family}:{count}" for family, count in source_families.most_common()),
        )

    def _crawl_ticker_year(
        self,
        ticker: str,
        year: int,
        resume: bool = False,
        retry_failed: bool = False,
        max_retries_per_ticker_year: int = 0,
    ) -> CrawlOutcome:
        config = get_company_source_config(ticker)
        source_family = config.preferred_source_family if config else ""
        if resume and self.metadata_writer.has_ticker_year(ticker, year):
            self.logger.info("Skipping existing ticker-year %s %s due to resume mode", ticker, year)
            self._write_state(ticker, year, source_family, "completed", "resumed", "resume_skip")
            return CrawlOutcome(
                ticker=ticker,
                year=year,
                status="resumed",
                reason="resume_skip",
                source_family=source_family,
            )
        if resume and self.run_state_writer.has_completed_state(ticker, year, source_family):
            if retry_failed:
                terminal_attempts = self.run_state_writer.terminal_attempt_count(ticker, year)
                if max_retries_per_ticker_year > 0 and terminal_attempts >= max_retries_per_ticker_year:
                    self.logger.info(
                        "Skipping retry for %s %s due to retry limit %s",
                        ticker,
                        year,
                        max_retries_per_ticker_year,
                    )
                    return CrawlOutcome(
                        ticker=ticker,
                        year=year,
                        status="skipped",
                        reason="retry_limit_skip",
                        source_family=source_family,
                    )
            else:
                self.logger.info("Skipping checkpointed ticker-year %s %s due to resume state", ticker, year)
                return CrawlOutcome(
                    ticker=ticker,
                    year=year,
                    status="resumed",
                    reason="resume_state_skip",
                    source_family=source_family,
                )
        self.logger.info("ticker=%s year=%s stage=start", ticker, year)
        self._write_state(ticker, year, source_family, "start", "in_progress")
        try:
            discovery_result = self.discovery.discover(ticker, year)
        except Exception as exc:
            self.logger.exception("ticker=%s year=%s stage=discovery reason=failed detail=%s", ticker, year, exc)
            self._write_state(ticker, year, source_family, "completed", "failed", "failed")
            return CrawlOutcome(ticker=ticker, year=year, status="failed", reason="failed")

        candidates = discovery_result.candidates
        if not candidates:
            status = discovery_result.status if discovery_result.status else ("unmapped_source" if config is None else "no_candidate")
            reason = discovery_result.reason or status
            self.logger.info("ticker=%s year=%s stage=discovery reason=%s", ticker, year, status)
            self._write_state(ticker, year, source_family, "discovery", status, reason)
            self._write_state(ticker, year, source_family, "completed", status, reason)
            return CrawlOutcome(
                ticker=ticker,
                year=year,
                status=status,
                reason=reason,
                source_family=source_family,
                source_url=(
                    config.official_sources[0].url
                    if config and config.official_sources
                    else config.fallback_sources[0].url
                    if config and config.fallback_sources
                    else ""
                ),
                attempted_candidates=0,
                candidates_found=0,
            )
        self._write_state(ticker, year, source_family, "discovery", "completed", "candidates_found")

        split_candidates = self._split_report_candidates(candidates)
        if split_candidates:
            attempted_candidates = 0
            records: list[ReportRecord] = []
            for candidate in split_candidates:
                attempted_candidates += 1
                if not is_candidate_annual_report(candidate):
                    self.logger.info(
                        "ticker=%s year=%s stage=validation candidate=%s reason=filtered_candidate",
                        ticker,
                        year,
                        candidate.url,
                    )
                    continue
                self._write_state(
                    ticker,
                    year,
                    candidate.source_family or source_family,
                    "download",
                    "in_progress",
                    source_url=candidate.url,
                )
                record, reason = self._download_candidate(candidate)
                if record is None:
                    continue
                if reason != "duplicate":
                    self.metadata_writer.append(record)
                records.append(record)
            if len(records) == len(split_candidates):
                downloaded_files = ";".join(record.file_path for record in records)
                source_urls = ";".join(candidate.source_url for candidate in split_candidates)
                self.logger.info(
                    "ticker=%s year=%s stage=download reason=split_success files=%s",
                    ticker,
                    year,
                    downloaded_files,
                )
                self._write_state(
                    ticker,
                    year,
                    split_candidates[0].source_family or source_family,
                    "completed",
                    "downloaded",
                    "split_success",
                    source_url=source_urls,
                )
                return CrawlOutcome(
                    ticker=ticker,
                    year=year,
                    status="downloaded",
                    reason="split_success",
                    source_family=split_candidates[0].source_family or split_candidates[0].source_type,
                    source_url=source_urls,
                    attempted_candidates=attempted_candidates,
                    candidates_found=len(candidates),
                    downloaded_file=downloaded_files,
                    document_title=f"split annual report ({len(records)} files)",
                    http_status=records[0].http_status,
                )

        attempted_candidates = 0
        for candidate in candidates:
            attempted_candidates += 1
            if not is_candidate_annual_report(candidate):
                self.logger.info(
                    "ticker=%s year=%s stage=validation candidate=%s reason=filtered_candidate",
                    ticker,
                    year,
                    candidate.url,
                )
                continue
            self._write_state(
                ticker,
                year,
                candidate.source_family or source_family,
                "download",
                "in_progress",
                source_url=candidate.url,
            )
            record, reason = self._download_candidate(candidate)
            if record is None:
                continue
            if reason != "duplicate":
                self.metadata_writer.append(record)
            self.logger.info(
                "ticker=%s year=%s stage=download reason=success file=%s",
                ticker,
                year,
                record.file_path,
            )
            self._write_state(
                ticker,
                year,
                candidate.source_family or source_family,
                "completed",
                "downloaded",
                "success",
                source_url=candidate.source_url,
            )
            return CrawlOutcome(
                ticker=ticker,
                year=year,
                status="downloaded",
                reason="duplicate_success" if reason == "duplicate" else "success",
                source_family=candidate.source_family or candidate.source_type,
                source_url=candidate.source_url,
                attempted_candidates=attempted_candidates,
                candidates_found=len(candidates),
                downloaded_file=record.file_path,
                document_title=record.document_title,
                http_status=record.http_status,
            )

        self.logger.info("ticker=%s year=%s stage=download reason=no_candidate_succeeded", ticker, year)
        top_candidate = candidates[0]
        self._write_state(
            ticker,
            year,
            top_candidate.source_family or source_family,
            "completed",
            "no_candidate",
            "no_candidate_succeeded",
            source_url=top_candidate.source_url,
        )
        return CrawlOutcome(
            ticker=ticker,
            year=year,
            status="no_candidate",
            reason="no_candidate_succeeded",
            source_family=top_candidate.source_family or top_candidate.source_type,
            source_url=top_candidate.source_url,
            attempted_candidates=attempted_candidates,
            candidates_found=len(candidates),
        )

    def _download_candidate(self, candidate: LinkCandidate) -> tuple[ReportRecord | None, str]:
        if not self.http_client.can_fetch(candidate.url):
            self.logger.warning(
                "ticker=%s year=%s stage=download candidate=%s reason=robots_blocked",
                candidate.ticker,
                candidate.year,
                candidate.url,
            )
            return None, "robots_blocked"

        try:
            response = self.http_client.get(candidate.url, stream=True)
            http_status = response.status_code
            response.raise_for_status()
            content = response.content
        except Exception as exc:
            content = self._download_with_browser(candidate, exc)
            if content is None:
                self.logger.warning(
                    "ticker=%s year=%s stage=download candidate=%s reason=http_error detail=%s",
                    candidate.ticker,
                    candidate.year,
                    candidate.url,
                    exc,
                )
                return None, "http_error"
            http_status = 200
        if not content.startswith(b"%PDF"):
            archived_pdf = self._extract_pdf_from_archive(content)
            if archived_pdf is not None:
                content = archived_pdf
            elif candidate.candidate_kind == "direct_pdf":
                browser_content = self._download_with_browser(candidate, RuntimeError("non_pdf_response"))
                if browser_content is not None:
                    content = browser_content
                    archived_pdf = self._extract_pdf_from_archive(content)
                    if archived_pdf is not None:
                        content = archived_pdf
        if not content.startswith(b"%PDF"):
            reason = "landing_page_only" if candidate.candidate_kind != "direct_pdf" else "non_pdf"
            self.logger.info(
                "ticker=%s year=%s stage=download candidate=%s reason=%s",
                candidate.ticker,
                candidate.year,
                candidate.url,
                reason,
            )
            return None, reason

        looks_valid, detected_language = inspect_pdf_content(content)
        if not looks_valid and not has_strong_candidate_signal(candidate):
            self.logger.info(
                "ticker=%s year=%s stage=validation candidate=%s reason=weak_pdf",
                candidate.ticker,
                candidate.year,
                candidate.url,
            )
            return None, "weak_pdf"

        digest = sha256_bytes(content)
        if self.metadata_writer.exists(candidate.ticker, candidate.year, digest):
            existing = self.metadata_writer.get_existing_record(candidate.ticker, candidate.year, digest)
            self.logger.info(
                "ticker=%s year=%s stage=download candidate=%s reason=duplicate",
                candidate.ticker,
                candidate.year,
                candidate.url,
            )
            return existing, "duplicate"

        target_dir = DOWNLOADS_DIR / candidate.ticker / str(candidate.year)
        target_dir.mkdir(parents=True, exist_ok=True)
        sequence = self.metadata_writer.next_sequence_for_ticker_year(candidate.ticker, candidate.year)
        target_path = target_dir / f"{build_standard_report_filename(candidate.ticker, candidate.year, sequence)}.pdf"
        while target_path.exists():
            sequence += 1
            target_path = target_dir / f"{build_standard_report_filename(candidate.ticker, candidate.year, sequence)}.pdf"
        target_path.write_bytes(content)

        return ReportRecord(
            ticker=candidate.ticker,
            company_name=candidate.company_name,
            year=candidate.year,
            source_url=candidate.source_url,
            document_title=candidate.title,
            file_path=str(target_path),
            file_size=len(content),
            sha256=digest,
            download_status="downloaded",
            http_status=http_status,
            detected_language=detected_language,
            created_at=datetime.now(timezone.utc).isoformat(),
        ), "success"

    def _download_with_browser(self, candidate: LinkCandidate, exc: Exception) -> bytes | None:
        """Fallback to Playwright for direct downloads when requests fails."""

        if candidate.candidate_kind != "direct_pdf":
            return None
        if self.browser_client is None or not self.browser_client.is_available():
            return None
        try:
            result = self.browser_client.download_file_with_metadata(candidate.url)
        except Exception as browser_exc:
            self.logger.warning(
                "ticker=%s year=%s stage=download candidate=%s reason=browser_download_error detail=%s original=%s",
                candidate.ticker,
                candidate.year,
                candidate.url,
                browser_exc,
                exc,
            )
            return None
        self.logger.info(
            "ticker=%s year=%s stage=download candidate=%s reason=browser_downloaded final_url=%s",
            candidate.ticker,
            candidate.year,
            candidate.url,
            result.url,
        )
        return result.content

    def _extract_pdf_from_archive(self, content: bytes) -> bytes | None:
        """Extract the first PDF payload from a zip archive."""

        if not content.startswith(b"PK"):
            return None
        try:
            with ZipFile(BytesIO(content)) as archive:
                pdf_names = [
                    info.filename
                    for info in archive.infolist()
                    if not info.is_dir() and info.filename.lower().endswith(".pdf")
                ]
                if not pdf_names:
                    return None
                pdf_names.sort(key=lambda name: (0 if "annual" in name.lower() else 1, len(name)))
                return archive.read(pdf_names[0])
        except Exception:
            return None

    def _split_report_candidates(self, candidates: list[LinkCandidate]) -> list[LinkCandidate]:
        """Return ordered split annual-report candidates when a report is published in parts."""

        keyed: dict[int, LinkCandidate] = {}
        for candidate in candidates:
            if candidate.candidate_kind != "direct_pdf":
                continue
            part = self._split_part_number(candidate)
            if part is None:
                continue
            if part not in keyed or candidate.score > keyed[part].score:
                keyed[part] = candidate
        if len(keyed) < 2:
            return []
        return [keyed[part] for part in sorted(keyed)]

    def _split_part_number(self, candidate: LinkCandidate) -> int | None:
        """Infer a split report part number from configured labels or URLs."""

        text = f"{candidate.title} {candidate.url}".lower()
        part_markers = {
            1: (" part 1", "part-1", "_p1", "-p1", " p1.", " p1 "),
            2: (" part 2", "part-2", "_p2", "-p2", " p2.", " p2 "),
            3: (" part 3", "part-3", "_p3", "-p3", " p3.", " p3 "),
        }
        for part, markers in part_markers.items():
            if any(marker in text for marker in markers):
                return part
        return None

    def _write_state(
        self,
        ticker: str,
        year: int,
        source_family: str,
        stage: str,
        status: str,
        reason: str = "",
        source_url: str = "",
    ) -> None:
        """Persist one resume checkpoint."""

        self.run_state_writer.append(
            RunStateRecord(
                ticker=ticker,
                year=year,
                source_family=source_family,
                stage=stage,
                status=status,
                reason=reason,
                source_url=source_url,
                updated_at=datetime.now(timezone.utc).isoformat(),
            )
        )
