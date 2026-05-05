"""Optional Playwright helpers for JS-dependent pages and downloads."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple


class BrowserFetchResult(NamedTuple):
    """Browser-rendered page content."""

    url: str
    html: str


class BrowserDownloadResult(NamedTuple):
    """Browser-downloaded binary payload."""

    url: str
    content: bytes


def challenge_page_detected(html: str) -> bool:
    """Return True when the HTML looks like an anti-bot or JS challenge page."""

    lowered = html.lower()
    return (
        "challenge validation" in lowered
        or "cf-challenge" in lowered
        or 'id="sec-cpt-if"' in lowered
        or "enable javascript" in lowered
    )


@dataclass(slots=True)
class PlaywrightBrowserClient:
    """Thin wrapper around Playwright for optional browser rendering."""

    headless: bool = True
    timeout_ms: int = 30000
    post_load_wait_ms: int = 4000

    def is_available(self) -> bool:
        """Return True when Playwright can be imported."""

        try:
            import playwright.sync_api  # noqa: F401
        except ImportError:
            return False
        return True

    def fetch_html(self, url: str) -> BrowserFetchResult:
        """Load a page in the browser and return rendered HTML."""

        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError("playwright_not_installed") from exc

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=self.headless)
            context = browser.new_context(ignore_https_errors=True)
            page = context.new_page()
            page.set_default_timeout(self.timeout_ms)
            try:
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_timeout(self.post_load_wait_ms)
                if challenge_page_detected(page.content()):
                    page.wait_for_timeout(self.post_load_wait_ms)
                return BrowserFetchResult(url=page.url, html=page.content())
            finally:
                browser.close()

    def download_file(self, url: str) -> bytes:
        """Download a file through Playwright when direct HTTP fetch fails."""

        return self.download_file_with_metadata(url).content

    def download_file_with_metadata(self, url: str) -> BrowserDownloadResult:
        """Download a file through Playwright and preserve the final URL."""

        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError("playwright_not_installed") from exc

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=self.headless)
            context = browser.new_context(ignore_https_errors=True)
            page = context.new_page()
            page.set_default_timeout(self.timeout_ms)
            try:
                try:
                    with page.expect_download(timeout=self.timeout_ms) as download_info:
                        try:
                            response = page.goto(url, wait_until="domcontentloaded")
                        except Exception:
                            response = None
                    download = download_info.value
                    path = Path(download.path())
                    return BrowserDownloadResult(url=download.url, content=path.read_bytes())
                except Exception:
                    response = page.goto(url, wait_until="domcontentloaded")
                    if response is None:
                        raise RuntimeError("browser_no_response")
                    headers = response.headers or {}
                    content_type = str(headers.get("content-type", "")).lower()
                    body = response.body()
                    if "application/pdf" not in content_type and not body.startswith(b"%PDF"):
                        raise RuntimeError("browser_non_pdf_response")
                    return BrowserDownloadResult(url=response.url, content=body)
            finally:
                browser.close()
