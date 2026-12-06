"""Decode Uniswap v3 `Swap` events straight from raw `eth_getLogs` output.

No web3 wrapper: the event is identified by its topic0 (the keccak-256 hash of
the event signature), the two indexed addresses are read from the topics and
the five non-indexed fields are read from the 32-byte words of the data blob.

    event Swap(
        address indexed sender,
        address indexed recipient,
        int256 amount0,
        int256 amount1,
        uint160 sqrtPriceX96,
        uint128 liquidity,
        int24 tick
    );
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SWAP_SIGNATURE = "Swap(address,address,int256,int256,uint160,uint128,int24)"
# keccak256(SWAP_SIGNATURE); tests/test_abi.py recomputes it.
SWAP_TOPIC0 = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"

_WORD = 32
_DATA_WORDS = 5


class LogDecodeError(ValueError):
    """Raised when a log is not a well-formed Uniswap v3 Swap event."""


@dataclass(frozen=True)
class SwapLog:
    pool: str
    block_number: int
    block_hash: str
    tx_hash: str
    tx_index: int
    log_index: int
    sender: str
    recipient: str
    amount0: int  # signed pool balance change of token0, raw units
    amount1: int  # signed pool balance change of token1, raw units
    sqrt_price_x96: int
    liquidity: int
    tick: int
    block_timestamp: int | None  # only some nodes include it in the log


def _hex_to_int(value: str) -> int:
    return int(value, 16)


def _topic_to_address(topic: str) -> str:
    raw = bytes.fromhex(topic.removeprefix("0x"))
    if len(raw) != _WORD or any(raw[:12]):
        raise LogDecodeError(f"topic is not a left-padded address: {topic}")
    return "0x" + raw[12:].hex()


def _word(data: bytes, index: int, *, signed: bool) -> int:
    start = index * _WORD
    return int.from_bytes(data[start : start + _WORD], "big", signed=signed)


def decode_swap_log(log: dict[str, Any]) -> SwapLog:
    """Decode one raw JSON-RPC log object into a `SwapLog`."""
    topics = log.get("topics") or []
    if len(topics) != 3 or topics[0].lower() != SWAP_TOPIC0:
        raise LogDecodeError("not a Uniswap v3 Swap log (topics)")
    if log.get("removed"):
        raise LogDecodeError("log was removed by a chain reorganisation")

    data = bytes.fromhex(str(log["data"]).removeprefix("0x"))
    if len(data) != _DATA_WORDS * _WORD:
        raise LogDecodeError(f"expected {_DATA_WORDS * _WORD} data bytes, got {len(data)}")

    sqrt_price_x96 = _word(data, 2, signed=False)
    liquidity = _word(data, 3, signed=False)
    tick = _word(data, 4, signed=True)  # int24, sign-extended to 256 bits by the ABI
    if sqrt_price_x96 >= 1 << 160 or liquidity >= 1 << 128 or not -(1 << 23) <= tick < 1 << 23:
        raise LogDecodeError("field outside its Solidity type range")

    timestamp = log.get("blockTimestamp")
    return SwapLog(
        pool=str(log["address"]).lower(),
        block_number=_hex_to_int(log["blockNumber"]),
        block_hash=str(log["blockHash"]).lower(),
        tx_hash=str(log["transactionHash"]).lower(),
        tx_index=_hex_to_int(log["transactionIndex"]),
        log_index=_hex_to_int(log["logIndex"]),
        sender=_topic_to_address(topics[1]),
        recipient=_topic_to_address(topics[2]),
        amount0=_word(data, 0, signed=True),
        amount1=_word(data, 1, signed=True),
        sqrt_price_x96=sqrt_price_x96,
        liquidity=liquidity,
        tick=tick,
        block_timestamp=_hex_to_int(timestamp) if timestamp else None,
    )
