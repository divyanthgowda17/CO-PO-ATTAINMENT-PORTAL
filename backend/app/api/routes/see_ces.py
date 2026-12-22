"""SEE CO-wise data and the Course End Survey (configuration, item-CO mapping, responses)."""
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_offering_for_edit, get_offering_for_view
from app.core.database import get_db
from app.models import CesItem, CesItemCoMapping, CesResponse, CesSurvey, Enrolment, SeeCoScore, Student, User
from app.schemas.assessment import CesSurveyIn, SeeCoSave
from app.services.audit import audit

router = APIRouter(tags=["SEE & CES"])


def _roster(db, offering_id):
    return db.execute(select(Student, Enrolment).join(Enrolment, Enrolment.student_id == Student.id)
                      .where(Enrolment.offering_id == offering_id).order_by(Student.usn)).all()


# ------------------------------------------------------------------ SEE
@router.get("/offerings/{offering_id}/see")
def get_see(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    off = get_offering_for_view(offering_id, db, user)
    cos = off.outcomes
    scores = {(s.student_id, s.co_id): s for s in db.scalars(select(SeeCoScore).where(SeeCoScore.offering_id == off.id))}
    rows = []
    missing_students = 0
    for s, e in _roster(db, off.id):
        vals = {}
        for c in cos:
            r = scores.get((s.id, c.id))
            vals[c.code] = {"percent": r.percent, "status": r.status} if r else None
        if all(v is None for v in vals.values()):
            missing_students += 1
        rows.append({"student_id": s.id, "usn": s.usn, "name": s.full_name, "eligibility": e.eligibility, "values": vals})
    co_avgs = {}
    for c in cos:
        v = [scores[k].percent for k in scores if k[1] == c.id and scores[k].percent is not None]
        co_avgs[c.code] = round(sum(v) / len(v), 2) if v else None
    warnings = []
    if off.see_mode == "question_wise":
        warnings.append("This offering records SEE question-wise; use the SEE paper under Assessments.")
    if missing_students:
        warnings.append(f"{missing_students} students have no SEE data.")
    return {"see_mode": off.see_mode, "cos": [{"id": c.id, "code": c.code} for c in cos], "rows": rows,
            "co_averages": co_avgs, "warnings": warnings}


@router.put("/offerings/{offering_id}/see")
def save_see(offering_id: int, body: SeeCoSave, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    off = get_offering_for_edit(offering_id, db, user)
    if off.see_mode != "co_wise":
        raise HTTPException(409, "This offering records SEE question-wise")
    co_ids = {c.id for c in off.outcomes}
    enrolled = {s.id for s, _ in _roster(db, off.id)}
    errors = [f"Entry {i}: student not enrolled" for i, e in enumerate(body.entries) if e.student_id not in enrolled]
    errors += [f"Entry {i}: CO does not belong to this offering" for i, e in enumerate(body.entries) if e.co_id not in co_ids]
    if errors:
        raise HTTPException(422, {"message": "Invalid SEE entries; nothing saved.", "errors": errors})
    existing = {(s.student_id, s.co_id): s for s in db.scalars(select(SeeCoScore).where(SeeCoScore.offering_id == off.id))}
    for e in body.entries:
        rec = existing.get((e.student_id, e.co_id))
        if e.status == "present" and e.percent is None:
            if rec:
                db.delete(rec)
            continue
        if rec:
            rec.percent, rec.status = (e.percent if e.status == "present" else None), e.status
        else:
            db.add(SeeCoScore(offering_id=off.id, student_id=e.student_id, co_id=e.co_id,
                              percent=e.percent if e.status == "present" else None, status=e.status))
    audit(db, user, "see.saved", "offering", off.id, offering_id=off.id, entries=len(body.entries))
    db.commit()
    return get_see(offering_id, db, user)


# ------------------------------------------------------------------ CES
def ces_out(db: Session, off) -> dict:
    survey = db.scalar(select(CesSurvey).where(CesSurvey.offering_id == off.id))
    roster = _roster(db, off.id)
    if not survey:
        return {"survey": None, "items": [], "rows": [], "summary": {"students": len(roster), "respondents": 0},
                "warnings": ["No survey configured yet. Upload CES responses or create the survey items."]}
    items = survey.items
    ids = [i.id for i in items]
    resp = {(r.item_id, r.student_id): r.value for r in db.scalars(select(CesResponse).where(CesResponse.item_id.in_(ids or [0])))}
    rows, non = [], []
    for s, e in roster:
        vals = {str(i.number): resp.get((i.id, s.id)) for i in items}
        answered = sum(v is not None for v in vals.values())
        if not answered:
            non.append(s.usn)
        rows.append({"student_id": s.id, "usn": s.usn, "name": s.full_name, "values": vals,
                     "answered": answered, "status": "complete" if answered == len(items) else ("partial" if answered else "no_response")})
    item_stats = []
    for i in items:
        vals = [v for (iid, _), v in resp.items() if iid == i.id and v is not None]
        dist = Counter(vals)
        item_stats.append({"id": i.id, "number": i.number, "text": i.text, "co_ids": [l.co_id for l in i.co_links],
                           "co_codes": [l.co.code for l in i.co_links], "responses": len(vals),
                           "mean": round(sum(vals) / len(vals), 2) if vals else None,
                           "distribution": {f"{k:g}": dist[k] for k in sorted(dist)}})
    warnings = []
    unmapped = [str(i.number) for i in items if not i.co_links]
    if unmapped:
        warnings.append("Items not mapped to any CO: " + ", ".join(unmapped))
    if non:
        warnings.append(f"{len(non)} enrolled students did not respond.")
    return {"survey": {"id": survey.id, "title": survey.title, "scale_min": survey.scale_min, "scale_max": survey.scale_max,
                       "scale_labels": survey.scale_labels},
            "items": item_stats, "rows": rows,
            "summary": {"students": len(roster), "respondents": len(roster) - len(non), "non_respondents": non[:200]},
            "warnings": warnings, "cos": [{"id": c.id, "code": c.code} for c in off.outcomes]}


@router.get("/offerings/{offering_id}/ces")
def get_ces(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    off = get_offering_for_view(offering_id, db, user)
    out = ces_out(db, off)
    out["cos"] = [{"id": c.id, "code": c.code} for c in off.outcomes]
    return out


@router.put("/offerings/{offering_id}/ces")
def save_ces(offering_id: int, body: CesSurveyIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    off = get_offering_for_edit(offering_id, db, user)
    if body.scale_max <= body.scale_min:
        raise HTTPException(422, "Scale maximum must be greater than the minimum")
    survey = db.scalar(select(CesSurvey).where(CesSurvey.offering_id == off.id))
    if not survey:
        survey = CesSurvey(offering_id=off.id)
        db.add(survey)
        db.flush()
    ids = [i.id for i in survey.items]
    out_of_scale = db.scalar(select(CesResponse.id).where(
        CesResponse.item_id.in_(ids or [0]), (CesResponse.value < body.scale_min) | (CesResponse.value > body.scale_max)).limit(1))
    if out_of_scale:
        raise HTTPException(422, "Existing responses fall outside the new scale; correct the responses first")
    survey.title, survey.scale_min, survey.scale_max, survey.scale_labels = body.title, body.scale_min, body.scale_max, body.scale_labels
    if body.items is not None:
        co_ids = {c.id for c in off.outcomes}
        bad = sorted({cid for it in body.items for cid in it.co_ids if cid not in co_ids})
        if bad:
            raise HTTPException(422, f"CO ids {bad} do not belong to this offering")
        nums = [it.number for it in body.items]
        if len(nums) != len(set(nums)):
            raise HTTPException(422, "Survey item numbers must be unique")
        by_num = {i.number: i for i in survey.items}
        for it in body.items:
            item = by_num.get(it.number)
            if not item:
                item = CesItem(survey_id=survey.id, number=it.number, text=it.text)
                db.add(item)
                db.flush()
                survey.items.append(item)
            item.text = it.text
            links = {l.co_id: l for l in item.co_links}  # reuse: a replaced row would clash with the unique key
            item.co_links = [links.get(c) or CesItemCoMapping(co_id=c) for c in dict.fromkeys(it.co_ids)]
        keep = set(nums)
        for i in list(survey.items):
            if i.number not in keep:
                survey.items.remove(i)
                db.delete(i)
    audit(db, user, "ces.configured", "ces_survey", survey.id, offering_id=off.id, scale=[body.scale_min, body.scale_max],
          items=[{"n": it.number, "cos": it.co_ids} for it in (body.items or [])])
    db.commit()
    db.refresh(survey)
    return get_ces(offering_id, db, user)
