"""Helpers for planning historical backfill work from pilot outputs."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from annual_report_crawler.utils.csvs import safe_read_csv


PRIORITY_COLUMNS = [
    "priority_rank",
    "ticker",
    "year",
    "row_status",
    "reason",
    "source_family",
    "priority_group",
    "source_confidence",
    "action_bucket",
    "recommended_action",
    "source_url",
]


def build_historical_backfill_priority(
    *,
    unresolved_path: Path,
    not_applicable_path: Path,
    master_ticker_path: Path,
    output_path: Path,
    year: int,
) -> pd.DataFrame:
    """Build a prioritized work queue for one historical pilot year."""

    unresolved = _load_pilot_rows(unresolved_path, "unresolved", year)
    not_applicable = _load_pilot_rows(not_applicable_path, "not_applicable", year)
    master = safe_read_csv(master_ticker_path)
    master_lookup = _master_lookup(master)

    rows: list[dict[str, object]] = []
    for row in pd.concat([unresolved, not_applicable], ignore_index=True).to_dict(orient="records"):
        ticker = str(row.get("ticker", "")).upper()
        master_row = master_lookup.get(ticker, {})
        action_bucket, priority_rank, recommended_action = classify_historical_action(
            reason=str(row.get("reason", "")),
            source_family=str(row.get("source_family", "")),
            row_status=str(row.get("row_status", "")),
            source_confidence=str(master_row.get("source_confidence", "")),
        )
        rows.append(
            {
                "priority_rank": priority_rank,
                "ticker": ticker,
                "year": int(row.get("year", year)),
                "row_status": row.get("row_status", ""),
                "reason": row.get("reason", ""),
                "source_family": row.get("source_family", ""),
                "priority_group": master_row.get("priority_group", ""),
                "source_confidence": master_row.get("source_confidence", ""),
                "action_bucket": action_bucket,
                "recommended_action": recommended_action,
                "source_url": row.get("source_url", ""),
            }
        )

    frame = pd.DataFrame(rows, columns=PRIORITY_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(
            ["priority_rank", "priority_group", "ticker"],
            kind="stable",
        ).reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False)
    return frame


def write_historical_backfill_summary(
    *,
    priority_frame: pd.DataFrame,
    output_path: Path,
    year: int,
    coverage: str,
    target_coverage: str,
) -> Path:
    """Write a markdown summary for the historical backfill queue."""

    total_rows = len(priority_frame)
    unresolved_count = int((priority_frame["row_status"] == "unresolved").sum()) if not priority_frame.empty else 0
    not_applicable_count = int((priority_frame["row_status"] == "not_applicable").sum()) if not priority_frame.empty else 0
    action_counts = (
        priority_frame.groupby("action_bucket", dropna=False).size().sort_values(ascending=False)
        if not priority_frame.empty
        else pd.Series(dtype=int)
    )
    family_counts = (
        priority_frame.groupby("source_family", dropna=False).size().sort_values(ascending=False)
        if not priority_frame.empty
        else pd.Series(dtype=int)
    )

    lines = [
        f"# Historical Backfill Priority - {year}",
        "",
        "## Baseline",
        "",
        f"- Current pilot coverage: `{coverage}`",
        f"- Target coverage: `{target_coverage}`",
        f"- Priority rows: `{total_rows}`",
        f"- Unresolved rows: `{unresolved_count}`",
        f"- Not-applicable rows requiring historical source seeding: `{not_applicable_count}`",
        "",
        "## Action Buckets",
        "",
    ]
    lines.extend(f"- `{bucket}`: `{count}`" for bucket, count in action_counts.items())
    lines.extend(["", "## Source Families", ""])
    lines.extend(f"- `{family}`: `{count}`" for family, count in family_counts.items())
    lines.extend(
        [
            "",
            "## Execution Notes",
            "",
            "- Work in priority order, starting with `disclosure_detail_hardening` and `disclosure_source_repair`.",
            "- Seed only full annual-report PDFs with `source_year` matching the target year.",
            "- Keep link-disclosure PDFs, corporate profiles, and financial statements out of `reports.csv`.",
            "- After each batch, rerun unresolved-only for the pilot year and save a new round snapshot.",
        ]
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def classify_historical_action(
    *,
    reason: str,
    source_family: str,
    row_status: str,
    source_confidence: str,
) -> tuple[str, int, str]:
    """Classify a pilot row into a deterministic implementation bucket."""

    if reason == "pre_listing_year":
        return "accepted_not_applicable", 90, "Keep as not-applicable; no historical source needed."
    if reason == "no_year_aligned_source":
        return "historical_year_source_seed", 40, "Find and seed a source with source_year matching the pilot year."
    if source_family == "bank_ir":
        return "bank_ir_historical_hardening", 30, "Follow annual-report archive/detail pages until a PDF is reached."
    if source_family == "static_pdf_cdn" or source_confidence == "seeded_fallback_pdf":
        return "historical_direct_pdf_seed", 35, "Find the equivalent direct PDF for the pilot year."
    if source_family == "disclosure_attachment" and reason == "no_candidate_succeeded":
        return "disclosure_detail_hardening", 10, "Improve nested detail-page to PDF extraction for annual-report pages."
    if source_family == "disclosure_attachment":
        return "disclosure_source_repair", 20, "Repair entrypoint or seed direct annual-report PDF for the pilot year."
    if source_family == "credible_public_fallback":
        return "credible_historical_source_search", 50, "Search official, exchange, or credible mirrors for the pilot-year PDF."
    return "manual_review", 80, "Review manually and classify before seeding."


def _load_pilot_rows(path: Path, row_status: str, year: int) -> pd.DataFrame:
    frame = safe_read_csv(path)
    if frame.empty:
        return pd.DataFrame(columns=["ticker", "year", "reason", "source_family", "source_url", "row_status"])
    frame = frame.copy()
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce").fillna(year).astype(int)
    frame = frame[frame["year"] == year]
    frame["row_status"] = row_status
    return frame.reindex(columns=["ticker", "year", "reason", "source_family", "source_url", "row_status"])


def _master_lookup(master: pd.DataFrame) -> dict[str, dict[str, object]]:
    if master.empty or "ticker" not in master.columns:
        return {}
    return {
        str(row.get("ticker", "")).upper(): row
        for row in master.to_dict(orient="records")
    }
