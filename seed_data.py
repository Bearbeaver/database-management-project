"""Deterministic synthetic data generator (no external dependencies)."""

from __future__ import annotations

import random
import sqlite3
from typing import Sequence

FIRST_NAMES = [
    "Thando", "Sipho", "Lerato", "Naledi", "Thabo", "Zanele", "Aisha", "Pieter", "Johan", "Ayanda",
    "Nomsa", "Kagiso", "Bongani", "Fatima", "Liam", "Emma", "Mpho", "Sizwe", "Lindiwe", "Tshepo",
    "Candice", "Yusuf", "Palesa", "Andile", "Megan", "Themba", "Refilwe", "Dineo", "Kabelo", "Zinhle",
]
LAST_NAMES = [
    "Nkosi", "Dlamini", "Mokoena", "Ndlovu", "Khumalo", "Patel", "van der Merwe", "Botha", "Naidoo", "Sithole",
    "Zulu", "Mahlangu", "Molefe", "Pillay", "Smith", "Jacobs", "Mthembu", "Radebe", "Cele", "Ncube",
    "Mabaso", "Venter", "Abrahams", "Tshabalala", "Fourie", "Maseko", "Ismail", "Baloyi", "Du Plessis", "Moyo",
]

# department -> (course prefix, [(programme, years)], [8 course titles])
DEPARTMENTS = {
    "Computer Science": ("CSC", [("BSc Computer Science", 3), ("BSc Information Systems", 3),
                                 ("BSc Computer Science and Applied Mathematics", 3)],
                         ["Introduction to Programming", "Computer Organisation", "Discrete Structures",
                          "Data Structures and Algorithms", "Database Systems", "Operating Systems",
                          "Software Engineering", "Cloud Computing"]),
    "Mathematics": ("MAT", [("BSc Mathematics", 3), ("BSc Statistics", 3)],
                    ["Calculus", "Linear Algebra", "Probability", "Real Analysis",
                     "Numerical Methods", "Differential Equations", "Statistical Inference", "Optimisation"]),
    "Physics": ("PHY", [("BSc Physics", 3)],
                ["Mechanics", "Waves and Optics", "Electromagnetism", "Thermal Physics",
                 "Quantum Physics", "Astrophysics", "Solid State Physics", "Computational Physics"]),
    "Chemistry": ("CHE", [("BSc Chemistry", 3)],
                  ["General Chemistry", "Organic Chemistry", "Inorganic Chemistry", "Physical Chemistry",
                   "Analytical Chemistry", "Biochemistry", "Polymer Chemistry", "Environmental Chemistry"]),
    "Biological Sciences": ("BIO", [("BSc Biological Sciences", 3), ("BSc Honours Biotechnology", 4)],
                            ["Cell Biology", "Genetics", "Ecology", "Microbiology",
                             "Physiology", "Evolution", "Bioinformatics", "Molecular Biology"]),
    "Engineering": ("ENG", [("BEng Electrical Engineering", 4)],
                    ["Engineering Mathematics", "Circuit Analysis", "Digital Systems", "Signals and Systems",
                     "Control Systems", "Power Systems", "Embedded Systems", "Communications"]),
}
RESIDENCES = ["Hector Peterson House", "Mandela Hall", "Biko Court", "Sobukwe Residence", "Tambo Lodge", "Kgosi Village"]


def populate(conn: sqlite3.Connection, n_students: int = 3000, seed: int = 42,
             years: Sequence[int] = (2023, 2024, 2025)) -> None:
    rng = random.Random(seed)

    departments, programmes, courses, lecturers = [], [], [], []
    dept_lecturers, dept_courses, programme_years = {}, {}, {}
    for d_id, (dept, (prefix, progs, titles)) in enumerate(DEPARTMENTS.items(), start=1):
        departments.append((d_id, dept))
        for name, duration in progs:
            p_id = len(programmes) + 1
            programmes.append((p_id, d_id, name, duration))
            programme_years[p_id] = duration
        dept_lecturers[d_id], dept_courses[d_id] = [], []
        for i, title in enumerate(titles):
            c_id = len(courses) + 1
            courses.append((c_id, d_id, f"{prefix}{1 + i // 3}{i % 3 + 1:02d}", title, rng.choice([12, 12, 16])))
            dept_courses[d_id].append(c_id)
        for k in range(4):
            l_id = len(lecturers) + 1
            first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
            lecturers.append((l_id, d_id, first, last, f"{first}.{last}.{l_id}@staff.example.ac.za".lower().replace(" ", "")))
            dept_lecturers[d_id].append(l_id)

    course_dept = {c[0]: c[1] for c in courses}
    offerings, offerings_by_year = [], {y: [] for y in years}
    for c_id in course_dept:
        for y in years:
            o_id = len(offerings) + 1
            offerings.append((o_id, c_id, rng.choice(dept_lecturers[course_dept[c_id]]), y, c_id % 2 + 1))
            offerings_by_year[y].append(o_id)

    programme_ids = list(programme_years)
    students, enrollments = [], []
    for s_id in range(1, n_students + 1):
        p_id = rng.choice(programme_ids)
        start = rng.randint(years[0] - 2, years[-1])
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        students.append((s_id, f"{start}{s_id:05d}", p_id, first, last,
                         f"{first}.{last}.{s_id}@students.example.ac.za".lower().replace(" ", ""), start))
        ability = rng.gauss(0, 8)  # per-student offset so rankings are meaningful
        for y in years:
            if start <= y < start + programme_years[p_id]:
                for o_id in rng.sample(offerings_by_year[y], 8):
                    grade = None if rng.random() < 0.01 else round(min(100.0, max(0.0, rng.gauss(62 + ability, 13))), 1)
                    enrollments.append((s_id, o_id, grade))

    rooms = []
    room_residence = {}
    weights = []
    for r_id, _ in enumerate(RESIDENCES, start=1):
        weights.append(rng.choice([2, 3, 4, 5]))
        for n in range(1, rng.randint(40, 70) + 1):
            room_id = len(rooms) + 1
            rooms.append((room_id, r_id, f"{n:03d}", rng.choice([1, 2, 2])))
            room_residence[room_id] = r_id

    allocations = []
    for y in years:
        slots = {r: [] for r in range(1, len(RESIDENCES) + 1)}
        for room_id, _, _, cap in rooms:
            slots[room_residence[room_id]].extend([room_id] * cap)
        for lst in slots.values():
            rng.shuffle(lst)
        for s in students:
            _, _, p_id, _, _, _, start = s
            if start <= y < start + programme_years[p_id] and rng.random() < 0.20:
                open_res = [r for r, lst in slots.items() if lst]
                if not open_res:
                    break
                pref = rng.choices(range(1, len(RESIDENCES) + 1), weights=weights)[0]
                res = pref if slots[pref] else rng.choice(open_res)
                allocations.append((s[0], slots[res].pop(), y))

    with conn:
        conn.executemany("INSERT INTO departments VALUES (?, ?)", departments)
        conn.executemany("INSERT INTO programmes VALUES (?, ?, ?, ?)", programmes)
        conn.executemany("INSERT INTO lecturers VALUES (?, ?, ?, ?, ?)", lecturers)
        conn.executemany("INSERT INTO courses VALUES (?, ?, ?, ?, ?)", courses)
        conn.executemany("INSERT INTO course_offerings VALUES (?, ?, ?, ?, ?)", offerings)
        conn.executemany("INSERT INTO students VALUES (?, ?, ?, ?, ?, ?, ?)", students)
        conn.executemany("INSERT INTO enrollments VALUES (?, ?, ?)", enrollments)
        conn.executemany("INSERT INTO residences VALUES (?, ?)", list(enumerate(RESIDENCES, start=1)))
        conn.executemany("INSERT INTO rooms VALUES (?, ?, ?, ?)", rooms)
        conn.executemany(
            "INSERT INTO accommodation_allocations (student_id, room_id, academic_year) VALUES (?, ?, ?)",
            allocations,
        )
