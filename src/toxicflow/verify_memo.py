"""Check every number in a model-written memo against the SQL results.

    python -m toxicflow.verify_memo --results results/results.json --memo results/memo.md

A number in the memo passes if it equals a value in the results JSON after
cutting or rounding that value to the number of decimal places the memo shows.
Numbers that describe the study design (horizons, fee tiers, thresholds) are
allowed by an explicit list. Anything else fails the run with exit code 1.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator, Sequence
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

# Study-design constants a memo may mention without them being query outputs.
DESIGN_NUMBERS = frozenset(
    Decimal(x)
    for x in ("0.05", "0.30", "0.3", "5", "30", "500", "3000", "1", "25", "60", "300", "0", "3", "10", "100")
)

# A number may be glued to a unit ("4.8bps") but not be part of an identifier ("060_fee", "v3").
_NUMBER = re.compile(r"(?<![\w.])[-+−]?\$?\d[\d,]*(?:\.\d+)?(?![\d_])")
_ROUNDINGS = (ROUND_DOWN, ROUND_HALF_UP, ROUND_HALF_EVEN)


def result_numbers(node: Any) -> Iterator[Decimal]:
    """Every numeric value anywhere in the results JSON."""
    if isinstance(node, bool):
        return
    if isinstance(node, int | float):
        yield Decimal(str(node))
    elif isinstance(node, dict):
        for value in node.values():
            yield from result_numbers(value)
    elif isinstance(node, list):
        for value in node:
            yield from result_numbers(value)


def memo_numbers(text: str) -> list[tuple[str, Decimal]]:
    """Every number written in the memo, as (text as written, value)."""
    found = []
    for match in _NUMBER.finditer(text):
        token = match.group(0)
        cleaned = token.replace(",", "").replace("$", "").replace("−", "-").lstrip("+")
        found.append((token, Decimal(cleaned)))
    return found


def _matches(value: Decimal, sources: Sequence[Decimal]) -> bool:
    if value in DESIGN_NUMBERS or -value in DESIGN_NUMBERS:
        return True
    places = max(-int(value.as_tuple().exponent), 0)
    quantum = Decimal(1).scaleb(-places)
    for source in sources:
        for magnitude in (source, abs(source)):  # "a loss of 12.3" may drop the sign
            if any(magnitude.quantize(quantum, rounding=mode) == value for mode in _ROUNDINGS):
                return True
    return False


def unverified_numbers(memo: str, results: Any) -> list[str]:
    sources = list(result_numbers(results))
    return [token for token, value in memo_numbers(memo) if not _matches(value, sources)]


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", required=True)
    parser.add_argument("--memo", required=True)
    args = parser.parse_args(argv)

    results = json.loads(Path(args.results).read_text(encoding="utf-8"))
    memo = Path(args.memo).read_text(encoding="utf-8")
    bad = unverified_numbers(memo, results)
    checked = len(memo_numbers(memo))
    if bad:
        print(f"FAIL: {len(bad)} of {checked} numbers in the memo are not in the results: {', '.join(bad)}")
        sys.exit(1)
    print(f"OK: all {checked} numbers in the memo match the results")


if __name__ == "__main__":
    main()
