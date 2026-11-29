from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Dict
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

app = FastAPI(title="CO-PO Attainment Portal API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

COURSE = {
    "code": "MCA262IA",
    "name": "DevOps Automation",
    "department": "Department of MCA",
    "semester": "III Semester",
    "batch": "2024 Batch",
    "faculty": "Demo Faculty",
    "weights": {"cie": 0.60, "see": 0.30, "ces": 0.10},
    "cos": [
        {"code": "CO1", "description": "Understand Docker basics, installation and work with containers."},
        {"code": "CO2", "description": "Use containers and move applications across environments with CI/CD."},
        {"code": "CO3", "description": "Use Docker automated builds and Kubernetes container images."},
        {"code": "CO4", "description": "Explore Kubernetes architecture, clusters and pods."},
    ],
}
TARGETS = {"student_score_threshold": 50.0, "cohort_targets": {"CO1": 50.0, "CO2": 50.0, "CO3": 50.0, "CO4": 35.0}}
# Synthetic demonstration data only. Each assessment value is a percentage out of 100.
STUDENTS = [
    {"usn":"DEMO001","name":"Student One","cie":{"CO1":78,"CO2":72,"CO3":66,"CO4":80},"see":{"CO1":80,"CO2":75,"CO3":70,"CO4":82},"ces":{"CO1":90,"CO2":80,"CO3":85,"CO4":90}},
    {"usn":"DEMO002","name":"Student Two","cie":{"CO1":42,"CO2":64,"CO3":55,"CO4":30},"see":{"CO1":45,"CO2":70,"CO3":62,"CO4":40},"ces":{"CO1":60,"CO2":80,"CO3":75,"CO4":70}},
    {"usn":"DEMO003","name":"Student Three","cie":{"CO1":88,"CO2":90,"CO3":78,"CO4":70},"see":{"CO1":85,"CO2":92,"CO3":80,"CO4":75},"ces":{"CO1":90,"CO2":95,"CO3":90,"CO4":80}},
    {"usn":"DEMO004","name":"Student Four","cie":{"CO1":55,"CO2":48,"CO3":62,"CO4":45},"see":{"CO1":58,"CO2":52,"CO3":65,"CO4":48},"ces":{"CO1":70,"CO2":65,"CO3":75,"CO4":60}},
    {"usn":"DEMO005","name":"Student Five","cie":{"CO1":30,"CO2":40,"CO3":35,"CO4":25},"see":{"CO1":35,"CO2":42,"CO3":38,"CO4":30},"ces":{"CO1":50,"CO2":55,"CO3":60,"CO4":50}},
    {"usn":"DEMO006","name":"Student Six","cie":{"CO1":72,"CO2":80,"CO3":84,"CO4":88},"see":{"CO1":75,"CO2":82,"CO3":86,"CO4":90},"ces":{"CO1":80,"CO2":90,"CO3":90,"CO4":95}},
    {"usn":"DEMO007","name":"Student Seven","cie":{"CO1":61,"CO2":58,"CO3":48,"CO4":52},"see":{"CO1":63,"CO2":60,"CO3":50,"CO4":55},"ces":{"CO1":75,"CO2":70,"CO3":65,"CO4":70}},
    {"usn":"DEMO008","name":"Student Eight","cie":{"CO1":90,"CO2":35,"CO3":70,"CO4":60},"see":{"CO1":92,"CO2":40,"CO3":75,"CO4":65},"ces":{"CO1":95,"CO2":50,"CO3":80,"CO4":70}},
]
LATEST_RESULTS = None

class TargetPayload(BaseModel):
    student_score_threshold: float = Field(ge=0, le=100)
    cohort_targets: Dict[str, float]

@app.get("/api/health")
def health():
    return {"status":"ok","service":"co-po-attainment-api"}

@app.get("/api/course")
def get_course():
    return {**COURSE, "targets": TARGETS, "student_count": len(STUDENTS)}

@app.get("/api/students")
def get_students():
    return [{"usn":s["usn"],"name":s["name"]} for s in STUDENTS]

@app.put("/api/targets")
def update_targets(payload: TargetPayload):
    known = {co["code"] for co in COURSE["cos"]}
    if set(payload.cohort_targets) != known:
        raise HTTPException(400, "Targets must be supplied for every configured CO exactly once.")
    for co, value in payload.cohort_targets.items():
        if not 0 <= value <= 100:
            raise HTTPException(400, f"{co} target must be between 0 and 100.")
    TARGETS["student_score_threshold"] = payload.student_score_threshold
    TARGETS["cohort_targets"] = payload.cohort_targets
    return {"message":"Targets saved","targets":TARGETS}

def calculate():
    global LATEST_RESULTS
    weights = COURSE["weights"]
    cos = [co["code"] for co in COURSE["cos"]]
    rows = []
    for student in STUDENTS:
        scores, attained = {}, {}
        for co in cos:
            score = (
                student["cie"][co] * weights["cie"] +
                student["see"][co] * weights["see"] +
                student["ces"][co] * weights["ces"]
            )
            scores[co] = round(score, 2)
            attained[co] = score >= TARGETS["student_score_threshold"]
        rows.append({"usn":student["usn"],"name":student["name"],"scores":scores,"attained":attained})
    summary = {}
    for co in cos:
        count = sum(1 for row in rows if row["attained"][co])
        actual = round(count / len(rows) * 100, 2) if rows else 0
        target = TARGETS["cohort_targets"][co]
        summary[co] = {
            "attained_students": count, "eligible_students": len(rows),
            "actual_percent": actual, "target_percent": target,
            "target_met": actual >= target,
            "gap_percentage_points": round(actual-target, 2)
        }
    LATEST_RESULTS = {"students":rows,"summary":summary,"threshold":TARGETS["student_score_threshold"],"weights":weights}
    return LATEST_RESULTS

@app.post("/api/calculate")
def run_calculation():
    return calculate()

@app.get("/api/results")
def results():
    return LATEST_RESULTS or calculate()

def make_workbook():
    result = LATEST_RESULTS or calculate()
    wb = Workbook()
    ws = wb.active
    ws.title = "1. Course Details"
    details = [
        ["RV College of Engineering - Demonstration Workbook"],
        [COURSE["department"]],
        [COURSE["semester"] + " " + COURSE["batch"]],
        ["Course Code", COURSE["code"], "Course", COURSE["name"]],
        ["Faculty Incharge", COURSE["faculty"]],
        [],
        ["Course Outcomes"],
    ]
    for co in COURSE["cos"]:
        details.append([co["code"], co["description"]])
    details += [[], ["CO", "Student score threshold", "Cohort target %", "Actual attainment %", "Target status"]]
    for co in COURSE["cos"]:
        c=co["code"]; r=result["summary"][c]
        details.append([c, TARGETS["student_score_threshold"], TARGETS["cohort_targets"][c], r["actual_percent"], "MET" if r["target_met"] else "NOT MET"])
    for row in details: ws.append(row)

    ws2=wb.create_sheet("2. Student List")
    ws2.append(["Sl.No.","USN","STUDENT NAME"])
    for i,s in enumerate(STUDENTS,1): ws2.append([i,s["usn"],s["name"]])

    ws3=wb.create_sheet("3. CIE"); ws3.append(["USN","STUDENT NAME"]+[co["code"] for co in COURSE["cos"]])
    for s in STUDENTS: ws3.append([s["usn"],s["name"]]+[s["cie"][co["code"]] for co in COURSE["cos"]])

    ws4=wb.create_sheet("4. SEE"); ws4.append(["USN","STUDENT NAME"]+[co["code"] for co in COURSE["cos"]])
    for s in STUDENTS: ws4.append([s["usn"],s["name"]]+[s["see"][co["code"]] for co in COURSE["cos"]])

    ws5=wb.create_sheet("5. CES"); ws5.append(["USN","STUDENT NAME"]+[co["code"] for co in COURSE["cos"]])
    for s in STUDENTS: ws5.append([s["usn"],s["name"]]+[s["ces"][co["code"]] for co in COURSE["cos"]])

    ws6=wb.create_sheet("6. CO Attainment")
    ws6.append(["USN","STUDENT NAME"]+[f"{co['code']} CO SCORE" for co in COURSE["cos"]]+[f"{co['code']} ATTAINED" for co in COURSE["cos"]])
    for row in result["students"]:
        ws6.append([row["usn"],row["name"]]+[row["scores"][co["code"]] for co in COURSE["cos"]]+["YES" if row["attained"][co["code"]] else "NO" for co in COURSE["cos"]])
    ws6.append([])
    ws6.append(["CO","Attained Students","Eligible Students","Actual %","Target %","Target Met"])
    for co in COURSE["cos"]:
        c=co["code"]; r=result["summary"][c]
        ws6.append([c,r["attained_students"],r["eligible_students"],r["actual_percent"],r["target_percent"],"YES" if r["target_met"] else "NO"])

    for sheet in wb.worksheets:
        sheet.freeze_panes = "A2"
        for cell in sheet[1]:
            cell.font = Font(bold=True,color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="17365D")
        for col in sheet.columns:
            max_len=max((len(str(c.value)) if c.value is not None else 0) for c in col)
            sheet.column_dimensions[get_column_letter(col[0].column)].width=min(max(max_len+2,12),48)
    buf=BytesIO(); wb.save(buf); buf.seek(0); return buf

@app.get("/api/export")
def export_workbook():
    buf=make_workbook()
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":'attachment; filename="CO_PO_Attainment_Demo.xlsx"'})
