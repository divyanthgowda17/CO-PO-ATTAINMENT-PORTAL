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
from openpyxl.worksheet.properties import PageSetupProperties

from app.services.reports.charts import attained_vs_target, score_bands, stacked_components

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
OVER = PatternFill("solid", fgColor="F8CBAD")
YELLOW = PatternFill("solid", fgColor="FFFF00")
CENTER = Alignment(horizontal="center")
CENTER_V = Alignment(horizontal="center", vertical="center", wrap_text=True)


RULE_TEXT = {
    "pooled_marks": "All marks mapped to a CO, divided by the CO's maximum",
    "mean_of_assessment_percent": "Mean of each assessment's CO percentage",
    "eligible_enrolled": "All eligible students", "complete_only": "Eligible students with complete data",
    "baseline": "Course achievable matrix", "adjusted": "Adjusted achievable matrix",
}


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
    is_provisional: bool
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
                row.append(round(v, 2) if isinstance(v, float) else
                           v.strftime("%d-%m-%Y %H:%M") if isinstance(v, datetime) else v)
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
    if d.is_provisional:
        w.put(6, 1, "PROVISIONAL - calculated with rules that have not been approved "
                    f"({d.config_label}, status: {d.config_status}). Not a final attainment record.", font=RED_B)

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
        ("CIE aggregation", RULE_TEXT.get(p["cie"]["aggregation"], p["cie"]["aggregation"])),
        ("Percentage is out of", RULE_TEXT.get(p["denominator_policy"], p["denominator_policy"])),
        ("Target used", RULE_TEXT.get(p["target_basis"], p["target_basis"])),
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
        label = "PO Attainment" + ("*" if po.get("is_provisional", True) else "")
        w.put(r, 3, label, font=RED_B if po.get("is_provisional", True) else ARIAL_B, border=BOX)
        vals = {x["code"]: x["value"] for x in po.get("pos", [])}
        for j, p_ in enumerate(d.pos):
            w.put(r, 4 + j, vals.get(p_["code"]), font=ARIAL_B, border=BOX, align=CENTER, fmt="0.00")
        if d.mappings and po.get("is_provisional"):
            r += 1
            w.put(r, 3, "* Provisional: the PO calculation method has not been approved.", font=ARIAL)
        if not d.mappings:
            r += 1
            w.put(r, 3, "CO-PO levels have not been entered for this course, so PO attainment is not calculated.", font=ARIAL)

    # Graphs sit beside the outcomes; their data is a small table to the right of them.
    dc = 27  # column AA
    w.put(7, dc, "Graph data", font=ARIAL_B)
    for j, t in enumerate(("Course outcome", "Attained", "Target")):
        w.put(8, dc + j, t, font=ARIAL_B, border=BOX, align=CENTER)
    for i, co in enumerate(d.cos):
        sm = summary.get(co["code"], {})
        rr, src = 9 + i, first + i
        adjusted = str(sm.get("target_basis", "")) == "adjusted"
        tp = sm.get("target_percent")
        w.put(rr, dc, co["code"], font=ARIAL, border=BOX, align=CENTER)
        w.put(rr, dc + 1, w.values.get((src, 13)), formula=f"=M{src}", font=ARIAL, border=BOX, align=CENTER, fmt="0%")
        w.put(rr, dc + 2, None if tp is None else tp / 100, formula=None if tp is None else f"={'L' if adjusted else 'H'}{src}",
              font=ARIAL, border=BOX, align=CENTER, fmt="0%")
    ws.add_chart(attained_vs_target(ws, "CO attainment against target", 8, len(d.cos), dc, dc + 1, dc + 2), "P8")
    done = [(x["code"], x["value"]) for x in po.get("pos", []) if x.get("value") is not None]
    if done:
        top_po = 9 + len(d.cos) + 2
        for j, t in enumerate(("Programme outcome", "PO attainment")):
            w.put(top_po, dc + j, t, font=ARIAL_B, border=BOX, align=CENTER)
        for i, (code, v) in enumerate(done, 1):
            w.put(top_po + i, dc, code, font=ARIAL, border=BOX, align=CENTER)
            w.put(top_po + i, dc + 1, v / 100 if po.get("co_value") == "attainment_percent" else v, font=ARIAL, border=BOX,
                  align=CENTER, fmt="0%" if po.get("co_value") == "attainment_percent" else "0.00")
        if po.get("co_value") == "attainment_percent":
            ws.add_chart(attained_vs_target(ws, "PO attainment", top_po, len(done), dc, dc + 1), "P27")
    ws.column_dimensions[L(dc)].width = 20
    ws.column_dimensions[L(dc + 1)].width = 15

    for c_, width in (("C", 16), ("D", 14), ("G", 16), ("H", 22), ("K", 16), ("L", 22), ("M", 22)):
        ws.column_dimensions[c_].width = width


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

    def share_of(q, co_id):
        if q.get("co_shares"):
            return q["co_shares"].get(co_id, 0.0)
        return 1 / len(q["co_ids"]) if split else 1.0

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
    # co -> [(column, max, assessment)]; subtotals show the marks as awarded, scaling is applied in CO ATTAINMENT
    co_subtotal_cells: dict[int, list[tuple[int, float, dict]]] = {c["id"]: [] for c in cos}
    used = [a for a in d.cie if a["include"]]
    for a in used:
        qs = a["questions"]
        start = col
        rule = [f"best {a['best_of']} of {a['group']}"] if a.get("group") else []
        if a.get("scale", 1) != 1:
            rule.append(f"x {a['scale']:.4g}")
        w.put(1, start, a["name"].upper() + (f" ({', '.join(rule)})" if rule else "")
              + ("" if a["status"] == "submitted" else " (DRAFT - not used)"),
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
                    share = share_of(q, c["id"])
                    terms.append((qcol[q["id"]], share))
                    mx += q["max_marks"] * share
            w.put(4, col, c["code"], font=ARIAL_B, border=BOX, align=CENTER)
            w.put(6, col, mx, formula="=" + "+".join(f"{L(cc)}6" + ("" if sh == 1 else f"*{sh:.10g}") for cc, sh in terms),
                  font=ARIAL_B, fill=GREY, border=BOX, align=CENTER, fmt="0.##")
            co_subtotal_cells[c["id"]].append((col, mx, a))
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
                above = m is not None and m > q["max_marks"] + 1e-9
                w.put(r, qcol[q["id"]], m, font=ARIAL, border=BOX, align=CENTER, fill=OVER if above else None,
                      comment=f"Higher than the question maximum of {q['max_marks']:g}. Please check." if above else None)
                total += m or 0
            w.put(r, total_col, total, formula=f"=SUM({L(start)}{r}:{L(total_col - 1)}{r})", font=ARIAL, border=BOX, align=CENTER)
            for c in a_cos:
                terms = [(qcol[q["id"]], share_of(q, c["id"]), a["marks"].get((q["id"], s["id"])))
                         for q in qs if c["id"] in q["co_ids"]]
                val = sum((m or 0) * sh for _, sh, m in terms)
                w.put(r, co_col[c["id"]], val,
                      formula="=" + "+".join(f"{L(cc)}{r}" + ("" if sh == 1 else f"*{sh:.10g}") for cc, sh, _ in terms),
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
        cells = co_subtotal_cells[c["id"]]
        term = lambda cc, row, a: f"{L(cc)}{row}" + ("" if a.get("scale", 1) == 1 else f"*{a['scale']:.10g}")
        grouped = any(a.get("group") for _, _, a in cells)
        mx = c.get("cie_max_marks") or next((x["cie_max_marks"] for x in d.results["cos"] if x["code"] == c["code"]), None) or 0
        summed = sum(m * a.get("scale", 1) for _, m, a in cells)
        plain = not grouped and abs(summed - mx) < 1e-6
        w.put(5, ac, c["code"], font=ARIAL, border=BOX, fill=PatternFill("solid", fgColor="FFFFFF"))
        w.put(5, pc, c["code"], font=ARIAL, border=BOX)
        w.put(6, ac, mx, formula="=" + "+".join(term(cc, 6, a) for cc, _, a in cells) if plain else None,
              font=ARIAL_B, border=BOX, align=CENTER, fmt="0.##",
              comment="Declared CIE maximum for this CO" if c.get("cie_max_marks") else None)
        w.put(6, pc, 100, font=ARIAL_B, border=BOX, align=CENTER)
        for s in students:
            r = row_of[s["id"]]
            counted = engine_rows.get(s["id"], {}).get("cie_counted")
            used_cells = [(cc, a) for cc, _, a in cells if a["status"] == "submitted" and (counted is None or a["id"] in counted)]
            obtained = sum((w.values.get((r, cc)) or 0) * a.get("scale", 1) for cc, a in used_cells)
            w.put(r, ac, obtained, formula="=" + ("+".join(term(cc, r, a) for cc, a in used_cells) or "0"),
                  font=ARIAL, border=BOX, align=CENTER, fmt="0.##")
            er = engine_rows.get(s["id"], {}).get("cos", {}).get(c["code"])
            comp = (er or {}).get("components", {}).get("cie", {})
            pct = comp.get("percent")
            ratio = obtained / mx * 100 if mx else None
            capped = ratio is not None and ratio > 100 and pct == 100
            formula_ok = (p["aggregation"] == "pooled_marks" and comp.get("state") == "value" and ratio is not None
                          and (capped or abs(ratio - (pct or 0)) < 0.01))
            if formula_ok:
                f = f"({L(ac)}{r}/{L(ac)}$6)*100"
                w.put(r, pc, pct, formula=f"=MIN(100,{f})" if capped else f"={f}", font=ARIAL, border=BOX, align=CENTER, fmt="0.00")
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

    for c in yn_col.values():
        ws.column_dimensions[L(c)].width = 13
    ws.column_dimensions[L(att_start - 2)].width = 25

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
                w.put(r, yn, "YES" if cr["attained"] else "NO", formula=f'=IF(ROUND({L(sc)}{r},6)<{thr:g},"NO","YES")',
                      font=ARIAL, border=BOX, align=CENTER)
            else:
                w.put(r, sc, score, font=ARIAL, border=BOX, align=CENTER, fmt="0.00",
                      comment="Weights renormalised for this student/CO by the configured policy; engine value shown.")
                w.put(r, yn, "YES" if cr["attained"] else "NO", formula=f'=IF(ROUND({L(sc)}{r},6)<{thr:g},"NO","YES")',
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
    if rows:
        _attainment_graphs(w, d, cos, summary, blocks, score_col, yn_col, first, last, att_r, tgt_r,
                           att_start + 2 * len(cos) + 2)


def _attainment_graphs(w: Writer, d: ReportData, cos, summary, blocks, score_col, yn_col, first, last, att_r, tgt_r, col):
    """Summary tables to the right of the attainment block, with the graphs drawn from them."""
    ws, res = w.ws, d.results
    cell = dict(font=ARIAL, border=BOX, align=CENTER)
    head = dict(font=ARIAL_B, border=BOX, align=CENTER, fill=GREY)
    w.put(2, col, "CO SUMMARY", font=ARIAL_B)
    parts = [(k, lab) for k, lab in (("cie_w", "CIE"), ("see_w", "SEE"), ("ces_w", "CES")) if k in blocks]
    for j, t in enumerate(["CO", "Attained", "Target"] + [lab for _, lab in parts]):
        w.put(3, col + j, t, **head)
    for i, c in enumerate(cos):
        r, code = 4 + i, c["code"]
        s, yn = summary[code], L(yn_col[code])
        pct, tgt = s["attainment_percent"], s["target_percent"]
        w.put(r, col, code, **cell)
        w.put(r, col + 1, None if pct is None else pct / 100, formula=f"={yn}{att_r}", fmt="0.0%", **cell)
        w.put(r, col + 2, None if tgt is None else tgt / 100, formula=None if tgt is None else f"={yn}{tgt_r}", fmt="0%", **cell)
        for j, (k, _) in enumerate(parts):
            src = blocks[k].get(code)
            vals = [w.values.get((x, src)) for x in range(first, last + 1)] if src else []
            vals = [v for v in vals if isinstance(v, (int, float))]
            w.put(r, col + 3 + j, sum(vals) / len(vals) if vals else 0,
                  formula=f"=AVERAGE({L(src)}{first}:{L(src)}{last})" if vals else None, fmt="0.0", **cell)
    n = len(cos)
    band_row = 4 + n + 2
    w.put(band_row - 1, col, "STUDENTS BY CO SCORE", font=ARIAL_B)
    w.put(band_row, col, "Score", **head)
    for j, c in enumerate(cos):
        w.put(band_row, col + 1 + j, c["code"], **head)
    bands = [("Below 40", 0, 40), ("40-49", 40, 50), ("50-59", 50, 60), ("60-69", 60, 70), ("70-79", 70, 80), ("80-89", 80, 90),
             ("90-100", 90, 1000)]
    eps = 5e-7  # a score of exactly 60 may be held as 59.9999999999 in Excel
    for i, (label, lo, hi) in enumerate(bands, 1):
        w.put(band_row + i, col, label, **cell)
        for j, c in enumerate(cos):
            sc = score_col[c["code"]]
            n_in = sum(1 for x in range(first, last + 1)
                       if isinstance(w.values.get((x, sc)), (int, float)) and lo - eps <= w.values[(x, sc)] < hi - eps)
            rng = f"{L(sc)}{first}:{L(sc)}{last}"
            w.put(band_row + i, col + 1 + j, n_in, formula=f'=COUNTIFS({rng},">={lo - eps:.7f}",{rng},"<{hi - eps:.7f}")', **cell)
    ws.column_dimensions[L(col)].width = 12
    left = L(col + max(4 + len(parts), n + 2))
    right = L(col + max(4 + len(parts), n + 2) + 10)
    ws.add_chart(attained_vs_target(ws, "Students attaining each CO against target", 3, n, col, col + 1, col + 2), f"{left}2")
    ws.add_chart(stacked_components(ws, "Where the CO score comes from", 3, n, col, col + 3, len(parts)), f"{right}2")
    ws.add_chart(score_bands(ws, "Distribution of student CO scores", band_row, len(bands), col, col + 1, n, width=34.5), f"{left}20")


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
        ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", ws.PAPERSIZE_A3
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        ws.freeze_panes = {"2. Student List": "A4", "3. CIE": "D7", "4. SEE": "D5", "5. CES": "E2", "6. CO Attainment": "D6"}.get(name)
        preview["sheets"].append({"name": name, **w.preview()})
    wb.calculation.fullCalcOnLoad = True
    wb.properties.title = f"{d.course_code} CO Attainment"
    wb.properties.creator = "CO-PO Attainment Portal"
    if d.is_provisional:
        wb.properties.description = "PROVISIONAL - rules not approved"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), preview
