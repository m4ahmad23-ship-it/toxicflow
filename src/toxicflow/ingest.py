"""Ingest Swap logs, block timestamps and CEX klines into SQLite.

    python -m toxicflow.ingest --db data/toxicflow.db --from-block N --to-block M \\
        --klines-csv data/ETHUSDC-1m.csv

The node URL is read from --rpc-url or the RPC_URL environment variable.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
from collections.abc import Sequence

from . import cex, db, rpc
from .abi import SWAP_TOPIC0, decode_swap_log
from .config import CEX_SYMBOL, POOLS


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


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", required=True)
    parser.add_argument("--from-block", type=int, required=True)
    parser.add_argument("--to-block", type=int, required=True)
    parser.add_argument("--rpc-url", default=os.environ.get("RPC_URL"))
    parser.add_argument("--chunk", type=int, default=2_000)
    parser.add_argument("--klines-csv", action="append", default=[])
    args = parser.parse_args(argv)
    if not args.rpc_url:
        parser.error("pass --rpc-url or set RPC_URL")

    conn = db.connect(args.db)
    count = ingest_swaps(
        conn, rpc.http_transport(args.rpc_url), POOLS, args.from_block, args.to_block, chunk=args.chunk
    )
    print(f"swaps stored: {count}")
    for path in args.klines_csv:
        bars = db.insert_cex_prices(conn, CEX_SYMBOL, cex.read_kline_csv(path))
        print(f"klines stored from {path}: {bars}")
    conn.commit()


if __name__ == "__main__":
    main()
