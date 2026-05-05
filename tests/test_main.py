import pytest

from main import parse_args


def test_parse_args_defaults_to_headless_true() -> None:
    args = parse_args([])
    assert args.headless is True


def test_parse_args_supports_no_headless_flag() -> None:
    args = parse_args(["--no-headless"])
    assert args.headless is False


def test_parse_args_rejects_invalid_year_range() -> None:
    with pytest.raises(SystemExit):
        parse_args(["--start-year", "2025", "--end-year", "2024"])


def test_parse_args_supports_master_csv_and_batch_generation_flags() -> None:
    args = parse_args(
        [
            "--tickers-master-file",
            "data/tickers_master.csv",
            "--master-priority-group",
            "p0",
            "--generate-batch-files",
            "--batch-file-size",
            "25",
        ]
    )

    assert args.tickers_master_file == "data/tickers_master.csv"
    assert args.master_priority_group == "p0"
    assert args.generate_batch_files is True
    assert args.batch_file_size == 25
    assert args.exchange_challenge_policy == "strict"


def test_parse_args_rejects_invalid_batch_file_size() -> None:
    with pytest.raises(SystemExit):
        parse_args(["--generate-batch-files", "--batch-file-size", "0"])
