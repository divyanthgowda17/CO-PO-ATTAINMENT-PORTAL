"""Unit tests for the pure CO and PO attainment engines."""
import pytest
from pydantic import ValidationError

from app.services.engine.co_engine import (
    AssessmentInput, CalculationInput, CesInput, CoInput, QuestionInput, SeeCoEntry, StudentInput, calculate,
    deserialize_input, serialize_input,
)
from app.services.engine.params import CalculationParams, ComponentWeights
from app.services.engine.po_engine import MappingInput, PoInput, calculate_po


def P(**kw) -> CalculationParams:
    base = CalculationParams().model_dump()
    for k, v in kw.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k] = {**base[k], **v}
        else:
            base[k] = v
    return CalculationParams.model_validate(base)


# ------------------------------------------------------------------ sample workbook reproduction
def sample_row_input():
    """One de-identified row from the sample workbook's formulas: CIE CO1 28/58, CO2 33/42, CO3 10/20;
    SEE 0.80/0.87/0.78/0.63; CES response 3 on a 1-3 scale for all four items; CO4 has no CIE questions."""
    cos = [CoInput(1, "CO1", 50, 0.5), CoInput(2, "CO2", 50, 0.5), CoInput(3, "CO3", 50, 0.5), CoInput(4, "CO4", 35, 0.35)]
    st = [StudentInput(1, "1TS24MC001", "Test Student")]
    qs = [QuestionInput(10, "co1", 58, [1]), QuestionInput(11, "co2", 42, [2]), QuestionInput(12, "co3", 20, [3])]
    cie = [AssessmentInput(1, "All CIE (pooled)", qs, marks={(10, 1): 28, (11, 1): 33, (12, 1): 10})]
    see = {(1, 1): SeeCoEntry(80), (1, 2): SeeCoEntry(87), (1, 3): SeeCoEntry(78), (1, 4): SeeCoEntry(63)}
    ces = CesInput(1, 3, {101: [1], 102: [2], 103: [3], 104: [4]}, {(i, 1): 3 for i in (101, 102, 103, 104)})
    return CalculationInput("theory", cos, st, cie, see_co=see, ces=ces)


def test_reproduces_sample_workbook_row():
    res = calculate(sample_row_input(), CalculationParams())
    row = res["students"][0]["cos"]
    # Sample sheet "6. CO Attainment" columns: E=48.2758..., F6=78.571..., G6=50; W..Z = 10
    assert row["CO1"]["components"]["cie"]["percent"] == pytest.approx(48.28, abs=0.01)
    assert row["CO2"]["components"]["cie"]["percent"] == pytest.approx(78.57, abs=0.01)
    assert row["CO1"]["components"]["ces"]["weighted"] == 10.0
    # AC6 = SUM(W6,R6,I6) = 10 + 24 + 28.97
    assert row["CO1"]["score"] == pytest.approx(62.97, abs=0.01)
    assert row["CO1"]["attained"] is True
    # CO4: no CIE -> SEE*0.3 + CES = 18.9 + 10 = 28.9 < 35 -> "NO" (AI6/AJ6)
    assert row["CO4"]["components"]["cie"]["state"] == "unavailable"
    assert row["CO4"]["score"] == pytest.approx(28.9, abs=0.01)
    assert row["CO4"]["attained"] is False
    co4 = next(c for c in res["cos"] if c["code"] == "CO4")
    assert co4["max_points"] == 40 and co4["threshold"] == 35


def test_unavailable_component_renormalize():
    res = calculate(sample_row_input(), P(unavailable_component_policy="renormalize"))
    # (18.9 + 10) / 40 * 100
    assert res["students"][0]["cos"]["CO4"]["score"] == pytest.approx(72.25, abs=0.01)


# ------------------------------------------------------------------ CIE policies
def cie_input(attendance=None, marks=None, include=True, status="submitted", see=True):
    cos = [CoInput(1, "CO1", 50, 0.5), CoInput(2, "CO2", 50, 0.5)]
    st = [StudentInput(1, "U1", "A"), StudentInput(2, "U2", "B")]
    q = [QuestionInput(1, "1", 10, [1]), QuestionInput(2, "2", 10, [1, 2])]
    t1 = AssessmentInput(1, "T1", q, include=include, status=status, attendance=attendance or {},
                         marks=marks if marks is not None else {(1, 1): 8, (2, 1): 6, (1, 2): 4, (2, 2): 2})
    t2 = AssessmentInput(2, "T2", [QuestionInput(3, "1", 20, [1])], marks={(3, 1): 10, (3, 2): 20})
    see_co = {(s, c): SeeCoEntry(50) for s in (1, 2) for c in (1, 2)} if see else {}
    return CalculationInput("theory", cos, st, [t1, t2], see_co=see_co)


def cie_pct(res, sidx, co):
    return res["students"][sidx]["cos"][co]["components"]["cie"]["percent"]


def test_pooled_marks_and_full_to_each():
    res = calculate(cie_input(), P(weights={"cie": 70, "see": 30, "ces": 0}))
    # CO1 student 1: (8 + 6 + 10) / (10 + 10 + 20) = 60%
    assert cie_pct(res, 0, "CO1") == 60.0
    # CO2 student 1: only Q2 (6/10) under full_to_each
    assert cie_pct(res, 0, "CO2") == 60.0


def test_split_equally_and_mean_of_assessments():
    res = calculate(cie_input(), P(weights={"cie": 70, "see": 30, "ces": 0},
                                   cie={"multi_co_policy": "split_equally", "aggregation": "mean_of_assessment_percent"}))
    # T1 CO1: (8 + 3)/(10 + 5) = 73.33 ; T2: 50 -> mean 61.67
    assert cie_pct(res, 0, "CO1") == pytest.approx(61.67, abs=0.01)


def test_absent_policies():
    inp = cie_input(attendance={1: "absent"})
    w = {"cie": 70, "see": 30, "ces": 0}
    zero = calculate(inp, P(weights=w, cie={"absent_policy": "count_as_zero"}))
    assert cie_pct(zero, 0, "CO1") == pytest.approx(10 / 40 * 100)
    excl = calculate(inp, P(weights=w, cie={"absent_policy": "exclude_assessment"}))
    assert cie_pct(excl, 0, "CO1") == 50.0  # only T2: 10/20
    # CO2 is only assessed in T1: excluded -> component excluded for that student, weights renormalised
    co2 = excl["students"][0]["cos"]["CO2"]
    assert co2["components"]["cie"]["state"] == "excluded"
    assert co2["score"] == 50.0  # SEE 50% rescaled to the full scale


def test_exempt_is_never_zero():
    res = calculate(cie_input(attendance={1: "exempt"}), P(weights={"cie": 70, "see": 30, "ces": 0}))
    assert cie_pct(res, 0, "CO1") == 50.0


def test_missing_mark_makes_student_incomplete_not_zero():
    marks = {(1, 1): 8, (1, 2): 4, (2, 2): 2}  # student 1 has no mark for Q2
    res = calculate(cie_input(marks=marks), P(weights={"cie": 70, "see": 30, "ces": 0}))
    row = res["students"][0]["cos"]["CO1"]
    assert row["score"] is None and row["status"] == "incomplete"
    assert "missing" in row["issues"][0].lower()
    co1 = next(c for c in res["cos"] if c["code"] == "CO1")
    assert co1["incomplete"] == 1
    zero = calculate(cie_input(marks=marks), P(weights={"cie": 70, "see": 30, "ces": 0}, cie={"missing_mark_policy": "count_as_zero"}))
    assert zero["students"][0]["cos"]["CO1"]["score"] is not None


def test_draft_and_excluded_assessments_ignored():
    res = calculate(cie_input(status="draft"), P(weights={"cie": 70, "see": 30, "ces": 0}))
    assert cie_pct(res, 0, "CO1") == 50.0  # only T2
    assert any("Draft" in w for w in res["warnings"])
    res2 = calculate(cie_input(status="draft"), P(weights={"cie": 70, "see": 30, "ces": 0}, cie={"include_draft_assessments": True}))
    assert cie_pct(res2, 0, "CO1") == 60.0


# ------------------------------------------------------------------ SEE / CES
def test_see_absent_and_missing():
    inp = cie_input()
    inp.see_co[(1, 1)] = SeeCoEntry(None, "absent")
    del inp.see_co[(2, 1)]
    res = calculate(inp, P(weights={"cie": 70, "see": 30, "ces": 0}))
    assert res["students"][0]["cos"]["CO1"]["components"]["see"]["percent"] == 0.0
    assert res["students"][1]["cos"]["CO1"]["status"] == "incomplete"
    res2 = calculate(inp, P(weights={"cie": 70, "see": 30, "ces": 0}, see={"absent_policy": "incomplete"}))
    assert res2["students"][0]["cos"]["CO1"]["status"] == "incomplete"


def ces_input():
    inp = cie_input()
    inp.ces = CesInput(1, 5, {1: [1], 2: [1], 3: [2]}, {(1, 1): 5, (2, 1): 3, (3, 1): 4})  # student 2 did not respond
    return inp


def test_ces_normalization_and_non_respondents():
    res = calculate(ces_input(), P(weights={"cie": 60, "see": 30, "ces": 10}))
    assert res["students"][0]["cos"]["CO1"]["components"]["ces"]["percent"] == 80.0  # mean 4 / 5
    assert res["students"][1]["cos"]["CO1"]["status"] == "incomplete"  # default policy
    mm = calculate(ces_input(), P(ces={"normalization": "min_max"}))
    assert mm["students"][0]["cos"]["CO1"]["components"]["ces"]["percent"] == 75.0  # (4-1)/(5-1)
    zero = calculate(ces_input(), P(ces={"non_respondent_policy": "count_as_zero"}))
    assert zero["students"][1]["cos"]["CO1"]["components"]["ces"]["percent"] == 0.0
    ren = calculate(ces_input(), P(ces={"non_respondent_policy": "renormalize"}))
    r = ren["students"][1]["cos"]["CO1"]
    assert r["components"]["ces"]["state"] == "excluded"
    cie, see = r["components"]["cie"]["percent"], r["components"]["see"]["percent"]
    assert r["score"] == pytest.approx((cie * 60 + see * 30) / 90, abs=0.01)


# ------------------------------------------------------------------ cohort & targets
def test_denominator_and_eligibility():
    inp = cie_input()
    del inp.see_co[(2, 1)]  # student 2 incomplete for CO1
    inp.students.append(StudentInput(3, "U3", "C", eligibility="nssr"))
    elig = calculate(inp, P(weights={"cie": 70, "see": 30, "ces": 0}))
    co1 = next(c for c in elig["cos"] if c["code"] == "CO1")
    assert co1["cohort_size"] == 2 and co1["denominator"] == 2
    assert elig["course"]["excluded_students"][0]["eligibility"] == "nssr"
    comp = calculate(inp, P(weights={"cie": 70, "see": 30, "ces": 0}, denominator_policy="complete_only"))
    assert next(c for c in comp["cos"] if c["code"] == "CO1")["denominator"] == 1


def test_targets_and_levels():
    inp = cie_input()
    inp.cos[0].adjusted_target_fraction = 0.9
    res = calculate(inp, P(weights={"cie": 70, "see": 30, "ces": 0}, target_basis="adjusted",
                           attainment_levels=[{"level": 1, "min_percent": 40}, {"level": 2, "min_percent": 60}, {"level": 3, "min_percent": 70}]))
    co1, co2 = res["cos"]
    assert co1["target_percent"] == 90.0 and co1["target_basis"] == "adjusted"
    assert "adjusted target not set" in co2["target_basis"]
    assert co1["attainment_level"] in (1, 2, 3, None)


def test_weights_validation_and_course_type_override():
    with pytest.raises(ValidationError):
        ComponentWeights(cie=60, see=30, ces=20)
    p = P(weights_by_course_type={"lab": {"cie": 100, "see": 0, "ces": 0}})
    inp = cie_input()
    inp.course_type = "lab"
    res = calculate(inp, p)
    assert res["course"]["weights"] == {"cie": 100, "see": 0, "ces": 0}
    assert res["students"][0]["cos"]["CO1"]["score"] == 60.0


def test_reproducible_snapshot_round_trip():
    inp = ces_input()
    inp.cie[0].attendance = {2: "absent"}
    snap = serialize_input(inp)
    again = deserialize_input(snap)
    assert again.fingerprint() == inp.fingerprint()
    assert calculate(again, CalculationParams()) == calculate(inp, CalculationParams())


# ------------------------------------------------------------------ PO
def test_po_weighted_average_and_warnings():
    co_summary = [{"co_id": 1, "code": "CO1", "attainment_percent": 80.0, "attainment_level": 3},
                  {"co_id": 2, "code": "CO2", "attainment_percent": 50.0, "attainment_level": 1},
                  {"co_id": 3, "code": "CO3", "attainment_percent": None, "attainment_level": None}]
    pos = [PoInput(1, "PO1", "a"), PoInput(2, "PO2", "b"), PoInput(3, "PO3", "c")]
    maps = [MappingInput(1, 1, 3), MappingInput(2, 1, 1), MappingInput(3, 2, 2), MappingInput(2, 2, 5)]
    out = calculate_po(co_summary, pos, maps, CalculationParams(), config_approved=False)
    po1 = out["pos"][0]
    assert po1["value"] == pytest.approx((3 * 80 + 1 * 50) / 4)
    assert out["is_provisional"] is True and "Provisional" in out["label"]
    assert out["pos"][1]["status"] == "no_data"
    assert out["pos"][2]["status"] == "not_mapped"
    assert any("not an allowed level" in w for w in out["warnings"])
    assert any("CO3 has no attainment" in w for w in out["warnings"])


def test_po_approval_and_level_mode():
    co = [{"co_id": 1, "code": "CO1", "attainment_percent": 80.0, "attainment_level": 3}]
    p = P(po={"method_approved": True})
    assert calculate_po(co, [PoInput(1, "PO1", "a")], [MappingInput(1, 1, 2)], p, config_approved=True)["is_provisional"] is False
    assert calculate_po(co, [PoInput(1, "PO1", "a")], [MappingInput(1, 1, 2)], p, config_approved=False)["is_provisional"] is True
    lvl = calculate_po(co, [PoInput(1, "PO1", "a")], [MappingInput(1, 1, 2)], P(po={"co_value": "attainment_level"}), False)
    assert lvl["pos"] == [] and "no attainment levels" in lvl["warnings"][0]
    off = calculate_po(co, [PoInput(1, "PO1", "a")], [], P(po={"method": "none"}), False)
    assert off["pos"] == []
