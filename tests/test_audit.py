from pathlib import Path

import pandas as pd

from annual_report_crawler.audit import generate_audit_reports
from annual_report_crawler.models import CompanySourceConfig, SourceDefinition


def test_generate_audit_reports_detects_duplicates_and_split_reports(tmp_path: Path) -> None:
    master = tmp_path / "master.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    duplicates = tmp_path / "audit_duplicates.csv"
    split_reports = tmp_path / "audit_split_reports.csv"
    registry_health = tmp_path / "audit_registry_health.csv"
    broken_sources = tmp_path / "audit_broken_sources.csv"
    stale_sources = tmp_path / "audit_stale_sources.csv"
    registry_drift = tmp_path / "audit_registry_drift.csv"
    coverage_alerts = tmp_path / "audit_coverage_alerts.csv"
    summary = tmp_path / "audit_summary.md"

    pd.DataFrame(
        [
            {"ticker": "AAA"},
            {"ticker": "BBB"},
        ]
    ).to_csv(master, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "sha256": "same", "file_path": "a1.pdf"},
            {"ticker": "AAA", "year": 2024, "sha256": "different", "file_path": "a2.pdf"},
            {"ticker": "CCC", "year": 2024, "sha256": "same", "file_path": "c1.pdf"},
        ]
    ).to_csv(reports, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "status": "downloaded", "reason": "success", "source_family": "bank_ir", "source_url": "https://example.com/a"},
            {"ticker": "BBB", "year": 2024, "status": "no_candidate", "reason": "no_candidate", "source_family": "bank_ir", "source_url": "https://example.com/b"},
        ]
    ).to_csv(crawl_results, index=False)

    configs = (
        CompanySourceConfig(
            ticker="AAA",
            registry_status="verified",
            preferred_source_family="bank_ir",
            official_sources=(SourceDefinition(url="https://example.com/a", source_type="official_ir", label="A"),),
            known_domains=("example.com",),
        ),
        CompanySourceConfig(
            ticker="BBB",
            registry_status="verified",
            preferred_source_family="bank_ir",
            official_sources=(SourceDefinition(url="https://example.com/b", source_type="official_ir", label="B"),),
            known_domains=("example.com",),
        ),
    )

    generate_audit_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        configs=configs,
        duplicates_path=duplicates,
        split_reports_path=split_reports,
        registry_health_path=registry_health,
        broken_sources_path=broken_sources,
        stale_sources_path=stale_sources,
        registry_drift_path=registry_drift,
        coverage_alerts_path=coverage_alerts,
        audit_summary_path=summary,
    )

    duplicates_frame = pd.read_csv(duplicates)
    split_frame = pd.read_csv(split_reports)
    broken_frame = pd.read_csv(broken_sources)
    stale_frame = pd.read_csv(stale_sources)
    drift_frame = pd.read_csv(registry_drift)

    assert len(duplicates_frame) == 2
    assert split_frame.loc[0, "ticker"] == "AAA"
    assert broken_frame.loc[0, "ticker"] == "BBB"
    assert stale_frame.loc[0, "ticker"] == "BBB"
    assert drift_frame.empty
    assert summary.exists()


def test_generate_audit_reports_flags_drift_and_coverage_regression(tmp_path: Path) -> None:
    master = tmp_path / "master.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    duplicates = tmp_path / "audit_duplicates.csv"
    split_reports = tmp_path / "audit_split_reports.csv"
    registry_health = tmp_path / "audit_registry_health.csv"
    broken_sources = tmp_path / "audit_broken_sources.csv"
    stale_sources = tmp_path / "audit_stale_sources.csv"
    registry_drift = tmp_path / "audit_registry_drift.csv"
    coverage_alerts = tmp_path / "audit_coverage_alerts.csv"
    summary = tmp_path / "audit_summary.md"

    pd.DataFrame(
        [
            {"ticker": "AAA", "in_default_batch": True},
            {"ticker": "BBB", "in_default_batch": True},
        ]
    ).to_csv(master, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2022, "sha256": "a", "file_path": "a.pdf"},
            {"ticker": "AAA", "year": 2024, "sha256": "b", "file_path": "b.pdf"},
        ]
    ).to_csv(reports, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2022, "status": "downloaded", "reason": "success", "source_family": "bank_ir", "source_url": "https://example.com/a"},
            {"ticker": "AAA", "year": 2023, "status": "no_candidate", "reason": "no_candidate", "source_family": "bank_ir", "source_url": "https://example.com/a"},
            {"ticker": "AAA", "year": 2024, "status": "downloaded", "reason": "success", "source_family": "bank_ir", "source_url": "https://example.com/a"},
            {"ticker": "BBB", "year": 2024, "status": "no_candidate", "reason": "robots_blocked", "source_family": "bank_ir", "source_url": "https://example.com/b"},
        ]
    ).to_csv(crawl_results, index=False)

    configs = (
        CompanySourceConfig(
            ticker="AAA",
            registry_status="verified",
            preferred_source_family="bank_ir",
            official_sources=(SourceDefinition(url="https://example.com/a", source_type="official_ir", label="A"),),
            known_domains=("example.com",),
        ),
    )

    generate_audit_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        configs=configs,
        duplicates_path=duplicates,
        split_reports_path=split_reports,
        registry_health_path=registry_health,
        broken_sources_path=broken_sources,
        stale_sources_path=stale_sources,
        registry_drift_path=registry_drift,
        coverage_alerts_path=coverage_alerts,
        audit_summary_path=summary,
    )

    drift_frame = pd.read_csv(registry_drift)
    coverage_frame = pd.read_csv(coverage_alerts)

    assert "missing_registry_entry" in set(drift_frame["drift_rule"])
    assert "interior_coverage_gap" in set(coverage_frame["alert_type"])


def test_generate_audit_reports_handles_empty_existing_csv_files(tmp_path: Path) -> None:
    master = tmp_path / "master.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    duplicates = tmp_path / "audit_duplicates.csv"
    split_reports = tmp_path / "audit_split_reports.csv"
    registry_health = tmp_path / "audit_registry_health.csv"
    broken_sources = tmp_path / "audit_broken_sources.csv"
    stale_sources = tmp_path / "audit_stale_sources.csv"
    registry_drift = tmp_path / "audit_registry_drift.csv"
    coverage_alerts = tmp_path / "audit_coverage_alerts.csv"
    summary = tmp_path / "audit_summary.md"

    pd.DataFrame([{"ticker": "AAA", "in_default_batch": True}]).to_csv(master, index=False)
    reports.write_text("", encoding="utf-8")
    crawl_results.write_text("", encoding="utf-8")

    generate_audit_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        configs=(),
        duplicates_path=duplicates,
        split_reports_path=split_reports,
        registry_health_path=registry_health,
        broken_sources_path=broken_sources,
        stale_sources_path=stale_sources,
        registry_drift_path=registry_drift,
        coverage_alerts_path=coverage_alerts,
        audit_summary_path=summary,
    )

    assert duplicates.exists()
    assert split_reports.exists()
    assert registry_health.exists()
    assert broken_sources.exists()
    assert stale_sources.exists()
    assert registry_drift.exists()
    assert coverage_alerts.exists()
    assert summary.exists()


def test_generate_audit_reports_excludes_year_gap_rows_from_broken_sources(tmp_path: Path) -> None:
    master = tmp_path / "master.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    duplicates = tmp_path / "audit_duplicates.csv"
    split_reports = tmp_path / "audit_split_reports.csv"
    registry_health = tmp_path / "audit_registry_health.csv"
    broken_sources = tmp_path / "audit_broken_sources.csv"
    stale_sources = tmp_path / "audit_stale_sources.csv"
    registry_drift = tmp_path / "audit_registry_drift.csv"
    coverage_alerts = tmp_path / "audit_coverage_alerts.csv"
    summary = tmp_path / "audit_summary.md"

    pd.DataFrame([{"ticker": "AAA"}]).to_csv(master, index=False)
    reports.write_text("", encoding="utf-8")
    pd.DataFrame(
        [
            {
                "ticker": "AAA",
                "year": 2021,
                "status": "skipped",
                "reason": "no_year_aligned_source",
                "source_family": "static_pdf_cdn",
                "source_url": "https://example.com/annual-report-2024.pdf",
            }
        ]
    ).to_csv(crawl_results, index=False)

    generate_audit_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        configs=(
            CompanySourceConfig(
                ticker="AAA",
                registry_status="verified",
                preferred_source_family="static_pdf_cdn",
                official_sources=(
                    SourceDefinition(
                        url="https://example.com/annual-report-2024.pdf",
                        source_type="official_ir",
                        label="AAA annual report 2024 PDF",
                        source_family="static_pdf_cdn",
                    ),
                ),
            ),
        ),
        duplicates_path=duplicates,
        split_reports_path=split_reports,
        registry_health_path=registry_health,
        broken_sources_path=broken_sources,
        stale_sources_path=stale_sources,
        registry_drift_path=registry_drift,
        coverage_alerts_path=coverage_alerts,
        audit_summary_path=summary,
    )

    broken_frame = pd.read_csv(broken_sources)
    summary_text = summary.read_text(encoding="utf-8")

    assert broken_frame.empty
    assert "year_gap_registry_rows: `1`" in summary_text
