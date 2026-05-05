import logging
from pathlib import Path

import pandas as pd

from annual_report_crawler.crawler import AnnualReportCrawler
from annual_report_crawler.metadata import CrawlResultWriter, MetadataWriter, RunStateWriter
from annual_report_crawler.models import CrawlOutcome, DiscoveryResult, LinkCandidate, ReportRecord, RunStateRecord
from annual_report_crawler.utils.files import sha256_bytes


class FakeDiscovery:
    def __init__(
        self,
        candidates: list[LinkCandidate],
        *,
        status: str | None = None,
        reason: str = "",
    ) -> None:
        self._candidates = candidates
        self._status = status if status is not None else ("ok" if candidates else "no_candidate")
        self._reason = reason

    def discover(self, ticker: str, year: int) -> DiscoveryResult:
        return DiscoveryResult(candidates=self._candidates, status=self._status, reason=self._reason)


class FakeResponse:
    def __init__(self, content: bytes, status_code: int = 200) -> None:
        self.content = content
        self.status_code = status_code

    def raise_for_status(self) -> None:
        return None


class FakeHttpClient:
    def can_fetch(self, url: str) -> bool:
        return True

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        return FakeResponse(b"%PDF-1.4 fake")


class FakeHttpClientByUrl:
    def __init__(self, content_by_url: dict[str, bytes]) -> None:
        self.content_by_url = content_by_url

    def can_fetch(self, url: str) -> bool:
        return True

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        return FakeResponse(self.content_by_url[url])


def test_crawler_resume_skips_existing_metadata(tmp_path: Path) -> None:
    metadata_path = tmp_path / "reports.csv"
    writer = MetadataWriter(metadata_path)
    writer.append(
        ReportRecord(
            ticker="ABC",
            company_name="ABC JSC",
            year=2024,
            source_url="https://example.com/report",
            document_title="Annual Report 2024",
            file_path="data/downloads/ABC/2024/report.pdf",
            file_size=10,
            sha256="existing",
            download_status="downloaded",
            http_status=200,
            detected_language="en",
            created_at="2026-04-21T00:00:00+00:00",
        )
    )

    crawler = AnnualReportCrawler(
        discovery=FakeDiscovery([]),  # type: ignore[arg-type]
        metadata_writer=writer,
        crawl_result_writer=CrawlResultWriter(tmp_path / "crawl_results.csv"),
        run_state_writer=RunStateWriter(tmp_path / "run_state.csv"),
        logger=logging.getLogger("test_crawler_resume"),
        http_client=FakeHttpClient(),  # type: ignore[arg-type]
    )

    outcome = crawler._crawl_ticker_year("ABC", 2024, resume=True)
    assert outcome.status == "resumed"


def test_crawler_resume_skips_existing_run_state_checkpoint(tmp_path: Path) -> None:
    writer = MetadataWriter(tmp_path / "reports.csv")
    run_state_writer = RunStateWriter(tmp_path / "run_state.csv")
    run_state_writer.append(
        RunStateRecord(
            ticker="ABC",
            year=2024,
            source_family="",
            stage="completed",
            status="no_candidate",
            reason="no_candidate_succeeded",
            updated_at="2026-04-22T00:00:00+00:00",
        )
    )

    crawler = AnnualReportCrawler(
        discovery=FakeDiscovery([]),  # type: ignore[arg-type]
        metadata_writer=writer,
        crawl_result_writer=CrawlResultWriter(tmp_path / "crawl_results.csv"),
        run_state_writer=run_state_writer,
        logger=logging.getLogger("test_crawler_resume_state"),
        http_client=FakeHttpClient(),  # type: ignore[arg-type]
    )

    outcome = crawler._crawl_ticker_year("ABC", 2024, resume=True)
    assert outcome.status == "resumed"
    assert outcome.reason == "resume_state_skip"


def test_crawler_retry_failed_respects_retry_limit(tmp_path: Path) -> None:
    writer = MetadataWriter(tmp_path / "reports.csv")
    run_state_writer = RunStateWriter(tmp_path / "run_state.csv")
    run_state_writer.append(
        RunStateRecord(
            ticker="ABC",
            year=2024,
            source_family="",
            stage="completed",
            status="no_candidate",
            reason="no_candidate_succeeded",
            updated_at="2026-04-21T00:00:00+00:00",
        )
    )
    run_state_writer.append(
        RunStateRecord(
            ticker="ABC",
            year=2024,
            source_family="fallback",
            stage="completed",
            status="failed",
            reason="http_error",
            updated_at="2026-04-22T00:00:00+00:00",
        )
    )

    crawler = AnnualReportCrawler(
        discovery=FakeDiscovery([]),  # type: ignore[arg-type]
        metadata_writer=writer,
        crawl_result_writer=CrawlResultWriter(tmp_path / "crawl_results.csv"),
        run_state_writer=run_state_writer,
        logger=logging.getLogger("test_crawler_retry_limit"),
        http_client=FakeHttpClient(),  # type: ignore[arg-type]
    )

    outcome = crawler._crawl_ticker_year(
        "ABC",
        2024,
        resume=True,
        retry_failed=True,
        max_retries_per_ticker_year=2,
    )
    assert outcome.status == "skipped"
    assert outcome.reason == "retry_limit_skip"


def test_metadata_writer_is_thread_safe(tmp_path: Path) -> None:
    metadata_path = tmp_path / "reports.csv"
    writer = MetadataWriter(metadata_path)
    record = ReportRecord(
        ticker="ABC",
        company_name="ABC JSC",
        year=2024,
        source_url="https://example.com/report",
        document_title="Annual Report 2024",
        file_path="data/downloads/ABC/2024/report.pdf",
        file_size=10,
        sha256="same-hash",
        download_status="downloaded",
        http_status=200,
        detected_language="en",
        created_at="2026-04-21T00:00:00+00:00",
    )

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(lambda _: writer.append(record), range(12)))

    frame = pd.read_csv(metadata_path)
    assert len(frame) == 1


def test_crawl_result_writer_replaces_same_ticker_year(tmp_path: Path) -> None:
    path = tmp_path / "crawl_results.csv"
    writer = CrawlResultWriter(path)

    writer.append(CrawlOutcome(ticker="ABC", year=2024, status="no_candidate", reason="no_candidate"))
    writer.append(CrawlOutcome(ticker="ABC", year=2024, status="downloaded", reason="success"))

    frame = pd.read_csv(path)
    assert len(frame) == 1
    assert frame.loc[0, "status"] == "downloaded"


def test_crawler_resume_handles_large_batch_mixed_states(tmp_path: Path) -> None:
    metadata_writer = MetadataWriter(tmp_path / "reports.csv")
    metadata_writer.append(
        ReportRecord(
            ticker="AAA",
            company_name="AAA JSC",
            year=2024,
            source_url="https://example.com/a.pdf",
            document_title="AAA Annual Report 2024",
            file_path="data/downloads/AAA/2024/AAA_2024.pdf",
            file_size=10,
            sha256="aaa-2024",
            download_status="downloaded",
            http_status=200,
            detected_language="en",
            created_at="2026-04-21T00:00:00+00:00",
        )
    )
    run_state_writer = RunStateWriter(tmp_path / "run_state.csv")
    run_state_writer.append(
        RunStateRecord(
            ticker="BBB",
            year=2024,
            source_family="",
            stage="completed",
            status="no_candidate",
            reason="no_candidate_succeeded",
            updated_at="2026-04-22T00:00:00+00:00",
        )
    )
    crawl_result_writer = CrawlResultWriter(tmp_path / "crawl_results.csv")

    crawler = AnnualReportCrawler(
        discovery=FakeDiscovery([]),  # type: ignore[arg-type]
        metadata_writer=metadata_writer,
        crawl_result_writer=crawl_result_writer,
        run_state_writer=run_state_writer,
        logger=logging.getLogger("test_crawler_large_batch_resume"),
        http_client=FakeHttpClient(),  # type: ignore[arg-type]
    )

    crawler.crawl(
        tickers=["AAA", "BBB", "CCC", "DDD"],
        years=[2024, 2023],
        max_workers=2,
        resume=True,
    )

    frame = pd.read_csv(tmp_path / "crawl_results.csv")
    assert len(frame) == 8
    assert frame.loc[(frame["ticker"] == "AAA") & (frame["year"] == 2024), "status"].iloc[0] == "resumed"
    assert frame.loc[(frame["ticker"] == "BBB") & (frame["year"] == 2024), "reason"].iloc[0] == "resume_state_skip"
    assert frame.loc[(frame["ticker"] == "CCC") & (frame["year"] == 2024), "status"].iloc[0] == "no_candidate"
    assert frame.loc[(frame["ticker"] == "DDD") & (frame["year"] == 2023), "status"].iloc[0] == "no_candidate"


def test_crawler_marks_no_year_aligned_source_as_skipped(tmp_path: Path) -> None:
    crawler = AnnualReportCrawler(
        discovery=FakeDiscovery([], status="skipped", reason="no_year_aligned_source"),  # type: ignore[arg-type]
        metadata_writer=MetadataWriter(tmp_path / "reports.csv"),
        crawl_result_writer=CrawlResultWriter(tmp_path / "crawl_results.csv"),
        run_state_writer=RunStateWriter(tmp_path / "run_state.csv"),
        logger=logging.getLogger("test_crawler_year_gap"),
        http_client=FakeHttpClient(),  # type: ignore[arg-type]
    )

    outcome = crawler._crawl_ticker_year("ABC", 2021)

    assert outcome.status == "skipped"
    assert outcome.reason == "no_year_aligned_source"


def test_crawler_treats_duplicate_download_as_success(tmp_path: Path) -> None:
    content = b"%PDF-1.4 fake"
    digest = sha256_bytes(content)
    metadata_writer = MetadataWriter(tmp_path / "reports.csv")
    metadata_writer.append(
        ReportRecord(
            ticker="ABC",
            company_name="ABC JSC",
            year=2024,
            source_url="https://example.com/a.pdf",
            document_title="Annual Report 2024",
            file_path="data/downloads/ABC/2024/ABC_2024.pdf",
            file_size=len(content),
            sha256=digest,
            download_status="downloaded",
            http_status=200,
            detected_language="en",
            created_at="2026-04-21T00:00:00+00:00",
        )
    )
    candidate = LinkCandidate(
        ticker="ABC",
        year=2024,
        url="https://example.com/a.pdf",
        title="Annual Report 2024",
        source_url="https://example.com/a.pdf",
        candidate_kind="direct_pdf",
        source_family="static_pdf_cdn",
    )
    crawler = AnnualReportCrawler(
        discovery=FakeDiscovery([candidate]),  # type: ignore[arg-type]
        metadata_writer=metadata_writer,
        crawl_result_writer=CrawlResultWriter(tmp_path / "crawl_results.csv"),
        run_state_writer=RunStateWriter(tmp_path / "run_state.csv"),
        logger=logging.getLogger("test_crawler_duplicate_success"),
        http_client=FakeHttpClient(),  # type: ignore[arg-type]
    )

    outcome = crawler._crawl_ticker_year("ABC", 2024)

    frame = pd.read_csv(tmp_path / "reports.csv")
    assert outcome.status == "downloaded"
    assert outcome.reason == "duplicate_success"
    assert len(frame) == 1


def test_crawler_downloads_split_annual_report_parts(tmp_path: Path) -> None:
    part_1 = LinkCandidate(
        ticker="ABC",
        year=2024,
        url="https://example.com/abc-bctn-2024-p1.pdf",
        title="ABC annual report 2024 part 1",
        source_url="https://example.com/abc-bctn-2024-p1.pdf",
        candidate_kind="direct_pdf",
        source_family="credible_public_fallback",
    )
    part_2 = LinkCandidate(
        ticker="ABC",
        year=2024,
        url="https://example.com/abc-bctn-2024-p2.pdf",
        title="ABC annual report 2024 part 2",
        source_url="https://example.com/abc-bctn-2024-p2.pdf",
        candidate_kind="direct_pdf",
        source_family="credible_public_fallback",
    )
    crawler = AnnualReportCrawler(
        discovery=FakeDiscovery([part_2, part_1]),  # type: ignore[arg-type]
        metadata_writer=MetadataWriter(tmp_path / "reports.csv"),
        crawl_result_writer=CrawlResultWriter(tmp_path / "crawl_results.csv"),
        run_state_writer=RunStateWriter(tmp_path / "run_state.csv"),
        logger=logging.getLogger("test_crawler_split_report"),
        http_client=FakeHttpClientByUrl(
            {
                part_1.url: b"%PDF-1.4 split part 1",
                part_2.url: b"%PDF-1.4 split part 2",
            }
        ),  # type: ignore[arg-type]
    )

    outcome = crawler._crawl_ticker_year("ABC", 2024)

    frame = pd.read_csv(tmp_path / "reports.csv")
    assert outcome.status == "downloaded"
    assert outcome.reason == "split_success"
    assert len(frame) == 2
    assert frame["document_title"].tolist() == ["ABC annual report 2024 part 1", "ABC annual report 2024 part 2"]
