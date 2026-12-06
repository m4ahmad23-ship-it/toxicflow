"""Render the SQL results as Markdown tables.

Formatting only: every value is a query output, shown to two decimal places.
"""

from __future__ import annotations

from typing import Any

TITLES = {
    "070_coverage": "Sample coverage",
    "060_fee_tier_pnl": "Fee tiers: net LP P&L at 300 seconds against the CEX price",
    "050_flow_split": "Flow split by position in the block (300 seconds, CEX price)",
    "040_markouts_vs_cex": "Markouts against the CEX price",
    "030_markouts_by_block_horizon": "Markouts against the pool's own later price",
}


def _cell(value: Any) -> str:
    if isinstance(value, bool) or value is None:
        return "" if value is None else str(value)
    if isinstance(value, int):
        return f"{value:,}" if abs(value) < 10_000_000 else str(value)  # block numbers stay plain
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


def _table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "_No rows._\n"
    columns = list(rows[0])
    lines = ["| " + " | ".join(columns) + " |", "|" + "|".join("---" for _ in columns) + "|"]
    lines += ["| " + " | ".join(_cell(row[c]) for c in columns) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def render_summary(results: dict[str, list[dict[str, Any]]]) -> str:
    parts = [
        "# Results\n",
        "Every figure below is the output of a query in `sql/`. bps are of USDC volume.\n",
    ]
    for name, title in TITLES.items():
        if name in results:
            parts += [f"## {title}\n", f"`sql/{name}.sql`\n", _table(results[name])]
    return "\n".join(parts)
