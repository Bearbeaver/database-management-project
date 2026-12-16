"""Measure what the secondary indexes in sql/indexes.sql actually buy you.

Builds the database WITHOUT secondary indexes, times every report, applies the
indexes, then times them again. Best of N runs; the data set is deterministic.

    python benchmark_indexes.py --students 20000
"""

from __future__ import annotations

import argparse
import sqlite3
import tempfile
import time
from pathlib import Path

from build_db import apply_indexes, build
from run_reports import discover, query_plan


def best_ms(conn: sqlite3.Connection, sql: str, repeats: int) -> float:
    times = []
    for _ in range(repeats):
        t = time.perf_counter()
        conn.execute(sql).fetchall()
        times.append((time.perf_counter() - t) * 1000)
    return min(times)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--students", type=int, default=20000)
    ap.add_argument("--repeats", type=int, default=5)
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        db = build(Path(tmp) / "bench.db", students=args.students, with_indexes=False)
        conn = sqlite3.connect(str(db))
        enrol = conn.execute("SELECT COUNT(*) FROM enrollments").fetchone()[0]
        print(f"{args.students:,} students, {enrol:,} enrolments\n")

        files = discover()
        sqls = {f: f.read_text(encoding="utf-8") for f in files}
        before = {f: best_ms(conn, s, args.repeats) for f, s in sqls.items()}
        plans_before = {f: query_plan(conn, s) for f, s in sqls.items()}

        apply_indexes(conn)
        after = {f: best_ms(conn, s, args.repeats) for f, s in sqls.items()}
        plans_after = {f: query_plan(conn, s) for f, s in sqls.items()}

        print(f"{'report':<38}{'no indexes':>12}{'indexed':>10}{'speed-up':>10}")
        print("-" * 70)
        for f in files:
            print(f"{f.stem:<38}{before[f]:>10.1f}ms{after[f]:>8.1f}ms{before[f] / after[f]:>9.1f}x")

        print("\nQuery plans for the first report that changed most:")
        worst = max(files, key=lambda f: before[f] / after[f])
        print(f"\n{worst.stem}\n  before:")
        for line in plans_before[worst]:
            print(f"    {line}")
        print("  after:")
        for line in plans_after[worst]:
            print(f"    {line}")
        conn.close()


if __name__ == "__main__":
    main()
