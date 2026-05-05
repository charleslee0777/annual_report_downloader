from pathlib import Path

import pandas as pd

from annual_report_crawler.orchestration import (
    build_long_run_plan,
    write_execution_manifest,
    write_restart_and_batch_health_outputs,
    write_run_plan_outputs,
)


def test_build_long_run_plan_creates_batch_year_steps() -> None:
    frame = build_long_run_plan(["AAA", "BBB", "CCC"], [2024, 2023], batch_size=2)

    assert len(frame) == 4
    assert set(frame["batch_index"]) == {1, 2}
    assert list(frame["year"]) == [2024, 2023, 2024, 2023]


def test_write_run_plan_outputs_persists_manifest_and_summary(tmp_path: Path) -> None:
    run_plan = tmp_path / "run_plan.csv"
    manifest = tmp_path / "batch_manifest.csv"
    summary = tmp_path / "run_plan_summary.md"

    write_run_plan_outputs(
        tickers=["AAA", "BBB", "CCC", "DDD"],
        years=[2024, 2023],
        batch_size=2,
        selected_batch_index=2,
        run_plan_path=run_plan,
        batch_manifest_path=manifest,
        run_plan_summary_path=summary,
    )

    run_plan_frame = pd.read_csv(run_plan)
    manifest_frame = pd.read_csv(manifest)

    assert len(run_plan_frame) == 4
    assert set(manifest_frame["batch_index"]) == {2}
    assert summary.exists()


def test_write_execution_manifest_marks_completed_partial_and_pending(tmp_path: Path) -> None:
    run_plan = tmp_path / "run_plan.csv"
    run_state = tmp_path / "run_state.csv"
    reports = tmp_path / "reports.csv"
    execution_manifest = tmp_path / "execution_manifest.csv"
    execution_summary = tmp_path / "execution_summary.md"

    pd.DataFrame(
        [
            {"batch_index": 1, "year": 2024, "year_priority": 1, "ticker_count": 2, "tickers": "AAA,BBB", "global_priority": 1},
            {"batch_index": 1, "year": 2023, "year_priority": 2, "ticker_count": 2, "tickers": "AAA,BBB", "global_priority": 2},
            {"batch_index": 2, "year": 2024, "year_priority": 1, "ticker_count": 1, "tickers": "CCC", "global_priority": 3},
        ]
    ).to_csv(run_plan, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "source_family": "bank_ir", "stage": "completed", "status": "downloaded"},
        ]
    ).to_csv(run_state, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024},
            {"ticker": "BBB", "year": 2024},
        ]
    ).to_csv(reports, index=False)

    write_execution_manifest(run_plan, run_state, reports, execution_manifest, execution_summary)

    frame = pd.read_csv(execution_manifest)
    assert frame.loc[frame["year"] == 2024, "step_status"].iloc[0] == "completed"
    assert frame.loc[frame["year"] == 2023, "step_status"].iloc[0] == "pending"
    assert frame.loc[frame["batch_index"] == 2, "step_status"].iloc[0] == "pending"
    assert execution_summary.exists()


def test_write_restart_and_batch_health_outputs_marks_stalled_and_retryable(tmp_path: Path) -> None:
    run_plan = tmp_path / "run_plan.csv"
    run_state = tmp_path / "run_state.csv"
    reports = tmp_path / "reports.csv"
    restart_manifest = tmp_path / "restart_manifest.csv"
    batch_health = tmp_path / "batch_health.csv"
    batch_health_summary = tmp_path / "batch_health_summary.md"

    pd.DataFrame(
        [
            {"batch_index": 1, "year": 2024, "year_priority": 1, "ticker_count": 2, "tickers": "AAA,BBB", "global_priority": 1},
            {"batch_index": 2, "year": 2024, "year_priority": 1, "ticker_count": 1, "tickers": "CCC", "global_priority": 2},
        ]
    ).to_csv(run_plan, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "source_family": "bank_ir", "stage": "start", "status": "in_progress", "updated_at": "2026-04-20T00:00:00+00:00"},
            {"ticker": "BBB", "year": 2024, "source_family": "bank_ir", "stage": "completed", "status": "no_candidate", "updated_at": "2026-04-22T00:00:00+00:00"},
        ]
    ).to_csv(run_state, index=False)
    pd.DataFrame(columns=["ticker", "year"]).to_csv(reports, index=False)

    write_restart_and_batch_health_outputs(
        run_plan_path=run_plan,
        run_state_path=run_state,
        reports_path=reports,
        restart_manifest_path=restart_manifest,
        batch_health_path=batch_health,
        summary_path=batch_health_summary,
        max_retries_per_ticker_year=2,
        stall_hours=24,
    )

    restart_frame = pd.read_csv(restart_manifest)
    batch_frame = pd.read_csv(batch_health)

    assert "stalled_in_progress" in set(restart_frame["restart_reason"])
    assert "retryable_terminal_failure" in set(restart_frame["restart_reason"])
    assert int(batch_frame.loc[batch_frame["batch_index"] == 1, "stalled_tickers"].iloc[0]) == 1
    assert batch_health_summary.exists()


def test_multi_year_execution_outputs_cover_representative_plan(tmp_path: Path) -> None:
    run_plan = tmp_path / "run_plan.csv"
    run_state = tmp_path / "run_state.csv"
    reports = tmp_path / "reports.csv"
    execution_manifest = tmp_path / "execution_manifest.csv"
    execution_summary = tmp_path / "execution_summary.md"
    restart_manifest = tmp_path / "restart_manifest.csv"
    batch_health = tmp_path / "batch_health.csv"
    batch_health_summary = tmp_path / "batch_health_summary.md"

    pd.DataFrame(
        [
            {"batch_index": 1, "year": 2024, "year_priority": 1, "ticker_count": 3, "tickers": "AAA,BBB,CCC", "global_priority": 1},
            {"batch_index": 1, "year": 2023, "year_priority": 2, "ticker_count": 3, "tickers": "AAA,BBB,CCC", "global_priority": 2},
            {"batch_index": 2, "year": 2024, "year_priority": 1, "ticker_count": 2, "tickers": "DDD,EEE", "global_priority": 3},
        ]
    ).to_csv(run_plan, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024, "source_family": "bank_ir", "stage": "completed", "status": "downloaded", "updated_at": "2026-04-22T00:00:00+00:00"},
            {"ticker": "BBB", "year": 2024, "source_family": "bank_ir", "stage": "completed", "status": "no_candidate", "updated_at": "2026-04-22T00:00:00+00:00"},
            {"ticker": "AAA", "year": 2023, "source_family": "bank_ir", "stage": "start", "status": "in_progress", "updated_at": "2026-04-20T00:00:00+00:00"},
            {"ticker": "DDD", "year": 2024, "source_family": "exchange_disclosure", "stage": "completed", "status": "downloaded", "updated_at": "2026-04-22T00:00:00+00:00"},
        ]
    ).to_csv(run_state, index=False)
    pd.DataFrame(
        [
            {"ticker": "AAA", "year": 2024},
            {"ticker": "DDD", "year": 2024},
        ]
    ).to_csv(reports, index=False)

    write_execution_manifest(run_plan, run_state, reports, execution_manifest, execution_summary)
    write_restart_and_batch_health_outputs(
        run_plan_path=run_plan,
        run_state_path=run_state,
        reports_path=reports,
        restart_manifest_path=restart_manifest,
        batch_health_path=batch_health,
        summary_path=batch_health_summary,
        max_retries_per_ticker_year=2,
        stall_hours=24,
    )

    execution_frame = pd.read_csv(execution_manifest)
    restart_frame = pd.read_csv(restart_manifest)
    batch_frame = pd.read_csv(batch_health)

    assert execution_frame.loc[(execution_frame["batch_index"] == 1) & (execution_frame["year"] == 2024), "step_status"].iloc[0] == "partial"
    assert execution_frame.loc[(execution_frame["batch_index"] == 1) & (execution_frame["year"] == 2023), "step_status"].iloc[0] == "partial"
    assert execution_frame.loc[(execution_frame["batch_index"] == 2) & (execution_frame["year"] == 2024), "step_status"].iloc[0] == "partial"
    assert {"retryable_terminal_failure", "stalled_in_progress", "never_started"} <= set(restart_frame["restart_reason"])
    assert int(batch_frame.loc[(batch_frame["batch_index"] == 1) & (batch_frame["year"] == 2023), "stalled_tickers"].iloc[0]) == 1
    assert execution_summary.exists()
    assert batch_health_summary.exists()


def test_orchestration_handles_empty_existing_csv_files(tmp_path: Path) -> None:
    run_plan = tmp_path / "run_plan.csv"
    run_state = tmp_path / "run_state.csv"
    reports = tmp_path / "reports.csv"
    execution_manifest = tmp_path / "execution_manifest.csv"
    execution_summary = tmp_path / "execution_summary.md"
    restart_manifest = tmp_path / "restart_manifest.csv"
    batch_health = tmp_path / "batch_health.csv"
    batch_health_summary = tmp_path / "batch_health_summary.md"

    pd.DataFrame(
        [
            {"batch_index": 1, "year": 2024, "year_priority": 1, "ticker_count": 1, "tickers": "AAA", "global_priority": 1},
        ]
    ).to_csv(run_plan, index=False)
    run_state.write_text("", encoding="utf-8")
    reports.write_text("", encoding="utf-8")

    write_execution_manifest(run_plan, run_state, reports, execution_manifest, execution_summary)
    write_restart_and_batch_health_outputs(
        run_plan_path=run_plan,
        run_state_path=run_state,
        reports_path=reports,
        restart_manifest_path=restart_manifest,
        batch_health_path=batch_health,
        summary_path=batch_health_summary,
        max_retries_per_ticker_year=2,
        stall_hours=24,
    )

    execution_frame = pd.read_csv(execution_manifest)
    restart_frame = pd.read_csv(restart_manifest)
    batch_frame = pd.read_csv(batch_health)

    assert execution_frame.loc[0, "step_status"] == "pending"
    assert restart_frame.loc[0, "restart_reason"] == "never_started"
    assert batch_frame.loc[0, "retryable_tickers"] == 1
