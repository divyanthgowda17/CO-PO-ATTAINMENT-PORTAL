"""Import validators/committers for each data kind.

Every row ends up 'valid', 'warning' (importable, with an explanation) or 'error'
(not importable until corrected). Rows are never dropped silently: error rows stay
in the import batch with their messages and are listed in the import summary.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    Assessment, AssessmentAttendance, CesItem, CesResponse, CesSurvey, CourseOffering, Enrolment, ImportBatch,
    SeeCoScore, Student, StudentMark, User,
)
from app.schemas.academic import USN_RE, normalize_usn
from app.services.importers.reader import ABSENT_TOKENS, EXEMPT_TOKENS, NAME_ALIASES, USN_ALIASES, norm, parse_number

KINDS = ("students", "enrolments", "assessment_marks", "see_co", "ces")


@dataclass
class Ctx:
    db: Session
    user: User
    batch: ImportBatch
    offering: CourseOffering | None = None
    assessment: Assessment | None = None
    options: dict = field(default_factory=dict)


def issue(level: str, message: str) -> dict:
    return {"level": level, "message": message}


def find_header(headers: list[str], aliases: set[str]) -> str | None:
    for h in headers:
        if norm(h) in aliases:
            return h
    for h in headers:
        if any(norm(h).startswith(a) for a in aliases):
            return h
    return None


def roster_by_usn(db: Session, offering_id: int) -> dict[str, tuple[Student, Enrolment]]:
    rows = db.execute(select(Student, Enrolment).join(Enrolment, Enrolment.student_id == Student.id)
                      .where(Enrolment.offering_id == offering_id)).all()
    return {s.usn: (s, e) for s, e in rows}


def _base_row(r: dict, cmap: dict) -> dict:
    raw = r["raw"]
    usn_raw = raw.get(cmap.get("usn")) if cmap.get("usn") else None
    usn = normalize_usn(usn_raw) if usn_raw is not None else ""
    if usn.endswith(".0"):
        usn = usn[:-2]
    name = raw.get(cmap.get("name")) if cmap.get("name") else None
    return {"row_number": r["row_number"], "raw": raw, "usn": usn, "name": name, "status": "valid",
            "messages": [], "parsed": {}, "action": "import"}


def _err(row, msg):
    row["status"] = "error"
    row["messages"].append(msg)


def _warn(row, msg):
    if row["status"] != "error":
        row["status"] = "warning"
    row["messages"].append(msg)


def _check_usn_and_dupes(rows: list[dict]):
    seen: dict[str, int] = {}
    for row in rows:
        if not row["usn"]:
            _err(row, "USN is blank")
            continue
        if not USN_RE.match(row["usn"]):
            _err(row, f"Invalid USN format '{row['usn']}'")
            continue
        if row["usn"] in seen:
            _err(row, f"Duplicate USN (first seen on row {seen[row['usn']]}); correct or remove this row")
        else:
            seen[row["usn"]] = row["row_number"]


def _check_roster(ctx: Ctx, rows: list[dict]) -> dict[str, tuple[Student, Enrolment]]:
    roster = roster_by_usn(ctx.db, ctx.offering.id)
    known = {s.usn for s in ctx.db.scalars(select(Student).where(Student.usn.in_([r["usn"] for r in rows if r["usn"]] or [""])))}
    elective = ctx.offering.course.course_type == "elective"
    for row in rows:
        if row["status"] == "error" or not row["usn"]:
            continue
        if row["usn"] not in roster:
            if row["usn"] in known:
                _err(row, "Student exists but is not enrolled in this offering"
                     + (" (not registered for this elective)" if elective else ""))
            else:
                _err(row, "Unknown USN: not in the student master list")
            continue
        s, e = roster[row["usn"]]
        row["parsed"]["student_id"] = s.id
        if row["name"] and norm(row["name"]) != norm(s.full_name):
            _warn(row, f"Name '{row['name']}' differs from roster name '{s.full_name}'")
        if e.eligibility != "eligible":
            _warn(row, f"Student eligibility is '{e.eligibility}'")
    return roster


def _missing_from_file(roster: dict, rows: list[dict], what: str) -> list[dict]:
    in_file = {r["usn"] for r in rows}
    missing = sorted(u for u, (s, e) in roster.items() if u not in in_file and e.eligibility != "withdrawn")
    if missing:
        return [issue("warning", f"{len(missing)} enrolled students are not in the file and will have no {what}: "
                      + ", ".join(missing[:15]) + (" ..." if len(missing) > 15 else ""))]
    return []


# =========================================================================== students
class StudentsImporter:
    kind = "students"
    fields = ["usn", "name", "batch_year", "semester", "section", "email"]

    def detect(self, table, ctx):
        h = table["headers"]
        return {"usn": table["usn_header"], "name": find_header(h, NAME_ALIASES),
                "batch_year": find_header(h, {"batch", "batchyear", "year"}),
                "semester": find_header(h, {"semester", "sem", "currentsemester"}),
                "section": find_header(h, {"section", "sec"}),
                "email": find_header(h, {"email", "emailaddress", "emailid"})}, []

    def validate(self, rows, cmap, ctx):
        issues = []
        if not ctx.options.get("program_id"):
            issues.append(issue("error", "Select the program the students belong to"))
        if not cmap.get("name"):
            issues.append(issue("error", "No student name column identified"))
        out = [_base_row(r, cmap) for r in rows]
        _check_usn_and_dupes(out)
        existing = {s.usn: s for s in ctx.db.scalars(select(Student).where(Student.usn.in_([r["usn"] for r in out] or [""])))}
        update = bool(ctx.options.get("update_existing"))
        for row in out:
            if row["status"] == "error":
                continue
            if not row["name"]:
                _err(row, "Student name is blank")
            p = row["parsed"]
            p["full_name"] = str(row["name"] or "").strip()
            for f, lo, hi in (("batch_year", 1990, 2100), ("semester", 1, 12)):
                if cmap.get(f):
                    n, e = parse_number(row["raw"].get(cmap[f]))
                    if e:
                        _err(row, f"{f}: {e}")
                    elif n is not None and not (lo <= n <= hi):
                        _err(row, f"{f} {n:g} outside {lo}-{hi}")
                    p[f] = int(n) if n is not None else None
            if cmap.get("section"):
                p["section"] = (str(row["raw"].get(cmap["section"]) or "").strip().upper()) or None
            if cmap.get("email"):
                em = row["raw"].get(cmap["email"])
                if em and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", str(em)):
                    _warn(row, f"Email '{em}' looks invalid and will be ignored")
                    em = None
                p["email"] = em
            if row["usn"] in existing and row["status"] != "error":
                if update:
                    row["action"] = "update"
                    _warn(row, "USN already exists: details will be updated")
                else:
                    row["action"] = "skip"
                    _warn(row, "USN already exists: row will be skipped (enable 'update existing' to update)")
        return out, issues

    def commit(self, rows, ctx):
        db, opts = ctx.db, ctx.options
        created = updated = enrolled = 0
        off = db.get(CourseOffering, opts["enrol_offering_id"]) if opts.get("enrol_offering_id") else None
        for row in rows:
            p = row["parsed"]
            s = db.scalar(select(Student).where(Student.usn == row["usn"]))
            if row["action"] == "skip":
                pass
            elif s is None:
                s = Student(usn=row["usn"], full_name=p["full_name"], program_id=opts["program_id"],
                            batch_year=p.get("batch_year"), current_semester=p.get("semester"), section=p.get("section"),
                            email=p.get("email"), academic_year_id=opts.get("academic_year_id"))
                db.add(s)
                db.flush()
                created += 1
            else:
                s.full_name = p["full_name"]
                for k_src, k_dst in (("batch_year", "batch_year"), ("semester", "current_semester"), ("section", "section"), ("email", "email")):
                    if p.get(k_src) is not None:
                        setattr(s, k_dst, p[k_src])
                updated += 1
            if off and s is not None:
                if not db.scalar(select(Enrolment.id).where(Enrolment.offering_id == off.id, Enrolment.student_id == s.id)):
                    db.add(Enrolment(offering_id=off.id, student_id=s.id,
                                     registration_type="elective" if off.course.course_type == "elective" else "regular"))
                    enrolled += 1
        return {"created": created, "updated": updated, "enrolled": enrolled}


# =========================================================================== enrolments
class EnrolmentsImporter:
    kind = "enrolments"
    fields = ["usn", "name"]

    def detect(self, table, ctx):
        return {"usn": table["usn_header"], "name": find_header(table["headers"], NAME_ALIASES)}, []

    def validate(self, rows, cmap, ctx):
        out = [_base_row(r, cmap) for r in rows]
        _check_usn_and_dupes(out)
        students = {s.usn: s for s in ctx.db.scalars(select(Student).where(Student.usn.in_([r["usn"] for r in out] or [""])))}
        enrolled = set(roster_by_usn(ctx.db, ctx.offering.id))
        for row in out:
            if row["status"] == "error":
                continue
            s = students.get(row["usn"])
            if not s:
                _err(row, "Unknown USN: import the student into the master list first")
                continue
            if not s.is_active:
                _err(row, "Student record is inactive")
                continue
            row["parsed"]["student_id"] = s.id
            if row["usn"] in enrolled:
                row["action"] = "skip"
                _warn(row, "Already enrolled; skipped")
        return out, []

    def commit(self, rows, ctx):
        reg = "elective" if ctx.offering.course.course_type == "elective" else "regular"
        n = 0
        for row in rows:
            if row["action"] == "skip":
                continue
            ctx.db.add(Enrolment(offering_id=ctx.offering.id, student_id=row["parsed"]["student_id"], registration_type=reg))
            n += 1
        return {"enrolled": n}


# =========================================================================== question-wise marks
def _label_key(s) -> str:
    k = norm(s)
    k = re.sub(r"^(q|qn|question)", "", k)
    return k


class AssessmentMarksImporter:
    kind = "assessment_marks"

    def detect(self, table, ctx):
        a = ctx.assessment
        h = table["headers"]
        cmap = {"usn": table["usn_header"], "name": find_header(h, NAME_ALIASES),
                "total": find_header(h, {"total", "totalmarks"})}
        issues = []
        by_key = {}
        for col in h:
            by_key.setdefault(_label_key(col), col)
        matched = 0
        for q in a.questions:
            col = by_key.get(_label_key(q.label))
            cmap[f"q:{q.id}"] = col
            matched += col is not None
        if not a.questions:
            issues.append(issue("error", "The assessment has no questions configured. Configure questions first."))
        elif matched == 0:
            issues.append(issue("error", "None of the configured question labels ("
                                + ", ".join(q.label for q in a.questions) + ") were found in the file headers."))
        elif matched < len(a.questions):
            miss = [q.label for q in a.questions if not cmap[f"q:{q.id}"]]
            issues.append(issue("warning", "Questions not found in the file (marks will stay blank): " + ", ".join(miss)))
        # Compare CO-mapping / max-marks meta rows with the configured paper.
        for meta in table.get("meta_rows", []):
            vals = meta["values"]
            for q in a.questions:
                col = cmap.get(f"q:{q.id}")
                if not col or vals.get(col) is None:
                    continue
                v = vals[col]
                n, e = parse_number(v)
                if e is None and n is not None and n != q.max_marks:
                    issues.append(issue("warning", f"Row {meta['row_number']}: file says Q{q.label} max is {n:g}, configured max is {q.max_marks:g}"))
                elif e and "CO" in str(v).upper():
                    file_cos = sorted(set(re.findall(r"C[O0]\s*-?\s*(\d+)", str(v).upper())))
                    cfg = sorted({re.sub(r"\D", "", l.co.code).lstrip("0") for l in q.co_links})
                    if [c.lstrip("0") for c in file_cos] != cfg:
                        issues.append(issue("warning", f"Row {meta['row_number']}: file maps Q{q.label} to {v}, configuration maps it to "
                                            + (", ".join(l.co.code for l in q.co_links) or "no CO")))
        return cmap, issues

    def validate(self, rows, cmap, ctx):
        a = ctx.assessment
        issues = []
        if a.status != "draft":
            issues.append(issue("error", "The assessment is submitted. An administrator must reopen it before importing."))
        out = [_base_row(r, cmap) for r in rows]
        _check_usn_and_dupes(out)
        roster = _check_roster(ctx, out)
        qcols = [(q, cmap.get(f"q:{q.id}")) for q in a.questions]
        for row in out:
            if row["status"] == "error":
                continue
            raw = row["raw"]
            cells = [raw.get(col) if col else None for _, col in qcols]
            total_raw = raw.get(cmap["total"]) if cmap.get("total") else None
            tokens = {norm(v) for v in cells + [total_raw] if v is not None and parse_number(v)[1]}
            numbers_present = any(v is not None and parse_number(v)[1] is None for v in cells)
            if tokens & ABSENT_TOKENS and not numbers_present:
                row["parsed"]["attendance"] = "absent"
                row["parsed"]["marks"] = {}
                row["messages"].append("Absent (AB): recorded as absent, not as zero marks")
                continue
            if tokens & EXEMPT_TOKENS and not numbers_present:
                row["parsed"]["attendance"] = "exempt"
                row["parsed"]["marks"] = {}
                row["messages"].append("Exempt: recorded as an approved exemption")
                continue
            special = tokens & (ABSENT_TOKENS | EXEMPT_TOKENS)
            if special and numbers_present:
                _err(row, "Row mixes marks with an absence/exemption token ("
                     + ", ".join(sorted(special)) + "); correct the row")
                continue
            marks, blanks = {}, []
            for (q, col), v in zip(qcols, cells):
                if col is None:
                    continue
                n, e = parse_number(v)
                if e:
                    _err(row, f"Q{q.label}: {e}")
                elif n is None:
                    blanks.append(q.label)
                    marks[str(q.id)] = None
                elif n < 0 or n > q.max_marks:
                    _err(row, f"Q{q.label}: {n:g} outside 0-{q.max_marks:g}")
                else:
                    marks[str(q.id)] = n
            row["parsed"]["attendance"] = "present"
            row["parsed"]["marks"] = marks
            if blanks and row["status"] != "error":
                _warn(row, "Blank marks (left blank, not zero): Q" + ", Q".join(blanks))
            if total_raw is not None and row["status"] != "error":
                t, e = parse_number(total_raw)
                s = sum(v for v in marks.values() if v is not None)
                if e is None and t is not None and abs(t - s) > 0.01:
                    _warn(row, f"Total in file {t:g} differs from sum of question marks {s:g}")
        issues += _missing_from_file(roster, out, "marks from this file")
        return out, issues

    def commit(self, rows, ctx):
        a = ctx.assessment
        qids = {q.id for q in a.questions}
        existing = {(m.student_id, m.question_id): m for m in
                    ctx.db.scalars(select(StudentMark).where(StudentMark.question_id.in_(list(qids) or [0])))}
        att = {r.student_id: r for r in ctx.db.scalars(select(AssessmentAttendance).where(AssessmentAttendance.assessment_id == a.id))}
        cells = present = absent = exempt = 0
        for row in rows:
            sid = row["parsed"]["student_id"]
            status = row["parsed"]["attendance"]
            present += status == "present"
            absent += status == "absent"
            exempt += status == "exempt"
            if sid in att:
                att[sid].status = status
            else:
                ctx.db.add(AssessmentAttendance(assessment_id=a.id, student_id=sid, status=status))
            for qid, v in row["parsed"]["marks"].items():
                key = (sid, int(qid))
                if key in existing:
                    existing[key].marks = v
                    existing[key].updated_by_id = ctx.user.id
                else:
                    ctx.db.add(StudentMark(question_id=int(qid), student_id=sid, marks=v, updated_by_id=ctx.user.id))
                cells += 1
        return {"students": len(rows), "present": present, "absent": absent, "exempt": exempt, "mark_cells": cells}


# =========================================================================== SEE CO-wise
TOTAL_ALIASES = {"total", "totalmarks", "marks", "see", "seemarks", "score", "totalscore", "marksobtained"}


def _co_header_map(headers, cos):
    """Map CO code -> header. Accepts CO1, CO-1, 'CO 1'; reports 'C01'-style typos as warnings."""
    cmap, notes = {}, []
    for c in cos:
        num = re.sub(r"\D", "", c.code).lstrip("0")
        for h in headers:
            m = re.fullmatch(r"co(\d+)", norm(h))
            if m and m.group(1).lstrip("0") == num:
                cmap[c.code] = h
                break
        else:
            for h in headers:
                m = re.fullmatch(r"c0(\d+)", norm(h))
                if m and m.group(1).lstrip("0") == num:
                    cmap[c.code] = h
                    notes.append(issue("warning", f"Header '{h}' interpreted as {c.code}"))
                    break
    return cmap, notes


class SeeCoImporter:
    kind = "see_co"

    def detect(self, table, ctx):
        h = table["headers"]
        cos = ctx.offering.outcomes
        comap, issues = _co_header_map(h, cos)
        cmap = {"usn": table["usn_header"], "name": find_header(h, NAME_ALIASES)}
        cmap.update({f"co:{k}": v for k, v in comap.items()})
        if ctx.offering.see_mode != "co_wise":
            issues.append(issue("error", "This offering records SEE question-wise. Import SEE marks against the SEE paper instead."))
        if not cos:
            issues.append(issue("error", "Define the course outcomes before importing SEE data."))
        elif not comap:
            total_col = find_header(h, TOTAL_ALIASES)
            if total_col:
                issues.append(issue("error", f"This file has only total SEE marks (column '{total_col}'). Total marks cannot be "
                                    "split into CO-wise attainment without a question-to-CO mapping. Upload CO-wise SEE "
                                    "scores, or switch the offering to question-wise SEE and upload question marks."))
            else:
                issues.append(issue("error", "No CO columns (CO1, CO2, ...) were found in the file."))
        elif len(comap) < len(cos):
            issues.append(issue("warning", "No column for: " + ", ".join(c.code for c in cos if c.code not in comap)
                                + ". Those COs will have no SEE data from this file."))
        return cmap, issues

    def validate(self, rows, cmap, ctx):
        cos = [c for c in ctx.offering.outcomes if cmap.get(f"co:{c.code}")]
        out = [_base_row(r, cmap) for r in rows]
        _check_usn_and_dupes(out)
        roster = _check_roster(ctx, out)
        scale = ctx.options.get("scale", "auto")
        issues = []
        if scale == "auto":
            nums = [parse_number(r["raw"].get(cmap[f"co:{c.code}"]))[0] for r in out for c in cos]
            nums = [n for n in nums if n is not None]
            share_le1 = sum(1 for n in nums if n <= 1.0) / len(nums) if nums else 1.0
            # A single typo must not flip the scale of the whole file: decide by the clear majority
            # and flag outliers per row; refuse to guess when the file is genuinely mixed.
            if share_le1 >= 0.9:
                scale = "fraction"
            elif share_le1 <= 0.1:
                scale = "percent"
            else:
                issues.append(issue("error", f"Ambiguous value scale: {share_le1:.0%} of values are <= 1 and the rest are larger. "
                                    "Choose 'fraction (0-1)' or 'percent (0-100)' explicitly and re-upload."))
                scale = "percent"
            issues.append(issue("info", "Values detected as " + ("fractions (0-1); converted to percentages."
                                                                if scale == "fraction" else "percentages (0-100).")))
        factor = 100.0 if scale == "fraction" else 1.0
        limit = 1.0 if scale == "fraction" else 100.0
        for row in out:
            if row["status"] == "error":
                continue
            vals = {}
            blank = []
            for c in cos:
                v = row["raw"].get(cmap[f"co:{c.code}"])
                n, e = parse_number(v)
                if e:
                    if norm(v) in ABSENT_TOKENS:
                        vals[c.code] = {"status": "absent", "percent": None}
                    elif norm(v) in EXEMPT_TOKENS:
                        vals[c.code] = {"status": "exempt", "percent": None}
                    else:
                        _err(row, f"{c.code}: {e}")
                elif n is None:
                    blank.append(c.code)
                elif n < 0 or n > limit:
                    _err(row, f"{c.code}: {n:g} outside 0-{limit:g}")
                else:
                    vals[c.code] = {"status": "present", "percent": round(n * factor, 4)}
            if blank and row["status"] != "error":
                _warn(row, "Blank (left missing, not zero): " + ", ".join(blank))
            row["parsed"]["values"] = vals
        issues += _missing_from_file(roster, out, "SEE data")
        return out, issues

    def commit(self, rows, ctx):
        cos = {c.code: c for c in ctx.offering.outcomes}
        existing = {(s.student_id, s.co_id): s for s in ctx.db.scalars(select(SeeCoScore).where(SeeCoScore.offering_id == ctx.offering.id))}
        n = 0
        for row in rows:
            sid = row["parsed"]["student_id"]
            for code, v in row["parsed"]["values"].items():
                co = cos[code]
                rec = existing.get((sid, co.id))
                if rec:
                    rec.percent, rec.status, rec.import_batch_id = v["percent"], v["status"], ctx.batch.id
                else:
                    ctx.db.add(SeeCoScore(offering_id=ctx.offering.id, student_id=sid, co_id=co.id, percent=v["percent"],
                                          status=v["status"], import_batch_id=ctx.batch.id))
                n += 1
        return {"students": len(rows), "co_values": n}


# =========================================================================== CES
META_CES = {"timestamp", "emailaddress", "email", "emailid"}


class CesImporter:
    kind = "ces"

    def _survey(self, ctx) -> CesSurvey | None:
        return ctx.db.scalar(select(CesSurvey).where(CesSurvey.offering_id == ctx.offering.id))

    def detect(self, table, ctx):
        h = table["headers"]
        cmap = {"usn": table["usn_header"], "name": find_header(h, NAME_ALIASES),
                "timestamp": find_header(h, {"timestamp"})}
        issues = []
        survey = self._survey(ctx)
        items = {i.number: i for i in survey.items} if survey else {}
        candidates = []
        for col in h:
            k = norm(col)
            if col in (cmap["usn"], cmap["name"], cmap["timestamp"]) or k in META_CES or k.startswith("column"):
                continue
            if re.fullmatch(r"co\d+", k):  # computed CO columns from a previous workbook
                issues.append(issue("info", f"Column '{col}' looks like a computed CO value and is ignored"))
                continue
            m = re.match(r"^\s*(\d+)\s*[\.\):-]", str(col))
            candidates.append((int(m.group(1)) if m else None, col))
        nxt = 1
        for num, col in candidates:
            if num is None:
                num = nxt
            nxt = num + 1
            if items and num not in items:
                issues.append(issue("warning", f"Column '{col[:60]}' does not match any configured survey item; ignored"))
                continue
            cmap[f"item:{num}"] = col
        if not any(k.startswith("item:") for k in cmap):
            issues.append(issue("error", "No survey question columns were found."))
        if not survey or not survey.items:
            issues.append(issue("info", "Survey items will be created from the column headers. Map each item to COs before calculating."))
        return cmap, issues

    def validate(self, rows, cmap, ctx):
        survey = self._survey(ctx)
        lo = survey.scale_min if survey else float(ctx.options.get("scale_min", 1))
        hi = survey.scale_max if survey else float(ctx.options.get("scale_max", 3))
        issues = [issue("info", f"Responses validated against the configured scale {lo:g}-{hi:g}.")]
        out = [_base_row(r, cmap) for r in rows]
        _check_usn_and_dupes(out)
        roster = _check_roster(ctx, out)
        item_cols = [(int(k.split(":")[1]), v) for k, v in cmap.items() if k.startswith("item:") and v]
        for row in out:
            if row["status"] == "error":
                continue
            vals = {}
            for num, col in item_cols:
                n, e = parse_number(row["raw"].get(col))
                if e:
                    _err(row, f"Item {num}: {e}")
                elif n is None:
                    continue
                elif not (lo <= n <= hi):
                    _err(row, f"Item {num}: {n:g} outside the scale {lo:g}-{hi:g}")
                else:
                    vals[str(num)] = n
            if not vals and row["status"] != "error":
                _warn(row, "No responses in this row (treated as non-respondent)")
            elif len(vals) < len(item_cols) and row["status"] != "error":
                _warn(row, f"Answered {len(vals)} of {len(item_cols)} items")
            row["parsed"]["values"] = vals
            ts = row["raw"].get(cmap.get("timestamp")) if cmap.get("timestamp") else None
            row["parsed"]["timestamp"] = ts
        issues += _missing_from_file(roster, out, "CES responses (non-respondents)")
        return out, issues

    def commit(self, rows, ctx):
        db = ctx.db
        survey = self._survey(ctx)
        if survey is None:
            survey = CesSurvey(offering_id=ctx.offering.id, scale_min=float(ctx.options.get("scale_min", 1)),
                               scale_max=float(ctx.options.get("scale_max", 3)))
            db.add(survey)
            db.flush()
        items = {i.number: i for i in survey.items}
        cmap = ctx.batch.detected_columns
        for k, col in cmap.items():
            if k.startswith("item:") and col:
                num = int(k.split(":")[1])
                if num not in items:
                    it = CesItem(survey_id=survey.id, number=num, text=str(col))
                    db.add(it)
                    items[num] = it
        db.flush()
        n = 0
        item_ids = [i.id for i in items.values()]
        for row in rows:
            sid = row["parsed"]["student_id"]
            db.execute(delete(CesResponse).where(CesResponse.student_id == sid, CesResponse.item_id.in_(item_ids or [0])))
            ts = row["parsed"].get("timestamp")
            try:
                ts = datetime.fromisoformat(ts) if ts else None
            except (TypeError, ValueError):
                ts = None
            for num, v in row["parsed"]["values"].items():
                db.add(CesResponse(item_id=items[int(num)].id, student_id=sid, value=v, responded_at=ts, import_batch_id=ctx.batch.id))
                n += 1
        return {"students": len(rows), "responses": n,
                "respondents": sum(1 for r in rows if r["parsed"]["values"])}


IMPORTERS = {cls.kind: cls() for cls in (StudentsImporter, EnrolmentsImporter, AssessmentMarksImporter, SeeCoImporter, CesImporter)}
