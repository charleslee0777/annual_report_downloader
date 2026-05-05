from pathlib import Path

import pytest

from annual_report_crawler.universe import (
    load_ticker_universe_from_csv,
    load_tickers_from_txt,
    write_ticker_batch_files,
)


def test_load_tickers_from_txt_dedupes_and_uppercases(tmp_path: Path) -> None:
    path = tmp_path / "tickers.txt"
    path.write_text("aaa\nBBB\naaa\n\n", encoding="utf-8")

    assert load_tickers_from_txt(path) == ["AAA", "BBB"]


def test_load_ticker_universe_from_csv_filters_priority_group(tmp_path: Path) -> None:
    path = tmp_path / "tickers_master.csv"
    path.write_text(
        "\n".join(
            [
                "ticker,company_name,exchange,priority_group,registry_status",
                "aaa,AAA Corp,HOSE,p0,verified",
                "BBB,BBB Corp,HNX,p1,needs_review",
                "AAA,Duplicate,HOSE,p0,verified",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    universe = load_ticker_universe_from_csv(path, priority_group="p0")

    assert universe.tickers == ["AAA"]
    assert universe.rows[0]["company_name"] == "AAA Corp"


def test_load_ticker_universe_from_csv_requires_ticker_column(tmp_path: Path) -> None:
    path = tmp_path / "tickers_master.csv"
    path.write_text("symbol,company_name\nAAA,AAA Corp\n", encoding="utf-8")

    with pytest.raises(ValueError, match="ticker"):
        load_ticker_universe_from_csv(path)


def test_write_ticker_batch_files_writes_txt_batches(tmp_path: Path) -> None:
    paths = write_ticker_batch_files(["aaa", "BBB", "CCC"], tmp_path, batch_size=2)

    assert [path.name for path in paths] == ["batch_001.txt", "batch_002.txt"]
    assert paths[0].read_text(encoding="utf-8").splitlines() == ["AAA", "BBB"]
    assert paths[1].read_text(encoding="utf-8").splitlines() == ["CCC"]


def test_write_ticker_batch_files_rejects_invalid_batch_size(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="batch_size"):
        write_ticker_batch_files(["AAA"], tmp_path, batch_size=0)
