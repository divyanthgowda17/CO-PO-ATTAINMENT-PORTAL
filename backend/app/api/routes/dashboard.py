"""Dashboard metrics and charts, computed from the database (latest calculation run per offering)."""
from collections import Counter, defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_offering_for_view
from app.api.routes.courses import visible_offerings_query
from app.core.database import get_db
from app.models import (
    Assessment, AuditLog, CalculationRun, Course, CourseOffering, Enrolment, FacultyAssignment,
    GeneratedReport, Semester, User,
)
from app.services.readiness import readiness

router = APIRouter(tags=["dashboard & audit"])


@router.get("/dashboard")
def dashboard(academic_year_id: int | None = None, semester_id: int | None = None, department_id: int | None = None,
              course_type: str | None = None, faculty_id: int | None = None, offering_id: int | None = None,
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = visible_offerings_query(user)
    if academic_year_id:
        q = q.where(Semester.academic_year_id == academic_year_id)
    if semester_id:
        q = q.where(CourseOffering.semester_id == semester_id)
    if department_id:
        q = q.where(Course.department_id == department_id)
    if course_type:
        q = q.where(Course.course_type == course_type)
    if faculty_id:
        q = q.where(CourseOffering.id.in_(select(FacultyAssignment.offering_id).where(FacultyAssignment.user_id == faculty_id)))
    if offering_id:
        q = q.where(CourseOffering.id == offering_id)
    offerings = db.scalars(q).all()
    ids = [o.id for o in offerings]

    students = db.scalar(select(func.count(func.distinct(Enrolment.student_id))).where(Enrolment.offering_id.in_(ids or [0]))) or 0
    assessments = db.execute(select(Assessment.status, func.count()).where(Assessment.offering_id.in_(ids or [0]))
                             .group_by(Assessment.status)).all()
    a_counts = {s: n for s, n in assessments}
    mine = db.scalar(select(func.count()).select_from(FacultyAssignment).where(FacultyAssignment.user_id == user.id)) or 0

    latest: dict[int, CalculationRun] = {}
    if ids:
        sub = (select(CalculationRun.offering_id, func.max(CalculationRun.id).label("mid"))
               .where(CalculationRun.offering_id.in_(ids)).group_by(CalculationRun.offering_id).subquery())
        for r in db.scalars(select(CalculationRun).join(sub, CalculationRun.id == sub.c.mid)):
            latest[r.offering_id] = r

    incomplete = []
    course_rows = []
    sem_acc: dict[str, list[float]] = defaultdict(list)
    co_chart = []
    comp_acc = {"cie": [], "see": [], "ces": []}
    po_acc: dict[str, list[float]] = defaultdict(list)
    buckets = [0] * 10
    any_provisional = False
    labels = {o.id: f"{o.course.code}{'' if o.section == 'ALL' else '-' + o.section} ({o.semester.academic_year.label})" for o in offerings}
    repeated = {x for x, n in Counter(labels.values()).items() if n > 1}
    for o in offerings:
        term = f"{o.semester.academic_year.label}, {o.semester.label}" + (f", {o.batch_label}" if o.batch_label else "") \
            + ("" if o.section == "ALL" else f", Section {o.section}")
        base = {"offering_id": o.id, "code": o.course.code, "term": term, "title": o.course.title}
        rd = readiness(db, o)
        if not rd["complete"]:
            incomplete.append({"offering_id": o.id, "course_code": o.course.code, "course_title": o.course.title,
                               "section": o.section, "percent": rd["percent"],
                               "issues": [c["label"] + (f" ({c['detail']})" if c["detail"] else "") for c in rd["checks"] if not c["ok"]]})
        run = latest.get(o.id)
        label = labels[o.id] + (f" {o.course.title}" if labels[o.id] in repeated else "")
        if not run:
            course_rows.append({**base, "label": label, "average": None,
                                "cos_met": None, "cos_total": o.outcomes and len(o.outcomes), "run_id": None, "is_provisional": None})
            continue
        any_provisional = any_provisional or run.is_provisional
        res = run.results
        avg = res["course"]["average_attainment_percent"]
        course_rows.append({**base, "label": label, "average": avg,
                            "cos_met": res["course"]["cos_met"], "cos_total": res["course"]["cos_total"],
                            "run_id": run.id, "is_provisional": run.is_provisional})
        if avg is not None:
            sem_acc[f"{o.semester.academic_year.label} Sem {o.semester.number}"].append(avg)
        for c in res["cos"]:
            co_chart.append({"offering_id": o.id, "offering": label, "co": c["code"], "attainment": c["attainment_percent"],
                             "target": c["target_percent"], "met": c["target_met"]})
            for k in comp_acc:
                v = c["component_averages"].get(k)
                if v is not None:
                    comp_acc[k].append(v * res["course"]["weights"][k] / 100)
        for p in res.get("po", {}).get("pos", []):
            if p["value"] is not None:
                po_acc[p["code"]].append(p["value"])
        for srow in res["students"]:
            for cr in srow["cos"].values():
                if cr["score"] is not None:
                    buckets[min(int(cr["score"] // 10), 9)] += 1

    valid = [r["average"] for r in course_rows if r["average"] is not None]
    recent_reports = []
    for rep in db.scalars(select(GeneratedReport).where(GeneratedReport.offering_id.in_(ids or [0]))
                          .order_by(GeneratedReport.id.desc()).limit(8)):
        off = next(o for o in offerings if o.id == rep.offering_id)
        recent_reports.append({"id": rep.id, "offering_id": off.id, "filename": rep.filename, "course_code": off.course.code,
                               "course_title": off.course.title,
                               "created_at": rep.created_at.isoformat() if rep.created_at else None,
                               "created_by": rep.created_by.full_name if rep.created_by else None, "is_provisional": rep.is_provisional})
    return {
        "stats": {
            "courses": len(offerings), "students": students, "my_courses": mine,
            "assessments_submitted": a_counts.get("submitted", 0), "assessments_pending": a_counts.get("draft", 0),
            "incomplete_courses": len(incomplete), "calculated_courses": len(latest),
            "average_co_attainment": round(sum(valid) / len(valid), 2) if valid else None,
        },
        "is_provisional": any_provisional,
        "courses": course_rows,
        "incomplete": incomplete,
        "co_chart": co_chart,
        "semester_chart": [{"semester": k, "average": round(sum(v) / len(v), 2)} for k, v in sorted(sem_acc.items())],
        "component_chart": [{"component": k.upper(), "average_points": round(sum(v) / len(v), 2) if v else None}
                            for k, v in comp_acc.items()],
        "po_chart": [{"po": k, "value": round(sum(v) / len(v), 2), "courses": len(v)}
                     for k, v in sorted(po_acc.items(), key=lambda x: (x[0].startswith("PSO"), int("".join(filter(str.isdigit, x[0])) or 0)))],
        "distribution": [{"range": f"{i * 10}-{i * 10 + 10 if i < 9 else 100}", "count": n} for i, n in enumerate(buckets)],
        "recent_reports": recent_reports,
    }


@router.get("/audit")
def audit_log(action: str | None = None, user_id: int | None = None, offering_id: int | None = None,
              page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
              db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(AuditLog)
    if user.role != "admin":
        if not offering_id:
            raise HTTPException(403, "Only administrators can view the full audit log")
        get_offering_for_view(offering_id, db, user)
    if action:
        q = q.where(AuditLog.action.like(f"{action}%"))
    if user_id:
        q = q.where(AuditLog.user_id == user_id)
    if offering_id:
        q = q.where(AuditLog.offering_id == offering_id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    items = db.scalars(q.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"total": total, "page": page, "page_size": page_size, "items": [
        {"id": a.id, "created_at": a.created_at.isoformat() if a.created_at else None, "user": a.user.full_name if a.user else None,
         "user_email": a.user.email if a.user else None, "action": a.action, "entity_type": a.entity_type,
         "entity_id": a.entity_id, "offering_id": a.offering_id, "details": a.details, "ip_address": a.ip_address}
        for a in items]}


@router.get("/filters")
def filter_options(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Options for dashboard filters, limited to what the user can see."""
    offerings = db.scalars(visible_offerings_query(user)).all()
    years = {o.semester.academic_year_id: o.semester.academic_year.label for o in offerings}
    sems = {o.semester_id: f"{o.semester.academic_year.label} - {o.semester.label}" for o in offerings}
    depts = {o.course.department_id: o.course.department.code for o in offerings}
    fac = {}
    for o in offerings:
        for a in o.assignments:
            fac[a.user_id] = a.user.full_name
    return {"academic_years": [{"id": k, "label": v} for k, v in sorted(years.items(), key=lambda x: x[1], reverse=True)],
            "semesters": [{"id": k, "label": v} for k, v in sorted(sems.items(), key=lambda x: x[1])],
            "departments": [{"id": k, "label": v} for k, v in depts.items()],
            "faculty": [{"id": k, "label": v} for k, v in sorted(fac.items(), key=lambda x: x[1])],
            "course_types": sorted({o.course.course_type for o in offerings}),
            "offerings": [{"id": o.id, "label": f"{o.course.code} {o.course.title} ({o.semester.academic_year.label}{'' if o.section == 'ALL' else ', ' + o.section})"} for o in offerings]}
