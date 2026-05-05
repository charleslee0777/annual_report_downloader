from pathlib import Path

import pandas as pd

from annual_report_crawler.metadata import MetadataWriter, RunStateWriter, normalize_report_file_names
from annual_report_crawler.models import ReportRecord, RunStateRecord


def test_metadata_writer_appends_single_deduplicated_row(tmp_path: Path) -> None:
    path = tmp_path / "reports.csv"
    writer = MetadataWriter(path)
    record = ReportRecord(
        ticker="ABC",
        company_name="ABC JSC",
        year=2024,
        source_url="https://example.com",
        document_title="Annual Report 2024",
        file_path="data/downloads/ABC/2024/report.pdf",
        file_size=123,
        sha256="hash",
        download_status="downloaded",
        http_status=200,
        detected_language="en",
        created_at="2026-04-21T00:00:00+00:00",
    )

    writer.append(record)
    writer.append(record)

    frame = pd.read_csv(path)
    assert len(frame) == 1
    assert frame.loc[0, "ticker"] == "ABC"


def test_run_state_writer_replaces_stage_checkpoint_and_detects_completed(tmp_path: Path) -> None:
    path = tmp_path / "run_state.csv"
    writer = RunStateWriter(path)

    writer.append(
        RunStateRecord(
            ticker="ABC",
            year=2024,
            source_family="bank_ir",
            stage="start",
            status="in_progress",
            updated_at="2026-04-22T00:00:00+00:00",
        )
    )
    writer.append(
        RunStateRecord(
            ticker="ABC",
            year=2024,
            source_family="bank_ir",
            stage="completed",
            status="downloaded",
            reason="success",
            updated_at="2026-04-22T00:01:00+00:00",
        )
    )

    frame = pd.read_csv(path)
    assert len(frame) == 2
    assert writer.has_completed_state("ABC", 2024, "bank_ir") is True


def test_normalize_report_file_names_renames_existing_files_and_updates_metadata(tmp_path: Path) -> None:
    reports_path = tmp_path / "reports.csv"
    crawl_results_path = tmp_path / "crawl_results.csv"
    download_dir = tmp_path / "downloads" / "ABC" / "2024"
    download_dir.mkdir(parents=True)
    first = download_dir / "weird-name.pdf"
    second = download_dir / "another-name.pdf"
    first.write_bytes(b"%PDF-1.4 first")
    second.write_bytes(b"%PDF-1.4 second")

    pd.DataFrame(
        [
            {
                "ticker": "ABC",
                "company_name": "ABC JSC",
                "year": 2024,
                "source_url": "https://example.com/1",
                "document_title": "One",
                "file_path": str(first),
                "file_size": 1,
                "sha256": "hash-1",
                "download_status": "downloaded",
                "http_status": 200,
                "detected_language": "en",
                "created_at": "2026-04-22T00:00:00+00:00",
            },
            {
                "ticker": "ABC",
                "company_name": "ABC JSC",
                "year": 2024,
                "source_url": "https://example.com/2",
                "document_title": "Two",
                "file_path": str(second),
                "file_size": 1,
                "sha256": "hash-2",
                "download_status": "downloaded",
                "http_status": 200,
                "detected_language": "en",
                "created_at": "2026-04-22T00:01:00+00:00",
            },
        ]
    ).to_csv(reports_path, index=False)
    pd.DataFrame(
        [
            {
                "ticker": "ABC",
                "year": 2024,
                "status": "downloaded",
                "reason": "success",
                "downloaded_file": str(second),
            }
        ]
    ).to_csv(crawl_results_path, index=False)

    rename_map = normalize_report_file_names(reports_path, crawl_results_path)

    assert str(first) in rename_map
    assert str(second) in rename_map
    assert (download_dir / "ABC_2024.pdf").exists()
    assert (download_dir / "ABC_2024_2.pdf").exists()

    reports = pd.read_csv(reports_path)
    assert set(reports["file_path"]) == {
        str(download_dir / "ABC_2024.pdf"),
        str(download_dir / "ABC_2024_2.pdf"),
    }
    crawl_results = pd.read_csv(crawl_results_path)
    assert crawl_results.loc[0, "downloaded_file"] == str(download_dir / "ABC_2024_2.pdf")
