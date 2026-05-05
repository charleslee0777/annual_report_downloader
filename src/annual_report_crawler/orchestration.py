"""Orchestration helpers for long-running multi-year batch crawls."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from annual_report_crawler.utils.csvs import safe_read_csv


def build_long_run_plan(
    tickers: list[str],
    years: list[int],
    batch_size: int,
) -> pd.DataFrame:
    """Build a run plan covering all batches and years for the current universe."""

    normalized_tickers = [ticker.upper() for ticker in tickers]
    effective_batch_size = batch_size if batch_size and batch_size > 0 else len(normalized_tickers) or 1

    rows: list[dict[str, object]] = []
    global_priority = 1
    for batch_index, start in enumerate(range(0, len(normalized_tickers), effective_batch_size), start=1):
        batch_tickers = normalized_tickers[start : start + effective_batch_size]
        for year_priority, year in enumerate(years, start=1):
            rows.append(
                {
                    "batch_index": batch_index,
                    "year": year,
                    "year_priority": year_priority,
                    "ticker_count": len(batch_tickers),
                    "tickers": ",".join(batch_tickers),
                    "global_priority": global_priority,
                }
            )
            global_priority += 1
    return pd.DataFrame(rows)


def write_run_plan_outputs(
    tickers: list[str],
    years: list[int],
    batch_size: int,
    selected_batch_index: int,
    run_plan_path: Path,
    batch_manifest_path: Path,
    run_plan_summary_path: Path,
) -> tuple[Path, Path, Path]:
    """Persist the full long-run plan plus the currently selected batch manifest."""

    run_plan = build_long_run_plan(tickers, years, batch_size)
    run_plan_path.parent.mkdir(parents=True, exist_ok=True)
    run_plan.to_csv(run_plan_path, index=False)

    if run_plan.empty:
        batch_manifest = pd.DataFrame(
            columns=["batch_index", "year", "year_priority", "ticker_count", "tickers", "global_priority"]
        )
    else:
        batch_manifest = run_plan[run_plan["batch_index"] == selected_batch_index].copy()
    batch_manifest.to_csv(batch_manifest_path, index=False)

    total_batches = int(run_plan["batch_index"].max()) if not run_plan.empty else 0
    total_steps = len(run_plan)
    run_plan_summary_path.write_text(
        "\n".join(
            [
                "# Run Plan Summary",
                "",
                f"- total_batches: `{total_batches}`",
                f"- total_steps: `{total_steps}`",
                f"- selected_batch: `{selected_batch_index}`",
                f"- years: `{', '.join(str(year) for year in years)}`",
                f"- tickers: `{len(tickers)}`",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return run_plan_path, batch_manifest_path, run_plan_summary_path


def write_execution_manifest(
    run_plan_path: Path,
    run_state_path: Path,
    reports_path: Path,
    output_path: Path,
    summary_path: Path,
) -> tuple[Path, Path]:
    """Write execution status per batch-year step using run plan and checkpoints."""

    run_plan = safe_read_csv(run_plan_path)
    run_state = safe_read_csv(run_state_path)
    reports = safe_read_csv(reports_path)
    coverage_pairs, started_pairs, completed_pairs, _, _ = _build_execution_inputs(run_state, reports)

    manifest_rows: list[dict[str, object]] = []
    for row in run_plan.to_dict(orient="records"):
        tickers = [item for item in str(row["tickers"]).split(",") if item]
        year = int(row["year"])
        total = len(tickers)
        covered = sum(1 for ticker in tickers if (ticker, year) in coverage_pairs)
        started = sum(1 for ticker in tickers if (ticker, year) in started_pairs)
        completed = sum(1 for ticker in tickers if (ticker, year) in completed_pairs or (ticker, year) in coverage_pairs)
        if completed >= total and total > 0:
            status = "completed"
        elif started > 0 or covered > 0:
            status = "partial"
        else:
            status = "pending"
        manifest_rows.append(
            {
                **row,
                "started_tickers": started,
                "completed_tickers": completed,
                "covered_tickers": covered,
                "step_status": status,
            }
        )

    manifest = pd.DataFrame(manifest_rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest.to_csv(output_path, index=False)

    summary_counts = manifest["step_status"].value_counts().to_dict() if not manifest.empty else {}
    summary_path.write_text(
        "\n".join(
            [
                "# Execution Summary",
                "",
                f"- total_steps: `{len(manifest)}`",
                f"- completed_steps: `{summary_counts.get('completed', 0)}`",
                f"- partial_steps: `{summary_counts.get('partial', 0)}`",
                f"- pending_steps: `{summary_counts.get('pending', 0)}`",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return output_path, summary_path


def write_restart_and_batch_health_outputs(
    run_plan_path: Path,
    run_state_path: Path,
    reports_path: Path,
    restart_manifest_path: Path,
    batch_health_path: Path,
    summary_path: Path,
    *,
    max_retries_per_ticker_year: int,
    stall_hours: int,
) -> tuple[Path, Path, Path]:
    """Write restart candidates plus batch-health monitoring for long runs."""

    run_plan = safe_read_csv(run_plan_path)
    run_state = safe_read_csv(run_state_path)
    reports = safe_read_csv(reports_path)
    coverage_pairs, started_pairs, completed_pairs, terminal_counts, latest_updates = _build_execution_inputs(
        run_state,
        reports,
    )
    stalled_cutoff = datetime.now(timezone.utc) - timedelta(hours=stall_hours)

    restart_rows: list[dict[str, object]] = []
    batch_rows: list[dict[str, object]] = []
    for row in run_plan.to_dict(orient="records"):
        batch_index = int(row["batch_index"])
        year = int(row["year"])
        tickers = [item for item in str(row["tickers"]).split(",") if item]
        total = len(tickers)
        started = completed = covered = stalled = retryable = 0
        latest_step_update = ""

        for ticker in tickers:
            key = (ticker, year)
            covered_flag = key in coverage_pairs
            started_flag = key in started_pairs
            completed_flag = key in completed_pairs or covered_flag
            stalled_flag = False
            retry_reason = ""
            update_at = latest_updates.get(key)
            if update_at is not None:
                latest_step_update = max(latest_step_update, update_at.isoformat())

            if covered_flag:
                covered += 1
            if started_flag:
                started += 1
            if completed_flag:
                completed += 1

            if started_flag and not completed_flag and update_at is not None and update_at <= stalled_cutoff:
                stalled_flag = True
                stalled += 1
                retry_reason = "stalled_in_progress"
            elif terminal_counts.get(key, 0) > 0 and not covered_flag and terminal_counts.get(key, 0) < max_retries_per_ticker_year:
                retry_reason = "retryable_terminal_failure"
            elif completed_flag:
                retry_reason = ""
            elif terminal_counts.get(key, 0) == 0 and not started_flag:
                retry_reason = "never_started"

            if retry_reason:
                retryable += 1
                restart_rows.append(
                    {
                        "batch_index": batch_index,
                        "year": year,
                        "ticker": ticker,
                        "restart_reason": retry_reason,
                        "terminal_attempts": terminal_counts.get(key, 0),
                        "covered": covered_flag,
                        "last_updated_at": update_at.isoformat() if update_at is not None else "",
                    }
                )

        status = "completed" if total and completed >= total else "partial" if started or covered else "pending"
        batch_rows.append(
            {
                "batch_index": batch_index,
                "year": year,
                "ticker_count": total,
                "started_tickers": started,
                "completed_tickers": completed,
                "covered_tickers": covered,
                "stalled_tickers": stalled,
                "retryable_tickers": retryable,
                "step_status": status,
                "latest_updated_at": latest_step_update,
            }
        )

    restart_frame = pd.DataFrame(restart_rows)
    batch_frame = pd.DataFrame(batch_rows)
    restart_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    _ensure_frame(
        restart_frame,
        ["batch_index", "year", "ticker", "restart_reason", "terminal_attempts", "covered", "last_updated_at"],
    ).to_csv(restart_manifest_path, index=False)
    _ensure_frame(
        batch_frame,
        [
            "batch_index",
            "year",
            "ticker_count",
            "started_tickers",
            "completed_tickers",
            "covered_tickers",
            "stalled_tickers",
            "retryable_tickers",
            "step_status",
            "latest_updated_at",
        ],
    ).to_csv(batch_health_path, index=False)

    summary_path.write_text(
        "\n".join(
            [
                "# Batch Health Summary",
                "",
                f"- batch_year_rows: `{len(batch_frame)}`",
                f"- stalled_steps: `{int((batch_frame['stalled_tickers'] > 0).sum()) if not batch_frame.empty else 0}`",
                f"- retry_candidates: `{len(restart_frame)}`",
                f"- max_retries_per_ticker_year: `{max_retries_per_ticker_year}`",
                f"- stall_hours: `{stall_hours}`",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return restart_manifest_path, batch_health_path, summary_path


def _build_execution_inputs(
    run_state: pd.DataFrame,
    reports: pd.DataFrame,
) -> tuple[set[tuple[str, int]], set[tuple[str, int]], set[tuple[str, int]], dict[tuple[str, int], int], dict[tuple[str, int], datetime]]:
    """Prepare covered, started, completed, attempt count, and last update lookups."""

    coverage_pairs = set()
    if not reports.empty:
        coverage_pairs = {
            (str(row["ticker"]), int(row["year"]))
            for row in reports[["ticker", "year"]].drop_duplicates().to_dict(orient="records")
        }

    started_pairs: set[tuple[str, int]] = set()
    completed_pairs: set[tuple[str, int]] = set()
    terminal_counts: dict[tuple[str, int], int] = {}
    latest_updates: dict[tuple[str, int], datetime] = {}
    if not run_state.empty:
        state_rows = run_state.to_dict(orient="records")
        for row in state_rows:
            try:
                key = (str(row["ticker"]), int(row["year"]))
            except Exception:
                continue
            started_pairs.add(key)
            if str(row.get("stage", "")) == "completed":
                completed_pairs.add(key)
                terminal_counts[key] = terminal_counts.get(key, 0) + 1
            updated_at = _parse_datetime(str(row.get("updated_at", "")))
            if updated_at is not None:
                current = latest_updates.get(key)
                if current is None or updated_at > current:
                    latest_updates[key] = updated_at

    return coverage_pairs, started_pairs, completed_pairs, terminal_counts, latest_updates


def _parse_datetime(value: str) -> datetime | None:
    """Parse an ISO datetime string."""

    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
def _ensure_frame(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Return a dataframe that always contains the requested columns."""

    if frame.empty:
        return pd.DataFrame(columns=columns)
    return frame.reindex(columns=columns)
