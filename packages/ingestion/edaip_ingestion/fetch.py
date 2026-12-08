"""Polite HTTP fetching for every web connector.

- robots.txt is fetched, cached per host and respected for our User-Agent. A robots.txt that
  can't be read because of a server error counts as "disallow" (be careful); a missing one (4xx)
  means "allowed", as the robots standard says.
- At most one request per `min_interval` seconds per host.
- Generic User-Agent, timeouts, and a hard cap on response size (streamed, never fully buffered
  beyond the cap).
- Only https URLs are fetched.
Content fetched here is data. It must never be placed into an LLM system prompt.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx


class FetchError(RuntimeError):
    pass


class RobotsDisallowedError(FetchError):
    pass


class ResponseTooLargeError(FetchError):
    pass


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    content: bytes
    content_type: str


@dataclass
class _Robots:
    parser: RobotFileParser | None  # None = allow everything (no robots.txt)
    deny_all: bool
    fetched_at: float
    why: str = ""


class PoliteFetcher:
    def __init__(
        self,
        user_agent: str,
        timeout: float = 20.0,
        max_bytes: int = 25 * 1024 * 1024,
        min_interval: float = 1.0,
        robots_ttl: float = 3600.0,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.user_agent = user_agent
        self.max_bytes = max_bytes
        self.min_interval = min_interval
        self.robots_ttl = robots_ttl
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}
        self._robots: dict[str, _Robots] = {}
        self._client = httpx.Client(
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": user_agent},
            follow_redirects=False,
        )
        self.requests = 0

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PoliteFetcher:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _wait_turn(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            wait = self.min_interval - (self._clock() - last)
            if wait > 0:
                self._sleep(wait)
        self._last[host] = self._clock()

    def _raw_get(self, url: str) -> httpx.Response:
        host = urlsplit(url).netloc
        self._wait_turn(host)
        self.requests += 1
        with self._client.stream("GET", url) as resp:
            chunks: list[bytes] = []
            total = 0
            try:
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > self.max_bytes:
                        raise ResponseTooLargeError(f"response from {host} exceeds {self.max_bytes} bytes")
                    chunks.append(chunk)
            except httpx.DecodingError:
                # Some servers label error bodies as compressed when they aren't (api.worldbank.org
                # does this for its 404 robots.txt). An error status is all we need, so drop the body.
                # A broken body on a success is still an error.
                if resp.status_code < 400:
                    raise
                chunks = []
            # The body is already decoded: drop the encoding headers so it isn't decoded twice.
            headers = [
                (k, v)
                for k, v in resp.headers.multi_items()
                if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")
            ]
            body = b"".join(chunks)
            return httpx.Response(resp.status_code, headers=headers, content=body, request=resp.request)

    def _robots_for(self, scheme: str, host: str) -> _Robots:
        cached = self._robots.get(host)
        if cached and self._clock() - cached.fetched_at < self.robots_ttl:
            return cached
        try:
            resp = self._raw_get(f"{scheme}://{host}/robots.txt")
        except ResponseTooLargeError:
            rules = _Robots(None, deny_all=True, fetched_at=self._clock(), why="robots.txt is too large")
        except httpx.HTTPError as exc:
            # Could not read the rules, so assume collection is not allowed (retry later).
            why = f"robots.txt could not be read ({type(exc).__name__})"
            rules = _Robots(None, deny_all=True, fetched_at=self._clock(), why=why)
        else:
            if resp.status_code >= 500 or resp.status_code in (401, 403):
                why = f"robots.txt answered HTTP {resp.status_code}"
                rules = _Robots(None, deny_all=True, fetched_at=self._clock(), why=why)
            elif resp.status_code >= 400 or 300 <= resp.status_code < 400:
                rules = _Robots(None, deny_all=False, fetched_at=self._clock())
            else:
                parser = RobotFileParser()
                parser.parse(resp.content.decode("utf-8", errors="replace").splitlines())
                rules = _Robots(parser, deny_all=False, fetched_at=self._clock())
        self._robots[host] = rules
        return rules

    def allowed(self, url: str) -> bool:
        return self._check(url)[0]

    def _check(self, url: str) -> tuple[bool, str]:
        parts = urlsplit(url)
        rules = self._robots_for(parts.scheme, parts.netloc)
        if rules.deny_all:
            return False, rules.why
        if rules.parser is None or rules.parser.can_fetch(self.user_agent, url):
            return True, ""
        return False, f"robots.txt of {parts.netloc} disallows {parts.path or '/'}"

    def get(self, url: str) -> FetchResult:
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.netloc:
            raise FetchError("only https URLs are fetched")
        ok, why = self._check(url)
        if not ok:
            raise RobotsDisallowedError(f"{parts.netloc}: {why}")
        try:
            resp = self._raw_get(url)
        except httpx.HTTPError as exc:
            raise FetchError(f"request to {parts.netloc} failed: {type(exc).__name__}") from exc
        if resp.status_code >= 400:
            raise FetchError(f"{parts.netloc} answered HTTP {resp.status_code}")
        if 300 <= resp.status_code < 400:
            raise FetchError(f"{parts.netloc} redirected; redirects are not followed automatically")
        return FetchResult(
            url=url,
            status=resp.status_code,
            content=resp.content,
            content_type=resp.headers.get("content-type", "application/octet-stream"),
        )
