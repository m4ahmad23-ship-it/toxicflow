"""Centralised-exchange reference prices from 1-minute klines.

A kline row is the list Binance's public market-data API returns:
[open_time_ms, open, high, low, close, volume, close_time_ms, ...].
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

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
