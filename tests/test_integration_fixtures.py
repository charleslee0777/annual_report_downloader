import logging
from pathlib import Path

from annual_report_crawler.models import CompanySourceConfig, SourceDefinition
from annual_report_crawler.parser import extract_report_links
from annual_report_crawler.source_adapters import (
    BankIrAdapter,
    DisclosureAttachmentAdapter,
    MicrositeAnnualReportAdapter,
    StaticPdfCdnAdapter,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures"


class FakeResponse:
    def __init__(self, text: str, url: str) -> None:
        self.text = text
        self.url = url
        self.content = text.encode("utf-8")
        self.status_code = 200

    def raise_for_status(self) -> None:
        return None


class RoutedHttpClient:
    def __init__(self, routes: dict[str, str]) -> None:
        self.routes = routes

    def can_fetch(self, url: str) -> bool:
        return True

    def get(self, url: str) -> FakeResponse:
        return FakeResponse(self.routes[url], url)


def test_bank_ir_adapter_with_realistic_fixture_follows_detail_page() -> None:
    listing_html = (FIXTURES_DIR / "bank_ir_realistic.html").read_text(encoding="utf-8")
    detail_html = (FIXTURES_DIR / "bank_ir_detail_realistic.html").read_text(encoding="utf-8")
    adapter = BankIrAdapter(
        http_client=RoutedHttpClient(
            {
                "https://example.com/investor/reports": listing_html,
                "https://example.com/en/investor-relations/annual-report-2024": detail_html,
            }
        ),  # type: ignore[arg-type]
        logger=logging.getLogger("test_bank_fixture"),
        headless=True,
        max_discovery_depth=2,
    )
    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        official_sources=(
            SourceDefinition(
                url="https://example.com/investor/reports",
                source_type="official_ir",
                label="Investor reports",
                source_family="bank_ir",
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2024)

    assert any(candidate.url.endswith("company-annual-report-2024.pdf") for candidate in candidates)
    assert all("financial-statements" not in candidate.url for candidate in candidates)
    assert all(not candidate.url.endswith("/investor/reports") for candidate in candidates)
    assert all(not candidate.url.endswith("/en/investor-relations/annual-report-2024") for candidate in candidates)
    assert mismatches == 0
    assert eligible == 1


def test_disclosure_attachment_adapter_with_realistic_fixture_extracts_pdf() -> None:
    html = (FIXTURES_DIR / "disclosure_attachment_realistic.html").read_text(encoding="utf-8")
    adapter = DisclosureAttachmentAdapter(
        http_client=RoutedHttpClient({"https://example.com/disclosure/annual-report": html}),  # type: ignore[arg-type]
        logger=logging.getLogger("test_disclosure_fixture"),
        headless=True,
        max_discovery_depth=2,
    )
    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        official_sources=(
            SourceDefinition(
                url="https://example.com/disclosure/annual-report",
                source_type="official_ir",
                label="Disclosure annual report",
                source_family="disclosure_attachment",
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2024)

    assert len(candidates) == 1
    assert candidates[0].url.endswith("company-annual-report-2024-en.pdf")
    assert mismatches == 0
    assert eligible == 1


def test_microsite_fixture_extracts_pdf_from_data_src() -> None:
    html = (FIXTURES_DIR / "microsite_realistic.html").read_text(encoding="utf-8")
    adapter = MicrositeAnnualReportAdapter(
        http_client=RoutedHttpClient(
            {
                "https://example.com/annual-report": html,
                "https://example.com/annual-report-2024": html,
            }
        ),  # type: ignore[arg-type]
        logger=logging.getLogger("test_microsite_fixture"),
        headless=True,
        max_discovery_depth=2,
    )
    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        official_sources=(
            SourceDefinition(
                url="https://example.com/annual-report",
                source_type="official_ir",
                label="Microsite annual report",
                source_family="microsite_annual_report",
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2024)

    assert any(candidate.candidate_kind == "direct_pdf" for candidate in candidates)
    assert any(candidate.url.endswith("microsite-annual-report-2024.pdf") for candidate in candidates)
    assert mismatches == 0
    assert eligible == 1


def test_parser_realistic_next_data_fixture_filters_non_annual_documents() -> None:
    html = (FIXTURES_DIR / "disclosure_next_data_realistic.html").read_text(encoding="utf-8")

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/disclosure",
        ticker="ABC",
        year=2024,
    )

    assert len(candidates) == 1
    assert candidates[0].url.endswith("annual-report-2024.pdf")


def test_static_pdf_cdn_adapter_treats_direct_pdf_source_as_candidate() -> None:
    adapter = StaticPdfCdnAdapter(
        http_client=RoutedHttpClient({}),  # type: ignore[arg-type]
        logger=logging.getLogger("test_static_pdf_fixture"),
        headless=True,
        max_discovery_depth=2,
    )
    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        official_sources=(
            SourceDefinition(
                url="https://cdn.example.com/reports/ABC-annual-report-2024.pdf",
                source_type="official_ir",
                label="ABC annual report 2024 PDF",
                source_family="static_pdf_cdn",
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2024)

    assert len(candidates) == 1
    assert candidates[0].candidate_kind == "direct_pdf"
    assert candidates[0].url.endswith("ABC-annual-report-2024.pdf")
    assert mismatches == 0
    assert eligible == 1


def test_bank_ir_adapter_filters_undefined_urls_from_archive_pages() -> None:
    html = """
    <html>
      <head><title>Annual reports</title></head>
      <body>
        <a href="undefined">Annual Report 2022</a>
        <a href="/en/nha-dau-tu/bao-cao-thuong-nien/bao-cao-thuong-nien-seabank-2022">Annual Report 2022</a>
      </body>
    </html>
    """
    adapter = BankIrAdapter(
        http_client=RoutedHttpClient(
            {
                "https://example.com/en/nha-dau-tu/bao-cao-thuong-nien": html,
                "https://example.com/en/nha-dau-tu/bao-cao-thuong-nien/bao-cao-thuong-nien-seabank-2022": html,
            }
        ),  # type: ignore[arg-type]
        logger=logging.getLogger("test_bank_ir_undefined_filter"),
        headless=True,
        max_discovery_depth=2,
    )
    config = CompanySourceConfig(
        ticker="SSB",
        company_name="SeABank",
        official_sources=(
            SourceDefinition(
                url="https://example.com/en/nha-dau-tu/bao-cao-thuong-nien",
                source_type="official_ir",
                label="SeABank annual reports",
                source_family="bank_ir",
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2022)

    assert mismatches == 0
    assert eligible == 1
    assert all("undefined" not in candidate.url for candidate in candidates)


def test_bank_ir_adapter_prefers_pdf_from_year_detail_over_archive_shells() -> None:
    listing_html = """
    <html>
      <body>
        <a href="/en/nha-dau-tu/bao-cao-thuong-nien">Annual Reports</a>
        <a href="/en/nha-dau-tu/bao-cao-thuong-nien/bao-cao-thuong-nien-seabank-2023">Annual Report 2023</a>
      </body>
    </html>
    """
    detail_html = """
    <html>
      <body>
        <a href="/files/seabank-annual-report-2023.pdf">Download PDF</a>
      </body>
    </html>
    """
    adapter = BankIrAdapter(
        http_client=RoutedHttpClient(
            {
                "https://example.com/en/nha-dau-tu/bao-cao-thuong-nien": listing_html,
                "https://example.com/en/nha-dau-tu/bao-cao-thuong-nien/bao-cao-thuong-nien-seabank-2023": detail_html,
            }
        ),  # type: ignore[arg-type]
        logger=logging.getLogger("test_bank_ir_pdf_preference"),
        headless=True,
        max_discovery_depth=2,
    )
    config = CompanySourceConfig(
        ticker="SSB",
        company_name="SeABank",
        official_sources=(
            SourceDefinition(
                url="https://example.com/en/nha-dau-tu/bao-cao-thuong-nien",
                source_type="official_ir",
                label="SeABank annual reports",
                source_family="bank_ir",
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2023)

    assert mismatches == 0
    assert eligible == 1
    assert any(candidate.url.endswith("seabank-annual-report-2023.pdf") for candidate in candidates)
    assert all(not candidate.url.endswith("/en/nha-dau-tu/bao-cao-thuong-nien") for candidate in candidates)
    assert all(not candidate.url.endswith("bao-cao-thuong-nien-seabank-2023") for candidate in candidates)
