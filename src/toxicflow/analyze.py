"""Run the versioned SQL reports and write their results as JSON.

    python -m toxicflow.analyze --db data/toxicflow.db --out results/results.json \\
        --summary results/summary.md

Every number in the output comes from a .sql file in sql/. Python only runs
the files and serialises the rows.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import db
from .report import render_summary

VIEWS_FILE = "010_views.sql"


def report_files() -> list[Path]:
    """The report queries: every numbered .sql file after the schema and views."""
    return sorted(p for p in db.SQL_DIR.glob("*.sql") if p.name[:3] >= "020")


def run_reports(conn: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    conn.executescript((db.SQL_DIR / VIEWS_FILE).read_text(encoding="utf-8"))
    results: dict[str, list[dict[str, Any]]] = {}
    for path in report_files():
        rows = conn.execute(path.read_text(encoding="utf-8")).fetchall()
        results[path.stem] = [dict(row) for row in rows]
    return results


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--summary", help="also write the results as Markdown tables")
    args = parser.parse_args(argv)

    results = run_reports(db.connect(args.db))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if args.summary:
        Path(args.summary).write_text(render_summary(results), encoding="utf-8")
    for name, rows in results.items():
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    main()
