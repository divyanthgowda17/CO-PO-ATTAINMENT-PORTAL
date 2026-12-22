"""Opening .ods files, account changes and the first administrator."""
import zipfile
from datetime import datetime

from app.college.ods import open_book

ODS = """<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
<office:body><office:spreadsheet><table:table table:name="CIE">
<table:table-row table:number-rows-repeated="2"><table:table-cell table:number-columns-repeated="3"/></table:table-row>
<table:table-row><table:table-cell table:number-columns-repeated="2" office:value-type="float" office:value="4.5"/>
<table:covered-table-cell/><table:table-cell office:value-type="string"><text:p>1TS24MC001</text:p></table:table-cell>
<table:table-cell office:value-type="time" office:time-value="PT24H30M15.4S"/></table:table-row>
</table:table></office:spreadsheet></office:body></office:document-content>"""


def test_ods_repeats_text_and_times(tmp_path):
    p = tmp_path / "a.ods"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("content.xml", ODS)
    ws = open_book(p)["CIE"]
    assert [c.value for c in ws[3]] == [4.5, 4.5, None, "1TS24MC001", datetime(1899, 12, 31, 0, 30, 15)]
    assert ws["A1"].value is None


def test_admin_can_change_a_sign_in_address(client, world):
    h, users = world["h"]["admin"], client.get("/api/users", headers=world["h"]["admin"]).json()
    a, b = [u for u in users if u["role"] == "faculty"][:2]
    assert client.patch(f"/api/users/{a['id']}", headers=h, json={"email": b["email"].upper().replace("TEST.LOCAL", "test.local")}).status_code in (409, 422)
    r = client.patch(f"/api/users/{a['id']}", headers=h, json={"email": "New.Name@rvce.edu.in"})
    assert r.status_code == 200 and r.json()["email"] == "new.name@rvce.edu.in"
    r = client.patch(f"/api/users/{b['id']}", headers=h, json={"email": "new.name@rvce.edu.in"})
    assert r.status_code == 409


def test_create_admin_command(client, world, monkeypatch, capsys):
    from app import create_admin
    db = world["db"]

    class Shared:
        def __enter__(self): return db
        def __exit__(self, *a): return False
    monkeypatch.setattr(create_admin, "SessionLocal", Shared)
    monkeypatch.setenv("ADMIN_PASSWORD", "a-long-password")
    monkeypatch.setattr("sys.argv", ["create_admin", "Head@rvce.edu.in", "Portal Head"])
    create_admin.main()
    r = client.post("/api/auth/login", data={"username": "head@rvce.edu.in", "password": "a-long-password"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
