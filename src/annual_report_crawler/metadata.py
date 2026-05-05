"""Metadata writer for downloaded reports."""

from __future__ import annotations

from pathlib import Path
from threading import Lock
from uuid import uuid4

import pandas as pd

from annual_report_crawler.models import CrawlOutcome, ReportRecord, RunStateRecord
from annual_report_crawler.utils.csvs import safe_read_csv
from annual_report_crawler.utils.files import build_standard_report_filename


class MetadataWriter:
    """Append report metadata to a CSV file while avoiding duplicates."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def exists(self, ticker: str, year: int, sha256: str) -> bool:
        """Return True when the same report already exists in metadata."""

        with self._lock:
            if not self.path.exists():
                return False
            frame = safe_read_csv(self.path)
            if frame.empty:
                return False
            mask = (
                (frame["ticker"] == ticker)
                & (frame["year"] == year)
                & (frame["sha256"] == sha256)
            )
            return bool(mask.any())

    def has_ticker_year(self, ticker: str, year: int) -> bool:
        """Return True when the ticker-year pair already has a saved record."""

        with self._lock:
            if not self.path.exists():
                return False
            frame = safe_read_csv(self.path)
            if frame.empty:
                return False
            mask = (frame["ticker"] == ticker) & (frame["year"] == year)
            return bool(mask.any())

    def append(self, record: ReportRecord) -> None:
        """Append a single record to the metadata file."""

        with self._lock:
            row = pd.DataFrame([record.to_dict()])
            if self.path.exists():
                existing = safe_read_csv(self.path)
                combined = pd.concat([existing, row], ignore_index=True)
                combined = combined.drop_duplicates(subset=["ticker", "year", "sha256"])
            else:
                combined = row
            combined.to_csv(self.path, index=False)

    def get_existing_record(self, ticker: str, year: int, sha256: str) -> ReportRecord | None:
        """Return an existing record for the same ticker-year-sha256, if any."""

        with self._lock:
            if not self.path.exists():
                return None
            frame = safe_read_csv(self.path)
            if frame.empty:
                return None
            mask = (
                (frame["ticker"] == ticker)
                & (frame["year"] == year)
                & (frame["sha256"] == sha256)
            )
            if not mask.any():
                return None
            row = frame.loc[mask].iloc[0].to_dict()
            return ReportRecord(
                ticker=str(row["ticker"]),
                company_name=str(row.get("company_name", "")),
                year=int(row["year"]),
                source_url=str(row.get("source_url", "")),
                document_title=str(row.get("document_title", "")),
                file_path=str(row.get("file_path", "")),
                file_size=int(row.get("file_size", 0)),
                sha256=str(row.get("sha256", "")),
                download_status=str(row.get("download_status", "downloaded")),
                http_status=int(row.get("http_status", 0)),
                detected_language=str(row.get("detected_language", "")),
                created_at=str(row.get("created_at", "")),
            )

    def next_sequence_for_ticker_year(self, ticker: str, year: int) -> int:
        """Return the next filename sequence for a ticker-year group."""

        with self._lock:
            if not self.path.exists():
                return 1
            frame = safe_read_csv(self.path)
            if frame.empty:
                return 1
            mask = (frame["ticker"] == ticker) & (frame["year"] == year)
            return int(mask.sum()) + 1


class CrawlResultWriter:
    """Append per ticker-year crawl outcomes to a CSV file."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def append(self, outcome: CrawlOutcome) -> None:
        """Append or replace the outcome row for one ticker-year."""

        with self._lock:
            row = pd.DataFrame([outcome.to_dict()])
            if self.path.exists():
                existing = safe_read_csv(self.path)
                combined = pd.concat([existing, row], ignore_index=True)
                combined = combined.drop_duplicates(subset=["ticker", "year"], keep="last")
            else:
                combined = row
            combined.to_csv(self.path, index=False)


class RunStateWriter:
    """Persist fine-grained resume checkpoints for batch runs."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def append(self, record: RunStateRecord) -> None:
        """Append or replace a run-state row for one stage checkpoint."""

        with self._lock:
            row = pd.DataFrame([record.to_dict()])
            if self.path.exists():
                existing = safe_read_csv(self.path)
                combined = pd.concat([existing, row], ignore_index=True)
                combined = combined.drop_duplicates(
                    subset=["ticker", "year", "source_family", "stage"],
                    keep="last",
                )
            else:
                combined = row
            combined.to_csv(self.path, index=False)

    def has_completed_state(self, ticker: str, year: int, source_family: str) -> bool:
        """Return True when a ticker/year/source-family has a terminal checkpoint."""

        with self._lock:
            if not self.path.exists():
                return False
            frame = safe_read_csv(self.path)
            if frame.empty:
                return False
            mask = (
                (frame["ticker"] == ticker)
                & (frame["year"] == year)
                & (frame["source_family"].fillna("") == source_family)
                & (frame["stage"] == "completed")
            )
            return bool(mask.any())

    def terminal_attempt_count(self, ticker: str, year: int) -> int:
        """Return the number of completed-stage attempts for a ticker-year."""

        with self._lock:
            if not self.path.exists():
                return 0
            frame = safe_read_csv(self.path)
            if frame.empty:
                return 0
            mask = (
                (frame["ticker"] == ticker)
                & (frame["year"] == year)
                & (frame["stage"] == "completed")
            )
            return int(mask.sum())


def normalize_report_file_names(
    metadata_path: Path,
    crawl_results_path: Path | None = None,
) -> dict[str, str]:
    """Rename downloaded report files to the standard {ticker}_{year}[_n].pdf pattern."""

    if not metadata_path.exists():
        return {}

    frame = safe_read_csv(metadata_path)
    if frame.empty:
        return {}

    frame = frame.copy()
    frame["_created_at_sort"] = frame["created_at"].fillna("")
    frame["_file_path_sort"] = frame["file_path"].fillna("")
    frame = frame.sort_values(["ticker", "year", "_created_at_sort", "_file_path_sort"]).reset_index(drop=True)

    rename_map: dict[str, str] = {}
    counters: dict[tuple[str, int], int] = {}
    for index, row in frame.iterrows():
        ticker = str(row["ticker"])
        year = int(row["year"])
        key = (ticker, year)
        counters[key] = counters.get(key, 0) + 1
        sequence = counters[key]
        current_path = Path(str(row["file_path"]))
        target_path = current_path.parent / f"{build_standard_report_filename(ticker, year, sequence)}.pdf"
        frame.at[index, "file_path"] = str(target_path)
        if str(current_path) != str(target_path):
            rename_map[str(current_path)] = str(target_path)

    temp_map: dict[Path, Path] = {}
    for old_str, new_str in rename_map.items():
        old_path = Path(old_str)
        if not old_path.exists():
            continue
        temp_path = old_path.with_name(f"{old_path.stem}.tmp-{uuid4().hex}{old_path.suffix}")
        old_path.rename(temp_path)
        temp_map[temp_path] = Path(new_str)

    for temp_path, final_path in temp_map.items():
        final_path.parent.mkdir(parents=True, exist_ok=True)
        if final_path.exists():
            final_path.unlink()
        temp_path.rename(final_path)

    frame = frame.drop(columns=["_created_at_sort", "_file_path_sort"])
    frame.to_csv(metadata_path, index=False)

    if crawl_results_path is not None and crawl_results_path.exists():
        crawl_frame = safe_read_csv(crawl_results_path)
        if not crawl_frame.empty and "downloaded_file" in crawl_frame.columns:
            crawl_frame["downloaded_file"] = crawl_frame["downloaded_file"].replace(rename_map)
            crawl_frame.to_csv(crawl_results_path, index=False)

    return rename_map
