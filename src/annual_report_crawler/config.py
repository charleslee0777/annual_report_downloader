"""Project configuration helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
DOWNLOADS_DIR = DATA_DIR / "downloads"
METADATA_DIR = DATA_DIR / "metadata"
LOGS_DIR = DATA_DIR / "logs"
BATCHES_DIR = DATA_DIR / "batches"
DEFAULT_TICKERS_FILE = DATA_DIR / "tickers.txt"
DEFAULT_TICKERS_MASTER_FILE = DATA_DIR / "tickers_master.csv"
DEFAULT_METADATA_FILE = METADATA_DIR / "reports.csv"
DEFAULT_CRAWL_RESULTS_FILE = METADATA_DIR / "crawl_results.csv"
DEFAULT_MASTER_TICKER_FILE = METADATA_DIR / "master_tickers.csv"
DEFAULT_RUN_STATE_FILE = METADATA_DIR / "run_state.csv"
DEFAULT_COVERAGE_BY_YEAR_FILE = METADATA_DIR / "coverage_by_year.csv"
DEFAULT_COVERAGE_BY_SOURCE_FAMILY_FILE = METADATA_DIR / "coverage_by_source_family.csv"
DEFAULT_COVERAGE_BY_SOURCE_TYPE_FILE = METADATA_DIR / "coverage_by_source_type.csv"
DEFAULT_UNRESOLVED_BY_YEAR_FILE = METADATA_DIR / "unresolved_by_year.csv"
DEFAULT_NOT_APPLICABLE_BY_YEAR_FILE = METADATA_DIR / "not_applicable_by_year.csv"
DEFAULT_COVERAGE_SUMMARY_FILE = METADATA_DIR / "coverage_summary.md"
DEFAULT_AUDIT_DUPLICATES_FILE = METADATA_DIR / "audit_duplicates.csv"
DEFAULT_AUDIT_SPLIT_REPORTS_FILE = METADATA_DIR / "audit_split_reports.csv"
DEFAULT_AUDIT_REGISTRY_HEALTH_FILE = METADATA_DIR / "audit_registry_health.csv"
DEFAULT_AUDIT_BROKEN_SOURCES_FILE = METADATA_DIR / "audit_broken_sources.csv"
DEFAULT_AUDIT_STALE_SOURCES_FILE = METADATA_DIR / "audit_stale_sources.csv"
DEFAULT_AUDIT_REGISTRY_DRIFT_FILE = METADATA_DIR / "audit_registry_drift.csv"
DEFAULT_AUDIT_COVERAGE_ALERTS_FILE = METADATA_DIR / "audit_coverage_alerts.csv"
DEFAULT_AUDIT_SUMMARY_FILE = METADATA_DIR / "audit_summary.md"
DEFAULT_RUN_PLAN_FILE = METADATA_DIR / "run_plan.csv"
DEFAULT_BATCH_MANIFEST_FILE = METADATA_DIR / "batch_manifest.csv"
DEFAULT_RUN_PLAN_SUMMARY_FILE = METADATA_DIR / "run_plan_summary.md"
DEFAULT_EXECUTION_MANIFEST_FILE = METADATA_DIR / "execution_manifest.csv"
DEFAULT_EXECUTION_SUMMARY_FILE = METADATA_DIR / "execution_summary.md"
DEFAULT_BATCH_HEALTH_FILE = METADATA_DIR / "batch_health.csv"
DEFAULT_BATCH_HEALTH_SUMMARY_FILE = METADATA_DIR / "batch_health_summary.md"
DEFAULT_RESTART_MANIFEST_FILE = METADATA_DIR / "restart_manifest.csv"


@dataclass(slots=True)
class CrawlSettings:
    """Runtime settings for the crawler."""

    tickers_file: Path = DEFAULT_TICKERS_FILE
    start_year: int = 2019
    end_year: int = 2026
    max_workers: int = 4
    headless: bool = True
    resume: bool = False
    timeout_seconds: int = 20
    min_request_delay_seconds: float = 1.0
    max_discovery_depth: int = 2


def ensure_data_directories() -> None:
    """Create the expected data directories if they do not exist."""

    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    BATCHES_DIR.mkdir(parents=True, exist_ok=True)
