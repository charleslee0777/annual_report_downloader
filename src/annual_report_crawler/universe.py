"""Ticker universe loading and batch-file generation."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from math import ceil
from pathlib import Path


REQUIRED_MASTER_COLUMNS = {"ticker"}
OPTIONAL_MASTER_COLUMNS = {
    "company_name",
    "exchange",
    "sector",
    "registry_status",
    "priority_group",
    "official_website",
    "ir_url",
}


@dataclass(frozen=True, slots=True)
class TickerUniverse:
    """Normalized ticker universe loaded from a CSV master file."""

    tickers: list[str]
    rows: list[dict[str, str]]


def load_tickers_from_txt(path: Path) -> list[str]:
    """Load one ticker per line from a text file."""

    with path.open("r", encoding="utf-8") as handle:
        return _dedupe_tickers(line.strip().upper() for line in handle if line.strip())


def load_ticker_universe_from_csv(
    path: Path,
    *,
    priority_group: str = "",
    registry_status: str = "",
) -> TickerUniverse:
    """Load and validate a master ticker CSV."""

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = {name.strip() for name in reader.fieldnames or []}
        missing = REQUIRED_MASTER_COLUMNS - fieldnames
        if missing:
            raise ValueError(f"tickers master CSV missing required columns: {', '.join(sorted(missing))}")

        normalized_rows: list[dict[str, str]] = []
        for raw_row in reader:
            row = {str(key).strip(): str(value or "").strip() for key, value in raw_row.items()}
            ticker = row.get("ticker", "").upper()
            if not ticker:
                continue
            row["ticker"] = ticker
            if priority_group and row.get("priority_group", "").lower() != priority_group.lower():
                continue
            if registry_status and row.get("registry_status", "").lower() != registry_status.lower():
                continue
            normalized_rows.append(row)

    seen: set[str] = set()
    deduped_rows: list[dict[str, str]] = []
    for row in normalized_rows:
        ticker = row["ticker"]
        if ticker in seen:
            continue
        seen.add(ticker)
        deduped_rows.append(row)
    return TickerUniverse(tickers=[row["ticker"] for row in deduped_rows], rows=deduped_rows)


def write_ticker_batch_files(
    tickers: list[str],
    output_dir: Path,
    *,
    batch_size: int = 25,
    prefix: str = "batch",
) -> list[Path]:
    """Write one-ticker-per-line batch files from a ticker list."""

    normalized = _dedupe_tickers(ticker.upper() for ticker in tickers if ticker.strip())
    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero")
    output_dir.mkdir(parents=True, exist_ok=True)
    total_batches = max(1, ceil(len(normalized) / batch_size))
    paths: list[Path] = []
    for batch_number in range(1, total_batches + 1):
        start = (batch_number - 1) * batch_size
        batch_tickers = normalized[start : start + batch_size]
        path = output_dir / f"{prefix}_{batch_number:03d}.txt"
        path.write_text("\n".join(batch_tickers) + ("\n" if batch_tickers else ""), encoding="utf-8")
        paths.append(path)
    return paths


def _dedupe_tickers(tickers: object) -> list[str]:
    """Normalize and dedupe tickers while preserving order."""

    seen: set[str] = set()
    normalized: list[str] = []
    for ticker in tickers:
        value = str(ticker).strip().upper()
        if not value or value in seen:
            continue
        seen.add(value)
        normalized.append(value)
    return normalized
