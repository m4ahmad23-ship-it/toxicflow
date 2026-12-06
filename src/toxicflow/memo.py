"""Draft a pool liquidity deployment memo from the verified SQL results.

The model writes prose only. It is given the results JSON and told to quote
figures from it without doing arithmetic; `toxicflow.verify_memo` then checks
every number in the memo against the same JSON and fails the run on a mismatch.

Any OpenAI-compatible chat-completions endpoint works. Configure with:
    MEMO_API_URL   e.g. https://api.deepseek.com/chat/completions
    MEMO_API_KEY
    MEMO_MODEL

    python -m toxicflow.memo --results results/results.json --out results/memo.md
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import requests

REPORTS_FOR_MEMO = (
    "030_markouts_by_block_horizon",
    "040_markouts_vs_cex",
    "050_flow_split",
    "060_fee_tier_pnl",
)

SYSTEM_PROMPT = """You are a corporate development analyst at a digital-asset market maker.
Write a short pool liquidity deployment memo in Markdown from the JSON results you are given.

Rules:
- Every figure you write must appear in the JSON. Copy figures; never add, subtract, average or annualise.
- Round only by cutting decimal places (2 for USD and bps, 1 for percentages), never to "about" values.
- If the JSON does not support a claim, say the data does not show it.
- Sections: Question, Findings (one bullet per fee tier), Toxic-flow profile, Recommendation, Caveats.
- Under 300 words. No preamble."""


def build_messages(results: dict[str, Any]) -> list[dict[str, str]]:
    subset = {name: results[name] for name in REPORTS_FOR_MEMO if name in results}
    question = (
        "Should a desk provide passive liquidity in the USDC/WETH 0.05% pool, the 0.30% pool, both or "
        "neither, and how much of the answer depends on top-of-block flow?"
    )
    user = f"Question: {question}\n\nResults JSON:\n{json.dumps(subset, indent=2)}"
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def draft_memo(
    results: dict[str, Any], *, api_url: str, api_key: str, model: str, timeout: float = 120.0
) -> str:
    response = requests.post(
        api_url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": model, "messages": build_messages(results), "temperature": 0},
        timeout=timeout,
    )
    response.raise_for_status()
    return str(response.json()["choices"][0]["message"]["content"]).strip() + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    missing = [name for name in ("MEMO_API_URL", "MEMO_API_KEY", "MEMO_MODEL") if not os.environ.get(name)]
    if missing:
        parser.error(f"set {', '.join(missing)}")

    results = json.loads(Path(args.results).read_text(encoding="utf-8"))
    memo = draft_memo(
        results,
        api_url=os.environ["MEMO_API_URL"],
        api_key=os.environ["MEMO_API_KEY"],
        model=os.environ["MEMO_MODEL"],
    )
    Path(args.out).write_text(memo, encoding="utf-8")
    print(f"memo written to {args.out} ({len(memo.split())} words)")


if __name__ == "__main__":
    main()
