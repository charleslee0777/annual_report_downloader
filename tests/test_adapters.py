import logging
from pathlib import Path

import json

from annual_report_crawler.models import CompanySourceConfig, SourceDefinition
from annual_report_crawler.source_adapters import (
    BankIrAdapter,
    CrediblePublicFallbackAdapter,
    DisclosureAttachmentAdapter,
    StaticPdfCdnAdapter,
)
from annual_report_crawler.source_registry import load_source_registry


class FakeResponse:
    def __init__(self, text: str, status_code: int = 200, url: str = "https://example.com") -> None:
        self.text = text
        self.status_code = status_code
        self.url = url
        self.content = text.encode("utf-8")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError("http error")


class FakeHttpClient:
    def __init__(self, text: str) -> None:
        self.text = text
        self.requested_urls: list[str] = []

    def can_fetch(self, url: str) -> bool:
        return True

    def get(self, url: str) -> FakeResponse:
        self.requested_urls.append(url)
        return FakeResponse(self.text, url=url)


def test_bank_ir_adapter_extracts_annual_report_candidate() -> None:
    html = """
    <html>
      <body>
        <a href="/reports/annual-report-2024.pdf">Annual Report 2024</a>
        <a href="/reports/financial-statements-2024.pdf">Financial Statements 2024</a>
      </body>
    </html>
    """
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

    adapter = BankIrAdapter(
        http_client=FakeHttpClient(html),  # type: ignore[arg-type]
        logger=logging.getLogger("test_adapter"),
        headless=True,
        max_discovery_depth=2,
    )
    candidates, mismatches, eligible = adapter.discover(config, 2024)

    assert len(candidates) == 1
    assert mismatches == 0
    assert eligible == 1
    assert candidates[0].source_url == "https://example.com/investor/reports"
    assert candidates[0].title == "Annual Report 2024"


def test_bank_ir_adapter_drops_generic_archive_shell_when_year_specific_detail_exists() -> None:
    html = """
    <html>
      <body>
        <a href="/investor/annual-reports">Annual Reports</a>
        <a href="/investor/annual-report-2024">Annual Report 2024</a>
      </body>
    </html>
    """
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

    adapter = BankIrAdapter(
        http_client=FakeHttpClient(html),  # type: ignore[arg-type]
        logger=logging.getLogger("test_adapter_bank_shell"),
        headless=True,
        max_discovery_depth=2,
    )
    candidates, _, _ = adapter.discover(config, 2024)

    assert any(candidate.url.endswith("/investor/annual-report-2024") for candidate in candidates)
    assert all(not candidate.url.endswith("/investor/annual-reports") for candidate in candidates)


def test_disclosure_attachment_adapter_follows_one_nested_hop_to_pdf() -> None:
    listing_html = """
    <html><body><a href="/annual-report-2024">Annual Report 2024</a></body></html>
    """
    detail_html = """
    <html><body><a href="/files/annual-report-2024.pdf">Download PDF</a></body></html>
    """

    class NestedFakeHttpClient:
        def can_fetch(self, url: str) -> bool:
            return True

        def get(self, url: str) -> FakeResponse:
            if url.endswith("/annual-report-2024"):
                return FakeResponse(detail_html, url=url)
            return FakeResponse(listing_html, url=url)

    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        official_sources=(
            SourceDefinition(
                url="https://example.com/investor/reports",
                source_type="official_ir",
                label="Investor reports",
                source_family="disclosure_attachment",
            ),
        ),
    )

    adapter = DisclosureAttachmentAdapter(
        http_client=NestedFakeHttpClient(),  # type: ignore[arg-type]
        logger=logging.getLogger("test_adapter_nested"),
        headless=True,
        max_discovery_depth=2,
    )
    candidates, mismatches, eligible = adapter.discover(config, 2024)

    assert any(candidate.url.endswith(".pdf") for candidate in candidates)
    assert mismatches == 0
    assert eligible == 1


def test_disclosure_attachment_adapter_follows_same_site_subdomain_microsite() -> None:
    listing_html = """
    <html><body><a href="https://bctn2023.example.com/">Annual Report 2023</a></body></html>
    """
    detail_html = """
    <html><body>
      <script>window.file = "https://www.example.com/files/company-ar-2023.pdf";</script>
    </body></html>
    """

    class SubdomainFakeHttpClient:
        def can_fetch(self, url: str) -> bool:
            return True

        def get(self, url: str) -> FakeResponse:
            if url == "https://bctn2023.example.com/":
                return FakeResponse(detail_html, url=url)
            return FakeResponse(listing_html, url=url)

    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        official_sources=(
            SourceDefinition(
                url="https://www.example.com/investor/annual-report",
                source_type="official_ir",
                label="Annual reports",
                source_family="disclosure_attachment",
            ),
        ),
    )

    adapter = DisclosureAttachmentAdapter(
        http_client=SubdomainFakeHttpClient(),  # type: ignore[arg-type]
        logger=logging.getLogger("test_adapter_subdomain"),
        headless=True,
        max_discovery_depth=2,
    )
    candidates, _, _ = adapter.discover(config, 2023)

    assert any(candidate.url == "https://www.example.com/files/company-ar-2023.pdf" for candidate in candidates)


def test_source_registry_loads_data_driven_config(tmp_path: Path) -> None:
    registry_path = tmp_path / "source_registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "ABC": {
                    "company_name": "ABC JSC",
                    "exchange": "HOSE",
                    "preferred_source_family": "bank_ir",
                    "known_domains": ["example.com"],
                    "allow_exchange_fallback": True,
                "official_sources": [
                    {
                        "url": "https://example.com/annual-report",
                        "source_type": "official_ir",
                        "label": "Annual reports",
                        "source_family": "bank_ir",
                    }
                ],
                "exchange_sources": [
                    {
                        "url": "https://exchange.example.com/annual-report-2024.pdf",
                        "source_type": "exchange",
                        "label": "Exchange annual report",
                        "source_family": "static_pdf_cdn",
                        "source_year": 2024
                    }
                ],
                }
            }
        ),
        encoding="utf-8",
    )

    registry = load_source_registry(registry_path)
    config = registry["ABC"]

    assert config.preferred_source_family == "bank_ir"
    assert config.known_domains == ("example.com",)
    assert config.official_sources[0].source_family == "bank_ir"
    assert config.exchange_sources[0].source_type == "exchange"
    assert config.exchange_sources[0].source_year == 2024


def test_static_pdf_adapter_skips_source_for_wrong_year() -> None:
    adapter = StaticPdfCdnAdapter(
        http_client=FakeHttpClient(""),  # type: ignore[arg-type]
        logger=logging.getLogger("test_static_pdf_year"),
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
                source_year=2024,
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2021)

    assert candidates == []
    assert mismatches == 1
    assert eligible == 0


def test_static_pdf_adapter_keeps_source_for_matching_year() -> None:
    adapter = StaticPdfCdnAdapter(
        http_client=FakeHttpClient(""),  # type: ignore[arg-type]
        logger=logging.getLogger("test_static_pdf_year_match"),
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
                source_year=2024,
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2024)

    assert len(candidates) == 1
    assert mismatches == 0
    assert eligible == 1


def test_adapter_skips_non_pdf_source_for_wrong_explicit_year() -> None:
    http_client = FakeHttpClient("<html></html>")
    adapter = DisclosureAttachmentAdapter(
        http_client=http_client,  # type: ignore[arg-type]
        logger=logging.getLogger("test_non_pdf_source_year"),
        headless=True,
        max_discovery_depth=2,
    )
    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        official_sources=(
            SourceDefinition(
                url="https://example.com/download?id=annual-report-2024",
                source_type="official_ir",
                label="ABC annual report 2024 download endpoint",
                source_family="disclosure_attachment",
                source_year=2024,
            ),
        ),
    )

    candidates, mismatches, eligible = adapter.discover(config, 2023)

    assert candidates == []
    assert mismatches == 1
    assert eligible == 0
    assert http_client.requested_urls == []


def test_credible_fallback_adapter_drops_generic_archive_shell() -> None:
    html = """
    <html>
      <body>
        <a href="https://finance.vietstock.vn/tai-lieu/bao-cao-thuong-nien.htm">Bao cao thuong nien</a>
        <a href="https://example.com/docs/annual-report-2023">Annual Report 2023</a>
      </body>
    </html>
    """
    config = CompanySourceConfig(
        ticker="ABC",
        company_name="ABC JSC",
        fallback_sources=(
            SourceDefinition(
                url="https://finance.vietstock.vn/ABC/tai-lieu.htm",
                source_type="credible_fallback",
                label="Fallback documents",
                source_family="credible_public_fallback",
            ),
        ),
    )

    adapter = CrediblePublicFallbackAdapter(
        http_client=FakeHttpClient(html),  # type: ignore[arg-type]
        logger=logging.getLogger("test_fallback_adapter"),
        headless=True,
        max_discovery_depth=2,
    )
    candidates, _, _ = adapter.discover(config, 2023)

    assert any(candidate.url.endswith("/annual-report-2023") for candidate in candidates)
    assert all("bao-cao-thuong-nien.htm" not in candidate.url for candidate in candidates)
