"""Helpers for multi-year and batched crawl execution."""

from __future__ import annotations

from math import ceil


def build_year_sequence(start_year: int, end_year: int, order: str = "newest") -> list[int]:
    """Return crawl years ordered for incremental or backfill runs."""

    if start_year > end_year:
        raise ValueError("start_year must be less than or equal to end_year")
    years = list(range(start_year, end_year + 1))
    if order == "newest":
        years.reverse()
    return years


def select_ticker_batch(
    tickers: list[str],
    batch_size: int | None = None,
    batch_index: int = 1,
) -> tuple[list[str], int, int]:
    """Return one 1-based batch of tickers plus batch metadata."""

    normalized = [ticker.upper() for ticker in tickers]
    if not batch_size or batch_size <= 0:
        return normalized, 1, 1

    total_batches = max(1, ceil(len(normalized) / batch_size))
    bounded_index = max(1, min(batch_index, total_batches))
    start = (bounded_index - 1) * batch_size
    end = start + batch_size
    return normalized[start:end], bounded_index, total_batches
