import requests

from annual_report_crawler.http import PoliteHttpClient


class FakeSession:
    def __init__(self) -> None:
        self.calls = 0
        self.headers = {}
        self.url_calls: list[str] = []
        self.responses: dict[str, requests.Response] = {}

    def get(self, url: str, timeout: int, headers: dict[str, str], **kwargs: object) -> requests.Response:
        self.calls += 1
        self.url_calls.append(url)
        response = self.responses.get(url)
        if response is not None:
            return response

        default = requests.Response()
        default.status_code = 200
        default._content = b"ok"
        default.url = url
        default.headers = {}
        default.reason = "OK"
        default.encoding = "utf-8"
        return default


def _build_response(url: str, content: bytes, *, status_code: int = 200, content_type: str = "text/plain") -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = content
    response.url = url
    response.headers = {"content-type": content_type}
    response.reason = "OK"
    response.encoding = "utf-8"
    return response


def test_http_client_returns_cached_response_for_same_url() -> None:
    client = PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0)
    fake_session = FakeSession()
    client.session = fake_session  # type: ignore[assignment]

    first = client.get("https://example.com/report")
    second = client.get("https://example.com/report")

    assert first.content == b"ok"
    assert second.content == b"ok"
    assert fake_session.calls == 1


def test_http_client_does_not_cache_streaming_requests() -> None:
    client = PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0)
    fake_session = FakeSession()
    client.session = fake_session  # type: ignore[assignment]

    client.get("https://example.com/report.pdf", stream=True)
    client.get("https://example.com/report.pdf", stream=True)

    assert fake_session.calls == 2


def test_http_client_evicts_oldest_cached_response_when_capacity_is_reached() -> None:
    client = PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0, max_cache_entries=2)
    fake_session = FakeSession()
    client.session = fake_session  # type: ignore[assignment]

    client.get("https://example.com/a")
    client.get("https://example.com/b")
    client.get("https://example.com/c")
    client.get("https://example.com/a")

    assert fake_session.calls == 4


def test_http_client_caches_robots_by_domain_and_user_agent() -> None:
    client = PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0)
    fake_session = FakeSession()
    fake_session.responses["https://example.com/robots.txt"] = _build_response(
        "https://example.com/robots.txt",
        b"User-agent: *\nDisallow: /private/\n",
        content_type="text/plain",
    )
    client.session = fake_session  # type: ignore[assignment]

    assert client.can_fetch("https://example.com/public/report.pdf") is True
    assert client.can_fetch("https://example.com/private/report.pdf") is False
    assert client.can_fetch("https://example.com/public/another.pdf") is True

    assert fake_session.url_calls.count("https://example.com/robots.txt") == 1


def test_http_client_allows_when_robots_fetch_fails_and_caches_the_result() -> None:
    client = PoliteHttpClient(timeout_seconds=5, min_delay_seconds=0)

    class FailingSession(FakeSession):
        def get(self, url: str, timeout: int, headers: dict[str, str], **kwargs: object) -> requests.Response:
            self.calls += 1
            self.url_calls.append(url)
            if url.endswith("/robots.txt"):
                raise requests.RequestException("robots down")
            return super().get(url, timeout, headers, **kwargs)

    fake_session = FailingSession()
    client.session = fake_session  # type: ignore[assignment]

    assert client.can_fetch("https://example.com/report.pdf") is True
    assert client.can_fetch("https://example.com/another-report.pdf") is True

    assert fake_session.url_calls.count("https://example.com/robots.txt") == 1
