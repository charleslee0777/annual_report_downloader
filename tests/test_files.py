from annual_report_crawler.utils.files import build_standard_report_filename, sanitize_filename


def test_sanitize_filename_replaces_invalid_characters() -> None:
    assert sanitize_filename(' Bao cao: thuong nien/2024? ') == "Bao_cao__thuong_nien_2024"


def test_sanitize_filename_strips_pdf_extension() -> None:
    assert sanitize_filename("Annual Report 2024.pdf") == "Annual_Report_2024"


def test_build_standard_report_filename_uses_ticker_year_pattern() -> None:
    assert build_standard_report_filename("vnm", 2024) == "VNM_2024"
    assert build_standard_report_filename("vnm", 2024, 2) == "VNM_2024_2"
