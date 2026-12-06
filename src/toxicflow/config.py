"""The two pools compared: the same pair at two fee tiers on Ethereum mainnet."""

from __future__ import annotations

from .db import Pool

USDC_DECIMALS = 6
WETH_DECIMALS = 18

POOLS = (
    Pool(
        address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
        name="USDC/WETH 0.05%",
        fee_ppm=500,
        decimals0=USDC_DECIMALS,
        decimals1=WETH_DECIMALS,
    ),
    Pool(
        address="0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8",
        name="USDC/WETH 0.30%",
        fee_ppm=3000,
        decimals0=USDC_DECIMALS,
        decimals1=WETH_DECIMALS,
    ),
)

CEX_SYMBOL = "ETHUSDC"
