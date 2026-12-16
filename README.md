# University Database Management Project

[![CI](https://github.com/<your-username>/database-management-project/actions/workflows/ci.yml/badge.svg)](https://github.com/<your-username>/database-management-project/actions)

A relational database for a university: students, programmes, courses, lecturers, results and residence allocation. It has a normalised schema (3NF), a reproducible data generator, six analytical SQL reports, and a benchmark that measures what each index and query rewrite actually buys. Pure Python standard library (SQLite), with no dependencies to install.

## Quick start

```bash
git clone https://github.com/<your-username>/database-management-project.git
cd database-management-project

python build_db.py                        # creates university.db (3,000 students, ~45k enrolments)
python run_reports.py                     # run all 6 reports
python run_reports.py --report 02         # one report (number or name fragment)
python run_reports.py --explain           # also print SQLite's query plan
python benchmark_indexes.py --students 20000   # indexed vs. non-indexed timings
pytest                                    # run the tests
```

Open `university.db` in any SQLite client (DB Browser for SQLite, DBeaver, `sqlite3`) to explore it yourself; the `v_student_results` view is a good starting point.

## Schema

```mermaid
erDiagram
    DEPARTMENTS ||--o{ PROGRAMMES : offers
    DEPARTMENTS ||--o{ LECTURERS : employs
    DEPARTMENTS ||--o{ COURSES : owns
    PROGRAMMES  ||--o{ STUDENTS : "enrolled in"
    COURSES     ||--o{ COURSE_OFFERINGS : "offered as"
    LECTURERS   ||--o{ COURSE_OFFERINGS : teaches
    STUDENTS    ||--o{ ENROLLMENTS : takes
    COURSE_OFFERINGS ||--o{ ENROLLMENTS : "has"
    RESIDENCES  ||--o{ ROOMS : contains
    ROOMS       ||--o{ ACCOMMODATION_ALLOCATIONS : "assigned via"
    STUDENTS    ||--o{ ACCOMMODATION_ALLOCATIONS : "housed through"
```

Design decisions:

- **`course_offerings`** separates a course (what is taught) from an offering (who taught it, when). This is what lets one course be tracked across years.
- **`enrollments`** resolves the student ↔ offering many-to-many relationship and is `WITHOUT ROWID` with a composite primary key.
- **Integrity lives in the database**: foreign keys, `CHECK` constraints (grades 0 to 100, semester 1 or 2) and a **trigger** that makes over-allocating a room impossible.
- Secondary indexes are kept in `sql/indexes.sql`, separate from the schema, so they can be benchmarked.

## The reports (`queries/`)

| # | Report | Techniques |
|---|---|---|
| 01 | Top 3 students per programme | CTEs, `RANK() OVER (PARTITION BY ...)` |
| 02 | 10 hardest courses (lowest pass rate) | Conditional aggregation in a single pass |
| 03 | Lecturer workload per year | Pre-aggregation to avoid join fan-out |
| 04 | Residence occupancy (latest year) | Separate capacity/occupancy aggregates, then join |
| 05 | Students at academic risk | Aggregate-then-join, `HAVING` |
| 06 | Year-on-year performance per programme | `LAG()` window function, student-year pre-aggregation |

Each `.sql` file starts with `-- Title:` and `-- Purpose:` comments, which `run_reports.py` prints.

## Query optimisation: what was measured

`benchmark_indexes.py` builds a 20,000-student database (about 300,000 enrolments) with no secondary indexes, times every report (best of 15 runs), applies `sql/indexes.sql`, runs `ANALYZE`, and times them again:

```
report                                  no indexes   indexed  speed-up
----------------------------------------------------------------------
01_top_students_per_programme               61.9ms    61.9ms      1.0x
02_course_pass_rates                       149.7ms    33.4ms      4.5x
03_lecturer_workload                        53.9ms     9.5ms      5.7x
04_residence_occupancy                       0.2ms     0.1ms      1.9x
05_students_at_risk                         39.6ms    33.5ms      1.2x
06_year_on_year_performance                120.6ms   123.2ms      1.0x
```

*(Your numbers will vary by machine. Run the benchmark yourself.)*

What this showed, including two things I got wrong first:

1. **Covering indexes are the big win.** `idx_enrollments_offering_grade` carries `offering_id`, `grade` and (because the table is `WITHOUT ROWID`) `student_id`, so reports 02 and 03 never touch the table. They run roughly **4 to 6 times faster**.
2. **Adding indexes made a query slower, and I fixed the query.** My first versions of reports 05 and 06 joined `students`/`programmes` *before* aggregating. With indexes available, the planner chose a bad join order for 06 (it ran about 8x **slower**, 205 ms to 1,697 ms) and performed ~100k needless lookups in 05. Rewriting both to **aggregate first, join afterwards** fixed this. Report 06 now runs in about 115 ms with or without indexes and no longer uses `COUNT(DISTINCT)`.
3. **Some reports can't be indexed away.** Reports 01, 05 and 06 must read every enrolment of the relevant period once. Their plans are identical with and without indexes, and timing differences there are noise. The right optimisation for them is the query shape (aggregate early, one pass), not another index.

General rules applied throughout:

- Aggregate before joining so lookups happen per result row, not per input row
- Replace `COUNT(DISTINCT x)` with pre-aggregation where possible
- Use window functions (`RANK`, `LAG`) instead of self-joins
- Index foreign keys and filter columns, prefer covering indexes, and run `ANALYZE`
- Open reporting connections read-only (`mode=ro`)
- Load data with `executemany` in a single transaction (45k rows in about 0.2 s)

## Project layout

```
database-management-project/
├── sql/
│   ├── schema.sql        # tables, constraints, capacity trigger
│   ├── indexes.sql       # secondary indexes (benchmarked separately)
│   └── views.sql         # v_student_results
├── queries/              # 01..06 reporting queries
├── seed_data.py          # deterministic synthetic data generator
├── build_db.py           # create schema + load data
├── run_reports.py        # execute reports, optional EXPLAIN QUERY PLAN
├── benchmark_indexes.py  # before/after index measurements
├── tests/test_database.py
├── .github/workflows/ci.yml
└── pytest.ini  requirements.txt  LICENSE  .gitignore
```

## Tests

`pytest` verifies: integrity and foreign-key checks pass after seeding, the generator is deterministic, every report runs and returns rows, the room-capacity trigger rejects over-allocation, and the `CHECK`/foreign-key constraints reject bad data.

## Porting to MySQL / PostgreSQL

The DDL is standard apart from SQLite specifics (`WITHOUT ROWID`, `INTEGER PRIMARY KEY`, the trigger syntax). The report queries use only CTEs and window functions, which MySQL 8+ and PostgreSQL support.

## License

MIT
