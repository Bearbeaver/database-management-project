"""Run the reporting queries in ./queries and print the results.

    python run_reports.py                 # all reports
    python run_reports.py --report 02     # one report (number or name fragment)
    python run_reports.py --explain       # also show SQLite's query plan
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent
QUERY_DIR = ROOT / "queries"


def discover(selector: str = "") -> List[Path]:
    files = sorted(QUERY_DIR.glob("*.sql"))
    return [f for f in files if selector.lower() in f.name.lower()] if selector else files


def metadata(sql: str) -> Tuple[str, str]:
    title = purpose = ""
    for line in sql.splitlines():
        if line.startswith("-- Title:"):
            title = line[len("-- Title:"):].strip()
        elif line.startswith("-- Purpose:"):
            purpose = line[len("-- Purpose:"):].strip()
    return title, purpose


def render(headers, rows) -> str:
    body = [["" if v is None else str(v) for v in r] for r in rows]
    if not body:
        return "(no rows)"
    widths = [max([len(h)] + [len(r[i]) for r in body]) for i, h in enumerate(headers)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    return "\n".join([fmt.format(*headers), fmt.format(*("-" * w for w in widths))] + [fmt.format(*r) for r in body])


def query_plan(conn: sqlite3.Connection, sql: str) -> List[str]:
    return [r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql.strip().rstrip(";"))]


def run(conn: sqlite3.Connection, path: Path, explain: bool = False) -> None:
    sql = path.read_text(encoding="utf-8")
    title, purpose = metadata(sql)
    print(f"\n=== {path.stem}: {title} ===")
    if purpose:
        print(f"    {purpose}")
    cur = conn.execute(sql)
    headers = [d[0] for d in cur.description]
    print(render(headers, cur.fetchall()))
    if explain:
        print("\n  Query plan:")
        for line in query_plan(conn, sql):
            print(f"    {line}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="university.db")
    ap.add_argument("--report", default="", help="Report number or name fragment, e.g. 02 or pass_rates")
    ap.add_argument("--explain", action="store_true", help="Show EXPLAIN QUERY PLAN output")
    args = ap.parse_args()

    if not Path(args.db).exists():
        print(f"{args.db} not found. Run `python build_db.py` first.", file=sys.stderr)
        return 1
    files = discover(args.report)
    if not files:
        print(f"No report matches '{args.report}'.", file=sys.stderr)
        return 1
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)  # reports never modify data
    try:
        for f in files:
            run(conn, f, args.explain)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # e.g. `python run_reports.py | head`
        sys.exit(0)
