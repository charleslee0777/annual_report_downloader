from annual_report_crawler.batching import build_year_sequence, select_ticker_batch
import pytest


def test_build_year_sequence_supports_newest_first() -> None:
    assert build_year_sequence(2022, 2024, "newest") == [2024, 2023, 2022]
    assert build_year_sequence(2022, 2024, "oldest") == [2022, 2023, 2024]


def test_select_ticker_batch_returns_expected_slice() -> None:
    tickers = ["AAA", "BBB", "CCC", "DDD", "EEE"]
    selected, batch_index, total_batches = select_ticker_batch(tickers, batch_size=2, batch_index=2)
    assert selected == ["CCC", "DDD"]
    assert batch_index == 2
    assert total_batches == 3


def test_build_year_sequence_rejects_invalid_range() -> None:
    with pytest.raises(ValueError, match="start_year"):
        build_year_sequence(2025, 2024, "newest")
