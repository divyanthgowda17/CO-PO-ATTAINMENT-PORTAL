"""Reads the department's own CO attainment workbooks into one normalised structure.

Every faculty member laid their workbook out differently, so each one has a small
reader here that knows its columns. A reader takes only *recorded* values (marks, SEE
scores, survey answers, titles, names) and the workbook's *published* result. It does
not copy the workbook's intermediate formulas: the portal's engine recalculates those,
and app.college.verify compares the two.

No student data lives in this file; the workbooks themselves are never committed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from openpyxl.utils import column_index_from_string as col

from app.college.ods import open_book

COS = ["CO1", "CO2", "CO3", "CO4"]


@dataclass
class Item:
    """One question, or one CO-wise component when the workbook only records CO totals."""
    label: str
    max_marks: float
    shares: dict[str, float]            # CO -> fraction of this item's marks


@dataclass
class Paper:
    name: str
    kind: str
    items: list[Item]
    marks: dict[str, dict[str, float]] = field(default_factory=dict)   # usn -> item label -> marks
    scale: float = 1.0
    group: str | None = None            # best-of group
    best_of: int | None = None
    counted: bool = True

    @property
    def max_marks(self) -> float:
        return sum(i.max_marks for i in self.items)


@dataclass
class Published:
    """What the workbook's final sheet shows, per student and per CO."""
    rows: dict[str, dict[str, dict]] = field(default_factory=dict)     # usn -> CO -> cie/see/ces/score/attained
    attained: dict[str, int] = field(default_factory=dict)
    percent: dict[str, float] = field(default_factory=dict)
    denominator: int = 0


@dataclass
class CourseData:
    key: str
    source: str
    code: str
    title: str
    course_type: str
    semester: int
    academic_year: str
    batch: int
    faculty: list[str]
    cos: list[dict]                     # code, description, syllabus, target, threshold, cie_max
    students: list[tuple[str, str]]     # usn, name
    papers: list[Paper]
    see: dict[str, dict[str, float]]
    ces: dict[str, dict]                # usn -> {CO: 1..3, "at": datetime}
    ces_items: list[str]
    published: Published
    eligibility: dict[str, str] = field(default_factory=dict)
    emails: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- helpers
def num(v) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip())
    except ValueError:
        return None


def frac(v) -> float | None:
    """'70%', 70, 0.7 -> 0.7"""
    if isinstance(v, str):
        v = num(v.replace("%", ""))
        return None if v is None else v / 100
    v = num(v)
    return None if v is None else (v / 100 if v > 1 else v)


def text(v) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()


def usn(v) -> str:
    return text(v).upper().replace(" ", "")


def person(v) -> str:
    """Names are typed in mixed case; show them consistently."""
    n = text(v).strip(" .")
    return " ".join(w.capitalize() if len(w) > 1 else w.upper() for w in n.split())


def name_key(v) -> str:
    return re.sub(r"[^A-Z]", "", text(v).upper())


def faculty_names(line: str) -> list[str]:
    body = line.split(":", 1)[1]
    out = []
    for part in re.split(r"\s+and\s+|,", body):
        part = text(part)
        m = re.match(r"^(Dr|Prof|Mr|Mrs|Ms)\.?\s*(.+)$", part)
        n = f"{m[1]}. {m[2]}" if m else part
        out.append(text(re.sub(r"\.(?=[A-Z][a-z])", ". ", n)))
    return out


def marks_row(ws, r: int, cols: dict[str, int], maxima: dict[str, float]) -> dict[str, float]:
    out = {}
    for label, c in cols.items():
        v = num(ws.cell(r, c).value)
        if v is not None:
            out[label] = v
    return out


def question_paper(ws, name, kind, first, last, label_row, co_row, max_row, rows, usn_of, **kw) -> Paper:
    items, cols = [], {}
    for c in range(col(first), col(last) + 1):
        mx = num(ws.cell(max_row, c).value)
        co = text(ws.cell(co_row, c).value).upper().replace("C0", "CO")
        if mx is None or co not in COS:
            continue
        label = text(ws.cell(label_row, c).value).removesuffix(".0")
        items.append(Item(label, mx, {co: 1.0}))
        cols[label] = c
    p = Paper(name, kind, items, **kw)
    for r in rows:
        m = marks_row(ws, r, cols, {})
        if m:
            p.marks[usn_of(r)] = m
    return p


def co_paper(ws, name, kind, first, maxima: dict[str, float], rows, usn_of, **kw) -> Paper:
    """An assessment recorded as four CO columns (CO1..CO4) starting at `first`."""
    cols = {co: col(first) + i for i, co in enumerate(COS) if maxima.get(co)}
    p = Paper(name, kind, [Item(co, maxima[co], {co: 1.0}) for co in cols], **kw)
    for r in rows:
        m = marks_row(ws, r, cols, {})
        if m:
            p.marks[usn_of(r)] = m
    return p


def split_paper(ws, name, kind, column, mx, shares, rows, usn_of, **kw) -> Paper:
    """One mark whose value is divided between COs by fixed proportions."""
    p = Paper(name, kind, [Item("Total", mx, shares)], **kw)
    for r in rows:
        v = num(ws.cell(r, col(column)).value)
        if v is not None:
            p.marks[usn_of(r)] = {"Total": v}
    return p


def published(ws, rows, usn_of, cie, see, ces, score, see_scale=1.0, ces_scale=1.0) -> Published:
    out = Published()
    for r in rows:
        u = usn_of(r)
        out.rows[u] = {}
        for i, co in enumerate(COS):
            g = lambda c: num(ws.cell(r, col(c[i])).value)
            yes = text(ws.cell(r, col(score[i]) + 1).value).upper()
            s, c = g(see), g(ces)
            out.rows[u][co] = {"cie": g(cie), "see": None if s is None else s * see_scale,
                               "ces": None if c is None else c * ces_scale, "score": g(score), "attained": yes == "YES"}
    return out


def co_specs(ws, desc_rows, desc_col, syl, tgt, table_row, thresholds, cie_max) -> list[dict]:
    return [{"code": co, "description": text(ws.cell(desc_rows + i, col(desc_col)).value),
             "syllabus": frac(ws.cell(table_row + i, col(syl)).value), "target": frac(ws.cell(table_row + i, col(tgt)).value),
             "threshold": thresholds[i], "cie_max": cie_max[i]} for i, co in enumerate(COS)]


def survey(ws, usn_col, first_q, rows, time_col=1, email_col=2):
    out, emails = {}, {}
    for r in rows:
        u = usn(ws.cell(r, usn_col).value)
        if not u:
            continue
        vals = {co: num(ws.cell(r, first_q + i).value) for i, co in enumerate(COS)}
        if all(v is None for v in vals.values()):
            continue
        at = ws.cell(r, time_col).value
        out[u] = {**{k: v for k, v in vals.items() if v is not None}, "at": at if isinstance(at, datetime) else None}
        e = text(ws.cell(r, email_col).value)
        if "@" in e:
            emails[u] = e.lower()
    return out, emails


def see_table(ws, rows, usn_col, first) -> dict[str, dict[str, float]]:
    out = {}
    for r in rows:
        u = usn(ws.cell(r, usn_col).value)
        if u:
            vals = {co: num(ws.cell(r, first + i).value) for i, co in enumerate(COS)}
            out[u] = {k: round(v * 100, 4) for k, v in vals.items() if v is not None}
    return out


def mark_ineligible(cd: "CourseData", nsar, nssr) -> "CourseData":
    """The workbooks give only the *number* of NSAR/NSSR students. When exactly that many
    students have no SEE record, they are those students; otherwise nobody is marked."""
    nsar, nssr = int(num(nsar) or 0), int(num(nssr) or 0)
    absent = [u for u, _ in cd.students if not cd.see.get(u)]
    if len(absent) == nsar + nssr and not (nsar and nssr):
        cd.eligibility = {u: "nsar" if nsar else "nssr" for u in absent}
    return cd


def counts(p: Published, ws, count_row, pct_row, cols, denominator, pct_scale=1.0):
    for co, c in zip(COS, cols):
        p.attained[co] = int(num(ws.cell(count_row, col(c)).value))
        p.percent[co] = num(ws.cell(pct_row, col(c)).value) * pct_scale
    p.denominator = denominator


# --------------------------------------------------------------------------- readers
def lss_2022(path: Path) -> CourseData:
    wb = open_book(path)
    d, c, f, s, e = (wb[n] for n in ("Course Details", "CIE Attainment", "Final Attainment", "SEE", "CES"))
    # The CIE sheet has no USN, only names and an admission number that is wrong for many rows.
    # Its rows follow the class list (one USN per row, in order) except for two neighbours in swapped
    # order; the class list in the Data Modeling workbook of the same batch confirms this.
    # Names in the SEE sheet are NOT used: part-way down they have slipped one row against the
    # USN and admission number, which agree with each other throughout.
    rows = range(8, 128)
    ids = {r: f"1RV22MC{r - 7:03d}" for r in rows}
    ids[58], ids[59] = ids[59], ids[58]
    at = ids.__getitem__
    kw = dict(label_row=6, co_row=5, max_row=7, rows=rows, usn_of=at)
    t1 = question_paper(c, "CIE 1", "test", "D", "M", scale=0.2, **kw)
    t2 = question_paper(c, "CIE 2", "test", "S", "Z", scale=0.2, **kw)
    t3 = question_paper(c, "CIE 3", "test", "AD", "AL", scale=0.2, **kw)
    q1 = split_paper(c, "Quiz 1", "quiz", "P", 10, {"CO1": .4, "CO2": .2, "CO3": .4}, rows, at, scale=0.5)
    q2 = split_paper(c, "Quiz 2", "quiz", "AB", 10, {"CO1": .1, "CO2": .8, "CO3": .1}, rows, at, scale=0.5)
    quarter = {co: .25 for co in COS}
    e1 = split_paper(c, "Experiential Learning 1", "experiential", "BK", 15, quarter, rows, at, scale=2 / 3)
    e2 = split_paper(c, "Experiential Learning 2", "experiential", "BL", 15, quarter, rows, at, scale=2 / 3)
    ces, emails = survey(e, 3, 5, range(5, 200))
    pub = published(f, rows, at, "DFHJ", "MOQS", "VWXY", ["AA", "AC", "AE", "AG"], 100, 10)
    counts(pub, f, 130, 133, ["AB", "AD", "AF", "AH"], 119)
    cd = CourseData(
        key="lss-2022", source=path.name, code="MCA101T", title=text(d["J4"].value), course_type="theory", semester=1,
        academic_year="2022-23", batch=2022, faculty=faculty_names(d["A5"].value),
        cos=co_specs(d, 8, "C", "C", "G", 19, [70, 65, 65, 70], [None] * 4),
        students=[(ids[r], person(c.cell(r, 3).value)) for r in rows], papers=[t1, q1, t2, q2, t3, e1, e2],
        see=see_table(s, range(6, 126), 2, 5), ces=ces, emails=emails,
        ces_items=[text(e.cell(4, 5 + i).value) for i in range(4)], published=pub)
    return mark_ineligible(cd, d["E26"].value, d["E27"].value)


def lss_2023(path: Path) -> CourseData:
    wb = open_book(path)
    d, c, f, s, e = (wb[n] for n in ("Course Details", "CIE_Attainment", "Final Attainment", "SEE", "CES"))
    rows = range(10, 131)
    at = lambda r: usn(c.cell(r, 3).value)
    kw = dict(label_row=7, co_row=8, max_row=9, rows=rows, usn_of=at)
    t1 = question_paper(c, "CIE 1", "test", "E", "M", **kw)
    t2 = question_paper(c, "CIE 2", "test", "Q", "W", **kw)
    q1 = split_paper(c, "Quiz 1", "quiz", "P", 10, {"CO1": 1.0}, rows, at)
    q2 = split_paper(c, "Quiz 2", "quiz", "Z", 10, {"CO2": .6, "CO3": .4}, rows, at)
    quarter = {co: .25 for co in COS}
    e1 = split_paper(c, "Experiential Learning 1", "experiential", "AD", 30, quarter, rows, at)
    e2 = split_paper(c, "Experiential Learning 2", "experiential", "AM", 30, quarter, rows, at)
    ces, emails = survey(e, 3, 5, range(10, 200))
    pub = published(f, rows, at, "FGHI", "PQRS", ["Z", "AA", "AB", "AC"], ["AE", "AG", "AI", "AK"], 1, 10)
    counts(pub, f, 133, 135, ["AF", "AH", "AJ", "AL"], 121)
    return CourseData(
        key="lss-2023", source=path.name, code="MCA141T", title=text(d["J4"].value), course_type="theory", semester=1,
        academic_year="2023-24", batch=2023, faculty=faculty_names(d["A5"].value),
        cos=co_specs(d, 8, "C", "C", "G", 19, [70, 70, 70, 60], [None] * 4),
        students=[(at(r), person(c.cell(r, 4).value)) for r in rows], papers=[t1, q1, t2, q2, e1, e2],
        see=see_table(s, range(9, 131), 2, 4), ces=ces, emails=emails,
        ces_items=[text(e.cell(9, 5 + i).value) for i in range(4)], published=pub)


def data_modelling(path: Path) -> CourseData:
    wb = open_book(path)
    d, c, f, s = wb["1. COURSE ARTICULATION"], wb["3. CIE CO-ATTAINMENT"], wb["6. FINAL CO-ATTAINMENT"], wb["4.SEE"]
    e = wb["Sheet1"]  # the complete survey export; '5.CES' holds only half of the class
    rows = range(5, 125)
    at = lambda r: usn(c.cell(r, 2).value)
    kw = dict(label_row=2, co_row=3, max_row=4, rows=rows, usn_of=at)
    best = dict(group="CIE tests", best_of=2, scale=0.5)
    t1 = question_paper(c, "CIE 1", "test", "D", "L", **best, **kw)
    t2 = question_paper(c, "CIE 2", "test", "S", "AB", **best, **kw)
    t3 = question_paper(c, "CIE 3", "test", "AI", "AR", **best, **kw)
    qb = dict(group="Quizzes", best_of=2)
    q1 = co_paper(c, "Quiz 1", "quiz", "BN", dict(zip(COS, (4, 2, 2, 2))), rows, at, **qb)
    q2 = co_paper(c, "Quiz 2", "quiz", "CB", dict(zip(COS, (1, 5, 1, 3))), rows, at, **qb)
    q3 = co_paper(c, "Quiz 3", "quiz", "CO", dict(zip(COS, (1, 5, 1, 3))), rows, at, **qb)
    a1 = co_paper(c, "Assignment Phase 1", "assignment", "CY", {"CO1": 8, "CO2": 7, "CO3": 15}, rows, at, scale=0.5)
    a2 = Paper("Assignment Phase 2", "assignment", [Item("CO3", 5, {"CO3": 1}), Item("CO4", 25, {"CO4": 1})], scale=0.5)
    for r in rows:
        m = marks_row(c, r, {"CO3": col("DC"), "CO4": col("DD")}, {})
        if m:
            a2.marks[at(r)] = m
    lab = split_paper(c, "Lab", "lab", "DO", 50, dict(zip(COS, (.1, .4, .3, .2))), rows, at)
    ces, emails = survey(e, 3, 5, range(2, 200))
    pub = published(f, range(3, 123), lambda r: usn(f.cell(r, 3).value), "EGIK", "NPRT", ["W", "Y", "AA", "AC"],
                    ["AF", "AH", "AJ", "AL"], 100, 1)
    counts(pub, f, 125, 126, ["AG", "AI", "AK", "AM"], 119)
    cd = CourseData(
        key="dm-2022", source=path.name, code="22MCA23TL", title=text(d["H4"].value).split(":")[1].strip(),
        course_type="theory_lab", semester=2, academic_year="2022-23", batch=2022, faculty=faculty_names(d["A5"].value),
        cos=co_specs(d, 8, "C", "C", "G", 27, [60] * 4, [21, 45.5, 44, 39.5]),
        students=[(at(r), person(c.cell(r, 3).value)) for r in rows], papers=[t1, t2, t3, q1, q2, q3, a1, a2, lab],
        see=see_table(s, range(2, 200), 3, 5), ces=ces, emails=emails,
        ces_items=[text(e.cell(1, 5 + i).value) for i in range(4)], published=pub)
    return mark_ineligible(cd, d["E34"].value, d["E35"].value)


def data_science_2(path: Path) -> CourseData:
    wb = open_book(path)
    d, c, f, s, e = (wb[n] for n in ("1. COURSE Details", "3. CIE CO-ATTAINMENT", "6. FINAL CO-ATTAINMENT", "4.SEE", "5.CES"))
    rows = range(5, 90)
    at = lambda r: usn(c.cell(r, 2).value)
    kw = dict(label_row=2, co_row=3, max_row=4, rows=rows, usn_of=at)
    best = dict(group="CIE tests", best_of=2, scale=0.5)
    t1 = question_paper(c, "CIE 1", "test", "D", "N", **best, **kw)
    t2 = question_paper(c, "CIE 2", "test", "U", "AC", **best, **kw)
    t3 = question_paper(c, "CIE 3", "test", "AJ", "AR", **best, **kw)
    qb = dict(group="Quizzes", best_of=2)
    # Quiz 1's header gives CO2 4 marks and CO4 none, but some rows record 2 + 2; keep both columns.
    q1 = co_paper(c, "Quiz 1", "quiz", "BN", dict(zip(COS, (4, 4, 2, 2))), rows, at, **qb)
    q2 = co_paper(c, "Quiz 2", "quiz", "CB", dict(zip(COS, (4, 2, 2, 2))), rows, at, **qb)
    q3 = co_paper(c, "Quiz 3", "quiz", "CO", dict(zip(COS, (4, 2, 2, 2))), rows, at, **qb)
    a1 = Paper("Assignment 1", "assignment", [Item("1", 5, {"CO1": 1}), Item("2", 5, {"CO2": 1}), Item("3", 10, {"CO2": 1}),
                                              Item("4", 10, {"CO3": 1})], scale=0.5)
    a2 = Paper("Assignment 2", "assignment", [Item("1", 10, {"CO4": 1}), Item("2", 20, {"CO4": 1})], scale=0.5)
    for r in rows:
        for p, first in ((a1, "CY"), (a2, "DD")):
            m = marks_row(c, r, {i.label: col(first) + k for k, i in enumerate(p.items)}, {})
            if m:
                p.marks[at(r)] = m
    ces, emails = survey(e, 4, 6, range(2, 200), time_col=2, email_col=3)
    pub = published(f, range(3, 88), lambda r: usn(f.cell(r, 2).value), "DFHJ", "MOQS", ["V", "X", "Z", "AB"],
                    ["AE", "AG", "AI", "AK"], 100, 1)
    counts(pub, f, 89, 90, ["AF", "AH", "AJ", "AL"], 85)
    return CourseData(
        key="ds2-2023", source=path.name, code="MCA262C1", title="Data Science - II", course_type="theory", semester=3,
        academic_year="2024-25", batch=2023, faculty=faculty_names(d["A5"].value),
        cos=co_specs(d, 8, "C", "C", "G", 27, [65] * 4, [27, 23, 22.5, 27.5]),
        students=[(at(r), person(c.cell(r, 3).value)) for r in rows], papers=[t1, t2, t3, q1, q2, q3, a1, a2],
        see=see_table(s, range(4, 89), 2, 4), ces=ces, emails=emails,
        ces_items=[text(e.cell(1, 6 + i).value) for i in range(4)], published=pub)


def data_science_1(path: Path) -> CourseData:
    wb = open_book(path)
    d, c, f, s, e = (wb[n] for n in ("1. COURSE Details", "3. CIE CO-ATTAINMENT", "6. FINAL CO-ATTAINMENT", "4.SEE", "5.CES"))
    fix = lambda v: re.sub(r"^1RV32", "1RV23", usn(v))   # batch year typed with its digits swapped
    rows = range(5, 107)
    at = lambda r: fix(c.cell(r, 2).value)
    kw = dict(label_row=2, co_row=3, max_row=4, rows=rows, usn_of=at)
    best = dict(group="CIE tests", best_of=2, scale=0.5)
    t1 = question_paper(c, "CIE 1", "test", "D", "N", **best, **kw)
    t2 = question_paper(c, "CIE 2", "test", "U", "AG", **best, **kw)
    t3 = question_paper(c, "CIE 3", "test", "AN", "AW", **best, **kw)
    qb = dict(group="Quizzes", best_of=2)
    q1 = co_paper(c, "Quiz 1", "quiz", "BX", dict(zip(COS, (3, 3, 2, 2))), rows, at, **qb)
    q2 = co_paper(c, "Quiz 2", "quiz", "CL", dict(zip(COS, (2, 4, 2, 2))), rows, at, **qb)
    q3 = co_paper(c, "Quiz 3", "quiz", "CY", dict(zip(COS, (4, 2, 2, 2))), rows, at, **qb)
    e1 = co_paper(c, "Experiential Learning 1", "experiential", "DI", dict(zip(COS, (5, 7, 8, 10))), rows, at, scale=0.5)
    e2 = co_paper(c, "Experiential Learning 2", "experiential", "DN", dict(zip(COS, (10, 5, 5, 10))), rows, at, scale=0.5)
    lab = co_paper(c, "Lab", "lab", "ED", dict(zip(COS, (10, 15, 15, 10))), rows, at)
    ces, emails = survey(e, 3, 5, range(2, 200))
    pub = published(f, range(3, 105), lambda r: fix(f.cell(r, 2).value), "DFHJ", "MOQS",
                    ["V", "X", "Z", "AB"], ["AE", "AG", "AI", "AK"], 100, 1)
    counts(pub, f, 106, 108, ["AF", "AH", "AJ", "AL"], 102)
    return CourseData(
        key="ds1-2023", source=path.name, code="MCA262C1", title="Data Science - I", course_type="theory_lab", semester=2,
        academic_year="2023-24", batch=2023, faculty=faculty_names(d["A5"].value),
        cos=co_specs(d, 8, "C", "C", "G", 27, [65] * 4, [32.5, 45, 39, 33.5]),
        students=[(at(r), person(c.cell(r, 3).value)) for r in rows], papers=[t1, t2, t3, q1, q2, q3, e1, e2, lab],
        see=see_table(s, range(2, 130), 2, 4), ces=ces, emails=emails,
        ces_items=[text(e.cell(1, 5 + i).value) for i in range(4)], published=pub)


def devops_2024(path: Path) -> CourseData:
    wb = open_book(path)
    d, c, s, e, f = (wb[n] for n in ("1. Course Details", "3. CIE", "4. SEE", "5. CES", "6. CO Attainment"))
    rows = range(7, 121)
    fix = lambda v: usn(v).replace("IRV", "1RV")   # letter I typed for digit 1
    at = lambda r: fix(c.cell(r, 2).value)
    kw = dict(label_row=4, co_row=5, max_row=6, rows=rows, usn_of=at)
    t1 = question_paper(c, "Test 1", "test", "D", "K", **kw)
    t2 = question_paper(c, "Test 2", "test", "S", "Z", **kw)
    t3 = question_paper(c, "Improvement Test", "improvement", "AG", "AN", counted=False, **kw)
    # Question 5 is headed "CO4", but the workbook's final sheet uses it as the CIE of CO3 and gives
    # CO4 no CIE at all (hence CO4's threshold of 35 out of a possible 40). The final sheet decides.
    for t in (t1, t2, t3):
        for item in t.items:
            if item.shares == {"CO4": 1.0}:
                item.shares = {"CO3": 1.0}
    q1 = question_paper(c, "Quiz 1", "quiz", "AU", "BD", **kw)
    q2 = question_paper(c, "Quiz 2", "quiz", "BJ", "BS", **kw)
    ces, emails = survey(e, 3, 5, range(2, 200))
    pub = published(f, range(6, 120), lambda r: fix(f.cell(r, 2).value), ["E", "F", "G", "D"], "MNOP", "WXYZ",
                    ["AC", "AE", "AG", "AI"], 1, 10)
    counts(pub, f, 122, 124, ["AD", "AF", "AH", "AJ"], 113, 100)
    cos = co_specs(d, 9, "D", "D", "H", 18, [50, 50, 50, 35], [None] * 4)
    for i, co in enumerate(cos):
        co["adjusted"] = frac(d.cell(18 + i, 12).value)
    return CourseData(
        key="devops-2024", source=path.name, code="MCA262IA", title="DevOps Automation", course_type="theory_lab", semester=3,
        academic_year="2025-26", batch=2024, faculty=faculty_names(d["A5"].value), cos=cos,
        students=[(at(r), person(c.cell(r, 3).value)) for r in rows], papers=[t1, t2, t3, q1, q2],
        see=see_table(s, range(5, 200), 2, 4), ces=ces, emails=emails,
        ces_items=[text(e.cell(1, 5 + i).value) for i in range(4)], published=pub)


READERS = [
    ("2022_LSS*", lss_2022),
    ("22MCA23*", data_modelling),
    ("2023Batch*LSS*", lss_2023),
    ("Data Science I 2023*", data_science_1),
    ("Data Science 2023*", data_science_2),
    ("MCA262IA*", devops_2024),
]


def read_all(folder: Path) -> list[CourseData]:
    """Reads every known workbook in a folder. Lock files and other formats are ignored."""
    out = []
    for pattern, reader in READERS:
        hits = sorted(p for p in folder.glob(pattern) if p.suffix.lower() in (".xlsx", ".ods"))
        if hits:
            out.append(reader(hits[0]))
    return out
