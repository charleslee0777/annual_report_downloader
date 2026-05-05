"""HTTP client helpers with retry and polite crawling behavior."""

from __future__ import annotations

import random
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Lock
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from annual_report_crawler.constants import USER_AGENTS
from annual_report_crawler.utils.urls import normalize_url


@dataclass(slots=True)
class PoliteHttpClient:
    """Small wrapper around requests.Session with retry and rate limiting."""

    timeout_seconds: int
    min_delay_seconds: float
    max_cache_entries: int = 256
    robots_cache_ttl_seconds: int = 3600
    session: requests.Session = field(default_factory=requests.Session)
    _lock: Lock = field(default_factory=Lock)
    _last_request_at_by_domain: dict[str, float] = field(default_factory=dict)
    _cache: OrderedDict[str, requests.Response] = field(default_factory=OrderedDict)
    _robots_cache: dict[tuple[str, str], tuple[float, RobotFileParser | None]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.session.headers.update({"Accept-Language": "vi,en;q=0.8"})

    def can_fetch(self, url: str, user_agent: str = "*") -> bool:
        """Respect robots.txt when it is available."""

        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return False
        cache_key = (parsed.netloc.lower(), user_agent)
        parser = self._get_cached_robots_parser(cache_key)
        if parser is None and cache_key in self._robots_cache:
            return True
        if parser is not None:
            return parser.can_fetch(user_agent, url)

        robots_url = urljoin(f"{parsed.scheme}://{parsed.netloc}", "/robots.txt")
        parser = RobotFileParser()
        try:
            response = self.session.get(
                robots_url,
                timeout=self.timeout_seconds,
                headers={"User-Agent": user_agent},
            )
            if response.status_code >= 400:
                self._store_robots_parser(cache_key, None)
                return True
            parser.parse(response.text.splitlines())
            self._store_robots_parser(cache_key, parser)
            return parser.can_fetch(user_agent, url)
        except Exception:
            self._store_robots_parser(cache_key, None)
            return True

    def _throttle(self, url: str) -> None:
        domain = urlparse(url).netloc.lower()
        with self._lock:
            last_request_at = self._last_request_at_by_domain.get(domain, 0.0)
            elapsed = time.monotonic() - last_request_at
            if elapsed < self.min_delay_seconds:
                time.sleep(self.min_delay_seconds - elapsed)
            self._last_request_at_by_domain[domain] = time.monotonic()

    def _clone_response(self, response: requests.Response) -> requests.Response:
        cloned = requests.Response()
        cloned.status_code = response.status_code
        cloned._content = response.content
        cloned.headers = response.headers.copy()
        cloned.url = response.url
        cloned.encoding = response.encoding
        cloned.reason = response.reason
        cloned.request = response.request
        return cloned

    def _should_cache(self, response: requests.Response) -> bool:
        return response.status_code < 400

    def _get_cached_robots_parser(self, cache_key: tuple[str, str]) -> RobotFileParser | None:
        """Return a cached robots parser when it is still fresh."""

        with self._lock:
            cached = self._robots_cache.get(cache_key)
            if cached is None:
                return None
            cached_at, parser = cached
            if (time.monotonic() - cached_at) > self.robots_cache_ttl_seconds:
                self._robots_cache.pop(cache_key, None)
                return None
            return parser

    def _store_robots_parser(self, cache_key: tuple[str, str], parser: RobotFileParser | None) -> None:
        """Store a robots parser result with TTL tracking."""

        with self._lock:
            self._robots_cache[cache_key] = (time.monotonic(), parser)

    def _get_cached_response(self, cache_key: str) -> requests.Response | None:
        """Return a cached response and promote it for LRU behavior."""

        with self._lock:
            cached = self._cache.get(cache_key)
            if cached is None:
                return None
            self._cache.move_to_end(cache_key)
            return self._clone_response(cached)

    def _store_cached_response(self, cache_key: str, response: requests.Response) -> None:
        """Store one cached response and evict old entries when needed."""

        with self._lock:
            self._cache[cache_key] = self._clone_response(response)
            self._cache.move_to_end(cache_key)
            while len(self._cache) > self.max_cache_entries:
                self._cache.popitem(last=False)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=6),
        retry=retry_if_exception_type(requests.RequestException),
        reraise=True,
    )
    def get(self, url: str, **kwargs: object) -> requests.Response:
        """Issue a GET request with a rotating user-agent."""

        cache_key = normalize_url(url)
        use_cache = not bool(kwargs.get("stream", False))
        if use_cache:
            cached = self._get_cached_response(cache_key)
            if cached is not None:
                return cached

        self._throttle(url)
        headers = dict(kwargs.pop("headers", {}) or {})
        headers["User-Agent"] = random.choice(USER_AGENTS)
        response = self.session.get(
            url,
            timeout=kwargs.pop("timeout", self.timeout_seconds),
            headers=headers,
            **kwargs,
        )
        if response.status_code >= 500:
            response.raise_for_status()
        _ = response.content
        if use_cache and self._should_cache(response):
            self._store_cached_response(cache_key, response)
        return self._clone_response(response)
