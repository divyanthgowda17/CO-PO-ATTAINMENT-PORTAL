"""Calculation configs, calculation runs, reproducibility checks and Excel reports."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_offering_for_edit, get_offering_for_view, require_admin
from app.core.database import get_db
from app.models import CalculationConfig, CalculationRun, CourseOffering, GeneratedReport, User
from app.schemas.assessment import CalculateRequest, ConfigIn, ConfigOut
from app.services.attainment_service import run_calculation, verify_run
from app.services.audit import audit
from app.services.engine.params import CalculationParams
from app.services.readiness import readiness
from app.services.reports.report_service import generate_report

router = APIRouter(tags=["attainment & reports"])


# ------------------------------------------------------------------ configs
def config_out(db: Session, c: CalculationConfig) -> ConfigOut:
    in_use = db.scalar(select(CalculationRun.id).where(CalculationRun.config_id == c.id).limit(1)) is not None
    return ConfigOut(id=c.id, name=c.name, version=c.version, status=c.status, is_default=c.is_default, params=c.params,
                     notes=c.notes, created_at=c.created_at.isoformat() if c.created_at else None,
                     approved_at=c.approved_at.isoformat() if c.approved_at else None, in_use=in_use)


@router.get("/configs", response_model=list[ConfigOut])
def list_configs(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [config_out(db, c) for c in db.scalars(select(CalculationConfig).order_by(CalculationConfig.name, CalculationConfig.version.desc()))]


@router.get("/configs/defaults")
def config_defaults(_: User = Depends(get_current_user)):
    """Built-in defaults (= sample workbook reproduction) and the JSON schema with field documentation."""
    return {"params": CalculationParams().model_dump(mode="json"), "schema": CalculationParams.model_json_schema()}


@router.post("/configs", response_model=ConfigOut, status_code=201)
def create_config(body: ConfigIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Creates version 1 of a new config, or the next version of an existing name."""
    latest = db.scalar(select(func.max(CalculationConfig.version)).where(CalculationConfig.name == body.name)) or 0
    c = CalculationConfig(name=body.name, version=latest + 1, status=body.status, params=body.params.model_dump(mode="json"),
                          notes=body.notes, created_by_id=admin.id)
    db.add(c)
    db.flush()
    audit(db, admin, "config.created", "calculation_config", c.id, name=c.name, version=c.version, status=c.status,
          params=c.params)
    db.commit()
    return config_out(db, c)


@router.put("/configs/{config_id}", response_model=ConfigOut)
def update_config(config_id: int, body: ConfigIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    c = db.get(CalculationConfig, config_id)
    if not c:
        raise HTTPException(404, "Configuration not found")
    if c.status in ("approved", "archived") or config_out(db, c).in_use:
        raise HTTPException(409, "This configuration is approved or already used by a calculation. Create a new version instead.")
    before = c.params
    c.params, c.notes, c.status = body.params.model_dump(mode="json"), body.notes, body.status
    audit(db, admin, "config.updated", "calculation_config", c.id, name=c.name, version=c.version, before=before, after=c.params)
    db.commit()
    return config_out(db, c)


@router.post("/configs/{config_id}/approve", response_model=ConfigOut)
def approve_config(config_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    c = db.get(CalculationConfig, config_id)
    if not c:
        raise HTTPException(404, "Configuration not found")
    if c.status == "archived":
        raise HTTPException(409, "Archived configurations cannot be approved")
    c.status, c.approved_by_id, c.approved_at = "approved", admin.id, datetime.now(timezone.utc)
    audit(db, admin, "config.approved", "calculation_config", c.id, name=c.name, version=c.version)
    db.commit()
    return config_out(db, c)


@router.post("/configs/{config_id}/default", response_model=ConfigOut)
def set_default(config_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    c = db.get(CalculationConfig, config_id)
    if not c or c.status == "archived":
        raise HTTPException(404, "Configuration not found or archived")
    for other in db.scalars(select(CalculationConfig).where(CalculationConfig.is_default.is_(True))):
        other.is_default = False
    c.is_default = True
    audit(db, admin, "config.set_default", "calculation_config", c.id, name=c.name, version=c.version)
    db.commit()
    return config_out(db, c)


@router.post("/configs/{config_id}/archive", response_model=ConfigOut)
def archive_config(config_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    c = db.get(CalculationConfig, config_id)
    if not c:
        raise HTTPException(404, "Configuration not found")
    if c.is_default:
        raise HTTPException(409, "Choose another default configuration before archiving this one")
    c.status = "archived"
    audit(db, admin, "config.archived", "calculation_config", c.id, name=c.name, version=c.version)
    db.commit()
    return config_out(db, c)


# ------------------------------------------------------------------ readiness & runs
@router.get("/offerings/{offering_id}/readiness")
def get_readiness(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return readiness(db, get_offering_for_view(offering_id, db, user))


def run_summary(r: CalculationRun) -> dict:
    return {"id": r.id, "offering_id": r.offering_id, "created_at": r.created_at.isoformat() if r.created_at else None,
            "created_by": r.created_by.full_name if r.created_by else None, "config_id": r.config_id,
            "config_label": r.config_label, "config_status": r.config_status, "is_provisional": r.is_provisional,
            "engine_version": r.engine_version, "input_fingerprint": r.input_fingerprint,
            "course": r.results.get("course"), "warnings": r.results.get("warnings", []),
            "co_summary": [{k: c[k] for k in ("code", "attainment_percent", "target_percent", "target_met")} for c in r.results.get("cos", [])]}


@router.post("/offerings/{offering_id}/calculate")
def calculate(offering_id: int, body: CalculateRequest | None = None, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    off = get_offering_for_edit(offering_id, db, user)
    ready = readiness(db, off)
    if not ready["can_calculate"]:
        raise HTTPException(422, {"message": "Required data is missing; calculation not run.",
                                  "errors": [f"{c['label']}: {c['detail']}" for c in ready["checks"] if c["level"] == "error"]})
    cfg = None
    if body and body.config_id:
        if user.role != "admin" and body.config_id != off.calculation_config_id:
            raise HTTPException(403, "Only an administrator can calculate with a configuration other than the offering's")
        cfg = db.get(CalculationConfig, body.config_id)
        if not cfg or cfg.status == "archived":
            raise HTTPException(422, "Configuration not found or archived")
    run = run_calculation(db, off, user, cfg)
    audit(db, user, "calculation.executed", "calculation_run", run.id, offering_id=off.id, config=run.config_label,
          config_status=run.config_status, fingerprint=run.input_fingerprint,
          cos={c["code"]: c["attainment_percent"] for c in run.results["cos"]})
    db.commit()
    return get_run(run.id, db, user)


@router.get("/offerings/{offering_id}/runs")
def list_runs(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_offering_for_view(offering_id, db, user)
    runs = db.scalars(select(CalculationRun).where(CalculationRun.offering_id == offering_id).order_by(CalculationRun.id.desc())).all()
    return [run_summary(r) for r in runs]


@router.get("/runs/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = db.get(CalculationRun, run_id)
    if not r:
        raise HTTPException(404, "Calculation run not found")
    get_offering_for_view(r.offering_id, db, user)
    results = {k: v for k, v in r.results.items() if k != "po_snapshot"}
    return {**run_summary(r), "results": results, "config_snapshot": r.config_snapshot}


@router.post("/runs/{run_id}/verify")
def verify(run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = db.get(CalculationRun, run_id)
    if not r:
        raise HTTPException(404, "Calculation run not found")
    get_offering_for_view(r.offering_id, db, user)
    return verify_run(r)


# ------------------------------------------------------------------ reports
def report_out(rep: GeneratedReport, preview=False) -> dict:
    d = {"id": rep.id, "offering_id": rep.offering_id, "run_id": rep.run_id, "filename": rep.filename,
         "size_bytes": rep.size_bytes, "sha256": rep.sha256, "is_provisional": rep.is_provisional,
         "created_at": rep.created_at.isoformat() if rep.created_at else None,
         "created_by": rep.created_by.full_name if rep.created_by else None}
    if preview:
        d["preview"] = rep.preview
    return d


@router.post("/runs/{run_id}/report")
def create_report(run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = db.get(CalculationRun, run_id)
    if not r:
        raise HTTPException(404, "Calculation run not found")
    off = get_offering_for_view(r.offering_id, db, user)
    if user.role == "faculty":
        get_offering_for_edit(off.id, db, user)
    rep = generate_report(db, r, user)
    audit(db, user, "report.generated", "report", rep.id, offering_id=off.id, run_id=r.id, filename=rep.filename,
          sha256=rep.sha256, is_provisional=rep.is_provisional)
    db.commit()
    return report_out(rep, preview=True)


@router.get("/offerings/{offering_id}/reports")
def list_reports(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_offering_for_view(offering_id, db, user)
    reps = db.scalars(select(GeneratedReport).where(GeneratedReport.offering_id == offering_id).order_by(GeneratedReport.id.desc()))
    return [report_out(r) for r in reps]


def _report(db, user, report_id) -> GeneratedReport:
    rep = db.get(GeneratedReport, report_id)
    if not rep:
        raise HTTPException(404, "Report not found")
    get_offering_for_view(rep.offering_id, db, user)
    return rep


@router.get("/reports/{report_id}/preview")
def preview_report(report_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return report_out(_report(db, user, report_id), preview=True)


@router.get("/reports/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rep = _report(db, user, report_id)
    audit(db, user, "report.downloaded", "report", rep.id, offering_id=rep.offering_id, filename=rep.filename)
    db.commit()
    return Response(rep.content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{rep.filename}"',
                             "X-Report-SHA256": rep.sha256})


@router.get("/reports")
def recent_reports(limit: int = 20, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.api.routes.courses import visible_offerings_query
    ids = [o.id for o in db.scalars(visible_offerings_query(user))]
    reps = db.scalars(select(GeneratedReport).where(GeneratedReport.offering_id.in_(ids or [0]))
                      .order_by(GeneratedReport.id.desc()).limit(min(limit, 100)))
    out = []
    for r in reps:
        off = db.get(CourseOffering, r.offering_id)
        out.append({**report_out(r), "course_code": off.course.code, "course_title": off.course.title, "section": off.section})
    return out
