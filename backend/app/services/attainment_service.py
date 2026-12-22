"""Bridge between the database and the pure calculation engines."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Assessment, AssessmentAttendance, CalculationConfig, CalculationRun, CesResponse, CesSurvey, CoPoMapping,
    CourseOffering, Enrolment, ProgramOutcome, SeeCoScore, Student, StudentMark, User,
)
from app.services.config_service import get_params_for_offering
from app.services.engine.co_engine import (
    ENGINE_VERSION, AssessmentInput, CalculationInput, CesInput, CoInput, QuestionInput, SeeCoEntry, StudentInput,
    calculate, deserialize_input, serialize_input,
)
from app.services.engine.params import CalculationParams
from app.services.engine.po_engine import MappingInput, PoInput, calculate_po


def _assessment_inputs(db: Session, assessments: list[Assessment]) -> list[AssessmentInput]:
    out = []
    for a in assessments:
        qids = [q.id for q in a.questions]
        marks = {(m.question_id, m.student_id): m.marks for m in
                 db.scalars(select(StudentMark).where(StudentMark.question_id.in_(qids or [0])))}
        att = {r.student_id: r.status for r in
               db.scalars(select(AssessmentAttendance).where(AssessmentAttendance.assessment_id == a.id))}
        out.append(AssessmentInput(
            id=a.id, name=a.name, include=a.include_in_attainment, status=a.status, attendance=att, marks=marks,
            scale=a.scale_factor, group=a.best_of_group if a.best_of_count else None,
            best_of=a.best_of_count if a.best_of_group else None,
            questions=[QuestionInput(id=q.id, label=q.label, max_marks=q.max_marks, co_ids=[l.co_id for l in q.co_links],
                                     co_shares={l.co_id: l.share for l in q.co_links}
                                     if q.co_links and all(l.share is not None for l in q.co_links) else None)
                       for q in a.questions]))
    return out


def build_input(db: Session, off: CourseOffering) -> CalculationInput:
    cos = [CoInput(id=c.id, code=c.code, student_threshold=c.student_threshold, target_fraction=c.target_fraction,
                   adjusted_target_fraction=c.adjusted_target_fraction,
                   cie_max_marks=c.cie_max_marks) for c in off.outcomes]
    students = [StudentInput(id=s.id, usn=s.usn, name=s.full_name, eligibility=e.eligibility) for s, e in
                db.execute(select(Student, Enrolment).join(Enrolment, Enrolment.student_id == Student.id)
                           .where(Enrolment.offering_id == off.id).order_by(Student.usn)).all()]
    assessments = db.scalars(select(Assessment).where(Assessment.offering_id == off.id)
                             .order_by(Assessment.order, Assessment.id)).all()
    cie = _assessment_inputs(db, [a for a in assessments if a.component == "CIE"])
    see_assessments = _assessment_inputs(db, [a for a in assessments if a.component == "SEE"])
    see_co = {(s.student_id, s.co_id): SeeCoEntry(percent=s.percent, status=s.status)
              for s in db.scalars(select(SeeCoScore).where(SeeCoScore.offering_id == off.id))}
    survey = db.scalar(select(CesSurvey).where(CesSurvey.offering_id == off.id))
    ces = None
    if survey:
        item_ids = [i.id for i in survey.items]
        ces = CesInput(scale_min=survey.scale_min, scale_max=survey.scale_max,
                       item_cos={i.id: [l.co_id for l in i.co_links] for i in survey.items},
                       responses={(r.item_id, r.student_id): r.value for r in
                                  db.scalars(select(CesResponse).where(CesResponse.item_id.in_(item_ids or [0])))})
    return CalculationInput(course_type=off.course.course_type, cos=cos, students=students, cie=cie,
                            see_mode=off.see_mode, see_co=see_co, see_assessments=see_assessments, ces=ces)


def po_inputs(db: Session, off: CourseOffering):
    pos = db.scalars(select(ProgramOutcome).where(ProgramOutcome.program_id == off.course.program_id)
                     .order_by(ProgramOutcome.kind, ProgramOutcome.order)).all()
    co_ids = [c.id for c in off.outcomes]
    maps = db.scalars(select(CoPoMapping).where(CoPoMapping.co_id.in_(co_ids or [0]))).all()
    return ([PoInput(id=p.id, code=p.code, title=p.title) for p in pos],
            [MappingInput(co_id=m.co_id, po_id=m.po_id, level=m.level) for m in maps])


def config_label(cfg: CalculationConfig | None) -> str:
    return f"{cfg.name} v{cfg.version}" if cfg else "Built-in default rules"


def run_calculation(db: Session, off: CourseOffering, user: User, cfg: CalculationConfig | None = None) -> CalculationRun:
    if cfg is None:
        params, cfg = get_params_for_offering(db, off)
    else:
        params = CalculationParams.model_validate(cfg.params)
    inp = build_input(db, off)
    results = calculate(inp, params)
    pos, maps = po_inputs(db, off)
    status = cfg.status if cfg else "draft"
    results["po"] = calculate_po(results["cos"], pos, maps, params, config_approved=status == "approved")
    results["po_snapshot"] = {"pos": [vars(p) for p in pos], "mappings": [vars(m) for m in maps]}
    run = CalculationRun(
        offering_id=off.id, config_id=cfg.id if cfg else None, config_label=config_label(cfg), config_status=status,
        config_snapshot=params.model_dump(mode="json"), input_snapshot=serialize_input(inp),
        input_fingerprint=inp.fingerprint(), engine_version=ENGINE_VERSION, results=results,
        is_provisional=status != "approved", created_by_id=user.id)
    db.add(run)
    db.flush()
    return run


def verify_run(run: CalculationRun) -> dict:
    """Re-run the engine on the stored snapshot and compare: proves the run is reproducible."""
    params = CalculationParams.model_validate(run.config_snapshot)
    inp = deserialize_input(run.input_snapshot)
    fresh = calculate(inp, params)
    pos = [PoInput(**p) for p in run.results.get("po_snapshot", {}).get("pos", [])]
    maps = [MappingInput(**m) for m in run.results.get("po_snapshot", {}).get("mappings", [])]
    fresh["po"] = calculate_po(fresh["cos"], pos, maps, params, config_approved=run.config_status == "approved")
    same_cos = fresh["cos"] == run.results["cos"]
    same_students = fresh["students"] == run.results["students"]
    same_po = fresh["po"] == run.results["po"]
    return {"reproducible": same_cos and same_students and same_po, "fingerprint_matches": inp.fingerprint() == run.input_fingerprint,
            "co_summary_matches": same_cos, "student_rows_match": same_students, "po_matches": same_po,
            "engine_version_then": run.engine_version, "engine_version_now": ENGINE_VERSION}
