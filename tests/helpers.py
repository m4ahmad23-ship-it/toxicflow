"""Build raw JSON-RPC logs for tests by ABI-encoding known values."""

from __future__ import annotations

import math
from typing import Any

from toxicflow.abi import SWAP_TOPIC0

USDC = 10**6
WETH = 10**18
Q96 = 1 << 96


def _word(value: int) -> str:
    return value.to_bytes(32, "big", signed=value < 0).hex()


def _address_topic(address: str) -> str:
    return "0x" + address.removeprefix("0x").lower().rjust(64, "0")


def sqrt_price_for(eth_price_usdc: int) -> int:
    """sqrtPriceX96 for a USDC/WETH pool at a whole-number ETH price.

    raw ratio token1/token0 = 10^12 / price; exact when that is a perfect square.
    """
    ratio = 10**12 // eth_price_usdc
    root = math.isqrt(ratio)
    assert root * root == ratio and ratio * eth_price_usdc == 10**12, "pick a price with an exact root"
    return root * Q96


def make_log(
    *,
    pool: str,
    block: int,
    log_index: int,
    tx_index: int = 0,
    amount0: int,
    amount1: int,
    sqrt_price_x96: int,
    liquidity: int = 10**18,
    tick: int = -200_000,
    sender: str = "0x" + "11" * 20,
    recipient: str = "0x" + "22" * 20,
    timestamp: int | None = None,
) -> dict[str, Any]:
    log: dict[str, Any] = {
        "address": pool,
        "topics": [SWAP_TOPIC0, _address_topic(sender), _address_topic(recipient)],
        "data": "0x" + "".join(_word(v) for v in (amount0, amount1, sqrt_price_x96, liquidity, tick)),
        "blockNumber": hex(block),
        "blockHash": "0x" + f"{block:064x}",
        "transactionHash": "0x" + f"{block * 1000 + log_index:064x}",
        "transactionIndex": hex(tx_index),
        "logIndex": hex(log_index),
        "removed": False,
    }
    if timestamp is not None:
        log["blockTimestamp"] = hex(timestamp)
    return log
