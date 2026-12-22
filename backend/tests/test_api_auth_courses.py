"""Authentication, role permissions, academic setup, courses, enrolment and outcomes."""
from sqlalchemy import select

from app.models import AuditLog
from tests.conftest import PASSWORD


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_login_success_failure_and_audit(client, world):
    r = client.post("/api/auth/login", data={"username": "ADMIN@t.local", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
    token = r.json()["access_token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["email"] == "admin@t.local"
    assert client.post("/api/auth/login", data={"username": "admin@t.local", "password": "wrong"}).status_code == 401
    actions = [a.action for a in world["db"].scalars(select(AuditLog))]
    assert "auth.login" in actions and "auth.login_failed" in actions


def test_requires_token_and_rejects_bad_token(client, world):
    assert client.get("/api/offerings").status_code == 401
    assert client.get("/api/offerings", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_inactive_user_cannot_login(client, world):
    h = world["h"]["admin"]
    uid = world["users"]["faculty2"].id
    assert client.patch(f"/api/users/{uid}", json={"is_active": False}, headers=h).status_code == 200
    assert client.post("/api/auth/login", data={"username": "fac2@t.local", "password": PASSWORD}).status_code == 403


def test_passwords_are_hashed(client, world):
    r = client.post("/api/users", json={"email": "new@example.com", "full_name": "New Person", "password": "Secret@123",
                                        "role": "faculty"}, headers=world["h"]["admin"])
    assert r.status_code == 201
    from app.models import User
    u = world["db"].scalar(select(User).where(User.email == "new@example.com"))
    world["db"].refresh(u)
    assert u.hashed_password != "Secret@123" and u.hashed_password.startswith("$2")


def test_role_permissions_enforced_on_backend(client, world):
    h = world["h"]
    body = {"code": "X1", "title": "Extra course", "course_type": "theory", "department_id": world["dept"].id, "program_id": world["prog"].id}
    assert client.post("/api/courses", json=body, headers=h["faculty"]).status_code == 403
    assert client.post("/api/courses", json=body, headers=h["coord"]).status_code == 403
    assert client.post("/api/courses", json=body, headers=h["admin"]).status_code == 201
    assert client.post("/api/courses", json=body, headers=h["admin"]).status_code == 409  # duplicate code
    assert client.post("/api/users", json={"email": "z@example.com", "full_name": "Zed", "password": "Secret@123", "role": "admin"},
                       headers=h["faculty"]).status_code == 403


def test_offering_visibility_by_role(client, world):
    h, off = world["h"], world["offering"]
    assert {o["id"] for o in client.get("/api/offerings", headers=h["faculty"]).json()} == {off.id, world["elective_offering"].id}
    assert client.get("/api/offerings", headers=h["faculty2"]).json() == []
    assert client.get(f"/api/offerings/{off.id}", headers=h["faculty2"]).status_code == 403
    assert client.get(f"/api/offerings/{off.id}", headers=h["coord"]).status_code == 200
    assert client.get(f"/api/offerings/{off.id}", headers=h["coord_other"]).status_code == 403
    # coordinator can view but not edit
    assert client.post(f"/api/offerings/{off.id}/cos", json={"code": "CO9", "description": "Nope"}, headers=h["coord"]).status_code == 403


def test_academic_setup_and_offering_creation(client, world):
    h = world["h"]["admin"]
    y = client.post("/api/academic-years", json={"label": "2025-26", "is_current": True}, headers=h).json()
    assert client.post("/api/academic-years", json={"label": "bad"}, headers=h).status_code == 422
    sem = client.post("/api/semesters", json={"academic_year_id": y["id"], "number": 1, "label": "I Semester"}, headers=h)
    assert sem.status_code == 201
    assert client.post("/api/semesters", json={"academic_year_id": y["id"], "number": 1, "label": "dup"}, headers=h).status_code == 409
    off = client.post("/api/offerings", json={"course_id": world["course"].id, "semester_id": sem.json()["id"], "section": "b"}, headers=h)
    assert off.status_code == 201 and off.json()["section"] == "B"
    oid = off.json()["id"]
    r = client.post(f"/api/offerings/{oid}/faculty", json={"user_id": world["users"]["faculty2"].id}, headers=h)
    assert r.status_code == 201 and r.json()["faculty"][0]["user_name"] == "Faculty B"
    assert client.post(f"/api/offerings/{oid}/faculty", json={"user_id": world["users"]["coord"].id}, headers=h).status_code == 422


def test_enrolment_and_elective_rules(client, world):
    h = world["h"]["admin"]
    eoff = world["elective_offering"]
    sid = world["students"][1].id
    assert client.post(f"/api/offerings/{eoff.id}/enrolments", json={"student_ids": [sid]}, headers=h).status_code == 422
    r = client.post(f"/api/offerings/{eoff.id}/enrolments", json={"student_ids": [sid], "registration_type": "elective"}, headers=h)
    assert r.json()["added"] == 1
    again = client.post(f"/api/offerings/{eoff.id}/enrolments", json={"student_ids": [sid], "registration_type": "elective"}, headers=h)
    assert again.json()["added"] == 0 and again.json()["already_enrolled"]
    assert client.post(f"/api/offerings/{eoff.id}/enrolments", json={"student_ids": [99999], "registration_type": "elective"},
                       headers=h).status_code == 422
    rows = client.get(f"/api/offerings/{eoff.id}/enrolments", headers=world["h"]["faculty"]).json()
    assert {r["registration_type"] for r in rows} == {"elective"} and len(rows) == 2


def test_students_crud_and_validation(client, world):
    h = world["h"]["admin"]
    ok = client.post("/api/students", json={"usn": " 1ts24mc099 ", "full_name": "New", "program_id": world["prog"].id}, headers=h)
    assert ok.status_code == 201 and ok.json()["usn"] == "1TS24MC099"
    assert client.post("/api/students", json={"usn": "1TS24MC099", "full_name": "Dup", "program_id": world["prog"].id}, headers=h).status_code == 409
    assert client.post("/api/students", json={"usn": "bad usn!", "full_name": "X", "program_id": world["prog"].id}, headers=h).status_code == 422
    page = client.get("/api/students?search=MC099", headers=h).json()
    assert page["total"] == 1
    assert client.get("/api/students", headers=world["h"]["faculty"]).status_code == 403


def test_cos_and_matrix(client, world):
    h, off = world["h"]["faculty"], world["offering"]
    co = client.post(f"/api/offerings/{off.id}/cos", json={"code": "CO5", "description": "Fifth outcome", "target_fraction": 0.6}, headers=h)
    assert co.status_code == 201
    assert client.post(f"/api/offerings/{off.id}/cos", json={"code": "CO5", "description": "Dup"}, headers=h).status_code == 409
    assert client.post(f"/api/offerings/{off.id}/cos", json={"code": "CO6", "description": "Bad", "target_fraction": 1.5}, headers=h).status_code == 422
    m = client.get(f"/api/offerings/{off.id}/matrix", headers=h).json()
    assert m["allowed_levels"] == [1, 2, 3] and any("No CO–PO levels entered" in w for w in m["warnings"])
    co1, po1 = m["cos"][0]["id"], m["pos"][0]["id"]
    bad = client.put(f"/api/offerings/{off.id}/matrix", json={"cells": [{"co_id": co1, "po_id": po1, "level": 4}]}, headers=h)
    assert bad.status_code == 422
    good = client.put(f"/api/offerings/{off.id}/matrix", json={"cells": [{"co_id": co1, "po_id": po1, "level": 3}]}, headers=h).json()
    assert good["cells"] == [{"co_id": co1, "po_id": po1, "level": 3}]
    cleared = client.put(f"/api/offerings/{off.id}/matrix", json={"cells": [{"co_id": co1, "po_id": po1, "level": None}]}, headers=h).json()
    assert cleared["cells"] == []


def test_closed_offering_blocks_faculty_edits(client, world):
    off = world["offering"]
    client.patch(f"/api/offerings/{off.id}", json={"status": "closed"}, headers=world["h"]["admin"])
    r = client.post(f"/api/offerings/{off.id}/cos", json={"code": "CO7", "description": "Late"}, headers=world["h"]["faculty"])
    assert r.status_code == 409
    assert client.patch(f"/api/offerings/{off.id}", json={"status": "active"}, headers=world["h"]["faculty"]).status_code == 403
