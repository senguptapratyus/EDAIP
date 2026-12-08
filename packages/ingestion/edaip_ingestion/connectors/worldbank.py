"""World Bank Open Data, Indicators API v2 (licence CC BY 4.0). All requests go through PoliteFetcher.

Indicators are picked from World Development Indicators (source 2) by matching the approved search
terms against indicator names, unless the reviewer named indicator codes at G1. Each API response
page is landed in Bronze exactly as received ([paging metadata, records]).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlencode

from edaip_ingestion.connectors.base import ConnectionTest, Extracted, TableSchema
from edaip_ingestion.fetch import FetchError, PoliteFetcher

BASE = "https://api.worldbank.org/v2"
LICENCE = "CC BY 4.0"
_CODE = re.compile(r"^[A-Za-z0-9._]{2,60}$")
_COUNTRIES = re.compile(r"^(all|[A-Za-z]{2,3}(;[A-Za-z]{2,3}){0,49})$")
_DATE = re.compile(r"^\d{4}(:\d{4})?$")
_STOP = frozenset({"the", "and", "for", "with", "in", "of", "on", "by", "to", "per", "total", "data"})


@dataclass(frozen=True)
class Indicator:
    id: str
    name: str
    score: int = 0


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2 and t not in _STOP}


DEFAULT_COUNTRIES = "all"
DEFAULT_DATE = "2000:2025"


def check_scope(countries: str, date: str) -> tuple[str, str]:
    """Validate and normalise the country list and year range; raises ValueError."""
    countries = countries.strip()
    countries = "all" if countries.lower() == "all" else countries.upper().replace(" ", "")
    date = date.strip()
    if not _COUNTRIES.match(countries):
        raise ValueError("countries must be 'all' or ISO codes separated by ';' (for example IND;BGD)")
    if not _DATE.match(date):
        raise ValueError("years must be YYYY or YYYY:YYYY")
    if ":" in date and int(date[:4]) > int(date[5:]):
        raise ValueError("the first year must not be after the last")
    return countries, date


def rank_indicators(
    catalogue: Sequence[dict[str, Any]], search_terms: Sequence[str], limit: int
) -> list[Indicator]:
    """Indicators whose names share the most words with the search terms (at least one)."""
    wanted: set[str] = set()
    for term in search_terms:
        wanted |= _tokens(term)
    scored = []
    for item in catalogue:
        name = str(item.get("name", ""))
        score = len(_tokens(name) & wanted)
        if score and _CODE.match(str(item.get("id", ""))):
            scored.append(Indicator(str(item["id"]), name, score))
    scored.sort(key=lambda i: (-i.score, len(i.name), i.id))
    return scored[:limit]


class WorldBankConnector:
    connector_id = "worldbank"
    version = "worldbank@1"

    def __init__(
        self,
        fetcher: PoliteFetcher,
        search_terms: Sequence[str] = (),
        indicators: Sequence[str] = (),
        countries: str = DEFAULT_COUNTRIES,
        date: str = DEFAULT_DATE,
        max_indicators: int = 3,
    ) -> None:
        countries, date = check_scope(countries, date)
        bad = [c for c in indicators if not _CODE.match(c)]
        if bad:
            raise ValueError(f"not indicator codes: {bad}")
        if not search_terms and not indicators:
            raise ValueError("give search terms or indicator codes")
        self.fetcher = fetcher
        self.search_terms = list(search_terms)
        self.indicator_codes = list(indicators)
        self.countries = countries
        self.date = date
        self.max_indicators = max(1, min(max_indicators, 10))
        self._chosen: list[Indicator] | None = None

    def _get_json(self, path: str, params: dict[str, Any]) -> Any:
        url = f"{BASE}/{path}?{urlencode({'format': 'json', **params})}"
        body = self.fetcher.get(url).content
        data = json.loads(body)
        if isinstance(data, list) and data and isinstance(data[0], dict) and "message" in data[0]:
            raise FetchError(f"World Bank API error: {str(data[0]['message'])[:200]}")
        return data

    def test_connection(self) -> ConnectionTest:
        try:
            self._get_json("sources/2", {})
            return ConnectionTest(True, "World Bank API reachable")
        except Exception as exc:
            return ConnectionTest(False, f"World Bank API not reachable: {exc}")

    def chosen_indicators(self) -> list[Indicator]:
        if self._chosen is None:
            if self.indicator_codes:
                self._chosen = [Indicator(c, c) for c in self.indicator_codes[: self.max_indicators]]
            else:
                data = self._get_json("sources/2/indicators", {"per_page": 2000})
                catalogue = data[1] if isinstance(data, list) and len(data) > 1 and data[1] else []
                self._chosen = rank_indicators(catalogue, self.search_terms, self.max_indicators)
        return self._chosen

    def discover_schema(self) -> list[TableSchema]:
        cols = ["indicator.id", "indicator.value", "country.id", "country.value", "countryiso3code", "date",
                "value", "unit", "obs_status", "decimal"]  # fmt: skip
        return [TableSchema(i.id, cols, note=i.name) for i in self.chosen_indicators()]

    def extract(self) -> Iterator[Extracted]:
        for ind in self.chosen_indicators():
            page, pages = 1, 1
            while page <= pages:
                path = f"country/{quote(self.countries, safe=';')}/indicator/{quote(ind.id, safe='.')}"
                params = {"per_page": 20000, "date": self.date, "page": page}
                url = f"{BASE}/{path}?{urlencode({'format': 'json', **params})}"
                result = self.fetcher.get(url)
                data = json.loads(result.content)
                if isinstance(data, list) and data and isinstance(data[0], dict):
                    if "message" in data[0]:
                        raise FetchError(
                            f"World Bank API error for {ind.id}: {str(data[0]['message'])[:200]}"
                        )
                    pages = int(data[0].get("pages") or 1)
                yield Extracted(
                    f"{ind.id}_p{page}.json",
                    result.content,
                    {
                        "origin": "worldbank",
                        "url": url,
                        "indicator": ind.id,
                        "indicator_name": ind.name,
                        "page": page,
                        "licence": LICENCE,
                    },
                )
                page += 1
