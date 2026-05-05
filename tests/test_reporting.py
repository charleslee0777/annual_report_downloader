from pathlib import Path

import pandas as pd

from annual_report_crawler.models import CompanySourceConfig, SourceDefinition
from annual_report_crawler.reporting import build_master_ticker_dataset, generate_coverage_reports


def test_build_master_ticker_dataset_marks_registry_status(tmp_path: Path) -> None:
    output = tmp_path / "master_tickers.csv"
    configs = (
        CompanySourceConfig(
            ticker="AAA",
            company_name="AAA Corp",
            exchange="HOSE",
            registry_status="verified",
            preferred_source_family="bank_ir",
            official_sources=(SourceDefinition(url="https://example.com/a.pdf", source_type="official_ir", label="A"),),
        ),
    )

    build_master_ticker_dataset(["AAA", "BBB"], configs, output)

    frame = pd.read_csv(output)
    assert set(frame["ticker"]) == {"AAA", "BBB"}
    assert frame.loc[frame["ticker"] == "AAA", "registry_status"].iloc[0] == "verified"
    assert frame.loc[frame["ticker"] == "AAA", "source_confidence"].iloc[0] == "needs_review"
    assert frame.loc[frame["ticker"] == "BBB", "registry_status"].iloc[0] == "needs_review"


def test_build_master_ticker_dataset_merges_master_csv_metadata(tmp_path: Path) -> None:
    output = tmp_path / "master_tickers.csv"

    build_master_ticker_dataset(
        ["AAA"],
        (),
        output,
        master_rows=[
            {
                "ticker": "AAA",
                "company_name": "AAA Corp",
                "exchange": "HNX",
                "sector": "Banking",
                "priority_group": "p0",
                "registry_status": "seeded",
                "official_website": "https://example.com",
                "ir_url": "https://example.com/ir",
            }
        ],
    )

    frame = pd.read_csv(output)
    row = frame.loc[frame["ticker"] == "AAA"].iloc[0]
    assert row["company_name"] == "AAA Corp"
    assert row["exchange"] == "HNX"
    assert row["sector"] == "Banking"
    assert row["priority_group"] == "p0"
    assert row["registry_status"] == "seeded"
    assert row["source_confidence"] == "needs_review"
    assert row["official_website"] == "https://example.com"


def test_generate_coverage_reports_writes_year_and_family_outputs(tmp_path: Path) -> None:
    master = tmp_path / "master_tickers.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    coverage_by_year = tmp_path / "coverage_by_year.csv"
    coverage_by_family = tmp_path / "coverage_by_source_family.csv"
    coverage_by_type = tmp_path / "coverage_by_source_type.csv"
    unresolved = tmp_path / "unresolved_by_year.csv"
    not_applicable = tmp_path / "not_applicable_by_year.csv"
    summary = tmp_path / "coverage_summary.md"

    pd.DataFrame(
        [
            {"ticker": "AAA", "registry_status": "verified"},
            {"ticker": "BBB", "registry_status": "verified"},
        ]
    ).to_csv(master, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024},
        ]
    ).to_csv(reports, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "status": "downloaded", "source_family": "bank_ir", "reason": "success", "source_url": "https://example.com/a.pdf"},
            {"ticker": "BBB", "year": 2024, "status": "no_candidate", "source_family": "bank_ir", "reason": "no_candidate", "source_url": "https://example.com/b"},
        ]
    ).to_csv(crawl_results, index=False)

    generate_coverage_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        coverage_by_year_path=coverage_by_year,
        coverage_by_source_family_path=coverage_by_family,
        coverage_by_source_type_path=coverage_by_type,
        unresolved_by_year_path=unresolved,
        not_applicable_by_year_path=not_applicable,
        coverage_summary_path=summary,
    )

    by_year = pd.read_csv(coverage_by_year)
    by_family = pd.read_csv(coverage_by_family)
    by_type = pd.read_csv(coverage_by_type)
    unresolved_frame = pd.read_csv(unresolved)

    assert by_year.loc[0, "covered_tickers"] == 1
    assert by_year.loc[0, "total_tickers"] == 2
    assert by_family.loc[0, "source_family"] == "bank_ir"
    assert by_type.loc[0, "source_type_group"] == "official_ir"
    assert unresolved_frame.loc[0, "ticker"] == "BBB"
    assert summary.exists()


def test_generate_coverage_reports_handles_multi_year_regression_shape(tmp_path: Path) -> None:
    master = tmp_path / "master_tickers.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    coverage_by_year = tmp_path / "coverage_by_year.csv"
    coverage_by_family = tmp_path / "coverage_by_source_family.csv"
    coverage_by_type = tmp_path / "coverage_by_source_type.csv"
    unresolved = tmp_path / "unresolved_by_year.csv"
    not_applicable = tmp_path / "not_applicable_by_year.csv"
    summary = tmp_path / "coverage_summary.md"

    pd.DataFrame(
        [
            {"ticker": "AAA", "registry_status": "verified"},
            {"ticker": "BBB", "registry_status": "verified"},
            {"ticker": "CCC", "registry_status": "verified"},
        ]
    ).to_csv(master, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2023},
            {"ticker": "AAA", "year": 2024},
            {"ticker": "BBB", "year": 2024},
        ]
    ).to_csv(reports, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2023, "status": "downloaded", "source_family": "bank_ir", "reason": "success", "source_url": "https://example.com/a-2023.pdf"},
            {"ticker": "AAA", "year": 2024, "status": "downloaded", "source_family": "bank_ir", "reason": "success", "source_url": "https://example.com/a-2024.pdf"},
            {"ticker": "BBB", "year": 2023, "status": "no_candidate", "source_family": "exchange_disclosure", "reason": "no_candidate", "source_url": "https://hsx.vn/b-2023"},
            {"ticker": "BBB", "year": 2024, "status": "downloaded", "source_family": "exchange_disclosure", "reason": "success", "source_url": "https://hsx.vn/b-2024.pdf"},
            {"ticker": "CCC", "year": 2024, "status": "no_candidate", "source_family": "credible_public_fallback", "reason": "robots_blocked", "source_url": "https://vietstock.vn/c-2024"},
        ]
    ).to_csv(crawl_results, index=False)

    generate_coverage_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        coverage_by_year_path=coverage_by_year,
        coverage_by_source_family_path=coverage_by_family,
        coverage_by_source_type_path=coverage_by_type,
        unresolved_by_year_path=unresolved,
        not_applicable_by_year_path=not_applicable,
        coverage_summary_path=summary,
    )

    by_year = pd.read_csv(coverage_by_year)
    by_family = pd.read_csv(coverage_by_family)
    by_type = pd.read_csv(coverage_by_type)
    unresolved_frame = pd.read_csv(unresolved)

    assert set(by_year["year"]) == {2023, 2024}
    assert by_year.loc[by_year["year"] == 2024, "covered_tickers"].iloc[0] == 2
    assert set(by_family["source_family"]) == {"bank_ir", "exchange_disclosure", "credible_public_fallback"}
    assert set(by_type["source_type_group"]) == {"official_ir", "exchange", "credible_public_fallback"}
    assert set(unresolved_frame["ticker"]) == {"BBB", "CCC"}
    assert "latest_year_coverage" in summary.read_text(encoding="utf-8")


def test_generate_coverage_reports_handles_empty_existing_csv_files(tmp_path: Path) -> None:
    master = tmp_path / "master_tickers.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    coverage_by_year = tmp_path / "coverage_by_year.csv"
    coverage_by_family = tmp_path / "coverage_by_source_family.csv"
    coverage_by_type = tmp_path / "coverage_by_source_type.csv"
    unresolved = tmp_path / "unresolved_by_year.csv"
    not_applicable = tmp_path / "not_applicable_by_year.csv"
    summary = tmp_path / "coverage_summary.md"

    pd.DataFrame([{"ticker": "AAA", "registry_status": "verified"}]).to_csv(master, index=False)
    reports.write_text("", encoding="utf-8")
    crawl_results.write_text("", encoding="utf-8")

    generate_coverage_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        coverage_by_year_path=coverage_by_year,
        coverage_by_source_family_path=coverage_by_family,
        coverage_by_source_type_path=coverage_by_type,
        unresolved_by_year_path=unresolved,
        not_applicable_by_year_path=not_applicable,
        coverage_summary_path=summary,
    )

    assert coverage_by_year.exists()
    assert coverage_by_family.exists()
    assert coverage_by_type.exists()
    assert unresolved.exists()
    assert not_applicable.exists()
    assert summary.exists()


def test_generate_coverage_reports_splits_not_applicable_from_unresolved(tmp_path: Path) -> None:
    master = tmp_path / "master_tickers.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    coverage_by_year = tmp_path / "coverage_by_year.csv"
    coverage_by_family = tmp_path / "coverage_by_source_family.csv"
    coverage_by_type = tmp_path / "coverage_by_source_type.csv"
    unresolved = tmp_path / "unresolved_by_year.csv"
    not_applicable = tmp_path / "not_applicable_by_year.csv"
    summary = tmp_path / "coverage_summary.md"

    pd.DataFrame([{"ticker": "AAA"}, {"ticker": "BBB"}, {"ticker": "CCC"}]).to_csv(master, index=False)
    pd.DataFrame([{"ticker": "AAA", "year": 2024}]).to_csv(reports, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "status": "downloaded", "source_family": "bank_ir", "reason": "success", "source_url": "https://example.com/a.pdf"},
            {"ticker": "BBB", "year": 2021, "status": "skipped", "source_family": "static_pdf_cdn", "reason": "no_year_aligned_source", "source_url": "https://example.com/b-2024.pdf"},
            {"ticker": "CCC", "year": 2021, "status": "no_candidate", "source_family": "bank_ir", "reason": "robots_blocked", "source_url": "https://example.com/c"},
        ]
    ).to_csv(crawl_results, index=False)

    generate_coverage_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        coverage_by_year_path=coverage_by_year,
        coverage_by_source_family_path=coverage_by_family,
        coverage_by_source_type_path=coverage_by_type,
        unresolved_by_year_path=unresolved,
        not_applicable_by_year_path=not_applicable,
        coverage_summary_path=summary,
    )

    unresolved_frame = pd.read_csv(unresolved)
    not_applicable_frame = pd.read_csv(not_applicable)
    summary_text = summary.read_text(encoding="utf-8")

    assert set(unresolved_frame["ticker"]) == {"CCC"}
    assert set(not_applicable_frame["ticker"]) == {"BBB"}
    assert "not_applicable_ticker_years: `1`" in summary_text


def test_generate_coverage_reports_filters_to_target_window_and_treats_existing_report_as_success(tmp_path: Path) -> None:
    master = tmp_path / "master_tickers.csv"
    reports = tmp_path / "reports.csv"
    crawl_results = tmp_path / "crawl_results.csv"
    coverage_by_year = tmp_path / "coverage_by_year.csv"
    coverage_by_family = tmp_path / "coverage_by_source_family.csv"
    coverage_by_type = tmp_path / "coverage_by_source_type.csv"
    unresolved = tmp_path / "unresolved_by_year.csv"
    not_applicable = tmp_path / "not_applicable_by_year.csv"
    summary = tmp_path / "coverage_summary.md"

    pd.DataFrame([{"ticker": "AAA"}, {"ticker": "BBB"}]).to_csv(master, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024},
            {"ticker": "BBB", "year": 2025},
        ]
    ).to_csv(reports, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "status": "no_candidate", "reason": "no_candidate_succeeded", "source_family": "bank_ir", "source_url": "https://example.com/a"},
            {"ticker": "BBB", "year": 2025, "status": "no_candidate", "reason": "no_candidate_succeeded", "source_family": "bank_ir", "source_url": "https://example.com/b"},
        ]
    ).to_csv(crawl_results, index=False)

    generate_coverage_reports(
        master_ticker_path=master,
        reports_path=reports,
        crawl_results_path=crawl_results,
        coverage_by_year_path=coverage_by_year,
        coverage_by_source_family_path=coverage_by_family,
        coverage_by_source_type_path=coverage_by_type,
        unresolved_by_year_path=unresolved,
        not_applicable_by_year_path=not_applicable,
        coverage_summary_path=summary,
        start_year=2024,
        end_year=2024,
    )

    by_year = pd.read_csv(coverage_by_year)
    unresolved_frame = pd.read_csv(unresolved)
    summary_text = summary.read_text(encoding="utf-8")

    assert set(by_year["year"]) == {2024}
    assert unresolved_frame.empty
    assert "latest_year_coverage: `2024` => `1/2`" in summary_text
