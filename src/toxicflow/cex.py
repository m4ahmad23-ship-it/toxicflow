"""Centralised-exchange reference prices from 1-minute klines.

A kline row is the list Binance's public market-data API returns:
[open_time_ms, open, high, low, close, volume, close_time_ms, ...].
"""

from __future__ import annotations

import csv
from collections.abc import Callable, Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

import requests

Kline = tuple[int, float, float, float, float, float]


def parse_klines(rows: Iterable[list[Any]]) -> Iterator[Kline]:
    """Yield (open_time_seconds, open, high, low, close, volume)."""
    for row in rows:
        open_time = int(row[0])
        # Timestamps arrive in milliseconds; newer dump files use microseconds.
        while open_time > 10_000_000_000:
            open_time //= 1000
        yield (open_time, float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5]))


def read_kline_csv(path: str | Path) -> Iterator[Kline]:
    """Read a kline CSV file (with or without a header row)."""
    with open(path, newline="", encoding="utf-8") as handle:
        rows = [r for r in csv.reader(handle) if r and r[0].strip().isdigit()]
    yield from parse_klines(rows)


# Binance's market-data-only host needs no API key; the main host is the fallback.
KLINE_BASE_URLS = ("https://data-api.binance.vision", "https://api.binance.com")
HttpGet = Callable[[str, dict[str, Any]], Any]


def _http_get(url: str, params: dict[str, Any]) -> Any:
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def fetch_klines(
    symbol: str,
    start: int,
    end: int,
    *,
    get: HttpGet = _http_get,
    base_urls: Sequence[str] = KLINE_BASE_URLS,
    page: int = 1000,
) -> Iterator[Kline]:
    """Yield 1-minute klines whose open time is in [start, end] (Unix seconds)."""
    cursor = (start // 60) * 60
    while cursor <= end:
        params = {
            "symbol": symbol,
            "interval": "1m",
            "startTime": cursor * 1000,
            "endTime": end * 1000,
            "limit": page,
        }
        rows, failure = None, None
        for base in base_urls:
            try:
                rows = get(f"{base}/api/v3/klines", params)
                break
            except requests.RequestException as exc:
                failure = exc
        if rows is None:
            assert failure is not None
            raise failure
        bars = list(parse_klines(rows))
        if not bars:
            return
        yield from bars
        cursor = bars[-1][0] + 60
