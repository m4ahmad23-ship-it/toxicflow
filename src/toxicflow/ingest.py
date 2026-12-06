"""Ingest Swap logs, block timestamps and CEX klines into SQLite.

    # the latest 7,200 finalised blocks (about a day), no API key needed
    python -m toxicflow.ingest --db data/toxicflow.db --last-blocks 7200 --fetch-klines

    # an explicit range with reference prices from downloaded kline files
    python -m toxicflow.ingest --db data/toxicflow.db --from-block N --to-block M \\
        --klines-csv data/ETHUSDC-1m-2026-12-05.csv

Endpoints: --rpc-url (repeatable), else RPC_URL (comma separated), else the
public endpoints in config.DEFAULT_RPC_URLS.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
from collections.abc import Sequence

from . import cex, db, rpc
from .abi import SWAP_TOPIC0, decode_swap_log
from .config import CEX_SYMBOL, CONFIRMATIONS, DEFAULT_RPC_URLS, MAX_HORIZON_SECONDS, POOLS


def ingest_swaps(
    conn: sqlite3.Connection,
    transport: rpc.Transport,
    pools: Sequence[db.Pool],
    from_block: int,
    to_block: int,
    *,
    chunk: int = 2_000,
) -> int:
    """Fetch, decode and store every Swap log of each pool in the block range."""
    total = 0
    for pool in pools:
        db.upsert_pool(conn, pool)
        logs = rpc.get_logs(transport, pool.address, SWAP_TOPIC0, from_block, to_block, chunk=chunk)
        swaps = [decode_swap_log(log) for log in logs]
        total += db.insert_swaps(conn, pool, swaps)
        db.insert_blocks(
            conn, {s.block_number: s.block_timestamp for s in swaps if s.block_timestamp is not None}
        )
    missing = [
        row[0]
        for row in conn.execute(
            "SELECT DISTINCT s.block_number FROM swaps s "
            "LEFT JOIN blocks b ON b.block_number = s.block_number "
            "WHERE b.block_number IS NULL ORDER BY s.block_number"
        )
    ]
    if missing:
        db.insert_blocks(conn, rpc.get_block_timestamps(transport, missing))
    conn.commit()
    return total


def latest_window(
    transport: rpc.Transport, blocks: int, *, confirmations: int = CONFIRMATIONS
) -> tuple[int, int]:
    """The inclusive range of the latest `blocks` blocks that are `confirmations` behind the head."""
    to_block = rpc.get_block_number(transport) - confirmations
    return to_block - blocks + 1, to_block


def fetch_reference_prices(conn: sqlite3.Connection, *, get: cex.HttpGet | None = None) -> int:
    """Fetch klines covering every stored swap, from a minute before the first to the longest horizon."""
    first, last = conn.execute(
        "SELECT MIN(b.timestamp), MAX(b.timestamp) FROM swaps s JOIN blocks b USING (block_number)"
    ).fetchone()
    if first is None:
        return 0
    start, end = first - 60, last + MAX_HORIZON_SECONDS + 120
    if get is None:
        bars = cex.fetch_klines(CEX_SYMBOL, start, end)
    else:
        bars = cex.fetch_klines(CEX_SYMBOL, start, end, get=get)
    return db.insert_cex_prices(conn, CEX_SYMBOL, bars)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", required=True)
    parser.add_argument("--from-block", type=int)
    parser.add_argument("--to-block", type=int)
    parser.add_argument("--last-blocks", type=int, help="ingest the latest N finalised blocks")
    parser.add_argument("--rpc-url", action="append", default=[])
    parser.add_argument("--chunk", type=int, default=2_000)
    parser.add_argument("--klines-csv", action="append", default=[])
    parser.add_argument("--fetch-klines", action="store_true", help="fetch reference prices from Binance")
    args = parser.parse_args(argv)

    explicit = args.from_block is not None and args.to_block is not None
    if explicit == (args.last_blocks is not None):
        parser.error("pass either --from-block and --to-block, or --last-blocks")

    urls = args.rpc_url or [u.strip() for u in os.environ.get("RPC_URL", "").split(",") if u.strip()]
    urls = urls or list(DEFAULT_RPC_URLS)
    transport = rpc.fallback_transport([rpc.http_transport(url) for url in urls])

    if explicit:
        from_block, to_block = args.from_block, args.to_block
    else:
        from_block, to_block = latest_window(transport, args.last_blocks)
    print(f"blocks {from_block} to {to_block} ({to_block - from_block + 1} blocks), {len(urls)} endpoint(s)")

    conn = db.connect(args.db)
    count = ingest_swaps(conn, transport, POOLS, from_block, to_block, chunk=args.chunk)
    print(f"swaps stored: {count}")
    for path in args.klines_csv:
        bars = db.insert_cex_prices(conn, CEX_SYMBOL, cex.read_kline_csv(path))
        print(f"klines stored from {path}: {bars}")
    if args.fetch_klines:
        print(f"klines fetched: {fetch_reference_prices(conn)}")
    conn.commit()


if __name__ == "__main__":
    main()
