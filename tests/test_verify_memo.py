from decimal import Decimal

from toxicflow.memo import build_messages
from toxicflow.verify_memo import memo_numbers, unverified_numbers

RESULTS = {
    "060_fee_tier_pnl": [
        {
            "pool_name": "USDC/WETH 0.05%",
            "scope": "all_flow",
            "swaps": 41235,
            "net_lp_pnl_bps": -1.2374,
            "fees_usdc": 1234567.891,
        },
        {
            "pool_name": "USDC/WETH 0.30%",
            "scope": "all_flow",
            "swaps": 5120,
            "net_lp_pnl_bps": 4.5618,
            "fees_usdc": 98765.4321,
        },
    ]
}


def test_a_memo_that_only_quotes_results_passes() -> None:
    memo = (
        "The 0.05% pool lost 1.23 bps net over 41,235 swaps on $1,234,567.89 of fees. "
        "The 0.30% pool earned 4.56 bps over 5,120 swaps, marked 300 seconds after each swap."
    )
    assert unverified_numbers(memo, RESULTS) == []


def test_rounded_values_pass_but_invented_ones_fail() -> None:
    assert unverified_numbers("Net was -1.24 bps.", RESULTS) == []  # half-up rounding of -1.2374
    assert unverified_numbers("Net was 4.6 bps.", RESULTS) == []
    assert unverified_numbers("Net was 4.8 bps.", RESULTS) == ["4.8"]
    assert unverified_numbers("Fees were $1,300,000.", RESULTS) == ["$1,300,000"]


def test_derived_arithmetic_is_caught() -> None:
    # 41,235 + 5,120: true, but not a query output, so the memo may not state it
    assert unverified_numbers("Together the pools saw 46,355 swaps.", RESULTS) == ["46,355"]


def test_number_extraction_handles_signs_commas_and_currency() -> None:
    assert [value for _, value in memo_numbers("lost −1.5 bps on $2,000.50, or +3")] == [
        Decimal("-1.5"),
        Decimal("2000.50"),
        Decimal("3"),
    ]
    # identifiers are not numbers
    assert memo_numbers("see report 060_fee_tier_pnl and the v3 pool") == []
    # a unit glued to a number does not hide it from the check
    assert [value for _, value in memo_numbers("4.8bps")] == [Decimal("4.8")]


def test_prompt_contains_only_the_memo_reports() -> None:
    messages = build_messages({**RESULTS, "020_hourly_volume_fees": [{"swaps": 999999}]})
    assert "060_fee_tier_pnl" in messages[1]["content"]
    assert "999999" not in messages[1]["content"]
