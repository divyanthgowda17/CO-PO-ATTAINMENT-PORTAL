"""Helpers that build a complete course dataset through the public API."""
import io

from openpyxl import Workbook


def make_assessment(client, h, off_id, name, questions, cos, **kw):
    """questions: [(label, max, [co index...])]"""
    body = {"name": name, "assessment_type": kw.get("assessment_type", "test"), "max_marks": sum(q[1] for q in questions),
            "component": kw.get("component", "CIE")}
    a = client.post(f"/api/offerings/{off_id}/assessments", json=body, headers=h)
    assert a.status_code == 201, a.text
    a = a.json()
    r = client.put(f"/api/assessments/{a['id']}/questions", headers=h, json={"questions": [
        {"label": l, "max_marks": m, "co_ids": [cos[i].id for i in idx]} for l, m, idx in questions]})
    assert r.status_code == 200, r.text
    return r.json()


def fill(client, h, a, students, marks_fn, attendance=None):
    entries = []
    for s in students:
        if attendance and s.id in attendance:
            continue
        for q in a["questions"]:
            entries.append({"student_id": s.id, "question_id": q["id"], "marks": marks_fn(s, q)})
    att = [{"student_id": sid, "status": st} for sid, st in (attendance or {}).items()]
    r = client.put(f"/api/assessments/{a['id']}/marks", json={"marks": entries, "attendance": att}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def xlsx(rows) -> bytes:
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def upload(client, h, kind, filename, content, **form):
    data = {"kind": kind, **{k: (v if isinstance(v, str) else str(v)) for k, v in form.items()}}
    return client.post("/api/imports/preview", headers=h, data=data,
                       files={"file": (filename, content, "application/octet-stream")})


def full_course(client, world):
    """Two submitted CIE tests, SEE CO-wise for all students, CES for all but one, CO-PO mapping."""
    h, off, cos, st = world["h"]["faculty"], world["offering"], world["cos"], world["students"]
    t1 = make_assessment(client, h, off.id, "Test 1", [("1a", 10, [0]), ("1b", 10, [1]), ("2", 20, [2])], cos)
    t2 = make_assessment(client, h, off.id, "Test 2", [("1", 25, [0, 1]), ("2", 25, [2])], cos)
    fill(client, h, t1, st, lambda s, q: round(q["max_marks"] * (0.4 + 0.1 * (s.id % 6)), 0))
    fill(client, h, t2, st, lambda s, q: round(q["max_marks"] * (0.3 + 0.1 * (s.id % 6)), 0), attendance={st[5].id: "absent"})
    for a in (t1, t2):
        assert client.post(f"/api/assessments/{a['id']}/submit", headers=h).status_code == 200
    see = [{"student_id": s.id, "co_id": c.id, "percent": 40 + 10 * (s.id % 6)} for s in st for c in cos]
    assert client.put(f"/api/offerings/{off.id}/see", json={"entries": see}, headers=h).status_code == 200
    ces = client.put(f"/api/offerings/{off.id}/ces", headers=h, json={"scale_min": 1, "scale_max": 3, "items": [
        {"number": i + 1, "text": f"Item {i + 1}", "co_ids": [c.id]} for i, c in enumerate(cos)]})
    assert ces.status_code == 200, ces.text
    rows = [["USN", "NAME"] + [f"{i}. Item" for i in range(1, 5)]]
    rows += [[s.usn, s.full_name, 3, 2, 3, 2] for s in st[:-1]]
    b = upload(client, h, "ces", "ces.xlsx", xlsx(rows), offering_id=off.id).json()
    assert client.post(f"/api/imports/{b['id']}/commit", headers=h).status_code == 200
    m = client.get(f"/api/offerings/{off.id}/matrix", headers=h).json()
    cells = [{"co_id": c["id"], "po_id": m["pos"][j]["id"], "level": (i + j) % 3 + 1} for i, c in enumerate(m["cos"]) for j in range(2)]
    assert client.put(f"/api/offerings/{off.id}/matrix", json={"cells": cells}, headers=h).status_code == 200
    return {"t1": t1, "t2": t2}
