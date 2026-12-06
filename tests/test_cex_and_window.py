import sqlite3
from pathlib import Path
from typing import Any

import requests

from toxicflow import db
from toxicflow.cex import fetch_klines
from toxicflow.ingest import fetch_reference_prices, latest_window
from toxicflow.report import render_summary

T0 = 1_700_000_040  # a whole minute


class FakeBinance:
    """Serves one bar per minute for a fixed number of minutes, `limit` bars per request."""

    def __init__(self, minutes: int, fail_hosts: tuple[str, ...] = ()) -> None:
        self.minutes, self.fail_hosts, self.calls = minutes, fail_hosts, 0

    def __call__(self, url: str, params: dict[str, Any]) -> Any:
        if any(host in url for host in self.fail_hosts):
            raise requests.ConnectionError(url)
        self.calls += 1
        opens = [T0 + 60 * i for i in range(self.minutes)]
        wanted = [t for t in opens if params["startTime"] <= t * 1000 <= params["endTime"]]
        return [[t * 1000, "2000.5", "2001", "2000", "2000.7", "3.5"] for t in wanted[: params["limit"]]]


def test_klines_are_paged_until_the_window_is_covered() -> None:
    api = FakeBinance(minutes=25)
    bars = list(fetch_klines("ETHUSDC", T0 + 30, T0 + 60 * 20, get=api, page=10))
    # the window starts at the minute containing `start` and includes the bar that opens at `end`
    assert [b[0] for b in bars] == [T0 + 60 * i for i in range(0, 21)]
    assert bars[0][1] == 2000.5
    assert api.calls == 3


def test_klines_fall_back_to_the_second_host() -> None:
    api = FakeBinance(minutes=3, fail_hosts=("data-api.binance.vision",))
    assert len(list(fetch_klines("ETHUSDC", T0, T0 + 120, get=api))) == 3


def test_latest_window_stops_behind_the_head() -> None:
    def node(payload: Any) -> Any:
        return {"result": hex(1_000_000)}

    assert latest_window(node, 7_200) == (1_000_000 - 64 - 7_200 + 1, 1_000_000 - 64)


def test_reference_prices_cover_every_swap_to_the_longest_horizon(tmp_path: Path) -> None:
    conn: sqlite3.Connection = db.connect(tmp_path / "t.db")
    assert fetch_reference_prices(conn, get=FakeBinance(minutes=0)) == 0  # nothing to cover yet
    conn.execute("INSERT INTO pools VALUES ('0xp', 'P', 500, 6, 18)")
    conn.execute(
        "INSERT INTO swaps (block_number, log_index, pool, tx_hash, tx_index, block_hash, sender, recipient,"
        " amount0_raw, amount1_raw, sqrt_price_x96, liquidity, tick, token0_delta, token1_delta, price)"
        " VALUES (1, 0, '0xp', '0xt', 0, '0xb', '0xs', '0xr', '1', '-1', '1', '1', 0, 1.0, -1.0, 2000.0)"
    )
    db.insert_blocks(conn, {1: T0 + 600})
    stored = fetch_reference_prices(conn, get=FakeBinance(minutes=60))
    opens = [r[0] for r in conn.execute("SELECT open_time FROM cex_prices ORDER BY open_time")]
    assert stored == len(opens)
    assert opens[0] <= T0 + 600 - 60 and opens[-1] >= T0 + 600 + 300 + 60


def test_summary_renders_query_outputs_only() -> None:
    text = render_summary(
        {
            "070_coverage": [{"pool_name": "P", "first_block": 26_571_341, "swaps": 1612}],
            "060_fee_tier_pnl": [{"pool_name": "P", "net_lp_pnl_bps": -1.2374, "volume_usdc": 1234567.891}],
            "020_hourly_volume_fees": [{"swaps": 1}],  # not part of the summary
        }
    )
    assert "| P | 26571341 | 1,612 |" in text
    assert "| P | -1.24 | 1,234,567.89 |" in text
    assert "020_hourly" not in text


def test_connect_creates_the_database_folder(tmp_path: Path) -> None:
    conn = db.connect(tmp_path / "new" / "folder" / "t.db")
    assert conn.execute("SELECT COUNT(*) FROM swaps").fetchone()[0] == 0
