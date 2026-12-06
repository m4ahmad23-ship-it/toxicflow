"""The decoder against logs emitted by a real EVM (contracts/src/SwapEmitter.sol).

tests/helpers.py builds logs with its own ABI encoder, which could share a
mistake with the decoder. These logs were produced by the EVM itself, so the
two sides are independent. tools/make_evm_fixture.py regenerates the file.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from toxicflow.abi import decode_swap_log

FIXTURE = Path(__file__).parent / "fixtures" / "evm_swap_logs.json"
CASES: list[dict[str, Any]] = json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_fixture_covers_the_type_extremes() -> None:
    amounts = {int(c["inputs"]["amount0"]) for c in CASES}
    assert -(1 << 255) in amounts  # int256 minimum
    assert any(int(c["inputs"]["sqrtPriceX96"]) == (1 << 160) - 1 for c in CASES)
    assert any(c["inputs"]["tick"] == -887_272 for c in CASES)  # Uniswap's minimum tick


@pytest.mark.parametrize("case", CASES, ids=[f"case{i}" for i in range(len(CASES))])
def test_decoder_recovers_every_input(case: dict[str, Any]) -> None:
    inputs, swap = case["inputs"], decode_swap_log(case["log"])
    assert swap.sender == inputs["sender"]
    assert swap.recipient == inputs["recipient"]
    assert swap.amount0 == int(inputs["amount0"])
    assert swap.amount1 == int(inputs["amount1"])
    assert swap.sqrt_price_x96 == int(inputs["sqrtPriceX96"])
    assert swap.liquidity == int(inputs["liquidity"])
    assert swap.tick == inputs["tick"]
    assert swap.pool == case["log"]["address"].lower()
