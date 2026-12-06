"""End-to-end on a tiny hand-computed dataset: raw logs in, SQL numbers out."""

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from helpers import USDC, WETH, make_log, sqrt_price_for

from toxicflow import db
from toxicflow.analyze import run_reports
from toxicflow.cex import parse_klines
from toxicflow.db import Pool
from toxicflow.ingest import ingest_swaps

POOL = Pool("0x" + "aa" * 20, "TEST 0.30%", 3000, 6, 18)
T0 = 1_700_000_040  # a whole minute, so bar boundaries are easy to read

# block, log_index, tx_index, USDC into pool, WETH into pool, pool price after
SWAPS = [
    (100, 0, 0, 2_006 * USDC, -1 * WETH, 2_500),  # trader buys 1 ETH for 2,006 USDC, top of block
    (101, 0, 20, -2_000 * USDC, 1 * WETH, 6_400),  # trader sells 1 ETH for 2,000 USDC, late in block
    (106, 0, 5, 100 * USDC, -(WETH // 100), 10_000),  # small buy that moves the price
]
# open_time, open: the reference price at each minute boundary
BARS = [
    (T0 + 60 * i, price)
    for i, price in enumerate([2_005.0, 2_010.0, 2_012.0, 2_015.0, 2_020.0, 2_030.0, 2_040.0, 2_050.0])
]


class FakeNode:
    def __init__(self, logs: list[dict[str, Any]]) -> None:
        self.logs = logs

    def __call__(self, payload: Any) -> Any:
        if isinstance(payload, list):
            return [
                {"id": p["id"], "result": {"timestamp": hex(T0 + 12 * (int(p["params"][0], 16) - 100))}}
                for p in payload
            ]
        query = payload["params"][0]
        start, end = int(query["fromBlock"], 16), int(query["toBlock"], 16)
        return {"result": [x for x in self.logs if start <= int(x["blockNumber"], 16) <= end]}


@pytest.fixture
def logs() -> list[dict[str, Any]]:
    return [
        make_log(
            pool=POOL.address,
            block=block,
            log_index=log_index,
            tx_index=tx_index,
            amount0=amount0,
            amount1=amount1,
            sqrt_price_x96=sqrt_price_for(price),
        )
        for block, log_index, tx_index, amount0, amount1, price in SWAPS
    ]


@pytest.fixture
def conn(tmp_path: Path, logs: list[dict[str, Any]]) -> sqlite3.Connection:
    connection = db.connect(tmp_path / "test.db")
    assert ingest_swaps(connection, FakeNode(logs), [POOL], 100, 110) == 3
    db.insert_cex_prices(connection, "ETHUSDC", parse_klines([[t * 1000, o, o, o, o, 1.0] for t, o in BARS]))
    connection.commit()
    return connection


def test_ingest_is_idempotent(conn: sqlite3.Connection, logs: list[dict[str, Any]]) -> None:
    assert ingest_swaps(conn, FakeNode(logs), [POOL], 100, 110) == 3
    assert conn.execute("SELECT COUNT(*) FROM swaps").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM blocks").fetchone()[0] == 3


def test_a_reorged_block_replaces_the_old_row(conn: sqlite3.Connection) -> None:
    replacement = make_log(
        pool=POOL.address,
        block=106,
        log_index=0,
        amount0=50 * USDC,
        amount1=-(WETH // 200),
        sqrt_price_x96=sqrt_price_for(10_000),
    )
    replacement["blockHash"] = "0x" + "ff" * 32
    ingest_swaps(conn, FakeNode([replacement]), [POOL], 106, 106)
    row = conn.execute("SELECT block_hash, token0_delta FROM swaps WHERE block_number = 106").fetchone()
    assert row["block_hash"] == "0x" + "ff" * 32
    assert row["token0_delta"] == 50.0


def test_raw_values_are_stored_exactly(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT * FROM swaps WHERE block_number = 100").fetchone()
    assert row["amount1_raw"] == str(-WETH)
    assert row["sqrt_price_x96"] == str(sqrt_price_for(2_500))
    assert (row["token0_delta"], row["token1_delta"], row["price"]) == (2006.0, -1.0, 2500.0)


def test_block_markouts(conn: sqlite3.Connection) -> None:
    rows = {r["n_blocks"]: r for r in run_reports(conn)["030_markouts_by_block_horizon"]}
    # +1 block: swap@100 marked at 6,400 (price after block 101): 2006 - 6400 = -4394
    #           swap@101 marked at 6,400 (no swap in 102):        -2000 + 6400 = +4400
    #           swap@106 has no block 107 in the sample, so it is left out
    assert rows[1]["swaps"] == 2
    assert rows[1]["net_lp_pnl_usdc"] == pytest.approx(6.0)
    # fees: 2006 * 0.3% + 1 ETH * 0.3% * 6,400
    assert rows[1]["fees_usdc"] == pytest.approx(6.018 + 19.2)
    assert rows[1]["adverse_selection_usdc"] == pytest.approx(6.0 - 25.218)
    assert rows[1]["net_lp_pnl_bps"] == pytest.approx(1e4 * 6.0 / 4006.0)
    # +5 blocks: swap@100 marked at block 105 (still 6,400), swap@101 at block 106 (10,000)
    assert rows[5]["swaps"] == 2
    assert rows[5]["net_lp_pnl_usdc"] == pytest.approx((2006 - 6400) + (-2000 + 10_000))
    # the +25 horizon runs past the sample for every swap
    assert 25 not in rows


def test_cex_markouts(conn: sqlite3.Connection) -> None:
    rows = {r["seconds"]: r for r in run_reports(conn)["040_markouts_vs_cex"]}
    # reference = open of the first bar at or after swap time + horizon
    # swap@100 at T0:     T0, T0+60, T0+300   -> 2005, 2010, 2030
    # swap@101 at T0+12:  T0+60, T0+120, T0+360 -> 2010, 2012, 2040
    # swap@106 at T0+72:  T0+120, T0+180, T0+420 -> 2012, 2015, 2050
    assert rows[0]["swaps"] == 3
    assert rows[0]["net_lp_pnl_usdc"] == pytest.approx((2006 - 2005) + (-2000 + 2010) + (100 - 20.12))
    assert rows[60]["net_lp_pnl_usdc"] == pytest.approx((2006 - 2010) + (-2000 + 2012) + (100 - 20.15))
    assert rows[300]["net_lp_pnl_usdc"] == pytest.approx((2006 - 2030) + (-2000 + 2040) + (100 - 20.50))
    # only the first swap loses money for LPs at 60 and 300 seconds: 2,006 of 4,106 USDC of volume
    assert rows[0]["toxic_volume_share_pct"] == 0
    assert rows[60]["toxic_volume_share_pct"] == pytest.approx(100 * 2006 / 4106)
    assert rows[300]["toxic_volume_share_pct"] == pytest.approx(100 * 2006 / 4106)


def test_coverage_report(conn: sqlite3.Connection) -> None:
    (row,) = run_reports(conn)["070_coverage"]
    assert (row["first_block"], row["last_block"], row["swaps"], row["blocks_with_swaps"]) == (100, 106, 3, 3)
    assert row["first_swap_utc"] == "2023-11-14 22:14:00"
    assert row["swaps_with_cex_price_300s"] == 3


def test_flow_split_and_fee_tier_reports(conn: sqlite3.Connection) -> None:
    results = run_reports(conn)
    split = {r["flow_bucket"]: r for r in results["050_flow_split"]}
    assert set(split) == {"top_of_block", "mid_block", "late_block"}
    assert sum(r["volume_share_pct"] for r in split.values()) == pytest.approx(100.0)
    assert split["top_of_block"]["net_lp_pnl_bps"] == pytest.approx(1e4 * (2006 - 2030) / 2006)

    tiers = {r["scope"]: r for r in results["060_fee_tier_pnl"]}
    assert tiers["all_flow"]["swaps"] == 3
    assert tiers["ex_top_of_block"]["swaps"] == 2
    assert tiers["ex_top_of_block"]["net_lp_pnl_usdc"] == pytest.approx((-2000 + 2040) + (100 - 20.50))


def test_hourly_report(conn: sqlite3.Connection) -> None:
    (row,) = run_reports(conn)["020_hourly_volume_fees"]
    assert row["swaps"] == 3
    assert row["volume_usdc"] == pytest.approx(2006 + 2000 + 100)
