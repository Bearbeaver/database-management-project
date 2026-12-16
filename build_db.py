"""Create and populate the university database.

    python build_db.py                      # university.db, 3000 students
    python build_db.py --students 20000     # bigger data set
    python build_db.py --no-indexes         # skip secondary indexes (for benchmarking)
"""

from __future__ import annotations

import argparse
import sqlite3
import time
from pathlib import Path

from seed_data import populate

ROOT = Path(__file__).resolve().parent
SQL_DIR = ROOT / "sql"


def apply_indexes(conn: sqlite3.Connection) -> None:
    conn.executescript((SQL_DIR / "indexes.sql").read_text(encoding="utf-8"))
    conn.execute("ANALYZE")  # give the query planner real table statistics


def build(db_path, students: int = 3000, seed: int = 42, with_indexes: bool = True) -> Path:
    path = Path(db_path)
    for suffix in ("", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        conn.executescript((SQL_DIR / "views.sql").read_text(encoding="utf-8"))
        populate(conn, students, seed)
        if with_indexes:
            apply_indexes(conn)
        bad = conn.execute("PRAGMA foreign_key_check").fetchall()
        if bad:
            raise RuntimeError(f"Foreign key violations after seeding: {bad[:3]}")
    finally:
        conn.close()
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="university.db")
    ap.add_argument("--students", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-indexes", action="store_true")
    args = ap.parse_args()

    t0 = time.perf_counter()
    path = build(args.db, args.students, args.seed, with_indexes=not args.no_indexes)
    conn = sqlite3.connect(str(path))
    print(f"Built {path} in {time.perf_counter() - t0:.2f}s")
    for table in ("departments", "programmes", "lecturers", "courses", "course_offerings",
                  "students", "enrollments", "residences", "rooms", "accommodation_allocations"):
        print(f"  {table:<28}{conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]:>8,}")
    conn.close()


if __name__ == "__main__":
    main()
