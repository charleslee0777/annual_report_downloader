from annual_report_crawler.parser import extract_report_links


def test_extract_report_links_prefers_annual_report_pdf() -> None:
    html = """
    <html>
      <body>
        <a href="/files/ABC-annual-report-2024.pdf">Annual Report 2024</a>
        <a href="/files/ABC-financial-statements-2024.pdf">Financial Statements 2024</a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/investor-relations",
        ticker="ABC",
        year=2024,
    )

    assert len(candidates) == 1
    assert candidates[0].url == "https://example.com/files/ABC-annual-report-2024.pdf"


def test_extract_report_links_rejects_ambiguous_multi_year_pdf_without_report_year() -> None:
    html = """
    <html>
      <body>
        <a href="/files/19_04_2024_annual_report_2023.pdf">Annual documents</a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/investor-relations",
        ticker="ABC",
        year=2024,
    )

    assert candidates == []


def test_extract_report_links_supports_data_src_pdf() -> None:
    html = """
    <html>
      <body>
        <a class="flipbook-new-page"
           data-src="https://example.com/files/company-annual-report-2024.pdf"
           href="/investor/annual-report-2024"
           title="2024 Annual Report">2024 Annual Report</a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/investor/annual-report",
        ticker="ABC",
        year=2024,
    )

    assert any(candidate.url.endswith("company-annual-report-2024.pdf") for candidate in candidates)
    assert any(candidate.candidate_kind == "direct_pdf" for candidate in candidates)


def test_extract_report_links_supports_embedded_json_paths() -> None:
    html = """
    <html>
      <body>
        <script id="__NEXT_DATA__" type="application/json">
          {
            "props": {
              "pageProps": {
                "formdata": "{\\"category\\":[{\\"title\\":\\"Annual Report 2024\\",\\"_seoPaths\\":{\\"path\\":\\"en/investors/annual-report-2024\\"}}]}"
              }
            }
          }
        </script>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/en/investors/annual-report",
        ticker="ABC",
        year=2024,
    )

    assert any(candidate.url == "https://example.com/en/investors/annual-report-2024" for candidate in candidates)


def test_extract_report_links_uses_page_context_for_download_pdf_links() -> None:
    html = """
    <html>
      <head><title>Annual Report (2024)</title></head>
      <body>
        <h1>Annual Report 2024</h1>
        <a href="https://example.com/files/company-report-2024.pdf">Download PDF</a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/ar-2024.html",
        ticker="ABC",
        year=2024,
    )

    assert any(candidate.url.endswith("company-report-2024.pdf") for candidate in candidates)


def test_extract_report_links_rejects_fallback_root_and_manifest_noise() -> None:
    html = """
    <html>
      <head><title>Annual Report 2024</title></head>
      <body>
        <h1>Annual Report 2024</h1>
        <a href="https://finance.vietstock.vn/">Home</a>
        <a href="https://finance.vietstock.vn/manifest.json">Manifest</a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://finance.vietstock.vn/tai-lieu.htm",
        ticker="ABC",
        year=2024,
        source_family="credible_public_fallback",
    )

    assert candidates == []


def test_extract_report_links_rejects_undefined_candidate_urls() -> None:
    html = """
    <html>
      <head><title>Annual Report 2023</title></head>
      <body>
        <a href="undefined">Annual Report 2023</a>
        <a href="/en/investor/annual-report-2023">Annual Report 2023</a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/en/investor/annual-report",
        ticker="ABC",
        year=2023,
    )

    assert all("undefined" not in candidate.url for candidate in candidates)
    assert any(candidate.url.endswith("/en/investor/annual-report-2023") for candidate in candidates)


def test_extract_report_links_normalizes_duplicate_adjacent_path_segments() -> None:
    html = """
    <html>
      <body>
        <a href="nha-dau-tu/nha-dau-tu/bao-cao-thuong-nien/bao-cao-thuong-nien-seabank-2022">
          Annual Report 2022
        </a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://www.seabank.com.vn/en/nha-dau-tu/bao-cao-thuong-nien",
        ticker="SSB",
        year=2022,
    )

    assert any("/nha-dau-tu/bao-cao-thuong-nien/bao-cao-thuong-nien-seabank-2022" in candidate.url for candidate in candidates)
    assert all("/nha-dau-tu/nha-dau-tu/" not in candidate.url for candidate in candidates)


def test_extract_report_links_supports_bare_bctn_pdf_urls() -> None:
    html = """
    <html>
      <body>
        <script>
          window.reportFile = "uploads/files/2024/04/20/DIC-BCTN2023-Final.pdf";
        </script>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/bao-cao-thuong-nien/dig-bao-cao-thuong-nien-2023",
        ticker="DIG",
        year=2023,
    )

    assert any(candidate.url.endswith("DIC-BCTN2023-Final.pdf") for candidate in candidates)
    assert all(candidate.candidate_kind == "direct_pdf" for candidate in candidates)


def test_extract_report_links_supports_ar_year_pdf_urls() -> None:
    html = """
    <html>
      <body>
        <a href="https://example.com/wp-content/uploads/2024/12/MSC_AR2023_VIE_FINAL.pdf">
          Download
        </a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/bao-cao-thuong-nien",
        ticker="MCH",
        year=2023,
    )

    assert any(candidate.url.endswith("MSC_AR2023_VIE_FINAL.pdf") for candidate in candidates)


def test_extract_report_links_rejects_corporate_profile_pdf() -> None:
    html = """
    <html>
      <body>
        <a href="https://example.com/DGW-2023_11-DGW-Corporate-Profile-EN_investors.pdf">
          Download
        </a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/quan-he-nha-dau-tu",
        ticker="DGW",
        year=2023,
    )

    assert candidates == []


def test_extract_report_links_prefers_filename_report_year_over_upload_directory() -> None:
    html = """
    <html>
      <body>
        <a href="https://example.com/2024-bao-cao-thuong-nien/vie_1904_company-ar-2023.pdf">
          Download
        </a>
      </body>
    </html>
    """

    candidates = extract_report_links(
        html=html,
        source_url="https://example.com/annual-report-2023",
        ticker="ABC",
        year=2023,
    )

    assert any(candidate.url.endswith("company-ar-2023.pdf") for candidate in candidates)
