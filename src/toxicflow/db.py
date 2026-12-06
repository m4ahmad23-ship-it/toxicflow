"""SQLite storage. Loads are idempotent: re-running a range rewrites the same rows."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .abi import SwapLog
from .price import to_whole_units, token0_per_token1

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


@dataclass(frozen=True)
class Pool:
    address: str
    name: str
    fee_ppm: int  # 500 = 0.05%, 3000 = 0.30%
    decimals0: int
    decimals1: int


def connect(path: str | Path) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript((SQL_DIR / "001_schema.sql").read_text(encoding="utf-8"))
    return conn


def upsert_pool(conn: sqlite3.Connection, pool: Pool) -> None:
    conn.execute(
        "INSERT INTO pools (address, name, fee_ppm, decimals0, decimals1) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(address) DO UPDATE SET name = excluded.name, fee_ppm = excluded.fee_ppm, "
        "decimals0 = excluded.decimals0, decimals1 = excluded.decimals1",
        (pool.address.lower(), pool.name, pool.fee_ppm, pool.decimals0, pool.decimals1),
    )


def insert_swaps(conn: sqlite3.Connection, pool: Pool, swaps: Iterable[SwapLog]) -> int:
    """Insert decoded swaps. Raw integers are kept exactly as text; the analysis
    columns are computed with Decimal and stored as REAL for SQL aggregation.

    The key is (block_number, log_index). If a reorganisation replaced a block,
    the row for that key is overwritten with the canonical block's log.
    """
    rows = [
        (
            s.block_number,
            s.log_index,
            s.pool,
            s.block_hash,
            s.tx_hash,
            s.tx_index,
            s.sender,
            s.recipient,
            str(s.amount0),
            str(s.amount1),
            str(s.sqrt_price_x96),
            str(s.liquidity),
            s.tick,
            float(to_whole_units(s.amount0, pool.decimals0)),
            float(to_whole_units(s.amount1, pool.decimals1)),
            float(token0_per_token1(s.sqrt_price_x96, pool.decimals0, pool.decimals1)),
        )
        for s in swaps
    ]
    conn.executemany(
        "INSERT OR REPLACE INTO swaps (block_number, log_index, pool, block_hash, tx_hash, tx_index, "
        "sender, recipient, amount0_raw, amount1_raw, sqrt_price_x96, liquidity, tick, "
        "token0_delta, token1_delta, price) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    return len(rows)


def insert_blocks(conn: sqlite3.Connection, timestamps: dict[int, int]) -> None:
    conn.executemany(
        "INSERT OR REPLACE INTO blocks (block_number, timestamp) VALUES (?, ?)", timestamps.items()
    )


def insert_cex_prices(
    conn: sqlite3.Connection, symbol: str, klines: Iterable[tuple[int, float, float, float, float, float]]
) -> int:
    rows = [(symbol, *k) for k in klines]
    conn.executemany(
        "INSERT OR REPLACE INTO cex_prices (symbol, open_time, open, high, low, close, volume) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    return len(rows)
