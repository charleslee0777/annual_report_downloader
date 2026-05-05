from annual_report_crawler.utils.text import (
    contains_annual_report_keyword,
    contains_excluded_keyword,
    extract_report_years,
)


def test_contains_annual_report_keyword_supports_unicode_vietnamese() -> None:
    assert contains_annual_report_keyword("B\u00e1o c\u00e1o th\u01b0\u1eddng ni\u00ean n\u0103m 2024") is True


def test_contains_excluded_keyword_supports_unicode_vietnamese() -> None:
    assert contains_excluded_keyword("Ngh\u1ecb quy\u1ebft H\u1ed9i \u0111\u1ed3ng qu\u1ea3n tr\u1ecb") is True


def test_extract_report_years_ignores_upload_year_when_report_year_follows_keyword() -> None:
    value = "https://example.com/storage/2025/bao-cao-thuong-nien-2024-vn.pdf"

    assert extract_report_years(value) == {2024}


def test_extract_report_years_keeps_year_before_annual_keyword_when_no_later_year() -> None:
    value = "2024 Annual Report.pdf"

    assert extract_report_years(value) == {2024}
