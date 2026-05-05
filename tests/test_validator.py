from unittest.mock import patch

from annual_report_crawler.validator import inspect_pdf_content


class FakePage:
    def __init__(self, text: str) -> None:
        self._text = text

    def extract_text(self) -> str:
        return self._text


class FakeReader:
    def __init__(self, pages: list[FakePage]) -> None:
        self.pages = pages


def test_inspect_pdf_content_rejects_financial_statements_only() -> None:
    with patch(
        "annual_report_crawler.validator.PdfReader",
        return_value=FakeReader([FakePage("Consolidated financial statements for 2024")]),
    ):
        looks_valid, language = inspect_pdf_content(b"%PDF-1.4 fake")

    assert looks_valid is False
    assert language in {"en", "unknown"}
