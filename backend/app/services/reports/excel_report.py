"""Six-sheet CO attainment workbook, reproducing the layout of the sample workbook
(MCA262IA_DevOps_Batch_2024.xlsx): sheet names and order, header rows, merged
ranges, fonts, fills, borders, number formats, column widths and the formulas the
sample uses (SUM per CO, weighted columns, IF(...<target,"NO","YES"), COUNTIF and
the attainment ratio).

The layout adapts to the number of COs, assessments and questions. Where the
engine's result cannot be expressed by the template's simple formulas (absent or
exempt students under an exclusion policy, incomplete data, renormalised weights),
the engine value is written instead and the cell carries a comment explaining why,
so the workbook never shows a number that disagrees with the stored calculation.

Known inconsistencies in the sample workbook are NOT reproduced (see
docs/DECISIONS_AND_ASSUMPTIONS.md): a hard-coded attainment denominator, an AVERAGE
range starting part-way through the data, and a CIE column labelled CO3 that
actually holds CO4 marks.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

SHEETS = ["1. Course Details", "2. Student List", "3. CIE", "4. SEE", "5. CES", "6. CO Attainment"]

ARIAL = Font(name="Arial", size=10)
ARIAL_B = Font(name="Arial", size=10, bold=True)
ARIAL_8B = Font(name="Arial", size=8, bold=True)
ARIAL_14 = Font(name="Arial", size=14)
TNR = Font(name="Times New Roman", size=11)
TNR_B = Font(name="Times New Roman", size=11, bold=True)
TNR_12 = Font(name="Times New Roman", size=12)
CAMBRIA = Font(name="Cambria", size=14, bold=True)
RED_B = Font(name="Arial", size=10, bold=True, color="C00000")
THIN = Side(style="thin")
HAIR = Side(style="hair")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HAIRBOX = Border(left=HAIR, right=HAIR, top=HAIR, bottom=HAIR)
GREY = PatternFill("solid", fgColor="C0C0C0")
YELLOW = PatternFill("solid", fgColor="FFFF00")
CENTER = Alignment(horizontal="center")
CENTER_V = Alignment(horizontal="center", vertical="center", wrap_text=True)


@dataclass
class ReportData:
    institution: str
    department: str
    semester_label: str
    program_code: str
    batch_label: str
    course_code: str
    course_title: str
    faculty: list[str]
    cos: list[dict]           # id, code, description, syllabus_weight, target_fraction, adjusted_target_fraction
    students: list[dict]      # id, usn, name, eligibility, email
    cie: list[dict]           # assessments: name, questions[{id,label,max_marks,co_ids}], marks{(qid,sid)}, attendance{sid}
    see_mode: str
    see_co: dict              # (sid, co_id) -> {"percent", "status"}
    ces: dict | None          # scale_min, scale_max, items[{id,number,text,co_ids}], responses{(item,sid)}, responded_at{sid}
    params: dict
    results: dict
    run_id: int
    config_label: str
    config_status: str
    fingerprint: str
    is_demo: bool
    pos: list[dict] = field(default_factory=list)       # id, code, title
    mappings: list[dict] = field(default_factory=list)  # co_id, po_id, level


class Writer:
    """Writes cells and records the computed value of every cell for the preview."""

    def __init__(self, ws):
        self.ws = ws
        self.values: dict[tuple[int, int], object] = {}

    def put(self, row, col, value=None, formula=None, font=None, border=None, fill=None, align=None, fmt=None, comment=None):
        c = self.ws.cell(row=row, column=col, value=formula if formula is not None else value)
        self.values[(row, col)] = value
        if font:
            c.font = font
        if border:
            c.border = border
        if fill:
            c.fill = fill
        if align:
            c.alignment = align
        if fmt:
            c.number_format = fmt
        if comment:
            c.comment = Comment(comment, "CO-PO Portal")
        return c

    def merge(self, r1, c1, r2, c2):
        self.ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)

    def preview(self, max_rows=60, max_cols=40) -> dict:
        if not self.values:
            return {"rows": [], "merged": [], "total_rows": 0, "total_cols": 0}
        mr = max(r for r, _ in self.values)
        mc = max(c for _, c in self.values)
        rows = []
        for r in range(1, min(mr, max_rows) + 1):
            row = []
            for c in range(1, min(mc, max_cols) + 1):
                v = self.values.get((r, c))
                row.append(round(v, 2) if isinstance(v, float) else v)
            rows.append(row)
        merged = [str(m) for m in self.ws.merged_cells.ranges]
        return {"rows": rows, "merged": merged, "total_rows": mr, "total_cols": mc,
                "truncated": mr > max_rows or mc > max_cols}


def _co_codes(cos, ids):
    m = {c["id"]: c["code"] for c in cos}
    return ", ".join(m[i] for i in ids if i in m)


# =========================================================================== sheet 1
def course_details(w: Writer, d: ReportData):
    ws = w.ws
    res = d.results
    w.put(1, 1, d.institution, font=ARIAL)
    w.put(2, 1, d.department, font=ARIAL)
    w.put(3, 1, f"{d.semester_label} {d.program_code} {d.batch_label}".strip(), font=ARIAL)
    w.put(4, 1, f"Course Code: {d.course_code}", font=ARIAL)
    w.put(4, 12, f"Course: {d.course_title}", font=ARIAL)
    w.put(5, 1, f"Faculty Incharge: {', '.join(d.faculty) or '-'}", font=ARIAL)
    if d.is_demo:
        w.put(6, 1, "DEMONSTRATION OUTPUT - calculated with rules that are not institutionally approved "
                    f"({d.config_label}, status: {d.config_status}). Not an official attainment record.", font=RED_B)

    w.put(8, 3, "Course Outcomes", font=TNR_B, border=BOX)
    w.merge(8, 3, 8, 13)
    for i, co in enumerate(d.cos):
        r = 9 + i
        w.put(r, 3, co["code"], font=TNR_B, border=BOX)
        w.put(r, 4, co["description"], font=TNR, border=BOX)
        for c in range(5, 14):
            ws.cell(row=r, column=c).border = BOX
        w.merge(r, 4, r, 13)

    top = 9 + len(d.cos) + 3
    w.put(top, 3, "Course Articulation Matrix", font=ARIAL)
    w.put(top, 7, "Course Achievable Matrix", font=ARIAL)
    w.put(top, 11, "Course Achievable Matrix (Adjusted due to dynamic Situation)", font=ARIAL)
    hdr = top + 1
    for col, text in ((3, "Course Outcome"), (4, "% in Syllabus"), (7, "Course Outcome"), (8, "% of Students to attain"),
                      (11, "Course Outcome"), (12, "% of Students to attain"), (13, "% of Students attained")):
        w.put(hdr, col, text, font=ARIAL)
    summary = {c["code"]: c for c in res["cos"]}
    first = hdr + 1
    for i, co in enumerate(d.cos):
        r = first + i
        s = summary.get(co["code"], {})
        att = s.get("attainment_percent")
        w.put(r, 3, co["code"], font=ARIAL)
        w.put(r, 4, co.get("syllabus_weight"), font=ARIAL, fmt="0%", align=Alignment(horizontal="right"))
        w.put(r, 7, co["code"], font=ARIAL)
        w.put(r, 8, co.get("target_fraction"), font=ARIAL, fmt="0%")
        w.put(r, 11, co["code"], font=ARIAL)
        w.put(r, 12, co.get("adjusted_target_fraction"), font=ARIAL, fmt="0%", align=Alignment(horizontal="right"))
        w.put(r, 13, None if att is None else round(att / 100, 4), font=ARIAL, fmt="0%", align=Alignment(horizontal="right"))
    last = first + len(d.cos) - 1
    avg_row = last + 2
    adj = [c.get("adjusted_target_fraction") for c in d.cos if c.get("adjusted_target_fraction") is not None]
    att_vals = [summary[c["code"]]["attainment_percent"] / 100 for c in d.cos
                if summary.get(c["code"], {}).get("attainment_percent") is not None]
    w.put(avg_row, 11, "Co-Attained", font=ARIAL)
    w.put(avg_row, 12, sum(adj) / len(adj) if adj else None, formula=f"=AVERAGE(L{first}:L{last})" if adj else None,
          font=ARIAL, fmt="0%")
    w.put(avg_row, 13, sum(att_vals) / len(att_vals) if att_vals else None,
          formula=f"=AVERAGE(M{first}:M{last})" if att_vals else None, font=ARIAL, fmt="0%")

    elig = [s["eligibility"] for s in d.students]
    nsar, nssr = elig.count("nsar"), elig.count("nssr")
    r = avg_row + 1
    top_align = Alignment(vertical="top")
    for label, val in (("Total Students Admitted", len(d.students)), ("No. of students with NSAR", nsar or "Nil"),
                       ("No. of students with NSSR", nssr or "Nil"),
                       ("Total Appeared for the Exam", res["course"]["cohort_size"])):
        w.put(r, 3, label, font=ARIAL, align=top_align)
        w.put(r, 6, val, font=ARIAL, align=Alignment(horizontal="right", vertical="top"))
        r += 1

    # Provenance (additional to the template; needed for reproducibility).
    r += 1
    w.put(r, 3, "Calculation provenance", font=ARIAL_B)
    p = d.params
    w_ = res["course"]["weights"]
    for label, val in (
        ("Configuration", f"{d.config_label} (status: {d.config_status})"),
        ("Calculation run", f"#{d.run_id}, engine {res['engine_version']}"),
        ("Input fingerprint (SHA-256)", d.fingerprint),
        ("Weights", f"CIE {w_['cie']:g}% / SEE {w_['see']:g}% / CES {w_['ces']:g}%"),
        ("CIE aggregation", p["cie"]["aggregation"]),
        ("Denominator policy", p["denominator_policy"]),
        ("Target basis", p["target_basis"]),
        ("Generated (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")),
    ):
        r += 1
        w.put(r, 3, label, font=ARIAL)
        w.put(r, 6, val, font=ARIAL)

    # PO attainment (the sample template has no PO section; added below the provenance, clearly labelled).
    po = res.get("po") or {}
    if d.pos:
        r += 2
        w.put(r, 3, "CO-PO Articulation Matrix", font=ARIAL_B)
        r += 1
        w.put(r, 3, "CO", font=ARIAL_B, border=BOX, align=CENTER)
        for j, p_ in enumerate(d.pos):
            w.put(r, 4 + j, p_["code"], font=ARIAL_B, border=BOX, align=CENTER)
        lv = {(m["co_id"], m["po_id"]): m["level"] for m in d.mappings}
        for co in d.cos:
            r += 1
            w.put(r, 3, co["code"], font=ARIAL, border=BOX, align=CENTER)
            for j, p_ in enumerate(d.pos):
                w.put(r, 4 + j, lv.get((co["id"], p_["id"]), "-"), font=ARIAL, border=BOX, align=CENTER)
        r += 1
        label = "PO Attainment" + (" (DEMONSTRATION - method not approved)" if po.get("is_demo", True) else "")
        w.put(r, 3, label, font=RED_B if po.get("is_demo", True) else ARIAL_B, border=BOX)
        vals = {x["code"]: x["value"] for x in po.get("pos", [])}
        for j, p_ in enumerate(d.pos):
            w.put(r, 4 + j, vals.get(p_["code"]), font=ARIAL_B, border=BOX, align=CENTER, fmt="0.00")

    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 14


# =========================================================================== sheet 2
def student_list(w: Writer, d: ReportData):
    for col, text in ((1, "Sl.No."), (2, "USN"), (3, "STUDENT NAME")):
        w.put(1, col, text, font=CAMBRIA, border=BOX, align=Alignment(horizontal="center", vertical="center"))
        for r in (2, 3):
            w.ws.cell(row=r, column=col).border = BOX
        w.merge(1, col, 3, col)
    for i, s in enumerate(d.students, 1):
        r = 3 + i
        w.put(r, 1, i, font=TNR, border=BOX, align=Alignment(horizontal="center", vertical="bottom"))
        w.put(r, 2, s["usn"], font=TNR, border=BOX, align=Alignment(horizontal="center", vertical="bottom"))
        w.put(r, 3, s["name"], font=TNR, border=BOX, align=Alignment(vertical="bottom"))
    w.ws.column_dimensions["B"].width = 27.8
    w.ws.column_dimensions["C"].width = 29.8


# =========================================================================== sheet 3
def cie_sheet(w: Writer, d: ReportData):
    ws = w.ws
    p = d.params["cie"]
    split = p["multi_co_policy"] == "split_equally"
    cos = d.cos
    co_by_id = {c["id"]: c for c in cos}
    w.put(4, 3, "Question", font=TNR_B, fill=GREY, border=BOX, align=CENTER)
    w.put(5, 1, "Sl.No.", font=TNR, fill=GREY, border=BOX, align=CENTER)
    w.put(5, 2, "Student ID", font=TNR, fill=GREY, border=BOX, align=CENTER)
    w.put(5, 3, "Student Full Name", font=TNR, fill=GREY, border=BOX, align=CENTER)
    w.put(6, 3, "Marks Split Up", font=TNR, fill=GREY, border=BOX, align=CENTER)
    ws.column_dimensions["C"].width = 18
    first_row = 7
    students = [s for s in d.students]
    row_of = {s["id"]: first_row + i for i, s in enumerate(students)}
    for s in students:
        r = row_of[s["id"]]
        w.put(r, 1, r - first_row + 1, font=TNR, border=HAIRBOX, align=Alignment(horizontal="center", vertical="bottom"))
        w.put(r, 2, s["usn"], font=TNR, border=HAIRBOX, align=Alignment(horizontal="center", vertical="bottom"))
        w.put(r, 3, s["name"], font=TNR, border=HAIRBOX)

    col = 4
    co_subtotal_cells: dict[int, list[tuple[int, float]]] = {c["id"]: [] for c in cos}  # co -> [(column, max)]
    used = [a for a in d.cie if a["include"]]
    for a in used:
        qs = a["questions"]
        start = col
        w.put(1, start, a["name"].upper() + ("" if a["status"] == "submitted" else " (DRAFT - not used)"),
              font=ARIAL_B, align=CENTER)
        w.merge(1, start, 2, start + len(qs) + 1)
        qcol = {}
        for q in qs:
            qcol[q["id"]] = col
            lab = q["label"]
            w.put(4, col, int(lab) if lab.isdigit() else lab, font=ARIAL_B, border=BOX, align=CENTER)
            w.put(5, col, _co_codes(cos, q["co_ids"]) or "-", font=ARIAL_8B, border=BOX, align=CENTER)
            w.put(6, col, q["max_marks"], font=ARIAL_8B, fill=GREY, border=BOX, align=CENTER)
            ws.column_dimensions[L(col)].width = 6
            col += 1
        total_col = col
        w.put(4, total_col, "Total", font=ARIAL_B, border=BOX, align=CENTER)
        w.put(6, total_col, sum(q["max_marks"] for q in qs), formula=f"=SUM({L(start)}6:{L(total_col - 1)}6)",
              font=ARIAL_B, fill=GREY, border=BOX, align=CENTER)
        col += 2
        # per-CO subtotal columns for COs this assessment covers
        a_cos = [c for c in cos if any(c["id"] in q["co_ids"] for q in qs)]
        co_col = {}
        for c in a_cos:
            co_col[c["id"]] = col
            terms, mx = [], 0.0
            for q in qs:
                if c["id"] in q["co_ids"]:
                    share = 1 / len(q["co_ids"]) if split else 1.0
                    terms.append((qcol[q["id"]], share))
                    mx += q["max_marks"] * share
            w.put(4, col, c["code"], font=ARIAL_B, border=BOX, align=CENTER)
            w.put(6, col, mx, formula="=" + "+".join(f"{L(cc)}6" + ("" if sh == 1 else f"*{sh:.6g}") for cc, sh in terms),
                  font=ARIAL_B, fill=GREY, border=BOX, align=CENTER, fmt="0.##")
            co_subtotal_cells[c["id"]].append((col, mx))
            col += 1
        col += 1
        for s in students:
            r = row_of[s["id"]]
            att = a["attendance"].get(s["id"], "present")
            if att != "present":
                w.put(r, total_col, "AB" if att == "absent" else "EX", font=ARIAL, border=BOX, align=CENTER)
                for c in a_cos:
                    w.put(r, co_col[c["id"]], 0 if att == "absent" and p["absent_policy"] == "count_as_zero" else None,
                          font=ARIAL, border=BOX, align=CENTER)
                continue
            total = 0.0
            for q in qs:
                m = a["marks"].get((q["id"], s["id"]))
                w.put(r, qcol[q["id"]], m, font=ARIAL, border=BOX, align=CENTER)
                total += m or 0
            w.put(r, total_col, total, formula=f"=SUM({L(start)}{r}:{L(total_col - 1)}{r})", font=ARIAL, border=BOX, align=CENTER)
            for c in a_cos:
                terms = [(qcol[q["id"]], (1 / len(q["co_ids"]) if split else 1.0), a["marks"].get((q["id"], s["id"])))
                         for q in qs if c["id"] in q["co_ids"]]
                val = sum((m or 0) * sh for _, sh, m in terms)
                w.put(r, co_col[c["id"]], val,
                      formula="=" + "+".join(f"{L(cc)}{r}" + ("" if sh == 1 else f"*{sh:.6g}") for cc, sh, _ in terms),
                      font=ARIAL, border=BOX, align=CENTER, fmt="0.##")

    # CO ATTAINMENT (obtained marks per CO) and CO PERCENTAGE blocks
    cie_cos = [c for c in cos if co_subtotal_cells[c["id"]]]
    if not cie_cos:
        w.put(8, 4, "No CIE assessments with CO-mapped questions.", font=ARIAL)
        return
    col += 1
    att_start = col
    w.put(4, att_start, "CO ATTAINMENT", font=ARIAL_B, align=CENTER)
    w.merge(4, att_start, 4, att_start + len(cie_cos) - 1)
    pct_start = att_start + len(cie_cos) + 1
    w.put(4, pct_start, "CO PERCENTAGE", font=ARIAL_B, align=CENTER)
    w.merge(4, pct_start, 4, pct_start + len(cie_cos) - 1)
    engine_rows = {r["student_id"]: r for r in d.results["students"]}
    for j, c in enumerate(cie_cos):
        ac, pc = att_start + j, pct_start + j
        mx = sum(m for _, m in co_subtotal_cells[c["id"]])
        w.put(5, ac, c["code"], font=ARIAL, border=BOX, fill=PatternFill("solid", fgColor="FFFFFF"))
        w.put(5, pc, c["code"], font=ARIAL, border=BOX)
        w.put(6, ac, mx, formula="=" + "+".join(f"{L(cc)}6" for cc, _ in co_subtotal_cells[c["id"]]),
              font=ARIAL_B, border=BOX, align=CENTER, fmt="0.##")
        w.put(6, pc, 100, font=ARIAL_B, border=BOX, align=CENTER)
        for s in students:
            r = row_of[s["id"]]
            refs = [f"{L(cc)}{r}" for cc, _ in co_subtotal_cells[c["id"]]]
            obtained = sum((w.values.get((r, cc)) or 0) for cc, _ in co_subtotal_cells[c["id"]])
            w.put(r, ac, obtained, formula=f"=SUM({','.join(refs)})", font=ARIAL, border=BOX, align=CENTER, fmt="0.##")
            er = engine_rows.get(s["id"], {}).get("cos", {}).get(c["code"])
            comp = (er or {}).get("components", {}).get("cie", {})
            pct = comp.get("percent")
            formula_ok = (p["aggregation"] == "pooled_marks" and comp.get("state") == "value" and mx
                          and abs((obtained / mx * 100) - (pct or 0)) < 0.01)
            if formula_ok:
                w.put(r, pc, pct, formula=f"=({L(ac)}{r}/{L(ac)}$6)*100", font=ARIAL, border=BOX, align=CENTER, fmt="0.00")
            else:
                note = comp.get("detail") or (er or {}).get("issues") or "Not applicable"
                w.put(r, pc, pct if pct is not None else ("INCOMPLETE" if comp.get("state") == "missing" else "N/A"),
                      font=ARIAL, border=BOX, align=CENTER, fmt="0.00",
                      comment=f"Engine value (policy-adjusted): {note}"[:500])


# =========================================================================== sheet 4
def see_sheet(w: Writer, d: ReportData):
    cos = d.cos
    n = len(cos)
    pct_start = 4 + n + 1
    w.put(2, pct_start, "SEE-CO-ATTAINMENT PERCENTAGE", font=ARIAL_14)
    w.merge(2, pct_start, 3, pct_start + max(n, 3) - 1)
    hdr_align = Alignment(vertical="top")
    for col, text in ((1, "Sno"), (2, "USN"), (3, "STUDENT NAME")):
        w.put(4, col, text, font=ARIAL, fill=GREY, border=BOX, align=hdr_align)
    for j, c in enumerate(cos):
        w.put(4, 4 + j, c["code"], font=ARIAL, fill=GREY, border=BOX, align=hdr_align)
        w.put(4, pct_start + j, c["code"], font=ARIAL_14, fill=GREY, border=BOX, align=hdr_align)
    if d.see_mode == "question_wise":
        w.put(1, 1, "SEE recorded question-wise; CO values below are derived from question marks and the question-to-CO mapping.",
              font=ARIAL)
    engine_rows = {r["student_id"]: r for r in d.results["students"]}
    r = 5
    for i, s in enumerate(d.students, 1):
        w.put(r, 1, f" {i}", font=ARIAL)
        w.put(r, 2, s["usn"], font=ARIAL)
        w.put(r, 3, s["name"], font=ARIAL)
        for j, c in enumerate(cos):
            if d.see_mode == "co_wise":
                e = d.see_co.get((s["id"], c["id"]))
                status = e["status"] if e else "missing"
                pct = e["percent"] if e else None
            else:
                comp = engine_rows.get(s["id"], {}).get("cos", {}).get(c["code"], {}).get("components", {}).get("see", {})
                status = "present" if comp.get("state") == "value" else "missing"
                pct = comp.get("percent")
            if status == "present" and pct is not None:
                w.put(r, 4 + j, round(pct / 100, 4), font=ARIAL, fmt="#,##0.00", align=Alignment(horizontal="right", vertical="top"))
                w.put(r, pct_start + j, pct, formula=f"={L(4 + j)}{r}*100", font=ARIAL, fmt="0.##")
            else:
                label = {"absent": "AB", "exempt": "EX"}.get(status, "")
                w.put(r, 4 + j, label or None, font=ARIAL, align=Alignment(horizontal="right"))
                w.put(r, pct_start + j, label or None, font=ARIAL)
        r += 1
    last = r - 1
    w.put(r, 3, "Total percentage", font=ARIAL)
    for j, c in enumerate(cos):
        vals = [w.values.get((rr, 4 + j)) for rr in range(5, last + 1)]
        vals = [v for v in vals if isinstance(v, (int, float))]
        avg = sum(vals) / len(vals) if vals else None
        w.put(r, 4 + j, avg, formula=f"=AVERAGE({L(4 + j)}5:{L(4 + j)}{last})" if vals else None, font=ARIAL, fmt="#,##0.00")
        w.put(r, pct_start + j, None if avg is None else avg * 100, formula=f"={L(4 + j)}{r}*100" if vals else None,
              font=ARIAL, fmt="0.##")
    w.ws.column_dimensions["C"].width = 24
    w.ws.column_dimensions[L(pct_start + 2)].width = 17


# =========================================================================== sheet 5
def ces_sheet(w: Writer, d: ReportData):
    ws = w.ws
    ces = d.ces
    weight = d.results["course"]["weights"]["ces"]
    hdr = ["Timestamp", "Email Address", "USN NO ", "NAME "]
    for j, t in enumerate(hdr, 1):
        w.put(1, j, t, font=Font(name="Arial", size=11))
    if not ces or not ces["items"]:
        w.put(3, 1, "No Course End Survey data recorded for this offering.", font=ARIAL)
        return
    items = ces["items"]
    for j, it in enumerate(items):
        w.put(1, 5 + j, it["text"], font=Font(name="Arial", size=11), align=Alignment(wrap_text=True))
    co_start = 5 + len(items) + 2
    cos = d.cos
    co_items = {c["id"]: [j for j, it in enumerate(items) if c["id"] in it["co_ids"]] for c in cos}
    for j, c in enumerate(cos):
        w.put(1, co_start + j, c["code"].replace("CO", "CO-"), font=ARIAL_14, border=BOX)
    ws.row_dimensions[1].height = 51.75
    for col, width in (("A", 17.4), ("B", 29.8), ("C", 16), ("D", 26.4), ("E", 22.9)):
        ws.column_dimensions[col].width = width
    smin, smax = ces["scale_min"], ces["scale_max"]
    respondents = [s for s in d.students if any(ces["responses"].get((it["id"], s["id"])) is not None for it in items)]
    non = [s for s in d.students if s not in respondents]
    r = 2
    for s in respondents:
        ts = ces["responded_at"].get(s["id"])
        w.put(r, 1, ts, font=Font(name="Arial", size=11), fmt="m/d/yyyy h:mm:ss", align=Alignment(horizontal="right"))
        w.put(r, 2, s.get("email"), font=Font(name="Arial", size=11))
        w.put(r, 3, s["usn"], font=Font(name="Arial", size=11))
        w.put(r, 4, s["name"], font=Font(name="Arial", size=11))
        for j, it in enumerate(items):
            w.put(r, 5 + j, ces["responses"].get((it["id"], s["id"])), font=Font(name="Arial", size=11),
                  align=Alignment(horizontal="right"))
        for j, c in enumerate(cos):
            idx = co_items[c["id"]]
            answered = [ces["responses"].get((items[k]["id"], s["id"])) for k in idx]
            answered = [v for v in answered if v is not None]
            if not idx:
                continue
            if not answered:
                w.put(r, co_start + j, None, font=ARIAL, comment="No response to the items mapped to this CO")
                continue
            mean = sum(answered) / len(answered)
            cells = ",".join(f"{L(5 + k)}{r}" for k in idx)
            if d.params["ces"]["normalization"] == "divide_by_max":
                val = round(mean / smax * weight, 2)
                f = f"=ROUND(AVERAGE({cells})/{smax:g}*{weight:g},2)" if len(idx) > 1 else f"=ROUND({cells}/{smax:g}*{weight:g},2)"
            else:
                val = round((mean - smin) / (smax - smin) * weight, 2)
                f = f"=ROUND((AVERAGE({cells})-{smin:g})/{smax - smin:g}*{weight:g},2)"
            w.put(r, co_start + j, val, formula=f, font=ARIAL)
        r += 1
    if non:
        r += 1
        pol = d.params["ces"]["non_respondent_policy"]
        w.put(r, 3, f"Non-respondents ({len(non)}) - policy: {pol}", font=ARIAL_B)
        for s in non:
            r += 1
            w.put(r, 3, s["usn"], font=ARIAL)
            w.put(r, 4, s["name"], font=ARIAL)


# =========================================================================== sheet 6
def co_attainment_sheet(w: Writer, d: ReportData):
    ws = w.ws
    res = d.results
    cos = d.cos
    summary = {c["code"]: c for c in res["cos"]}
    weights = res["course"]["weights"]
    avail = {c["code"]: summary[c["code"]]["components_available"] for c in cos}
    cie_cos = [c for c in cos if avail[c["code"]]["cie"] and weights["cie"] > 0]
    see_cos = [c for c in cos if avail[c["code"]]["see"] and weights["see"] > 0]
    ces_cos = [c for c in cos if avail[c["code"]]["ces"] and weights["ces"] > 0]

    for col, text in ((1, "Sl.No."), (2, "USN"), (3, "STUDENT NAME")):
        w.put(3, col, text, font=CAMBRIA, border=BOX, align=Alignment(horizontal="center", vertical="center"))
        for rr in (4, 5):
            ws.cell(row=rr, column=col).border = BOX
        w.merge(3, col, 5, col)
    ws.column_dimensions["B"].width = 19.9
    ws.column_dimensions["C"].width = 28.1

    col = 5
    blocks = {}

    def block(key, title, co_list, title_row=2, hundred=False):
        nonlocal col
        if not co_list:
            return
        start = col
        w.put(title_row, start, title, font=ARIAL, border=BOX if title_row == 3 else None)
        if len(co_list) > 1:
            w.merge(title_row, start, title_row, start + len(co_list) - 1)
        for j, c in enumerate(co_list):
            w.put(4, start + j, c["code"], font=ARIAL_B, border=BOX, align=CENTER)
            if hundred:
                w.put(5, start + j, 100, font=ARIAL_B, border=BOX, align=CENTER)
        blocks[key] = {c["code"]: start + j for j, c in enumerate(co_list)}
        col = start + len(co_list) + 1

    block("cie100", "CIE 100", cie_cos, hundred=True)
    block("cie_w", f"CIE {weights['cie']:g}", cie_cos)
    block("see100", "SEE 100", see_cos)
    block("see_w", f"SEE {weights['see']:g}", see_cos)
    block("ces_w", f"CES {weights['ces']:g}%", ces_cos, title_row=3)
    col += 1
    att_start = col
    w.put(3, att_start, "CO ATTAINMENT", font=ARIAL, border=BOX)
    w.merge(3, att_start, 3, att_start + 2 * len(cos) - 1)
    score_col, yn_col = {}, {}
    for j, c in enumerate(cos):
        sc, yn = att_start + 2 * j, att_start + 2 * j + 1
        score_col[c["code"]], yn_col[c["code"]] = sc, yn
        w.put(4, sc, c["code"], font=ARIAL_B, border=BOX, align=CENTER)
        w.put(4, yn, f"TARGET = {summary[c['code']]['threshold']:g}", font=ARIAL_B, border=BOX, align=CENTER)

    first = 6
    rows = res["students"]
    r = first
    for i, srow in enumerate(rows, 1):
        w.put(r, 1, i, font=TNR, border=BOX, align=Alignment(horizontal="center", vertical="bottom"))
        w.put(r, 2, srow["usn"], font=TNR, border=BOX, align=Alignment(horizontal="center", vertical="bottom"))
        w.put(r, 3, srow["name"], font=TNR, border=BOX)
        for c in cos:
            code = c["code"]
            cr = srow["cos"][code]
            comps = cr["components"]
            parts = []
            for key100, keyw, comp, wt in (("cie100", "cie_w", "cie", weights["cie"]), ("see100", "see_w", "see", weights["see"])):
                if code not in blocks.get(key100, {}):
                    continue
                pct = comps[comp]["percent"]
                c100, cw = blocks[key100][code], blocks[keyw][code]
                if pct is None:
                    w.put(r, c100, {"missing": "MISSING", "excluded": "EXCL"}.get(comps[comp]["state"]), font=ARIAL,
                          border=BOX, align=CENTER, comment=comps[comp]["detail"][:300] or None)
                    w.put(r, cw, None, font=ARIAL, border=BOX, align=CENTER)
                else:
                    w.put(r, c100, pct, font=ARIAL, border=BOX, align=CENTER, fmt="0.00")
                    w.put(r, cw, pct * wt / 100, formula=f"={L(c100)}{r}*{wt / 100:g}", font=ARIAL, border=BOX, align=CENTER, fmt="0.00")
                    parts.append(f"{L(cw)}{r}")
            if code in blocks.get("ces_w", {}):
                cc = blocks["ces_w"][code]
                v = comps["ces"]["weighted"]
                if v is None:
                    w.put(r, cc, {"missing": "MISSING", "excluded": "EXCL"}.get(comps["ces"]["state"]), font=ARIAL,
                          border=BOX, align=CENTER, comment=comps["ces"]["detail"][:300] or None)
                else:
                    w.put(r, cc, v, font=ARIAL, border=BOX, align=CENTER, fmt="0.00")
                    parts.append(f"{L(cc)}{r}")
            sc, yn = score_col[code], yn_col[code]
            score = cr["score"]
            thr = summary[code]["threshold"]
            simple = score is not None and abs(sum(
                (comps[k]["weighted"] or 0) for k in ("cie", "see", "ces")) - score) < 0.011
            if score is None:
                w.put(r, sc, "INCOMPLETE", font=ARIAL, border=BOX, align=CENTER, comment="; ".join(cr["issues"])[:500] or None)
                w.put(r, yn, "N/A", font=ARIAL, border=BOX, align=CENTER)
            elif simple and parts:
                w.put(r, sc, score, formula=f"=SUM({','.join(reversed(parts))})", font=ARIAL, border=BOX, align=CENTER, fmt="0.00")
                w.put(r, yn, "YES" if cr["attained"] else "NO", formula=f'=IF({L(sc)}{r}<{thr:g},"NO","YES")',
                      font=ARIAL, border=BOX, align=CENTER)
            else:
                w.put(r, sc, score, font=ARIAL, border=BOX, align=CENTER, fmt="0.00",
                      comment="Weights renormalised for this student/CO by the configured policy; engine value shown.")
                w.put(r, yn, "YES" if cr["attained"] else "NO", formula=f'=IF({L(sc)}{r}<{thr:g},"NO","YES")',
                      font=ARIAL, border=BOX, align=CENTER)
        r += 1
    last = r - 1
    label_col = att_start - 2
    avg_r, cnt_r, att_r = last + 1, last + 3, last + 5
    den_r, tgt_r, met_r = last + 6, last + 7, last + 8
    for rr, text in ((avg_r, "AVERAGE"), (cnt_r, "No. of Students Attained"), (att_r, "Attainment"),
                     (den_r, "Denominator (students)"), (tgt_r, "Target % of students"), (met_r, "Target met")):
        w.put(rr, label_col, text, font=TNR_12, fill=YELLOW, border=BOX)
    for c in cos:
        code = c["code"]
        s = summary[code]
        sc, yn = score_col[code], yn_col[code]
        w.put(avg_r, sc, s["average_score"], formula=f"=AVERAGE({L(sc)}{first}:{L(sc)}{last})" if rows else None,
              font=TNR_12, fill=YELLOW, border=BOX, align=CENTER, fmt="0.00")
        w.put(cnt_r, yn, s["attained"], formula=f'=COUNTIF({L(yn)}{first}:{L(yn)}{last},"YES")' if rows else None,
              font=TNR_12, fill=YELLOW, border=BOX, align=CENTER)
        w.put(den_r, yn, s["denominator"], font=TNR_12, fill=YELLOW, border=BOX, align=CENTER,
              comment=f"Denominator policy: {d.params['denominator_policy']}; {s['incomplete']} incomplete")
        pct = s["attainment_percent"]
        w.put(att_r, yn, None if pct is None else pct / 100,
              formula=f"={L(yn)}{cnt_r}/{L(yn)}{den_r}" if s["denominator"] else None,
              font=TNR_12, fill=YELLOW, border=BOX, align=CENTER, fmt="0.00%")
        tp = s["target_percent"]
        w.put(tgt_r, yn, None if tp is None else tp / 100, font=TNR_12, fill=YELLOW, border=BOX, align=CENTER, fmt="0%")
        w.put(met_r, yn, {True: "YES", False: "NO", None: "-"}[s["target_met"]], font=TNR_12, fill=YELLOW, border=BOX, align=CENTER)


# =========================================================================== entry
def build_workbook(d: ReportData) -> tuple[bytes, dict]:
    wb = Workbook()
    builders = [course_details, student_list, cie_sheet, see_sheet, ces_sheet, co_attainment_sheet]
    preview = {"sheets": []}
    for i, (name, fn) in enumerate(zip(SHEETS, builders)):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = name
        w = Writer(ws)
        fn(w, d)
        preview["sheets"].append({"name": name, **w.preview()})
    wb.calculation.fullCalcOnLoad = True
    wb.properties.title = f"{d.course_code} CO Attainment"
    wb.properties.creator = "CO-PO Attainment Portal"
    if d.is_demo:
        wb.properties.description = "DEMONSTRATION OUTPUT - rules not approved"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), preview
