"""Exact price arithmetic for Uniswap v3.

A pool stores sqrt(token1/token0) as a Q64.96 fixed-point integer. Squaring it
overflows float64's 53-bit mantissa, so everything here is integer or Decimal.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

Q192 = 1 << 192
_PRECISION = 60


def token0_per_token1(sqrt_price_x96: int, decimals0: int, decimals1: int) -> Decimal:
    """Price of one whole token1 in whole token0 units.

    For USDC/WETH pools token0 is USDC (6 decimals) and token1 is WETH (18), so
    this is the ETH price in USDC.
    """
    if sqrt_price_x96 <= 0:
        raise ValueError("sqrtPriceX96 must be positive")
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        # raw ratio token1/token0 = sqrt^2 / 2^192; invert and rescale by decimals
        scale = Decimal(10) ** (decimals1 - decimals0)
        return scale * Decimal(Q192) / (Decimal(sqrt_price_x96) * Decimal(sqrt_price_x96))


def to_whole_units(raw_amount: int, decimals: int) -> Decimal:
    """Convert a raw token amount to whole tokens without losing precision."""
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        return Decimal(raw_amount) / (Decimal(10) ** decimals)
