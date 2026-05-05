from annual_report_crawler.browser import challenge_page_detected


def test_challenge_page_detected_matches_known_challenge_markup() -> None:
    html = """
    <html>
      <head><title>Challenge Validation</title></head>
      <body><iframe id="sec-cpt-if"></iframe></body>
    </html>
    """

    assert challenge_page_detected(html) is True


def test_challenge_page_detected_ignores_normal_pages() -> None:
    html = "<html><head><title>Annual Report 2024</title></head><body>OK</body></html>"

    assert challenge_page_detected(html) is False
