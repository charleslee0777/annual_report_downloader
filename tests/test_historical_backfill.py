from pathlib import Path

import pandas as pd

from annual_report_crawler.historical_backfill import (
    build_historical_backfill_priority,
    classify_historical_action,
    write_historical_backfill_summary,
)


def test_classify_historical_action_prioritizes_disclosure_detail_hardening() -> None:
    action, rank, recommendation = classify_historical_action(
        reason="no_candidate_succeeded",
        source_family="disclosure_attachment",
        row_status="unresolved",
        source_confidence="seeded_official",
    )

    assert action == "disclosure_detail_hardening"
    assert rank == 10
    assert "PDF" in recommendation


def test_classify_historical_action_separates_year_gap_from_runtime_failure() -> None:
    action, rank, recommendation = classify_historical_action(
        reason="no_year_aligned_source",
        source_family="credible_public_fallback",
        row_status="not_applicable",
        source_confidence="seeded_fallback_pdf",
    )

    assert action == "historical_year_source_seed"
    assert rank == 40
    assert "source_year" in recommendation


def test_build_historical_backfill_priority_merges_master_metadata(tmp_path: Path) -> None:
    unresolved = tmp_path / "unresolved.csv"
    not_applicable = tmp_path / "not_applicable.csv"
    master = tmp_path / "master.csv"
    output = tmp_path / "priority.csv"
    pd.DataFrame(
        [
            {
                "ticker": "AAA",
                "year": 2023,
                "status": "no_candidate",
                "reason": "no_candidate_succeeded",
                "source_family": "disclosure_attachment",
                "source_url": "https://example.com/a",
            }
        ]
    ).to_csv(unresolved, index=False)
    pd.DataFrame(
        [
            {
                "ticker": "BBB",
                "year": 2023,
                "status": "skipped",
                "reason": "no_year_aligned_source",
                "source_family": "credible_public_fallback",
                "source_url": "https://example.com/b-2024.pdf",
            }
        ]
    ).to_csv(not_applicable, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "priority_group": "p1", "source_confidence": "seeded_official"},
            {"ticker": "BBB", "priority_group": "p2", "source_confidence": "seeded_fallback_pdf"},
        ]
    ).to_csv(master, index=False)

    frame = build_historical_backfill_priority(
        unresolved_path=unresolved,
        not_applicable_path=not_applicable,
        master_ticker_path=master,
        output_path=output,
        year=2023,
    )

    assert output.exists()
    assert list(frame["ticker"]) == ["AAA", "BBB"]
    assert frame.loc[frame["ticker"] == "AAA", "priority_group"].iloc[0] == "p1"
    assert frame.loc[frame["ticker"] == "BBB", "action_bucket"].iloc[0] == "historical_year_source_seed"


def test_write_historical_backfill_summary_outputs_counts(tmp_path: Path) -> None:
    output = tmp_path / "summary.md"
    frame = pd.DataFrame(
        [
            {"row_status": "unresolved", "action_bucket": "disclosure_source_repair", "source_family": "disclosure_attachment"},
            {"row_status": "not_applicable", "action_bucket": "historical_year_source_seed", "source_family": "credible_public_fallback"},
        ]
    )

    write_historical_backfill_summary(
        priority_frame=frame,
        output_path=output,
        year=2023,
        coverage="108/403 (26.8%)",
        target_coverage=">=80%",
    )

    content = output.read_text(encoding="utf-8")
    assert "Priority rows: `2`" in content
    assert "`historical_year_source_seed`: `1`" in content
