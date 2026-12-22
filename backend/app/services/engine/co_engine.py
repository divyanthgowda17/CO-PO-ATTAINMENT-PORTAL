"""CO attainment engine.

Pure functions over plain data. No database, no HTTP. Given the same inputs and
parameters it always produces the same output, and the output explains itself.

Component percentages are on a 0..100 scale. A student's CO score is the weighted
combination of the component percentages, on a 0..100 scale (or 0..sum-of-available-
weights under the sample's no_renormalize policy).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field

from app.services.engine.params import CalculationParams

ENGINE_VERSION = "1.1.0"
COMPONENTS = ("cie", "see", "ces")


# --------------------------------------------------------------------------- inputs
@dataclass
class CoInput:
    id: int
    code: str
    student_threshold: float | None = None
    target_fraction: float | None = None
    adjusted_target_fraction: float | None = None
    # Declared CIE maximum for this CO. None = derive it from the papers.
    cie_max_marks: float | None = None


@dataclass
class StudentInput:
    id: int
    usn: str
    name: str
    eligibility: str = "eligible"


@dataclass
class QuestionInput:
    id: int
    label: str
    max_marks: float
    co_ids: list[int]
    # Fixed division of the marks between COs, {co_id: fraction}. None = multi_co_policy decides.
    co_shares: dict[int, float] | None = None

    def share(self, co_id: int, policy: str) -> float:
        if self.co_shares:
            return self.co_shares.get(co_id, 0.0)
        return 1.0 if policy == "full_to_each" else 1.0 / len(self.co_ids)


@dataclass
class AssessmentInput:
    """A CIE assessment (or a question-wise SEE paper)."""
    id: int
    name: str
    questions: list[QuestionInput]
    include: bool = True
    status: str = "submitted"
    attendance: dict[int, str] = field(default_factory=dict)  # student_id -> present/absent/exempt
    marks: dict[tuple[int, int], float | None] = field(default_factory=dict)  # (question_id, student_id)
    scale: float = 1.0               # marks and maxima are multiplied by this ("50 reduced to 25")
    group: str | None = None         # assessments sharing a group compete for the best `best_of` places
    best_of: int | None = None


@dataclass
class SeeCoEntry:
    percent: float | None
    status: str = "present"  # present / absent / exempt


@dataclass
class CesInput:
    scale_min: float
    scale_max: float
    item_cos: dict[int, list[int]]  # item_id -> co_ids
    responses: dict[tuple[int, int], float | None]  # (item_id, student_id) -> value


@dataclass
class CalculationInput:
    course_type: str
    cos: list[CoInput]
    students: list[StudentInput]
    cie: list[AssessmentInput]
    see_mode: str = "co_wise"  # co_wise / question_wise
    see_co: dict[tuple[int, int], SeeCoEntry] = field(default_factory=dict)  # (student_id, co_id)
    see_assessments: list[AssessmentInput] = field(default_factory=list)
    ces: CesInput | None = None

    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(serialize_input(self), sort_keys=True).encode()).hexdigest()


def serialize_input(inp: CalculationInput) -> dict:
    """JSON-safe snapshot of the input (tuple keys become 'a:b' strings)."""
    def tk(d):
        return {f"{k[0]}:{k[1]}": (asdict(v) if hasattr(v, "__dataclass_fields__") else v) for k, v in d.items()}

    # Optional settings are written only when used, so snapshots (and fingerprints) of runs made
    # before they existed stay identical.
    def ser_question(q: QuestionInput):
        d = {"id": q.id, "label": q.label, "max_marks": q.max_marks, "co_ids": q.co_ids}
        if q.co_shares:
            d["co_shares"] = {str(k): v for k, v in q.co_shares.items()}
        return d

    def ser_assessment(a: AssessmentInput):
        d = {"id": a.id, "name": a.name, "include": a.include, "status": a.status,
             "questions": [ser_question(q) for q in a.questions],
             "attendance": {str(k): v for k, v in a.attendance.items()}, "marks": tk(a.marks)}
        if a.scale != 1.0:
            d["scale"] = a.scale
        if a.group:
            d["group"], d["best_of"] = a.group, a.best_of
        return d

    def ser_co(c: CoInput):
        d = asdict(c)
        if d["cie_max_marks"] is None:
            del d["cie_max_marks"]
        return d

    return {
        "course_type": inp.course_type,
        "cos": [ser_co(c) for c in inp.cos],
        "students": [asdict(s) for s in inp.students],
        "cie": [ser_assessment(a) for a in inp.cie],
        "see_mode": inp.see_mode,
        "see_co": tk(inp.see_co),
        "see_assessments": [ser_assessment(a) for a in inp.see_assessments],
        "ces": None if inp.ces is None else {
            "scale_min": inp.ces.scale_min, "scale_max": inp.ces.scale_max,
            "item_cos": {str(k): v for k, v in inp.ces.item_cos.items()},
            "responses": tk(inp.ces.responses)},
    }


def deserialize_input(d: dict) -> CalculationInput:
    def kt(m, conv=lambda v: v):
        return {tuple(int(x) for x in k.split(":")): conv(v) for k, v in m.items()}

    def des_question(q):
        q = dict(q)
        if q.get("co_shares"):
            q["co_shares"] = {int(k): v for k, v in q["co_shares"].items()}
        return QuestionInput(**q)

    def des_assessment(a):
        return AssessmentInput(
            id=a["id"], name=a["name"], include=a["include"], status=a["status"],
            questions=[des_question(q) for q in a["questions"]],
            attendance={int(k): v for k, v in a["attendance"].items()}, marks=kt(a["marks"]),
            scale=a.get("scale", 1.0), group=a.get("group"), best_of=a.get("best_of"))

    ces = d.get("ces")
    return CalculationInput(
        course_type=d["course_type"],
        cos=[CoInput(**c) for c in d["cos"]],
        students=[StudentInput(**s) for s in d["students"]],
        cie=[des_assessment(a) for a in d["cie"]],
        see_mode=d["see_mode"],
        see_co=kt(d["see_co"], lambda v: SeeCoEntry(**v)),
        see_assessments=[des_assessment(a) for a in d["see_assessments"]],
        ces=None if ces is None else CesInput(
            scale_min=ces["scale_min"], scale_max=ces["scale_max"],
            item_cos={int(k): v for k, v in ces["item_cos"].items()}, responses=kt(ces["responses"])),
    )


# --------------------------------------------------------------------------- component values
# A component value for one student and one CO is one of:
#   ("value", pct)       usable percentage 0..100
#   ("missing", reason)  data required but absent -> student incomplete for this CO
#   ("excluded", reason) legitimately not applicable for this student -> weights renormalised
VALUE, MISSING, EXCLUDED = "value", "missing", "excluded"


def pick_best(assessments: list[AssessmentInput], student_id: int) -> set[int]:
    """Ids of the assessments that count for this student once best-of groups are resolved.

    Within a group the student's highest totals count. Not sitting a test ranks below any
    mark, an exempt test does not compete, and equal totals keep the earlier test.
    """
    chosen = {a.id for a in assessments if not a.group or not a.best_of}
    groups: dict[str, list[AssessmentInput]] = {}
    for a in assessments:
        if a.group and a.best_of and a.attendance.get(student_id) != "exempt":
            groups.setdefault(a.group, []).append(a)
    for members in groups.values():
        def total(a: AssessmentInput) -> float:
            got = [a.marks.get((q.id, student_id)) for q in a.questions]
            if a.attendance.get(student_id) == "absent" or all(m is None for m in got):
                return -1.0
            return sum(m or 0 for m in got) * a.scale
        ranked = sorted(members, key=total, reverse=True)  # stable: ties keep paper order
        chosen.update(a.id for a in ranked[:members[0].best_of])
    return chosen


def _assessment_co_scores(assessments: list[AssessmentInput], cos: list[CoInput], students: list[StudentInput],
                          p: CalculationParams, component: str):
    """Returns (per_student[(sid, co_id)] -> (state, value, detail), course_max[co_id], counted[sid], warnings)."""
    cie = p.cie
    usable = [a for a in assessments if a.include and (a.status == "submitted" or cie.include_draft_assessments)]
    per_assessment_max: dict[int, dict[int, float]] = {}
    group_sizes: dict[str, int] = {}
    for a in usable:
        amax = {c.id: 0.0 for c in cos}
        for q in a.questions:
            for co_id in q.co_ids:
                if co_id in amax:
                    amax[co_id] += q.max_marks * q.share(co_id, cie.multi_co_policy) * a.scale
        per_assessment_max[a.id] = amax
        if a.group and a.best_of:
            group_sizes[a.group] = group_sizes.get(a.group, 0) + 1
    # The course maximum of a best-of group is its average paper times the number that count.
    course_max = {c.id: 0.0 for c in cos}
    for a in usable:
        f = min(1.0, a.best_of / group_sizes[a.group]) if a.group and a.best_of else 1.0
        for k, v in per_assessment_max[a.id].items():
            course_max[k] += v * f
    declared = {c.id: c.cie_max_marks for c in cos
                if component == "cie" and c.cie_max_marks and course_max[c.id] > 0 and cie.aggregation == "pooled_marks"}
    course_max.update(declared)

    out = {}
    counted: dict[int, list[int]] = {}
    warnings: list[str] = []
    capped = {c.id: 0 for c in cos}
    for s in students:
        chosen = pick_best(usable, s.id) if group_sizes else {a.id for a in usable}
        if group_sizes:
            counted[s.id] = [a.id for a in usable if a.id in chosen]
        for c in cos:
            if course_max[c.id] == 0:
                continue  # component unavailable for this CO (handled by caller)
            num = den = 0.0
            pcts: list[float] = []
            missing: list[str] = []
            used: list[str] = []
            left_out = False
            for a in usable:
                amax = per_assessment_max[a.id][c.id]
                if amax == 0 or a.id not in chosen:
                    continue
                att = a.attendance.get(s.id, "present")
                if att == "exempt" or (att == "absent" and cie.absent_policy == "exclude_assessment"):
                    left_out = True
                    continue
                num_a = 0.0
                if att == "absent":
                    used.append(f"{a.name}: absent (counted as 0/{amax:g})")
                else:
                    blank = []
                    for q in a.questions:
                        if c.id not in q.co_ids:
                            continue
                        m = a.marks.get((q.id, s.id))
                        if m is None:
                            if cie.missing_mark_policy == "count_as_zero":
                                m = 0.0
                            else:
                                blank.append(q.label)
                                continue
                        num_a += m * q.share(c.id, cie.multi_co_policy) * a.scale
                    if blank:
                        missing.append(f"{a.name} Q{', Q'.join(blank)}")
                        continue
                    used.append(f"{a.name}: {num_a:g}/{amax:g}")
                num += num_a
                den += amax
                pcts.append(num_a / amax * 100)
            key = (s.id, c.id)
            if missing:
                out[key] = (MISSING, None, f"{component.upper()} marks missing: " + "; ".join(missing))
            elif den == 0:
                out[key] = (EXCLUDED, None, f"No applicable {component.upper()} assessment (exempt/absent)")
            else:
                if c.id in declared and not left_out:
                    den = declared[c.id]
                val = num / den * 100 if cie.aggregation == "pooled_marks" else sum(pcts) / len(pcts)
                if val > 100 + 1e-9 and cie.cap_at_100:
                    capped[c.id] += 1
                    val = 100.0
                out[key] = (VALUE, val, "; ".join(used))
    for c in cos:
        if capped[c.id]:
            warnings.append(f"{c.code}: {capped[c.id]} student(s) scored above the CO's {component.upper()} maximum; counted as 100%.")
    ids = {s.id for s in students}
    for a in usable:
        qmax = {q.id: q.max_marks for q in a.questions}
        over = sum(1 for (qid, sid), m in a.marks.items() if m is not None and sid in ids and m > qmax.get(qid, m) + 1e-9)
        if over:
            warnings.append(f"{a.name}: {over} mark(s) are higher than the question's maximum. Check the entries.")
    return out, course_max, counted, warnings


def _see_co_wise(inp: CalculationInput, p: CalculationParams):
    available = {c.id: False for c in inp.cos}
    for (_, co_id) in inp.see_co:
        if co_id in available:
            available[co_id] = True
    out = {}
    for s in inp.students:
        for c in inp.cos:
            if not available[c.id]:
                continue
            e = inp.see_co.get((s.id, c.id))
            if e is None:
                out[(s.id, c.id)] = (MISSING, None, "SEE CO score not uploaded")
            elif e.status == "exempt":
                out[(s.id, c.id)] = (EXCLUDED, None, "SEE exempted")
            elif e.status == "absent":
                if p.see.absent_policy == "count_as_zero":
                    out[(s.id, c.id)] = (VALUE, 0.0, "SEE absent (counted as 0)")
                else:
                    out[(s.id, c.id)] = (MISSING, None, "SEE absent (policy: incomplete)")
            elif e.percent is None:
                out[(s.id, c.id)] = (MISSING, None, "SEE CO score blank")
            else:
                out[(s.id, c.id)] = (VALUE, float(e.percent), f"SEE {e.percent:g}%")
    return out, available


def _ces(inp: CalculationInput, p: CalculationParams):
    available = {c.id: False for c in inp.cos}
    out = {}
    ces = inp.ces
    if ces is None:
        return out, available
    co_items: dict[int, list[int]] = {c.id: [] for c in inp.cos}
    for item_id, co_ids in ces.item_cos.items():
        for co_id in co_ids:
            if co_id in co_items:
                co_items[co_id].append(item_id)
    for c in inp.cos:
        available[c.id] = bool(co_items[c.id])
    span = ces.scale_max - ces.scale_min
    for s in inp.students:
        for c in inp.cos:
            items = co_items[c.id]
            if not items:
                continue
            vals = [ces.responses.get((i, s.id)) for i in items]
            vals = [v for v in vals if v is not None]
            if not vals:
                pol = p.ces.non_respondent_policy
                if pol == "count_as_zero":
                    out[(s.id, c.id)] = (VALUE, 0.0, "No CES response (counted as 0)")
                elif pol == "renormalize":
                    out[(s.id, c.id)] = (EXCLUDED, None, "No CES response (weights renormalised)")
                else:
                    out[(s.id, c.id)] = (MISSING, None, "No CES response")
                continue
            mean = sum(vals) / len(vals)
            if p.ces.normalization == "divide_by_max":
                pct = mean / ces.scale_max * 100
            else:
                pct = (mean - ces.scale_min) / span * 100
            out[(s.id, c.id)] = (VALUE, max(0.0, min(100.0, pct)), f"CES mean {mean:.2f} on {ces.scale_min:g}-{ces.scale_max:g}")
    return out, available


# --------------------------------------------------------------------------- main entry
def calculate(inp: CalculationInput, p: CalculationParams) -> dict:
    r = p.rounding_decimals

    def rnd(x):
        return None if x is None else round(x, r)

    warnings: list[str] = []
    weights = p.weights_for(inp.course_type).as_dict()
    excluded = set(p.excluded_eligibility)
    cohort = [s for s in inp.students if s.eligibility not in excluded]
    excluded_students = [s for s in inp.students if s.eligibility in excluded]

    cie_vals, cie_max, cie_counted, cie_warnings = _assessment_co_scores(inp.cie, inp.cos, cohort, p, "cie")
    if inp.see_mode == "question_wise":
        see_vals, see_max, _, see_warnings = _assessment_co_scores(inp.see_assessments, inp.cos, cohort, p, "see")
        see_avail = {k: v > 0 for k, v in see_max.items()}
    else:
        see_vals, see_avail = _see_co_wise(inp, p)
        see_warnings = []
    ces_vals, ces_avail = _ces(inp, p)
    comp_vals = {"cie": cie_vals, "see": see_vals, "ces": ces_vals}
    availability = {c.id: {"cie": cie_max[c.id] > 0, "see": see_avail[c.id], "ces": ces_avail[c.id]} for c in inp.cos}

    unmapped_draft = [a.name for a in inp.cie if a.include and a.status != "submitted" and not p.cie.include_draft_assessments]
    if unmapped_draft:
        warnings.append("Draft (not submitted) CIE assessments were not used: " + ", ".join(unmapped_draft))
    for a in inp.cie:
        if a.include and any(not q.co_ids for q in a.questions):
            warnings.append(f"{a.name}: some questions have no CO mapping and were ignored.")

    warnings += cie_warnings + see_warnings

    co_meta = {}
    for c in inp.cos:
        av = availability[c.id]
        avail_w = sum(weights[k] for k in COMPONENTS if av[k] and weights[k] > 0)
        for k in COMPONENTS:
            if weights[k] > 0 and not av[k]:
                warnings.append(f"{c.code}: no {k.upper()} data mapped to this CO; "
                                f"policy '{p.unavailable_component_policy}' applied.")
        max_points = 100.0 if p.unavailable_component_policy == "renormalize" else avail_w
        threshold = c.student_threshold if c.student_threshold is not None else p.default_student_threshold
        if max_points and threshold > max_points + 1e-9:
            warnings.append(f"{c.code}: threshold {threshold:g} exceeds the maximum achievable score {max_points:g}.")
        co_meta[c.id] = {"available_weight": avail_w, "max_points": max_points, "threshold": threshold}

    students_out = []
    per_co_scores: dict[int, list[tuple[StudentInput, float | None, bool | None]]] = {c.id: [] for c in inp.cos}
    for s in cohort:
        row = {"student_id": s.id, "usn": s.usn, "name": s.name, "eligibility": s.eligibility, "cos": {}}
        if s.id in cie_counted:
            row["cie_counted"] = cie_counted[s.id]
        for c in inp.cos:
            meta = co_meta[c.id]
            comps = {}
            issues = []
            used_w = 0.0
            weighted = 0.0
            incomplete = False
            for k in COMPONENTS:
                if weights[k] <= 0 or not availability[c.id][k]:
                    comps[k] = {"state": "unavailable", "percent": None, "weighted": None, "detail": ""}
                    continue
                state, val, detail = comp_vals[k].get((s.id, c.id), (MISSING, None, f"No {k.upper()} data"))
                if state == VALUE:
                    used_w += weights[k]
                    weighted += weights[k] * val / 100
                    comps[k] = {"state": state, "percent": rnd(val), "weighted": rnd(weights[k] * val / 100), "detail": detail}
                else:
                    comps[k] = {"state": state, "percent": None, "weighted": None, "detail": detail}
                    if state == MISSING:
                        incomplete = True
                        issues.append(detail)
            if incomplete or used_w == 0:
                score = None
                attained = None
                if used_w == 0 and not incomplete:
                    issues.append("No usable component data")
            else:
                # weighted / used_w is the weighted mean %; scale to the CO's maximum points.
                # Without exclusions and with no_renormalize this equals the plain weighted sum
                # (sample workbook); exclusions for one student (exempt, CES renormalise) rescale.
                score = weighted / used_w * meta["max_points"]
                attained = score >= meta["threshold"] - 1e-9
            row["cos"][c.code] = {"components": comps, "score": rnd(score), "attained": attained,
                                  "status": "incomplete" if score is None else ("attained" if attained else "not_attained"),
                                  "issues": issues}
            per_co_scores[c.id].append((s, score, attained))
        students_out.append(row)

    best_groups: dict[str, tuple[int, list[str]]] = {}
    for a in inp.cie:
        if a.include and a.group and a.best_of:
            best_groups.setdefault(a.group, (a.best_of, []))[1].append(a.name)

    co_summary = []
    for c in inp.cos:
        meta = co_meta[c.id]
        scores = per_co_scores[c.id]
        complete = [(s, sc, at) for s, sc, at in scores if sc is not None]
        attained_n = sum(1 for _, _, at in complete if at)
        denom = len(scores) if p.denominator_policy == "eligible_enrolled" else len(complete)
        pct = attained_n / denom * 100 if denom else None
        basis = p.target_basis
        target = c.adjusted_target_fraction if basis == "adjusted" else c.target_fraction
        if basis == "adjusted" and target is None:
            target = c.target_fraction
            basis = "baseline (adjusted target not set)"
        if target is None:
            warnings.append(f"{c.code}: no cohort target set.")
        target_pct = target * 100 if target is not None else None
        level = None
        if pct is not None and p.attainment_levels:
            for lv in sorted(p.attainment_levels, key=lambda x: x.min_percent):
                if pct >= lv.min_percent:
                    level = lv.level
        comp_avgs = {}
        for k in COMPONENTS:
            vals = [comp_vals[k][(s.id, c.id)][1] for s in cohort
                    if (s.id, c.id) in comp_vals[k] and comp_vals[k][(s.id, c.id)][0] == VALUE]
            comp_avgs[k] = rnd(sum(vals) / len(vals)) if vals else None
        avg_score = sum(sc for _, sc, _ in complete) / len(complete) if complete else None
        aw = ", ".join(f"{k.upper()} {weights[k]:g}%" for k in COMPONENTS if availability[c.id][k] and weights[k] > 0)
        explanation = [
            f"Components used for {c.code}: {aw or 'none'}.",
            f"CO score = sum(weight x component %) / 100" + (
                f", rescaled to 100 because the CO is not assessed in every component."
                if p.unavailable_component_policy == "renormalize" and meta['available_weight'] < 100 else
                f" (maximum achievable {meta['max_points']:g})."),
            f"A student attains {c.code} when the CO score >= {meta['threshold']:g}.",
            f"{attained_n} of {denom} students attained {c.code}"
            + (f" ({len(scores) - len(complete)} incomplete counted as not attained)."
               if p.denominator_policy == "eligible_enrolled" and len(scores) != len(complete) else
               f" ({len(scores) - len(complete)} incomplete excluded from the denominator)."
               if len(scores) != len(complete) else "."),
        ]
        if target_pct is not None and pct is not None:
            explanation.append(f"Attainment {pct:.{r}f}% vs target {target_pct:g}% ({basis}): "
                               + ("target met." if pct >= target_pct - 1e-9 else "target not met."))
        if p.cie.aggregation == "pooled_marks" and cie_max[c.id]:
            explanation.append(f"CIE % = CO-mapped marks obtained / {cie_max[c.id]:g} "
                               f"({'declared CO maximum' if c.cie_max_marks else 'total CO-mapped maximum'}).")
            for g, (n, names) in best_groups.items():
                explanation.append(f"{g}: the best {n} of {', '.join(names)} count for each student.")
        co_summary.append({
            "co_id": c.id, "code": c.code, "threshold": meta["threshold"], "max_points": meta["max_points"],
            "components_available": availability[c.id], "cie_max_marks": rnd(cie_max[c.id]),
            "cohort_size": len(scores), "complete": len(complete), "incomplete": len(scores) - len(complete),
            "attained": attained_n, "denominator": denom, "attainment_percent": rnd(pct),
            "target_percent": rnd(target_pct), "target_basis": basis,
            "target_met": None if (pct is None or target_pct is None) else pct >= target_pct - 1e-9,
            "attainment_level": level, "average_score": rnd(avg_score), "component_averages": comp_avgs,
            "explanation": explanation,
        })

    valid = [x["attainment_percent"] for x in co_summary if x["attainment_percent"] is not None]
    course = {
        "average_attainment_percent": rnd(sum(valid) / len(valid)) if valid else None,
        "cos_met": sum(1 for x in co_summary if x["target_met"]),
        "cos_total": len(co_summary),
        "cohort_size": len(cohort),
        "excluded_students": [{"usn": s.usn, "name": s.name, "eligibility": s.eligibility} for s in excluded_students],
        "weights": weights,
    }
    return {"engine_version": ENGINE_VERSION, "students": students_out, "cos": co_summary,
            "course": course, "warnings": sorted(set(warnings), key=warnings.index)}
