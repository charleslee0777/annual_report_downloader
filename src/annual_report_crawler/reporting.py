"""Batch reporting helpers for master ticker and coverage outputs."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from annual_report_crawler.models import CompanySourceConfig
from annual_report_crawler.source_registry import iter_company_source_configs
from annual_report_crawler.utils.csvs import safe_read_csv


def build_master_ticker_dataset(
    tickers: list[str],
    configs: tuple[CompanySourceConfig, ...],
    output_path: Path,
    master_rows: list[dict[str, str]] | None = None,
) -> Path:
    """Write a master ticker dataset with registry metadata."""

    config_by_ticker = {config.ticker: config for config in configs}
    master_by_ticker = {str(row.get("ticker", "")).upper(): row for row in master_rows or []}
    default_batch = {ticker.upper() for ticker in tickers}
    universe = sorted(default_batch | set(config_by_ticker) | set(master_by_ticker))
    rows: list[dict[str, object]] = []
    for ticker in universe:
        config = config_by_ticker.get(ticker)
        master_row = master_by_ticker.get(ticker, {})
        rows.append(
            {
                "ticker": ticker,
                "company_name": config.company_name if config else master_row.get("company_name", ""),
                "exchange": config.exchange if config else master_row.get("exchange", ""),
                "sector": master_row.get("sector", ""),
                "priority_group": master_row.get("priority_group", ""),
                "preferred_source_family": config.preferred_source_family if config else "",
                "registry_status": config.registry_status if config else master_row.get("registry_status", "needs_review"),
                "source_confidence": config.source_confidence if config else master_row.get("source_confidence", "needs_review"),
                "listing_start_year": config.listing_start_year if config and config.listing_start_year is not None else master_row.get("listing_start_year", ""),
                "official_source_count": len(config.official_sources) if config else 0,
                "exchange_source_count": len(config.exchange_sources) if config else 0,
                "fallback_source_count": len(config.fallback_sources) if config else 0,
                "known_domain_count": len(config.known_domains) if config else 0,
                "allow_exchange_fallback": bool(config.allow_exchange_fallback) if config else False,
                "official_website": master_row.get("official_website", ""),
                "ir_url": master_row.get("ir_url", ""),
                "in_default_batch": ticker in default_batch,
            }
        )
    frame = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False)
    return output_path


def generate_coverage_reports(
    master_ticker_path: Path,
    reports_path: Path,
    crawl_results_path: Path,
    coverage_by_year_path: Path,
    coverage_by_source_family_path: Path,
    coverage_by_source_type_path: Path,
    unresolved_by_year_path: Path,
    not_applicable_by_year_path: Path,
    coverage_summary_path: Path,
    start_year: int | None = None,
    end_year: int | None = None,
) -> None:
    """Generate CSV and markdown coverage summaries."""

    master = safe_read_csv(master_ticker_path)
    reports = safe_read_csv(reports_path)
    crawl_results = safe_read_csv(crawl_results_path)
    config_by_ticker = {config.ticker: config for config in iter_company_source_configs()}
    reports = _filter_to_year_window(reports, start_year, end_year)
    crawl_results = _filter_to_year_window(crawl_results, start_year, end_year)
    master_tickers = (
        {str(ticker).upper() for ticker in master["ticker"].dropna()}
        if "ticker" in master.columns
        else set()
    )
    if master_tickers:
        if not reports.empty and "ticker" in reports.columns:
            reports = reports[reports["ticker"].astype(str).str.upper().isin(master_tickers)]
        if not crawl_results.empty and "ticker" in crawl_results.columns:
            crawl_results = crawl_results[
                crawl_results["ticker"].astype(str).str.upper().isin(master_tickers)
            ]

    covered = reports[["ticker", "year"]].drop_duplicates() if not reports.empty else pd.DataFrame(columns=["ticker", "year"])
    ticker_count = len(master["ticker"].drop_duplicates()) if not master.empty else 0

    coverage_rows: list[dict[str, object]] = []
    if not covered.empty:
        for year in sorted(covered["year"].dropna().astype(int).unique()):
            covered_for_year = covered[covered["year"].astype(int) == year]["ticker"].nunique()
            coverage_rows.append(
                {
                    "year": year,
                    "total_tickers": ticker_count,
                    "covered_tickers": covered_for_year,
                    "coverage_pct": round((covered_for_year / ticker_count) * 100, 2) if ticker_count else 0.0,
                }
            )
    coverage_by_year = pd.DataFrame(coverage_rows)
    coverage_by_year_path.parent.mkdir(parents=True, exist_ok=True)
    coverage_by_year.to_csv(coverage_by_year_path, index=False)

    family_rows: list[dict[str, object]] = []
    type_rows: list[dict[str, object]] = []
    if not crawl_results.empty:
        latest = (
            crawl_results.sort_index()
            .drop_duplicates(subset=["ticker", "year"], keep="last")
            .copy()
        )
        latest["year"] = pd.to_numeric(latest["year"], errors="coerce")
        latest = latest.dropna(subset=["year"])
        latest["year"] = latest["year"].astype(int)
        covered_pairs = {
            (str(row["ticker"]), int(row["year"]))
            for row in covered.to_dict(orient="records")
        }
        latest["effective_status"] = latest.apply(
            lambda row: (
                "downloaded"
                if (str(row["ticker"]), int(row["year"])) in covered_pairs
                else row["status"]
            ),
            axis=1,
        )
        latest["is_success"] = latest["effective_status"].eq("downloaded")
        grouped = (
            latest.groupby(["year", "source_family"], dropna=False)
            .agg(
                ticker_years=("ticker", "count"),
                downloaded=("is_success", "sum"),
            )
            .reset_index()
        )
        for row in grouped.to_dict(orient="records"):
            attempts = int(row["ticker_years"])
            downloaded_count = int(row["downloaded"])
            family_rows.append(
                {
                    "year": row["year"],
                    "source_family": row["source_family"] or "",
                    "ticker_years": attempts,
                    "downloaded": downloaded_count,
                    "success_rate_pct": round((downloaded_count / attempts) * 100, 2) if attempts else 0.0,
                }
            )
        type_grouped = (
            latest.groupby(["year", "source_url"], dropna=False)
            .agg(
                ticker_years=("ticker", "count"),
                downloaded=("is_success", "sum"),
            )
            .reset_index()
        )
        for row in type_grouped.to_dict(orient="records"):
            source_url = str(row["source_url"] or "")
            lowered = source_url.lower()
            if "hsx.vn" in lowered or "hnx.vn" in lowered or "stream.vnx.vn" in lowered or "owa.hnx.vn" in lowered:
                source_type = "exchange"
            elif "vietstock" in lowered or "fpts" in lowered or "phs.vn" in lowered or "fhsc.com.vn" in lowered:
                source_type = "credible_public_fallback"
            else:
                source_type = "official_ir"
            attempts = int(row["ticker_years"])
            downloaded_count = int(row["downloaded"])
            type_rows.append(
                {
                    "year": row["year"],
                    "source_type_group": source_type,
                    "ticker_years": attempts,
                    "downloaded": downloaded_count,
                    "success_rate_pct": round((downloaded_count / attempts) * 100, 2) if attempts else 0.0,
                }
            )
        outcome_columns = ["ticker", "year", "status", "reason", "source_family", "source_url"]
        latest["is_not_applicable"] = latest.apply(
            lambda row: _is_not_applicable_result(row, config_by_ticker),
            axis=1,
        )
        not_applicable = latest[
            latest["is_not_applicable"]
        ][outcome_columns].sort_values(["year", "ticker"])
        if not not_applicable.empty:
            not_applicable = not_applicable.assign(status="skipped")
        unresolved = latest[
            ~latest["effective_status"].eq("downloaded")
            & ~latest["is_not_applicable"]
        ][
            ["ticker", "year", "status", "reason", "source_family", "source_url"]
        ].sort_values(["year", "ticker"])
    else:
        unresolved = pd.DataFrame(columns=["ticker", "year", "status", "reason", "source_family", "source_url"])
        not_applicable = pd.DataFrame(columns=["ticker", "year", "status", "reason", "source_family", "source_url"])

    pd.DataFrame(family_rows).to_csv(coverage_by_source_family_path, index=False)
    if type_rows:
        source_type_frame = (
            pd.DataFrame(type_rows)
            .groupby(["year", "source_type_group"], dropna=False)
            .sum(numeric_only=True)
            .reset_index()
            .assign(
                success_rate_pct=lambda frame: frame.apply(
                    lambda row: round((row["downloaded"] / row["ticker_years"]) * 100, 2) if row["ticker_years"] else 0.0,
                    axis=1,
                )
            )
        )
    else:
        source_type_frame = pd.DataFrame(
            columns=["year", "source_type_group", "ticker_years", "downloaded", "success_rate_pct"]
        )
    source_type_frame.to_csv(coverage_by_source_type_path, index=False)
    unresolved.to_csv(unresolved_by_year_path, index=False)
    not_applicable.to_csv(not_applicable_by_year_path, index=False)

    lines = [
        "# Coverage Summary",
        "",
        f"- master_tickers: `{ticker_count}`",
        f"- covered_rows: `{len(covered)}`",
    ]
    if not coverage_by_year.empty:
        latest_year = int(coverage_by_year["year"].max())
        latest_row = coverage_by_year[coverage_by_year["year"] == latest_year].iloc[0]
        lines.append(
            f"- latest_year_coverage: `{latest_year}` => `{int(latest_row['covered_tickers'])}/{int(latest_row['total_tickers'])}` ({latest_row['coverage_pct']}%)"
        )
    lines.append(f"- unresolved_ticker_years: `{len(unresolved)}`")
    lines.append(f"- not_applicable_ticker_years: `{len(not_applicable)}`")
    coverage_summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _is_not_applicable_result(row: pd.Series, config_by_ticker: dict[str, CompanySourceConfig]) -> bool:
    """Return True when a crawl result reflects a registry year gap, not a runtime failure."""

    reason = str(row.get("reason", ""))
    status = str(row.get("status", ""))
    if reason in {"source_year_mismatch", "no_year_aligned_source", "pre_listing_year"} or status == "skipped":
        return True

    return False


def _filter_to_year_window(frame: pd.DataFrame, start_year: int | None, end_year: int | None) -> pd.DataFrame:
    """Filter a dataframe with a `year` column to the requested reporting window."""

    if frame.empty or "year" not in frame.columns or (start_year is None and end_year is None):
        return frame
    filtered = frame.copy()
    filtered["year"] = pd.to_numeric(filtered["year"], errors="coerce")
    filtered = filtered.dropna(subset=["year"])
    filtered["year"] = filtered["year"].astype(int)
    if start_year is not None:
        filtered = filtered[filtered["year"] >= start_year]
    if end_year is not None:
        filtered = filtered[filtered["year"] <= end_year]
    return filtered
