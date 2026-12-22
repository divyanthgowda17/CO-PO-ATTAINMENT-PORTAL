"""Generic import workflow: upload -> detect columns -> preview/validate -> correct -> commit or cancel."""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.api.deps import get_current_user, get_offering_for_edit, get_offering_for_view
from app.core.config import get_settings
from app.core.database import get_db
from app.models import Assessment, CourseOffering, ImportBatch, User
from app.services.audit import audit
from app.services.importers.importers import IMPORTERS, Ctx
from app.services.importers.reader import FileFormatError, read_table

router = APIRouter(tags=["imports"])
ADMIN_KINDS = {"students", "enrolments"}


def _ctx(db: Session, user: User, batch: ImportBatch) -> Ctx:
    off = db.get(CourseOffering, batch.offering_id) if batch.offering_id else None
    a = db.get(Assessment, batch.assessment_id) if batch.assessment_id else None
    return Ctx(db=db, user=user, batch=batch, offering=off, assessment=a, options=batch.options or {})


def _authorize(db: Session, user: User, kind: str, offering_id: int | None, for_edit: bool = True):
    if kind == "students":
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can import the student master list")
        return
    if offering_id is None:
        raise HTTPException(422, "offering_id is required for this import")
    if kind == "enrolments":
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can import enrolments / elective registrations")
        get_offering_for_view(offering_id, db, user)
        return
    (get_offering_for_edit if for_edit else get_offering_for_view)(offering_id, db, user)


def _validate(db: Session, user: User, batch: ImportBatch) -> None:
    imp = IMPORTERS[batch.kind]
    ctx = _ctx(db, user, batch)
    base_rows = [{"row_number": r["row_number"], "raw": r["raw"]} for r in batch.rows]
    rows, issues = imp.validate(base_rows, batch.detected_columns, ctx)
    file_issues = [i for i in (batch.options.get("_detect_issues") or [])] + issues
    batch.rows = rows
    batch.file_issues = file_issues
    counts = {"total": len(rows), "valid": 0, "warning": 0, "error": 0, "skip": 0}
    for r in rows:
        counts[r["status"]] += 1
        counts["skip"] += r["status"] != "error" and r.get("action") == "skip"
    counts["file_errors"] = sum(1 for i in file_issues if i["level"] == "error")
    counts["skipped_rows"] = batch.options.get("_skipped", [])
    batch.summary = counts
    for attr in ("rows", "file_issues", "summary", "options", "detected_columns"):
        flag_modified(batch, attr)


def batch_out(b: ImportBatch, include_rows: bool = True) -> dict:
    d = {"id": b.id, "kind": b.kind, "offering_id": b.offering_id, "assessment_id": b.assessment_id,
         "filename": b.filename, "status": b.status, "created_at": b.created_at.isoformat() if b.created_at else None,
         "committed_at": b.committed_at.isoformat() if b.committed_at else None,
         "created_by": b.created_by.full_name if b.created_by else None,
         "summary": b.summary, "file_issues": b.file_issues,
         "columns": {k: v for k, v in (b.detected_columns or {}).items()},
         "headers": (b.options or {}).get("_headers", []), "sheets": (b.options or {}).get("_sheets", []),
         "sheet": (b.options or {}).get("_sheet"),
         "options": {k: v for k, v in (b.options or {}).items() if not k.startswith("_")}}
    if include_rows:
        d["rows"] = b.rows
    return d


@router.post("/imports/preview")
async def preview(kind: str = Form(...), file: UploadFile = File(...), offering_id: int | None = Form(None),
                  assessment_id: int | None = Form(None), sheet: str | None = Form(None), options: str = Form("{}"),
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if kind not in IMPORTERS:
        raise HTTPException(422, f"Unknown import kind '{kind}'")
    try:
        opts = json.loads(options or "{}")
        assert isinstance(opts, dict)
    except (ValueError, AssertionError):
        raise HTTPException(422, "options must be a JSON object")
    if kind == "assessment_marks":
        a = db.get(Assessment, assessment_id) if assessment_id else None
        if not a:
            raise HTTPException(422, "assessment_id is required for marks imports")
        offering_id = a.offering_id
    _authorize(db, user, kind, offering_id)
    content = await file.read()
    limit = get_settings().max_upload_mb * 1024 * 1024
    if len(content) > limit:
        raise HTTPException(413, f"File exceeds the {get_settings().max_upload_mb} MB limit")
    if not content:
        raise HTTPException(422, "The uploaded file is empty")
    try:
        table = read_table(content, file.filename or "upload", sheet)
    except FileFormatError as e:
        raise HTTPException(422, str(e))

    batch = ImportBatch(kind=kind, offering_id=offering_id, assessment_id=assessment_id, filename=file.filename or "upload",
                        created_by_id=user.id, rows=table["rows"], options=opts)
    db.add(batch)
    db.flush()
    imp = IMPORTERS[kind]
    cmap, detect_issues = imp.detect(table, _ctx(db, user, batch))
    for s in table["skipped"]:
        detect_issues.append({"level": "info", "message": f"Row {s['row_number']} not imported: {s['reason']}"})
    batch.detected_columns = cmap
    batch.options = {**opts, "_detect_issues": detect_issues, "_headers": table["headers"], "_sheets": table["sheets"],
                     "_sheet": table["sheet"], "_skipped": table["skipped"], "_header_row": table["header_row"]}
    _validate(db, user, batch)
    audit(db, user, "import.previewed", "import_batch", batch.id, offering_id=offering_id, kind=kind,
          filename=batch.filename, summary={k: v for k, v in batch.summary.items() if k != "skipped_rows"})
    db.commit()
    return batch_out(batch)


def _get_batch(db: Session, user: User, batch_id: int, for_edit=True) -> ImportBatch:
    b = db.get(ImportBatch, batch_id)
    if not b:
        raise HTTPException(404, "Import not found")
    _authorize(db, user, b.kind, b.offering_id, for_edit)
    return b


@router.get("/imports")
def history(offering_id: int | None = None, kind: str | None = None, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    q = select(ImportBatch).order_by(ImportBatch.id.desc()).limit(200)
    if offering_id:
        get_offering_for_view(offering_id, db, user)
        q = q.where(ImportBatch.offering_id == offering_id)
    elif user.role != "admin":
        q = q.where(ImportBatch.created_by_id == user.id)
    if kind:
        q = q.where(ImportBatch.kind == kind)
    return [batch_out(b, include_rows=False) for b in db.scalars(q)]


@router.get("/imports/{batch_id}")
def get_batch(batch_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return batch_out(_get_batch(db, user, batch_id, for_edit=False))


class ColumnsIn(BaseModel):
    columns: dict[str, str | None]


@router.patch("/imports/{batch_id}/columns")
def remap_columns(batch_id: int, body: ColumnsIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    b = _get_batch(db, user, batch_id)
    if b.status != "preview":
        raise HTTPException(409, "This import is no longer editable")
    headers = set(b.options.get("_headers", []))
    bad = [v for v in body.columns.values() if v and v not in headers]
    if bad:
        raise HTTPException(422, f"Unknown columns: {bad}")
    unknown_keys = [k for k in body.columns if k not in b.detected_columns]
    if unknown_keys:
        raise HTTPException(422, f"Unknown fields: {unknown_keys}")
    b.detected_columns = {**b.detected_columns, **body.columns}
    _validate(db, user, b)
    db.commit()
    return batch_out(b)


class RowFix(BaseModel):
    raw: dict[str, str | float | None]


@router.patch("/imports/{batch_id}/rows/{row_number}")
def correct_row(batch_id: int, row_number: int, body: RowFix, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    b = _get_batch(db, user, batch_id)
    if b.status != "preview":
        raise HTTPException(409, "This import is no longer editable")
    rows = [dict(r) for r in b.rows]
    for r in rows:
        if r["row_number"] == row_number:
            r["raw"] = {**r["raw"], **{k: (v if v != "" else None) for k, v in body.raw.items() if k in r["raw"]}}
            r.setdefault("corrected", True)
            break
    else:
        raise HTTPException(404, "Row not found")
    b.rows = rows
    _validate(db, user, b)
    audit(db, user, "import.row_corrected", "import_batch", b.id, offering_id=b.offering_id, row=row_number)
    db.commit()
    return batch_out(b)


@router.delete("/imports/{batch_id}/rows/{row_number}")
def exclude_row(batch_id: int, row_number: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Explicitly exclude a row (recorded in the batch and audit log, never silent)."""
    b = _get_batch(db, user, batch_id)
    if b.status != "preview":
        raise HTTPException(409, "This import is no longer editable")
    keep = [r for r in b.rows if r["row_number"] != row_number]
    if len(keep) == len(b.rows):
        raise HTTPException(404, "Row not found")
    b.options = {**b.options, "_skipped": b.options.get("_skipped", []) + [
        {"row_number": row_number, "reason": f"Excluded by {user.full_name} during review"}]}
    b.rows = keep
    _validate(db, user, b)
    audit(db, user, "import.row_excluded", "import_batch", b.id, offering_id=b.offering_id, row=row_number)
    db.commit()
    return batch_out(b)


@router.post("/imports/{batch_id}/commit")
def commit(batch_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    b = _get_batch(db, user, batch_id)
    if b.status != "preview":
        raise HTTPException(409, f"This import is already {b.status}")
    _validate(db, user, b)  # data may have changed since the preview
    if b.summary.get("file_errors"):
        db.commit()
        raise HTTPException(422, {"message": "Fix the file-level errors before importing.",
                                  "errors": [i["message"] for i in b.file_issues if i["level"] == "error"]})
    importable = [r for r in b.rows if r["status"] in ("valid", "warning")]
    if not importable:
        db.commit()
        raise HTTPException(422, "There are no valid rows to import")
    result = IMPORTERS[b.kind].commit(importable, _ctx(db, user, b))
    b.status = "committed"
    b.committed_at = datetime.now(timezone.utc)
    b.summary = {**b.summary, "imported_rows": len(importable),
                 "not_imported_rows": [{"row_number": r["row_number"], "usn": r["usn"], "messages": r["messages"]}
                                       for r in b.rows if r["status"] == "error"],
                 "result": result}
    audit(db, user, "import.committed", "import_batch", b.id, offering_id=b.offering_id, kind=b.kind,
          filename=b.filename, result=result, errors_not_imported=b.summary["error"])
    db.commit()
    return batch_out(b)


@router.post("/imports/{batch_id}/cancel")
def cancel(batch_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    b = _get_batch(db, user, batch_id)
    if b.status != "preview":
        raise HTTPException(409, f"This import is already {b.status}")
    b.status = "cancelled"
    audit(db, user, "import.cancelled", "import_batch", b.id, offering_id=b.offering_id, kind=b.kind)
    db.commit()
    return batch_out(b, include_rows=False)
