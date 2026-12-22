"""Compares the portal's calculation with the results published in the department's workbooks.

    python -m app.college.verify <folder with the workbooks> [--json out.json]

Two questions are answered separately, because they fail for different reasons:

1. *Same inputs, same answer?*  The CIE %, SEE % and CES % printed in the workbook's final
   sheet are given to the engine. Weights, thresholds, YES/NO and counts must match.
2. *Same answer from the recorded marks?*  The engine starts from the raw marks. A
   difference here means the workbook's own CIE/CES steps differ from its recorded marks.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.college.workbooks import COS, CourseData, read_all
from app.services.engine.co_engine import (
    AssessmentInput, CalculationInput, CesInput, CoInput, QuestionInput, SeeCoEntry, StudentInput, calculate,
)
from app.services.engine.params import CalculationParams

METHOD_NAME = "RVCE MCA CO attainment method"


def college_params() -> CalculationParams:
    """The rules every supplied workbook applies: 60/30/10, pooled CO marks, blank = not attempted = 0,
    no survey answer = 0, denominator = students who appeared. The workbooks contain no PO calculation, so the
    PO method stays unapproved until the college confirms it."""
    return CalculationParams.model_validate({
        "weights": {"cie": 60, "see": 30, "ces": 10},
        "cie": {"aggregation": "pooled_marks", "multi_co_policy": "full_to_each", "absent_policy": "count_as_zero",
                "missing_mark_policy": "count_as_zero", "cap_at_100": True},
        "see": {"absent_policy": "count_as_zero"},
        "ces": {"normalization": "divide_by_max", "non_respondent_policy": "count_as_zero"},
        "denominator_policy": "eligible_enrolled",
        "po": {"method": "weighted_average", "co_value": "attainment_percent", "method_approved": False},
    })


CO_ID = {co: i + 1 for i, co in enumerate(COS)}


def raw_input(c: CourseData) -> CalculationInput:
    sid = {u: i + 1 for i, (u, _) in enumerate(c.students)}
    qid = 0
    papers = []
    for k, p in enumerate(c.papers, 1):
        qs, marks = [], {}
        for it in p.items:
            qid += 1
            single = len(it.shares) == 1
            qs.append(QuestionInput(qid, it.label, it.max_marks, [CO_ID[x] for x in it.shares],
                                    None if single else {CO_ID[x]: v for x, v in it.shares.items()}))
            for u, m in p.marks.items():
                if u in sid and it.label in m:
                    marks[(qid, sid[u])] = m[it.label]
        papers.append(AssessmentInput(k, p.name, qs, include=p.counted, marks=marks, scale=p.scale, group=p.group, best_of=p.best_of,
                                      attendance={sid[u]: "absent" for u in sid if u not in p.marks}))
    return CalculationInput(
        course_type=c.course_type,
        cos=[CoInput(CO_ID[x["code"]], x["code"], x["threshold"], x["target"], x.get("adjusted"), x["cie_max"]) for x in c.cos],
        students=[StudentInput(sid[u], u, n, c.eligibility.get(u, "eligible")) for u, n in c.students], cie=papers,
        see_co={(sid[u], CO_ID[co]): SeeCoEntry(v.get(co), "present" if co in v else "absent")
                for u in sid for v in [c.see.get(u, {})] for co in COS},
        ces=CesInput(1, 3, {i: [i] for i in CO_ID.values()},
                     {(CO_ID[co], sid[u]): v[co] for u, v in c.ces.items() if u in sid for co in COS if co in v}))


def published_input(c: CourseData) -> CalculationInput:
    """The final sheet's own component percentages, fed in as if they were the data."""
    inp = raw_input(c)
    sid = {s.usn: s.id for s in inp.students}
    rows = c.published.rows
    has_cie = [co for co in COS if any(r[co]["cie"] is not None for r in rows.values())]
    inp.cie = [AssessmentInput(1, "CIE % as published", [QuestionInput(CO_ID[co], co, 100, [CO_ID[co]]) for co in has_cie],
                               marks={(CO_ID[co], sid[u]): r[co]["cie"] for u, r in rows.items() for co in has_cie})]
    for co in inp.cos:
        co.cie_max_marks = None
    inp.see_co = {(sid[u], CO_ID[co]): SeeCoEntry(r[co]["see"] or 0) for u, r in rows.items() for co in COS}
    inp.ces = CesInput(0, 100, {i: [i] for i in CO_ID.values()},
                       {(CO_ID[co], sid[u]): r[co]["ces"] or 0 for u, r in rows.items() for co in COS})
    return inp


def compare(c: CourseData) -> dict:
    params = college_params()
    as_is = params.model_copy(deep=True)
    as_is.cie.cap_at_100 = False  # the workbooks do not cap
    same = calculate(published_input(c), as_is)
    raw = calculate(raw_input(c), params)
    out = {"key": c.key, "code": c.code, "title": c.title, "batch": c.batch, "source": c.source,
           "students": len(c.students), "published_denominator": c.published.denominator, "cos": [], "warnings": raw["warnings"]}
    pick = lambda res: {r["usn"]: r["cos"] for r in res["students"]}
    s_rows, r_rows = pick(same), pick(raw)
    for i, co in enumerate(COS):
        a, b = same["cos"][i], raw["cos"][i]
        diff = {"cie": [], "see": [], "ces": [], "flag_same_inputs": [], "flag_raw": [], "score_same_inputs": []}
        for u, r in c.published.rows.items():
            if u not in r_rows:
                continue
            p, rr, sr = r[co], r_rows[u][co], s_rows[u][co]
            for k in ("cie", "see", "ces"):
                mine, theirs = rr["components"][k]["percent"], p[k]
                if abs((mine or 0) - (theirs or 0)) > 0.75:   # sheets round CES to 67 / 66.7
                    diff[k].append((u, theirs, mine))
            if sr["score"] is not None and p["score"] is not None and abs(sr["score"] - p["score"]) > 0.06:
                diff["score_same_inputs"].append((u, p["score"], sr["score"]))
            if bool(sr["attained"]) != p["attained"]:
                diff["flag_same_inputs"].append(u)
            if bool(rr["attained"]) != p["attained"]:
                diff["flag_raw"].append(u)
        out["cos"].append({
            "co": co, "threshold": b["threshold"], "published_attained": c.published.attained[co],
            "published_percent": round(c.published.percent[co], 2),
            "same_inputs_attained": a["attained"], "same_inputs_percent": round(a["attained"] / c.published.denominator * 100, 2),
            "portal_attained": b["attained"], "portal_percent": b["attainment_percent"], "portal_denominator": b["denominator"],
            "diff": diff})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path, nargs="+")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--examples", type=int, default=0, help="also list this many differing students per CO")
    a = ap.parse_args()
    results = [compare(c) for f in a.folder for c in read_all(f)]
    for r in results:
        print(f"\n{r['code']} {r['title']} ({r['batch']} batch) - {r['students']} students, workbook denominator {r['published_denominator']}")
        print("  CO   workbook        same inputs     from raw marks  | students whose value differs: CIE SEE CES  score  YES/NO")
        for x in r["cos"]:
            d = x["diff"]
            print(f"  {x['co']}  {x['published_attained']:3d} {x['published_percent']:6.2f}%   {x['same_inputs_attained']:3d} {x['same_inputs_percent']:6.2f}%"
                  f"   {x['portal_attained']:3d} {x['portal_percent']:6.2f}%  | {len(d['cie']):3d} {len(d['see']):3d} {len(d['ces']):3d}"
                  f"  {len(d['score_same_inputs']):3d}  {len(d['flag_same_inputs']):3d}/{len(d['flag_raw']):3d}")
            for k in ("cie", "ces", "score_same_inputs"):
                for u, theirs, mine in d[k][:a.examples]:
                    print(f"        {k}: {u} workbook {theirs} portal {mine}")
        for w in r["warnings"]:
            print("  !", w)
    if a.json:
        a.json.write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
