"""Audit reports for registry, coverage drift, and broken sources."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from annual_report_crawler.models import CompanySourceConfig
from annual_report_crawler.source_years import config_has_year_eligible_source
from annual_report_crawler.utils.csvs import safe_read_csv


STALE_FAILURE_REASONS = {
    "robots_blocked",
    "ssl_error",
    "http_error",
    "no_candidate",
    "no_candidate_succeeded",
    "landing_page_only",
}
YEAR_GAP_REASONS = {
    "source_year_mismatch",
    "no_year_aligned_source",
    "pre_listing_year",
}


def generate_audit_reports(
    master_ticker_path: Path,
    reports_path: Path,
    crawl_results_path: Path,
    configs: tuple[CompanySourceConfig, ...],
    duplicates_path: Path,
    split_reports_path: Path,
    registry_health_path: Path,
    broken_sources_path: Path,
    stale_sources_path: Path,
    registry_drift_path: Path,
    coverage_alerts_path: Path,
    audit_summary_path: Path,
    start_year: int | None = None,
    end_year: int | None = None,
) -> None:
    """Write audit outputs for duplicates, stale sources, drift, and coverage alerts."""

    master = safe_read_csv(master_ticker_path)
    reports = safe_read_csv(reports_path)
    crawl_results = safe_read_csv(crawl_results_path)
    reports = _filter_to_year_window(reports, start_year, end_year)
    crawl_results = _filter_to_year_window(crawl_results, start_year, end_year)
    config_by_ticker = {config.ticker: config for config in configs}

    duplicates = pd.DataFrame()
    split_reports = pd.DataFrame()
    if not reports.empty:
        duplicates = reports.groupby("sha256", dropna=False).filter(lambda frame: len(frame) > 1).copy()
        split_reports = (
            reports.groupby(["ticker", "year"], dropna=False)
            .agg(
                report_count=("file_path", "count"),
                unique_hashes=("sha256", "nunique"),
            )
            .reset_index()
        )
        split_reports = split_reports[split_reports["report_count"] > 1]

    latest_results = _build_latest_results(crawl_results)
    covered_pairs = (
        {
            (str(row["ticker"]), int(row["year"]))
            for row in reports[["ticker", "year"]].drop_duplicates().to_dict(orient="records")
        }
        if not reports.empty
        else set()
    )
    success_years = _build_success_years(reports)
    attempted_years = _build_attempted_years(latest_results)
    year_gap_count = _count_year_gap_rows(latest_results, config_by_ticker)

    registry_rows: list[dict[str, object]] = []
    broken_rows: list[dict[str, object]] = []
    stale_rows: list[dict[str, object]] = []
    drift_rows: list[dict[str, object]] = []
    coverage_alert_rows: list[dict[str, object]] = []
    year_gap_rows: list[dict[str, object]] = []

    universe = sorted(master["ticker"].dropna().astype(str).unique()) if not master.empty else []
    for ticker in universe:
        config = config_by_ticker.get(ticker)
        ticker_results = latest_results[latest_results["ticker"] == ticker] if not latest_results.empty else latest_results.copy()
        latest_row = ticker_results.sort_values("year").tail(1)

        status = ""
        reason = ""
        source_family = ""
        source_url = ""
        latest_year = None
        has_coverage = False
        if not latest_row.empty:
            row = latest_row.iloc[0]
            latest_year = int(row["year"])
            status = str(row.get("status", ""))
            reason = str(row.get("reason", ""))
            source_family = str(row.get("source_family", ""))
            source_url = str(row.get("source_url", ""))
            has_coverage = (ticker, latest_year) in covered_pairs

        registry_status = config.registry_status if config else "needs_review"
        source_confidence = config.source_confidence if config else "needs_review"
        listing_start_year = config.listing_start_year if config else None
        preferred_source_family = config.preferred_source_family if config else ""
        official_count = len(config.official_sources) if config else 0
        exchange_count = len(config.exchange_sources) if config else 0
        fallback_count = len(config.fallback_sources) if config else 0
        known_domain_count = len(config.known_domains) if config else 0
        stale_registry = registry_status == "verified" and official_count == 0 and exchange_count == 0
        unresolved_verified = bool(latest_year is not None and not has_coverage and registry_status == "verified")

        registry_rows.append(
            {
                "ticker": ticker,
                "registry_status": registry_status,
                "source_confidence": source_confidence,
                "listing_start_year": listing_start_year or "",
                "preferred_source_family": preferred_source_family,
                "official_source_count": official_count,
                "exchange_source_count": exchange_count,
                "fallback_source_count": fallback_count,
                "latest_year": latest_year or "",
                "latest_status": status,
                "latest_reason": reason,
                "has_coverage": has_coverage,
                "stale_registry": stale_registry,
                "unresolved_verified": unresolved_verified,
            }
        )

        has_year_gap = False
        if latest_year is not None and config is not None:
            has_year_gap = reason in YEAR_GAP_REASONS or not config_has_year_eligible_source(config, latest_year)

        if latest_year is not None and not has_coverage and not has_year_gap and status != "skipped":
            broken_rows.append(
                {
                    "ticker": ticker,
                    "year": latest_year,
                    "registry_status": registry_status,
                    "source_confidence": source_confidence,
                    "source_family": source_family,
                    "status": status,
                    "reason": reason,
                    "source_url": source_url,
                }
            )
        elif latest_year is not None and has_year_gap:
            year_gap_rows.append(
                {
                    "ticker": ticker,
                    "year": latest_year,
                    "registry_status": registry_status,
                    "source_confidence": source_confidence,
                    "source_family": source_family,
                    "status": status,
                    "reason": reason,
                    "source_url": source_url,
                }
            )

        drift_rows.extend(
            _build_registry_drift_rows(
                ticker=ticker,
                registry_status=registry_status,
                preferred_source_family=preferred_source_family,
                official_count=official_count,
                exchange_count=exchange_count,
                fallback_count=fallback_count,
                known_domain_count=known_domain_count,
                source_config_exists=config is not None,
                in_default_batch=bool(
                    master.loc[master["ticker"] == ticker, "in_default_batch"].astype(bool).any()
                )
                if not master.empty and "in_default_batch" in master.columns
                else False,
            )
        )

        stale_rows.extend(
            _build_stale_source_rows(
                ticker=ticker,
                registry_status=registry_status,
                latest_year=latest_year,
                latest_status=status,
                latest_reason=reason,
                source_family=source_family,
                source_url=source_url,
                official_count=official_count,
                exchange_count=exchange_count,
                ticker_results=ticker_results,
                has_latest_coverage=has_coverage,
            )
        )

        coverage_alert_rows.extend(
            _build_coverage_alert_rows(
                ticker=ticker,
                success_years=success_years.get(ticker, []),
                attempted_years=attempted_years.get(ticker, []),
            )
        )

    _ensure_frame(
        duplicates,
        ["ticker", "year", "sha256", "file_path"],
    ).to_csv(duplicates_path, index=False)
    _ensure_frame(
        split_reports,
        ["ticker", "year", "report_count", "unique_hashes"],
    ).to_csv(split_reports_path, index=False)
    _ensure_frame(
        pd.DataFrame(registry_rows),
        [
            "ticker",
            "registry_status",
            "source_confidence",
            "listing_start_year",
            "preferred_source_family",
            "official_source_count",
            "exchange_source_count",
            "fallback_source_count",
            "latest_year",
            "latest_status",
            "latest_reason",
            "has_coverage",
            "stale_registry",
            "unresolved_verified",
        ],
    ).to_csv(registry_health_path, index=False)
    _ensure_frame(
        pd.DataFrame(broken_rows),
        ["ticker", "year", "registry_status", "source_confidence", "source_family", "status", "reason", "source_url"],
    ).to_csv(broken_sources_path, index=False)
    _ensure_frame(
        pd.DataFrame(stale_rows),
        ["ticker", "year", "stale_rule", "severity", "reason", "source_family", "source_url", "recommended_action"],
    ).to_csv(stale_sources_path, index=False)
    _ensure_frame(
        pd.DataFrame(drift_rows),
        ["ticker", "drift_rule", "severity", "recommended_action"],
    ).to_csv(registry_drift_path, index=False)
    _ensure_frame(
        pd.DataFrame(coverage_alert_rows),
        ["ticker", "alert_type", "severity", "years", "recommended_action"],
    ).to_csv(coverage_alerts_path, index=False)

    duplicate_hashes = duplicates["sha256"].nunique() if not duplicates.empty else 0
    split_count = len(split_reports)
    broken_count = len(broken_rows)
    stale_count = len(stale_rows)
    drift_count = len(drift_rows)
    coverage_alert_count = len(coverage_alert_rows)
    audit_summary_path.write_text(
        "\n".join(
            [
                "# Audit Summary",
                "",
                f"- duplicate_hash_groups: `{duplicate_hashes}`",
                f"- split_report_ticker_years: `{split_count}`",
                f"- stale_source_alerts: `{stale_count}`",
                f"- registry_drift_alerts: `{drift_count}`",
                f"- coverage_alerts: `{coverage_alert_count}`",
                f"- unresolved_latest_rows: `{broken_count}`",
                f"- year_gap_registry_rows: `{year_gap_count}`",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def _build_latest_results(crawl_results: pd.DataFrame) -> pd.DataFrame:
    """Return latest per ticker-year crawl results with normalized years."""

    if crawl_results.empty:
        return pd.DataFrame(columns=["ticker", "year", "status", "reason", "source_family", "source_url"])
    latest_results = crawl_results.sort_index().drop_duplicates(subset=["ticker", "year"], keep="last").copy()
    latest_results["year"] = pd.to_numeric(latest_results["year"], errors="coerce")
    latest_results = latest_results.dropna(subset=["year"])
    latest_results["year"] = latest_results["year"].astype(int)
    return latest_results


def _build_success_years(reports: pd.DataFrame) -> dict[str, list[int]]:
    """Map tickers to covered years."""

    if reports.empty:
        return {}
    frame = reports.copy()
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce")
    frame = frame.dropna(subset=["year"])
    frame["year"] = frame["year"].astype(int)
    return {
        str(ticker): sorted(group["year"].astype(int).unique().tolist())
        for ticker, group in frame.groupby("ticker", dropna=False)
    }


def _build_attempted_years(latest_results: pd.DataFrame) -> dict[str, list[int]]:
    """Map tickers to attempted years from crawl outcomes."""

    if latest_results.empty:
        return {}
    return {
        str(ticker): sorted(group["year"].astype(int).unique().tolist())
        for ticker, group in latest_results.groupby("ticker", dropna=False)
    }


def _count_year_gap_rows(
    latest_results: pd.DataFrame,
    config_by_ticker: dict[str, CompanySourceConfig],
) -> int:
    """Count ticker-year rows that are registry year gaps rather than runtime failures."""

    if latest_results.empty:
        return 0
    count = 0
    for row in latest_results.to_dict(orient="records"):
        config = config_by_ticker.get(str(row.get("ticker", "")).upper())
        year = row.get("year")
        if config is None or year in ("", None):
            continue
        reason = str(row.get("reason", ""))
        if reason in YEAR_GAP_REASONS or (
            config.listing_start_year is not None and int(year) < config.listing_start_year
        ) or not config_has_year_eligible_source(config, int(year)):
            count += 1
    return count


def _build_registry_drift_rows(
    *,
    ticker: str,
    registry_status: str,
    preferred_source_family: str,
    official_count: int,
    exchange_count: int,
    fallback_count: int,
    known_domain_count: int,
    source_config_exists: bool,
    in_default_batch: bool,
) -> list[dict[str, str]]:
    """Build registry drift alerts for one ticker."""

    rows: list[dict[str, str]] = []
    if in_default_batch and not source_config_exists:
        rows.append(
            {
                "ticker": ticker,
                "drift_rule": "missing_registry_entry",
                "severity": "high",
                "recommended_action": "add a verified registry entry for the ticker",
            }
        )
    if source_config_exists and not preferred_source_family:
        rows.append(
            {
                "ticker": ticker,
                "drift_rule": "missing_preferred_source_family",
                "severity": "medium",
                "recommended_action": "set a preferred source family in the registry",
            }
        )
    if registry_status == "verified" and official_count == 0 and exchange_count == 0:
        rows.append(
            {
                "ticker": ticker,
                "drift_rule": "verified_without_primary_sources",
                "severity": "high",
                "recommended_action": "add at least one official or exchange source",
            }
        )
    if source_config_exists and known_domain_count == 0 and (official_count > 0 or exchange_count > 0 or fallback_count > 0):
        rows.append(
            {
                "ticker": ticker,
                "drift_rule": "missing_known_domains",
                "severity": "medium",
                "recommended_action": "add known domains for adapter allowlists",
            }
        )
    return rows


def _build_stale_source_rows(
    *,
    ticker: str,
    registry_status: str,
    latest_year: int | None,
    latest_status: str,
    latest_reason: str,
    source_family: str,
    source_url: str,
    official_count: int,
    exchange_count: int,
    ticker_results: pd.DataFrame,
    has_latest_coverage: bool,
) -> list[dict[str, object]]:
    """Build stale-source alerts for one ticker."""

    rows: list[dict[str, object]] = []
    if latest_year is None:
        return rows

    if registry_status == "verified" and official_count == 0 and exchange_count == 0:
        rows.append(
            {
                "ticker": ticker,
                "year": latest_year,
                "stale_rule": "missing_primary_source",
                "severity": "high",
                "reason": "verified registry entry has no official or exchange source",
                "source_family": source_family,
                "source_url": source_url,
                "recommended_action": "seed a fresh primary source before rerunning",
            }
        )

    if not has_latest_coverage and latest_reason in STALE_FAILURE_REASONS:
        rows.append(
            {
                "ticker": ticker,
                "year": latest_year,
                "stale_rule": "latest_failure_on_primary_path",
                "severity": "medium",
                "reason": latest_reason,
                "source_family": source_family,
                "source_url": source_url,
                "recommended_action": "review source accessibility or add an alternative source",
            }
        )

    if not ticker_results.empty and "source_url" in ticker_results.columns and "reason" in ticker_results.columns:
        repeated_failures = ticker_results[
            ticker_results["reason"].astype(str).isin(STALE_FAILURE_REASONS)
            & ticker_results["source_url"].astype(str).ne("")
        ]
        if not repeated_failures.empty:
            counts = (
                repeated_failures.groupby("source_url", dropna=False)
                .agg(year_count=("year", "nunique"))
                .reset_index()
            )
            stale_urls = counts[counts["year_count"] >= 2]
            for stale_row in stale_urls.to_dict(orient="records"):
                rows.append(
                    {
                        "ticker": ticker,
                        "year": latest_year,
                        "stale_rule": "repeated_multi_year_failure",
                        "severity": "medium",
                        "reason": f"same source failed across {int(stale_row['year_count'])} years",
                        "source_family": source_family,
                        "source_url": str(stale_row["source_url"]),
                        "recommended_action": "retire or replace the repeated failing source",
                    }
                )
    return rows


def _build_coverage_alert_rows(
    *,
    ticker: str,
    success_years: list[int],
    attempted_years: list[int],
) -> list[dict[str, str]]:
    """Build cross-year coverage alerts for one ticker."""

    rows: list[dict[str, str]] = []
    if not attempted_years:
        return rows

    if success_years:
        covered = set(success_years)
        attempted = set(attempted_years)
        interior_gaps = [
            year
            for year in range(min(success_years), max(success_years) + 1)
            if year in attempted and year not in covered
        ]
        if interior_gaps:
            rows.append(
                {
                    "ticker": ticker,
                    "alert_type": "interior_coverage_gap",
                    "severity": "medium",
                    "years": ",".join(str(year) for year in interior_gaps),
                    "recommended_action": "backfill missing years between existing successful downloads",
                }
            )

        latest_attempt = max(attempted_years)
        if latest_attempt not in covered and any(year < latest_attempt for year in success_years):
            rows.append(
                {
                    "ticker": ticker,
                    "alert_type": "latest_year_regression",
                    "severity": "high",
                    "years": str(latest_attempt),
                    "recommended_action": "prioritize the latest unresolved year before deeper backfill",
                }
            )
    return rows


def _ensure_frame(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Return a dataframe that always contains the requested columns."""

    if frame.empty:
        return pd.DataFrame(columns=columns)
    return frame.reindex(columns=columns)


def _filter_to_year_window(frame: pd.DataFrame, start_year: int | None, end_year: int | None) -> pd.DataFrame:
    """Filter a dataframe with a `year` column to the requested audit window."""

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
