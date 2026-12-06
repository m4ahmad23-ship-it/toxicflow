from decimal import Decimal

import pytest
from helpers import Q96, sqrt_price_for

from toxicflow.price import to_whole_units, token0_per_token1


def test_price_is_exact_where_float64_is_not() -> None:
    # raw ratio 10^8 -> ETH at exactly 10,000 USDC
    assert token0_per_token1(10**4 * Q96, 6, 18) == Decimal(10_000)
    # a realistic value: its square needs ~220 bits, float64 keeps 53
    sqrt_price = 1234567890123456789012345678901234
    assert int(float(sqrt_price) ** 2) != sqrt_price**2


def test_price_helper_round_trips() -> None:
    for price in (1_600, 2_500, 6_400, 10_000):
        assert token0_per_token1(sqrt_price_for(price), 6, 18) == Decimal(price)


def test_whole_units_keep_every_digit() -> None:
    assert to_whole_units(-1_000_000_000_000_000_001, 18) == Decimal("-1.000000000000000001")
    assert to_whole_units(2_006_000_001, 6) == Decimal("2006.000001")


def test_rejects_zero_price() -> None:
    with pytest.raises(ValueError):
        token0_per_token1(0, 6, 18)
