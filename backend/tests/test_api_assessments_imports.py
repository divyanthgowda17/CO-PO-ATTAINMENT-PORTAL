"""Assessment configuration, marks validation, SEE/CES handling and the import workflow."""
from tests.helpers import fill, make_assessment, upload, xlsx


def test_question_configuration_validation(client, world):
    h, off, cos = world["h"]["faculty"], world["offering"], world["cos"]
    a = client.post(f"/api/offerings/{off.id}/assessments", json={"name": "Test 1", "max_marks": 50}, headers=h).json()
    assert client.post(f"/api/offerings/{off.id}/assessments", json={"name": "Test 1", "max_marks": 50}, headers=h).status_code == 409
    assert "No questions configured" in a["validation"]
    r = client.put(f"/api/assessments/{a['id']}/questions", headers=h, json={"questions": [
        {"label": "1", "max_marks": 20, "co_ids": [cos[0].id]}, {"label": "2", "max_marks": 20, "co_ids": []}]}).json()
    assert any("add up to 40" in v for v in r["validation"])
    assert any("without a CO mapping: 2" in v for v in r["validation"])
    dup = client.put(f"/api/assessments/{a['id']}/questions", headers=h, json={"questions": [
        {"label": "1", "max_marks": 25, "co_ids": []}, {"label": "1", "max_marks": 25, "co_ids": []}]})
    assert dup.status_code == 422
    foreign = client.put(f"/api/assessments/{a['id']}/questions", headers=h, json={"questions": [
        {"label": "1", "max_marks": 50, "co_ids": [99999]}]})
    assert foreign.status_code == 422


def test_marks_validation_is_atomic(client, world):
    h, off, cos, st = world["h"]["faculty"], world["offering"], world["cos"], world["students"]
    a = make_assessment(client, h, off.id, "Quiz 1", [("1", 5, [0]), ("2", 5, [1])], cos)
    q1, q2 = a["questions"][0]["id"], a["questions"][1]["id"]
    bad = client.put(f"/api/assessments/{a['id']}/marks", headers=h, json={"marks": [
        {"student_id": st[0].id, "question_id": q1, "marks": 4},
        {"student_id": st[1].id, "question_id": q1, "marks": 6},       # above max
        {"student_id": st[1].id, "question_id": q2, "marks": -1},      # negative
        {"student_id": world["elective_offering"].id + 1000, "question_id": q1, "marks": 1},  # not enrolled
        {"student_id": st[0].id, "question_id": q1, "marks": 3},       # duplicate in request
    ]})
    assert bad.status_code == 422
    assert len(bad.json()["detail"]["errors"]) == 4
    grid = client.get(f"/api/assessments/{a['id']}/marks", headers=h).json()
    assert all(v is None for r in grid["rows"] for v in r["marks"].values())  # nothing saved


def test_absence_exemption_submit_and_reopen(client, world):
    h, off, cos, st = world["h"]["faculty"], world["offering"], world["cos"], world["students"]
    a = make_assessment(client, h, off.id, "Test 1", [("1", 10, [0]), ("2", 10, [1])], cos)
    fill(client, h, a, st[:4], lambda s, q: 7)
    r = client.post(f"/api/assessments/{a['id']}/submit", headers=h)
    assert r.status_code == 422 and "missing marks" in r.json()["detail"]["errors"][0]
    grid = fill(client, h, a, st[:4], lambda s, q: 7, attendance={st[4].id: "absent", st[5].id: "exempt"})
    absent = next(r for r in grid["rows"] if r["student_id"] == st[4].id)
    assert absent["attendance"] == "absent" and absent["total"] is None and not absent["missing"]
    assert client.post(f"/api/assessments/{a['id']}/submit", headers=h).json()["status"] == "submitted"
    locked = client.put(f"/api/assessments/{a['id']}/marks", headers=h, json={"marks": [], "attendance": []})
    assert locked.status_code == 409
    assert client.post(f"/api/assessments/{a['id']}/reopen", headers=h).status_code == 403
    assert client.post(f"/api/assessments/{a['id']}/reopen", headers=world["h"]["admin"]).json()["status"] == "draft"


def test_marks_import_with_absent_and_errors(client, world):
    h, off, cos, st = world["h"]["faculty"], world["offering"], world["cos"], world["students"]
    a = make_assessment(client, h, off.id, "Test 1", [("1a", 5, [0]), ("1b", 5, [0, 1]), ("2", 10, [2])], cos)
    rows = [["Sl.No.", "USN", "STUDENT NAME", "1a", "1b", "2", "Total"],
            [None, None, None, "CO1", "CO1, CO2", "CO4", "CO's"],   # CO mapping meta row (CO4 mismatches config CO3)
            [None, None, None, 5, 5, 10, 20],                       # max marks meta row
            [1, st[0].usn, st[0].full_name, 4, 3, 8, 15],
            [2, st[1].usn, st[1].full_name, None, None, None, "AB"],
            [3, st[2].usn, "Different Name", 6, 3, 8, 17],          # 6 > max 5
            [4, st[3].usn, st[3].full_name, 2, "x", 8, 10],          # non-numeric
            [5, "1ZZ99ZZ999", "Ghost", 1, 1, 1, 3],                   # unknown USN
            [6, st[0].usn, st[0].full_name, 1, 1, 1, 3],              # duplicate
            [7, st[4].usn, st[4].full_name, 2, 2, 5, 99],             # wrong total
            [None, None, "Class average", 3, 3, 6, None]]            # summary row (reported, not imported)
    b = upload(client, h, "assessment_marks", "test1.xlsx", xlsx(rows), assessment_id=a["id"])
    assert b.status_code == 200, b.text
    b = b.json()
    by_row = {r["row_number"]: r for r in b["rows"]}
    assert by_row[4]["status"] == "valid"
    assert by_row[5]["parsed"]["attendance"] == "absent"
    assert by_row[6]["status"] == "error" and any("outside 0-5" in m for m in by_row[6]["messages"])
    assert by_row[7]["status"] == "error"
    assert "Unknown USN" in by_row[8]["messages"][0]
    assert "Duplicate USN" in by_row[9]["messages"][0]
    assert by_row[10]["status"] == "warning" and "differs from sum" in by_row[10]["messages"][0]
    issues = " ".join(i["message"] for i in b["file_issues"])
    assert "maps Q2 to CO4" in issues and "not imported" in issues and "not in the file" in issues
    # correct row 6 and re-validate
    fixed = client.patch(f"/api/imports/{b['id']}/rows/6", json={"raw": {"1a": 4}}, headers=h).json()
    assert next(r for r in fixed["rows"] if r["row_number"] == 6)["status"] == "warning"  # name differs only
    done = client.post(f"/api/imports/{b['id']}/commit", headers=h).json()
    assert done["status"] == "committed" and done["summary"]["result"]["absent"] == 1
    assert len(done["summary"]["not_imported_rows"]) == 3
    grid = client.get(f"/api/assessments/{a['id']}/marks", headers=h).json()
    r0 = next(r for r in grid["rows"] if r["student_id"] == st[0].id)
    assert r0["total"] == 15
    assert client.post(f"/api/imports/{b['id']}/commit", headers=h).status_code == 409
    hist = client.get(f"/api/imports?offering_id={off.id}", headers=h).json()
    assert hist[0]["id"] == b["id"] and "rows" not in hist[0]


def test_import_rejects_bad_files(client, world):
    h, off = world["h"]["faculty"], world["offering"]
    assert upload(client, h, "see_co", "x.txt", b"hello", offering_id=off.id).status_code == 422
    assert upload(client, h, "see_co", "x.xlsx", b"not a zip", offering_id=off.id).status_code == 422
    no_usn = upload(client, h, "see_co", "x.csv", b"name,score\nA,1\n", offering_id=off.id)
    assert no_usn.status_code == 422 and "USN" in no_usn.json()["detail"]
    assert upload(client, world["h"]["faculty2"], "see_co", "x.csv", b"USN,CO1\n", offering_id=off.id).status_code == 403
    assert upload(client, h, "students", "s.csv", b"USN,Name\n", options="{}").status_code == 403


def test_see_total_only_file_is_rejected(client, world):
    h, off, st = world["h"]["faculty"], world["offering"], world["students"]
    content = ("USN,Name,Total\n" + "\n".join(f"{s.usn},{s.full_name},55" for s in st)).encode()
    b = upload(client, h, "see_co", "see.csv", content, offering_id=off.id).json()
    err = [i for i in b["file_issues"] if i["level"] == "error"]
    assert err and "only total SEE marks" in err[0]["message"]
    r = client.post(f"/api/imports/{b['id']}/commit", headers=h)
    assert r.status_code == 422


def test_see_co_wise_fraction_detection_and_absent(client, world):
    h, off, st = world["h"]["faculty"], world["offering"], world["students"]
    rows = [["Sno", "USN", "SIN", "CO1", "CO2", "C03", "CO4"]]
    rows += [[i, s.usn, f"SIN{i}", 0.8, 0.7, 0.6, 0.5] for i, s in enumerate(st[:4], 1)]
    rows += [[5, st[4].usn, "SIN5", "AB", "AB", "AB", "AB"], [6, st[5].usn, "SIN6", 1.2, 0.5, None, 0.5]]
    b = upload(client, h, "see_co", "see.xlsx", xlsx(rows), offering_id=off.id).json()
    msgs = " ".join(i["message"] for i in b["file_issues"])
    assert "interpreted as CO3" in msgs and "fractions" in msgs
    bad = next(r for r in b["rows"] if r["usn"] == st[5].usn)
    assert bad["status"] == "error"
    assert client.post(f"/api/imports/{b['id']}/commit", headers=h).status_code == 200
    see = client.get(f"/api/offerings/{off.id}/see", headers=h).json()
    r0 = next(r for r in see["rows"] if r["usn"] == st[0].usn)
    assert r0["values"]["CO1"]["percent"] == 80.0
    r4 = next(r for r in see["rows"] if r["usn"] == st[4].usn)
    assert r4["values"]["CO1"]["status"] == "absent"


def test_ces_import_excludes_non_enrolled_elective_students(client, world):
    h, eoff, st = world["h"]["faculty"], world["elective_offering"], world["students"]
    content = ("Timestamp,Email Address,USN,NAME,1. Q one,2. Q two,CO-1\n"
               f"2024-09-14 11:19:43,a@x,{st[0].usn} ,{st[0].full_name},3,2,10\n"
               f"2024-09-14 11:20:00,b@x,{st[1].usn},{st[1].full_name},3,3,10\n"   # not registered for the elective
               f"2024-09-14 11:21:00,c@x,{st[0].usn},{st[0].full_name},9,1,10\n").encode()
    b = upload(client, h, "ces", "ces.csv", content, offering_id=eoff.id, options='{"scale_min": 1, "scale_max": 3}').json()
    rows = {r["row_number"]: r for r in b["rows"]}
    assert rows[2]["status"] == "valid"
    assert "not registered for this elective" in rows[3]["messages"][0]
    assert rows[4]["status"] == "error"  # duplicate (and 9 out of scale)
    assert any("computed CO value" in i["message"] for i in b["file_issues"])
    done = client.post(f"/api/imports/{b['id']}/commit", headers=h).json()
    assert done["summary"]["result"]["respondents"] == 1
    ces = client.get(f"/api/offerings/{eoff.id}/ces", headers=h).json()
    assert ces["summary"]["respondents"] == 1 and len(ces["items"]) == 2
    assert any("not mapped to any CO" in w for w in ces["warnings"])


def test_students_and_enrolment_import(client, world):
    h = world["h"]["admin"]
    content = ("USN,Student Name,Batch,Section\n1NW24MC001,New One,2024,a\n1NW24MC002,New Two,2024,A\n"
               "1NW24MC001,Dup,2024,A\nbad!,Bad,2024,A\n" f"{world['students'][0].usn},Existing,2024,A\n").encode()
    b = upload(client, h, "students", "roster.csv", content, options=f'{{"program_id": {world["prog"].id}}}').json()
    st = [r["status"] for r in b["rows"]]
    assert st == ["valid", "valid", "error", "error", "warning"]
    done = client.post(f"/api/imports/{b['id']}/commit", headers=h).json()
    assert done["summary"]["result"] == {"created": 2, "updated": 0, "enrolled": 0}
    enr = upload(client, h, "enrolments", "e.csv", b"USN\n1NW24MC001\n1ZZ00ZZ000\n", offering_id=world["elective_offering"].id).json()
    assert [r["status"] for r in enr["rows"]] == ["valid", "error"]
    assert client.post(f"/api/imports/{enr['id']}/commit", headers=h).json()["summary"]["result"]["enrolled"] == 1


def test_import_cancel_and_column_remap(client, world):
    h, off, st = world["h"]["faculty"], world["offering"], world["students"]
    content = ("USN,Name,Outcome 1,CO2\n" + "\n".join(f"{s.usn},{s.full_name},50,60" for s in st)).encode()
    b = upload(client, h, "see_co", "see.csv", content, offering_id=off.id).json()
    assert "co:CO1" not in b["columns"]
    bad = client.patch(f"/api/imports/{b['id']}/columns", json={"columns": {"co:CO2": "Nope"}}, headers=h)
    assert bad.status_code == 422
    assert client.post(f"/api/imports/{b['id']}/cancel", headers=h).json()["status"] == "cancelled"
    assert client.post(f"/api/imports/{b['id']}/commit", headers=h).status_code == 409
