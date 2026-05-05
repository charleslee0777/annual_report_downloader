"""CLI entrypoint for the annual report crawler."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from annual_report_crawler.audit import generate_audit_reports
from annual_report_crawler.batching import build_year_sequence, select_ticker_batch
from annual_report_crawler.browser import PlaywrightBrowserClient
from annual_report_crawler.config import (
    BATCHES_DIR,
    DEFAULT_AUDIT_BROKEN_SOURCES_FILE,
    DEFAULT_AUDIT_COVERAGE_ALERTS_FILE,
    DEFAULT_AUDIT_DUPLICATES_FILE,
    DEFAULT_AUDIT_REGISTRY_DRIFT_FILE,
    DEFAULT_AUDIT_REGISTRY_HEALTH_FILE,
    DEFAULT_AUDIT_SPLIT_REPORTS_FILE,
    DEFAULT_AUDIT_STALE_SOURCES_FILE,
    DEFAULT_AUDIT_SUMMARY_FILE,
    DEFAULT_BATCH_HEALTH_FILE,
    DEFAULT_BATCH_HEALTH_SUMMARY_FILE,
    DEFAULT_BATCH_MANIFEST_FILE,
    DEFAULT_COVERAGE_BY_SOURCE_FAMILY_FILE,
    DEFAULT_COVERAGE_BY_SOURCE_TYPE_FILE,
    DEFAULT_COVERAGE_BY_YEAR_FILE,
    DEFAULT_CRAWL_RESULTS_FILE,
    DEFAULT_COVERAGE_SUMMARY_FILE,
    DEFAULT_EXECUTION_MANIFEST_FILE,
    DEFAULT_EXECUTION_SUMMARY_FILE,
    DEFAULT_MASTER_TICKER_FILE,
    DEFAULT_METADATA_FILE,
    DEFAULT_NOT_APPLICABLE_BY_YEAR_FILE,
    DEFAULT_RESTART_MANIFEST_FILE,
    DEFAULT_RUN_PLAN_FILE,
    DEFAULT_RUN_PLAN_SUMMARY_FILE,
    DEFAULT_RUN_STATE_FILE,
    DEFAULT_TICKERS_FILE,
    DEFAULT_TICKERS_MASTER_FILE,
    DEFAULT_UNRESOLVED_BY_YEAR_FILE,
    LOGS_DIR,
    CrawlSettings,
    ensure_data_directories,
)
from annual_report_crawler.crawler import AnnualReportCrawler
from annual_report_crawler.discovery import ReportDiscovery
from annual_report_crawler.http import PoliteHttpClient
from annual_report_crawler.logging_utils import configure_logging
from annual_report_crawler.metadata import (
    CrawlResultWriter,
    MetadataWriter,
    RunStateWriter,
    normalize_report_file_names,
)
from annual_report_crawler.orchestration import (
    write_execution_manifest,
    write_restart_and_batch_health_outputs,
    write_run_plan_outputs,
)
from annual_report_crawler.reporting import build_master_ticker_dataset, generate_coverage_reports
from annual_report_crawler.source_registry import iter_company_source_configs, reload_source_registry
from annual_report_crawler.universe import (
    load_ticker_universe_from_csv,
    load_tickers_from_txt,
    write_ticker_batch_files,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""

    parser = argparse.ArgumentParser(description="Download annual reports by ticker and year.")
    parser.add_argument("--tickers-file", default=str(DEFAULT_TICKERS_FILE))
    parser.add_argument("--tickers-master-file", default="")
    parser.add_argument("--master-priority-group", default="")
    parser.add_argument("--master-registry-status", default="")
    parser.add_argument("--generate-batch-files", action="store_true")
    parser.add_argument("--batch-output-dir", default=str(BATCHES_DIR))
    parser.add_argument("--batch-file-size", type=int, default=25)
    parser.add_argument("--exchange-challenge-policy", choices=("strict",), default="strict")
    parser.add_argument("--start-year", type=int, default=2019)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument("--headless", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--max-workers", type=int, default=4)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--year-order", choices=("newest", "oldest"), default="newest")
    parser.add_argument("--batch-size", type=int, default=0)
    parser.add_argument("--batch-index", type=int, default=1)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--max-retries-per-ticker-year", type=int, default=2)
    parser.add_argument("--stall-hours", type=int, default=24)
    parser.add_argument("--reload-registry", action="store_true")
    args = parser.parse_args(argv)
    if args.start_year > args.end_year:
        parser.error("--start-year must be less than or equal to --end-year")
    if args.batch_file_size <= 0:
        parser.error("--batch-file-size must be greater than zero")
    return args


def load_tickers(tickers_file: str) -> list[str]:
    """Load tickers from a text file."""

    return load_tickers_from_txt(Path(tickers_file))


def main() -> None:
    """CLI bootstrap."""

    args = parse_args()
    settings = CrawlSettings(
        tickers_file=Path(args.tickers_file),
        start_year=args.start_year,
        end_year=args.end_year,
        max_workers=args.max_workers,
        headless=args.headless,
        resume=args.resume,
    )
    ensure_data_directories()
    if args.reload_registry:
        reload_source_registry()

    log_file = LOGS_DIR / f"crawl_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    logger = configure_logging(log_file)
    master_rows: list[dict[str, str]] = []
    if args.tickers_master_file:
        universe = load_ticker_universe_from_csv(
            Path(args.tickers_master_file),
            priority_group=args.master_priority_group,
            registry_status=args.master_registry_status,
        )
        tickers = universe.tickers
        master_rows = universe.rows
    else:
        tickers = load_tickers(str(settings.tickers_file))
    configs = iter_company_source_configs()
    years = build_year_sequence(settings.start_year, settings.end_year, args.year_order)
    all_tickers = tickers[:]
    tickers, batch_index, total_batches = select_ticker_batch(all_tickers, args.batch_size, args.batch_index)
    if args.generate_batch_files:
        generated_batches = write_ticker_batch_files(
            all_tickers,
            Path(args.batch_output_dir),
            batch_size=args.batch_file_size,
        )
    else:
        generated_batches = []
    build_master_ticker_dataset(all_tickers, configs, DEFAULT_MASTER_TICKER_FILE, master_rows=master_rows)
    write_run_plan_outputs(
        tickers=all_tickers,
        years=years,
        batch_size=args.batch_size or len(all_tickers),
        selected_batch_index=batch_index,
        run_plan_path=DEFAULT_RUN_PLAN_FILE,
        batch_manifest_path=DEFAULT_BATCH_MANIFEST_FILE,
        run_plan_summary_path=DEFAULT_RUN_PLAN_SUMMARY_FILE,
    )

    http_client = PoliteHttpClient(
        timeout_seconds=settings.timeout_seconds,
        min_delay_seconds=settings.min_request_delay_seconds,
    )
    browser_client = PlaywrightBrowserClient(headless=settings.headless)
    discovery = ReportDiscovery(
        http_client=http_client,
        logger=logger,
        headless=settings.headless,
        max_discovery_depth=settings.max_discovery_depth,
        browser_client=browser_client,
    )
    metadata_writer = MetadataWriter(DEFAULT_METADATA_FILE)
    crawl_result_writer = CrawlResultWriter(DEFAULT_CRAWL_RESULTS_FILE)
    run_state_writer = RunStateWriter(DEFAULT_RUN_STATE_FILE)
    rename_map = normalize_report_file_names(DEFAULT_METADATA_FILE, DEFAULT_CRAWL_RESULTS_FILE)
    crawler = AnnualReportCrawler(
        discovery=discovery,
        metadata_writer=metadata_writer,
        crawl_result_writer=crawl_result_writer,
        run_state_writer=run_state_writer,
        logger=logger,
        http_client=http_client,
        browser_client=browser_client,
    )
    logger.info(
        "stage=bootstrap headless=%s playwright_status=%s year_order=%s batch=%s/%s batch_size=%s exchange_challenge_policy=%s",
        settings.headless,
        "available" if browser_client.is_available() else "not_installed",
        args.year_order,
        batch_index,
        total_batches,
        args.batch_size or len(tickers),
        args.exchange_challenge_policy,
    )
    if generated_batches:
        logger.info("stage=bootstrap generated_batch_files=%s output_dir=%s", len(generated_batches), args.batch_output_dir)
    if rename_map:
        logger.info("stage=bootstrap normalized_report_filenames=%s", len(rename_map))
    if not args.report_only and not args.audit_only:
        crawler.crawl(
            tickers=tickers,
            years=years,
            max_workers=settings.max_workers,
            resume=settings.resume,
            retry_failed=args.retry_failed,
            max_retries_per_ticker_year=args.max_retries_per_ticker_year,
        )
    generate_coverage_reports(
        master_ticker_path=DEFAULT_MASTER_TICKER_FILE,
        reports_path=DEFAULT_METADATA_FILE,
        crawl_results_path=DEFAULT_CRAWL_RESULTS_FILE,
        coverage_by_year_path=DEFAULT_COVERAGE_BY_YEAR_FILE,
        coverage_by_source_family_path=DEFAULT_COVERAGE_BY_SOURCE_FAMILY_FILE,
        coverage_by_source_type_path=DEFAULT_COVERAGE_BY_SOURCE_TYPE_FILE,
        unresolved_by_year_path=DEFAULT_UNRESOLVED_BY_YEAR_FILE,
        not_applicable_by_year_path=DEFAULT_NOT_APPLICABLE_BY_YEAR_FILE,
        coverage_summary_path=DEFAULT_COVERAGE_SUMMARY_FILE,
        start_year=settings.start_year,
        end_year=settings.end_year,
    )
    generate_audit_reports(
        master_ticker_path=DEFAULT_MASTER_TICKER_FILE,
        reports_path=DEFAULT_METADATA_FILE,
        crawl_results_path=DEFAULT_CRAWL_RESULTS_FILE,
        configs=configs,
        duplicates_path=DEFAULT_AUDIT_DUPLICATES_FILE,
        split_reports_path=DEFAULT_AUDIT_SPLIT_REPORTS_FILE,
        registry_health_path=DEFAULT_AUDIT_REGISTRY_HEALTH_FILE,
        broken_sources_path=DEFAULT_AUDIT_BROKEN_SOURCES_FILE,
        stale_sources_path=DEFAULT_AUDIT_STALE_SOURCES_FILE,
        registry_drift_path=DEFAULT_AUDIT_REGISTRY_DRIFT_FILE,
        coverage_alerts_path=DEFAULT_AUDIT_COVERAGE_ALERTS_FILE,
        audit_summary_path=DEFAULT_AUDIT_SUMMARY_FILE,
        start_year=settings.start_year,
        end_year=settings.end_year,
    )
    write_execution_manifest(
        run_plan_path=DEFAULT_RUN_PLAN_FILE,
        run_state_path=DEFAULT_RUN_STATE_FILE,
        reports_path=DEFAULT_METADATA_FILE,
        output_path=DEFAULT_EXECUTION_MANIFEST_FILE,
        summary_path=DEFAULT_EXECUTION_SUMMARY_FILE,
    )
    write_restart_and_batch_health_outputs(
        run_plan_path=DEFAULT_RUN_PLAN_FILE,
        run_state_path=DEFAULT_RUN_STATE_FILE,
        reports_path=DEFAULT_METADATA_FILE,
        restart_manifest_path=DEFAULT_RESTART_MANIFEST_FILE,
        batch_health_path=DEFAULT_BATCH_HEALTH_FILE,
        summary_path=DEFAULT_BATCH_HEALTH_SUMMARY_FILE,
        max_retries_per_ticker_year=args.max_retries_per_ticker_year,
        stall_hours=args.stall_hours,
    )


if __name__ == "__main__":
    main()
