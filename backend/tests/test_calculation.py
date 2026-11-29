from fastapi.testclient import TestClient
from app.main import app, calculate, TARGETS, STUDENTS

client = TestClient(app)

def test_health():
    assert client.get("/api/health").status_code == 200

def test_calculation_has_four_cos():
    data = client.post("/api/calculate").json()
    assert set(data["summary"].keys()) == {"CO1","CO2","CO3","CO4"}

def test_target_validation():
    response = client.put("/api/targets", json={
        "student_score_threshold": 50,
        "cohort_targets": {"CO1": 50, "CO2": 50, "CO3": 50, "CO4": 101}
    })
    assert response.status_code == 400

def test_export_has_six_sheets():
    from app.main import make_workbook
    import openpyxl
    wb = openpyxl.load_workbook(make_workbook())
    assert wb.sheetnames == [
        "1. Course Details","2. Student List","3. CIE","4. SEE","5. CES","6. CO Attainment"
    ]
