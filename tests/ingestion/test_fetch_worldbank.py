"""Polite fetching and the World Bank connector, against an in-process mock server (no network)."""

from __future__ import annotations

import json

import httpx
import pytest

from edaip_ingestion.connectors.worldbank import WorldBankConnector, check_scope, rank_indicators
from edaip_ingestion.fetch import (
    FetchError,
    PoliteFetcher,
    ResponseTooLargeError,
    RobotsDisallowedError,
)

UA = "EDAIP-collector/test"


class Clock:
    def __init__(self) -> None:
        self.now = 100.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.slept.append(round(s, 3))
        self.now += s


def _fetcher(handler, **kw) -> tuple[PoliteFetcher, Clock]:
    clock = Clock()
    f = PoliteFetcher(UA, transport=httpx.MockTransport(handler), clock=clock, sleep=clock.sleep, **kw)
    return f, clock


def _site(robots: tuple[int, str], pages: dict[str, bytes] | None = None):
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url.path)
        assert req.headers["user-agent"] == UA
        if req.url.path == "/robots.txt":
            return httpx.Response(robots[0], text=robots[1])
        body = (pages or {}).get(req.url.path)
        return httpx.Response(200, content=body) if body is not None else httpx.Response(404)

    return handler, seen


def test_robots_disallow_is_respected_and_nothing_is_fetched():
    handler, seen = _site(
        (200, "User-agent: *\nDisallow: /private\n"), {"/private/x": b"secret", "/open": b"ok"}
    )
    f, _ = _fetcher(handler)
    with pytest.raises(RobotsDisallowedError):
        f.get("https://example.test/private/x")
    assert "/private/x" not in seen
    assert f.get("https://example.test/open").content == b"ok"
    assert seen.count("/robots.txt") == 1  # cached


def test_missing_robots_means_allowed_but_server_error_means_disallowed():
    ok, _ = _fetcher(_site((404, ""), {"/a": b"1"})[0])
    assert ok.get("https://example.test/a").content == b"1"
    bad, _ = _fetcher(_site((503, ""), {"/a": b"1"})[0])
    with pytest.raises(RobotsDisallowedError):
        bad.get("https://example.test/a")


def test_missing_robots_with_a_mislabelled_body_still_counts_as_missing():
    """api.worldbank.org answers 404 with Content-Encoding set on a body that isn't compressed."""

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(
                404, headers={"content-encoding": "gzip"}, stream=httpx.ByteStream(b'{"statusCode":404}')
            )
        return httpx.Response(200, content=b"ok")

    f, _ = _fetcher(handler)
    assert f.get("https://example.test/a").content == b"ok"


def test_a_broken_body_on_success_is_still_an_error():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, headers={"content-encoding": "gzip"}, stream=httpx.ByteStream(b"not gzip"))

    f, _ = _fetcher(handler)
    with pytest.raises(FetchError):
        f.get("https://example.test/a")


def test_requests_to_one_host_are_spaced_out():
    f, clock = _fetcher(_site((404, ""), {"/a": b"1"})[0], min_interval=2.0)
    f.get("https://example.test/a")
    f.get("https://example.test/a")
    assert clock.slept and all(s <= 2.0 for s in clock.slept)
    assert sum(clock.slept) >= 2.0  # robots + 2 pages = 3 requests, at least 2 waits in total


def test_response_size_is_capped():
    f, _ = _fetcher(_site((404, ""), {"/big": b"x" * 5000})[0], max_bytes=1000)
    with pytest.raises(ResponseTooLargeError):
        f.get("https://example.test/big")


def test_only_https_and_no_redirects():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(302, headers={"location": "https://elsewhere.test/"})

    f, _ = _fetcher(handler)
    with pytest.raises(FetchError, match="https"):
        f.get("http://example.test/a")
    with pytest.raises(FetchError, match="redirect"):
        f.get("https://example.test/a")


CATALOGUE = [
    {"id": "NY.GDP.MKTP.CD", "name": "GDP (current US$)"},
    {"id": "EN.ATM.CO2E.KT", "name": "CO2 emissions (kt)"},
    {"id": "EG.ELC.ACCS.ZS", "name": "Access to electricity (% of population)"},
    {"id": "EG.USE.ELEC.KH.PC", "name": "Electric power consumption (kWh per capita)"},
]


def test_indicator_ranking_needs_shared_words():
    ranked = rank_indicators(CATALOGUE, ["electricity access india"], 3)
    assert [i.id for i in ranked] == ["EG.ELC.ACCS.ZS"]
    assert rank_indicators(CATALOGUE, ["unicorn startups"], 3) == []


def _wb_handler(calls: list[str]):
    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(str(req.url))
        p = req.url.path
        if p == "/robots.txt":
            return httpx.Response(404)
        if p == "/v2/sources/2/indicators":
            return httpx.Response(200, json=[{"page": 1, "pages": 1}, CATALOGUE])
        if p.startswith("/v2/country/IND;BRA/indicator/"):
            page = int(req.url.params["page"])
            rows = [{"date": str(2000 + page), "value": page}]
            return httpx.Response(200, json=[{"page": page, "pages": 2}, rows])
        return httpx.Response(404)

    return handler


def test_worldbank_lands_each_page_raw():
    calls: list[str] = []
    f, _ = _fetcher(_wb_handler(calls))
    wb = WorldBankConnector(f, search_terms=["gdp"], countries="IND;BRA", date="2000:2002")
    items = list(wb.extract())
    assert [i.name for i in items] == ["NY.GDP.MKTP.CD_p1.json", "NY.GDP.MKTP.CD_p2.json"]
    assert json.loads(items[1].data)[1] == [{"date": "2002", "value": 2}]
    assert items[0].meta["licence"] == "CC BY 4.0" and items[0].meta["url"].startswith(
        "https://api.worldbank.org/"
    )


def test_worldbank_uses_codes_named_by_the_reviewer_without_searching():
    calls: list[str] = []
    f, _ = _fetcher(_wb_handler(calls))
    wb = WorldBankConnector(f, indicators=["EG.ELC.ACCS.ZS"], countries="IND;BRA")
    assert [s.name for s in wb.discover_schema()] == ["EG.ELC.ACCS.ZS"]
    assert not any("sources/2/indicators" in c for c in calls)


def test_worldbank_api_error_message_is_raised():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, json=[{"message": [{"id": "120", "value": "Invalid value"}]}])

    f, _ = _fetcher(handler)
    with pytest.raises(FetchError, match="World Bank API error"):
        list(WorldBankConnector(f, indicators=["BAD.CODE"]).extract())


@pytest.mark.parametrize(
    "kwargs",
    [{"countries": "IND; DROP"}, {"date": "2000-2020"}, {"indicators": ["../etc"]}, {"search_terms": []}],
)
def test_worldbank_parameters_are_validated(kwargs):
    f, _ = _fetcher(lambda r: httpx.Response(404))
    base = {"search_terms": ["gdp"]}
    with pytest.raises(ValueError):
        WorldBankConnector(f, **{**base, **kwargs})


@pytest.mark.parametrize(
    ("countries", "date", "expected"),
    [
        ("ALL", "2000:2025", ("all", "2000:2025")),
        ("ind; bgd", " 2015 ", ("IND;BGD", "2015")),
    ],
)
def test_scope_is_normalised(countries, date, expected):
    assert check_scope(countries, date) == expected


@pytest.mark.parametrize(("countries", "date"), [("India", "2015"), ("IND", "2020:2010"), ("", "2015")])
def test_bad_scope_is_refused(countries, date):
    with pytest.raises(ValueError):
        check_scope(countries, date)
