"""End-to-end calculation, configuration versioning, Excel report, dashboard and audit."""
import io

import openpyxl
from sqlalchemy import select

from app.models import AuditLog
from tests.helpers import full_course


def test_calculation_requires_minimum_data(client, world):
    h, eoff = world["h"]["faculty"], world["elective_offering"]
    r = client.post(f"/api/offerings/{eoff.id}/calculate", headers=h)
    assert r.status_code == 422 and any("Course outcomes" in e for e in r.json()["detail"]["errors"])


def test_end_to_end_calculation_report_and_audit(client, world):
    h, off = world["h"]["faculty"], world["offering"]
    full_course(client, world)
    rd = client.get(f"/api/offerings/{off.id}/readiness", headers=h).json()
    assert rd["can_calculate"]
    run = client.post(f"/api/offerings/{off.id}/calculate", headers=h)
    assert run.status_code == 200, run.text
    run = run.json()
    assert run["is_provisional"] is True and run["config_status"] == "draft"
    res = run["results"]
    assert [c["code"] for c in res["cos"]] == ["CO1", "CO2", "CO3", "CO4"]
    # The student without a CES response is incomplete (default policy) and counted in the denominator.
    co1 = res["cos"][0]
    assert co1["incomplete"] == 1 and co1["denominator"] == 6
    assert co1["explanation"] and res["po"]["is_provisional"]
    assert client.post(f"/api/runs/{run['id']}/verify", headers=h).json()["reproducible"] is True

    rep = client.post(f"/api/runs/{run['id']}/report", headers=h).json()
    assert [s["name"] for s in rep["preview"]["sheets"]] == [
        "1. Course Details", "2. Student List", "3. CIE", "4. SEE", "5. CES", "6. CO Attainment"]
    dl = client.get(f"/api/reports/{rep['id']}/download", headers=h)
    assert dl.status_code == 200 and "attachment" in dl.headers["content-disposition"]
    wb = openpyxl.load_workbook(io.BytesIO(dl.content))
    assert wb.sheetnames == ["1. Course Details", "2. Student List", "3. CIE", "4. SEE", "5. CES", "6. CO Attainment"]
    cd = wb["1. Course Details"]
    assert cd["A4"].value == "Course Code: TST101" and cd["C8"].value == "Course Outcomes"
    assert "PROVISIONAL" in cd["A6"].value
    assert "C8:M8" in {str(m) for m in cd.merged_cells.ranges}
    sl = wb["2. Student List"]
    assert sl["B4"].value == world["students"][0].usn and sl["A1"].font.name == "Cambria"
    att = wb["6. CO Attainment"]
    assert att["A3"].value == "Sl.No." and att["E2"].value == "CIE 100"
    formulas = [c.value for row in att.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=IF(")]
    assert formulas, "CO attainment YES/NO formulas expected"
    assert any(isinstance(c.value, str) and c.value.startswith("=COUNTIF(") for row in att.iter_rows() for c in row)
    incomplete = [c.value for row in att.iter_rows() for c in row if c.value == "INCOMPLETE"]
    assert incomplete  # never silently zero
    assert client.get(f"/api/reports/{rep['id']}/download", headers=world["h"]["faculty2"]).status_code == 403

    actions = {a.action for a in world["db"].scalars(select(AuditLog))}
    for expected in ("assessment.created", "assessment.questions_configured", "marks.saved", "assessment.submitted",
                     "calculation.executed", "report.generated", "report.downloaded", "import.committed"):
        assert expected in actions, expected


def test_config_versioning_and_approval(client, world):
    ha, hf, off = world["h"]["admin"], world["h"]["faculty"], world["offering"]
    full_course(client, world)
    d = client.get("/api/configs/defaults", headers=hf).json()["params"]
    assert d["weights"] == {"cie": 60.0, "see": 30.0, "ces": 10.0}
    bad = dict(d, weights={"cie": 50, "see": 30, "ces": 10})
    assert client.post("/api/configs", json={"name": "Dept rules", "params": bad}, headers=ha).status_code == 422
    assert client.post("/api/configs", json={"name": "Dept rules", "params": d}, headers=hf).status_code == 403
    c1 = client.post("/api/configs", json={"name": "Dept rules", "params": dict(d, ces={**d["ces"], "non_respondent_policy": "renormalize"})},
                     headers=ha).json()
    assert c1["version"] == 1 and c1["status"] == "draft"
    client.patch(f"/api/offerings/{off.id}", json={"calculation_config_id": c1["id"]}, headers=ha)
    run = client.post(f"/api/offerings/{off.id}/calculate", headers=hf).json()
    assert run["config_label"] == "Dept rules v1" and run["results"]["cos"][0]["incomplete"] == 0
    # used configs are immutable: must create a new version
    assert client.put(f"/api/configs/{c1['id']}", json={"name": "Dept rules", "params": d}, headers=ha).status_code == 409
    c2 = client.post("/api/configs", json={"name": "Dept rules", "params": dict(d, po={**d["po"], "method_approved": True})},
                     headers=ha).json()
    assert c2["version"] == 2
    client.post(f"/api/configs/{c2['id']}/approve", headers=ha)
    client.patch(f"/api/offerings/{off.id}", json={"calculation_config_id": c2["id"]}, headers=ha)
    run2 = client.post(f"/api/offerings/{off.id}/calculate", headers=hf).json()
    assert run2["is_provisional"] is False and run2["results"]["po"]["is_provisional"] is False
    # first run still reproduces with its own stored config
    assert client.post(f"/api/runs/{run['id']}/verify", headers=hf).json()["reproducible"] is True
    acts = [a.action for a in world["db"].scalars(select(AuditLog).where(AuditLog.action.like("config.%")))]
    assert "config.created" in acts and "config.approved" in acts


def test_dashboard_reflects_database(client, world):
    h = world["h"]
    empty = client.get("/api/dashboard", headers=h["admin"]).json()
    assert empty["stats"]["calculated_courses"] == 0 and empty["stats"]["average_co_attainment"] is None
    full_course(client, world)
    client.post(f"/api/offerings/{world['offering'].id}/calculate", headers=h["faculty"])
    d = client.get("/api/dashboard", headers=h["coord"]).json()
    assert d["stats"]["courses"] == 2 and d["stats"]["students"] == 6
    assert d["stats"]["calculated_courses"] == 1 and d["is_provisional"] is True
    assert len(d["co_chart"]) == 4 and d["po_chart"]
    assert d["courses"][0]["label"] == "TST101-A (2024-25)"  # unique across years
    assert any(i["course_code"] == "TSTE01" for i in d["incomplete"])
    assert client.get("/api/dashboard", headers=h["coord_other"]).json()["stats"]["courses"] == 0
    assert client.get("/api/audit", headers=h["faculty"]).status_code == 403
    assert client.get("/api/audit", headers=h["admin"]).json()["total"] > 0
