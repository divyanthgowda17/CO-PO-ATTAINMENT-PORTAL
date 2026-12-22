"""Rules used by the department's workbooks: best-of tests, scaling, CO shares, declared maxima; report graphs."""
import io

import openpyxl

from app.services.engine.co_engine import (
    AssessmentInput, CalculationInput, CoInput, QuestionInput, StudentInput, calculate, deserialize_input, serialize_input,
)
from app.services.engine.params import CalculationParams
from tests.helpers import full_course

CIE_ONLY = {"weights": {"cie": 100, "see": 0, "ces": 0}, "cie": {"missing_mark_policy": "count_as_zero"}}


def cie(papers, cos=None, n=1, **params):
    inp = CalculationInput("theory", cos or [CoInput(1, "CO1", 50, .5)],
                           [StudentInput(i, f"U{i}", f"S{i}") for i in range(1, n + 1)], papers)
    p = CalculationParams.model_validate({**CIE_ONLY, **params})
    return calculate(inp, p), inp


def test_paper(i, mark, mx=50, **kw):
    marks = {} if mark is None else {(i, 1): mark}
    return AssessmentInput(i, f"CIE {i}", [QuestionInput(i, "1", mx, [1])], marks=marks, scale=.5, group="CIE", best_of=2,
                           attendance={1: "absent"} if mark is None else {}, **kw)


test_paper.__test__ = False


def percent(res, co="CO1"):
    return res["students"][0]["cos"][co]["components"]["cie"]["percent"]


def test_best_two_of_three_in_any_order():
    # 2 > 1 > 3 is the case the department's IF formula gets wrong: it averages CIE 2 with an unwritten CIE 3.
    for marks, counted in (((30, 40, None), [1, 2]), ((40, 30, 20), [1, 2]), ((20, 30, 40), [2, 3]), ((40, 10, 30), [1, 3])):
        res, _ = cie([test_paper(i, m) for i, m in enumerate(marks, 1)])
        best = sorted((m or 0 for m in marks), reverse=True)[:2]
        assert res["students"][0]["cie_counted"] == counted
        assert percent(res) == sum(best)


def test_ties_keep_the_earlier_test_and_exempt_does_not_compete():
    res, _ = cie([test_paper(1, 25), test_paper(2, 25), test_paper(3, 25)])
    assert res["students"][0]["cie_counted"] == [1, 2]
    papers = [test_paper(1, 50), test_paper(2, 20), test_paper(3, 40)]
    papers[0].attendance[1] = "exempt"
    res, _ = cie(papers)
    assert res["students"][0]["cie_counted"] == [2, 3] and percent(res) == 60


def test_fixed_co_shares_and_declared_maximum():
    cos = [CoInput(1, "CO1", 50, .5, cie_max_marks=20), CoInput(2, "CO2", 50, .5)]
    quiz = AssessmentInput(1, "Quiz", [QuestionInput(1, "Total", 10, [1, 2], {1: .6, 2: .4})], marks={(1, 1): 10})
    res, inp = cie([quiz], cos)
    assert percent(res, "CO1") == 30 and percent(res, "CO2") == 100   # 6/20 declared, 4/4 derived
    again = deserialize_input(serialize_input(inp))
    assert again.fingerprint() == inp.fingerprint() and again.cie[0].questions[0].co_shares == {1: .6, 2: .4}


def test_marks_above_maximum_are_capped_and_reported():
    quiz = AssessmentInput(1, "Quiz", [QuestionInput(1, "1", 10, [1])], marks={(1, 1): 12})
    res, _ = cie([quiz])
    assert percent(res) == 100
    assert any("counted as 100%" in w for w in res["warnings"]) and any("higher than the question's maximum" in w for w in res["warnings"])


def test_snapshots_without_the_new_settings_are_unchanged():
    _, inp = cie([AssessmentInput(1, "T", [QuestionInput(1, "1", 10, [1])], marks={(1, 1): 5})])
    d = serialize_input(inp)
    assert "cie_max_marks" not in d["cos"][0] and "scale" not in d["cie"][0] and "co_shares" not in d["cie"][0]["questions"][0]


def test_api_stores_grouping_and_shares_and_rejects_bad_shares(client, world):
    h, off, cos = world["h"]["faculty"], world["offering"], world["cos"]
    a = client.post(f"/api/offerings/{off.id}/assessments", headers=h, json={
        "name": "CIE 1", "max_marks": 50, "scale_factor": .5, "best_of_group": "CIE tests", "best_of_count": 2}).json()
    assert (a["scale_factor"], a["best_of_group"], a["best_of_count"]) == (.5, "CIE tests", 2)
    url, ids = f"/api/assessments/{a['id']}/questions", [cos[0].id, cos[1].id]
    q = {"label": "1", "max_marks": 50, "co_ids": ids}
    assert client.put(url, headers=h, json={"questions": [{**q, "co_shares": [.6, .6]}]}).status_code == 422
    r = client.put(url, headers=h, json={"questions": [{**q, "co_shares": [.6, .4]}]}).json()
    assert r["questions"][0]["co_shares"] == [.6, .4]
    # saving an existing paper again keeps the question and updates its links
    again = client.put(url, headers=h, json={"questions": [{**q, "co_ids": ids + [cos[2].id], "co_shares": [.5, .3, .2]}]})
    assert again.status_code == 200, again.text
    assert again.json()["questions"][0]["id"] == r["questions"][0]["id"] and again.json()["questions"][0]["co_shares"] == [.5, .3, .2]
    plain = client.put(url, headers=h, json={"questions": [{**q, "co_ids": ids[:1]}]}).json()
    assert plain["questions"][0]["co_ids"] == ids[:1] and plain["questions"][0]["co_shares"] is None


def test_report_has_graphs_and_survives_survey_timestamps(client, world):
    from datetime import datetime
    from app.models import CesResponse
    h, off, db = world["h"]["faculty"], world["offering"], world["db"]
    full_course(client, world)
    for x in db.query(CesResponse):
        x.responded_at = datetime(2026, 2, 5, 8, 58)
    db.commit()
    run = client.post(f"/api/offerings/{off.id}/calculate", headers=h).json()
    rep = client.post(f"/api/runs/{run['id']}/report", headers=h)
    assert rep.status_code == 200, rep.text
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"/api/reports/{rep.json()['id']}/download", headers=h).content))
    assert len(wb["1. Course Details"]._charts) == 2      # CO and PO attainment
    assert len(wb["6. CO Attainment"]._charts) == 3


def test_same_code_different_title_is_allowed(client, world):
    h, c = world["h"]["admin"], world["course"]
    body = {"code": c.code, "course_type": "theory", "department_id": c.department_id, "program_id": c.program_id}
    assert client.post("/api/courses", headers=h, json={**body, "title": "Test Course II"}).status_code == 201
    assert client.post("/api/courses", headers=h, json={**body, "title": c.title}).status_code == 409


def test_survey_can_be_saved_again(client, world):
    h, off, cos = world["h"]["faculty"], world["offering"], world["cos"]
    body = {"scale_min": 1, "scale_max": 3, "items": [{"number": 1, "text": "Question one", "co_ids": [cos[0].id]}]}
    url = f"/api/offerings/{off.id}/ces"
    assert client.put(url, json=body, headers=h).status_code == 200
    body["items"][0]["co_ids"].append(cos[1].id)
    r = client.put(url, json=body, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["items"][0]["co_ids"] == [cos[0].id, cos[1].id]
