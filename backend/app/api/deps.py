"""Authentication and authorization dependencies.

Authorization is enforced here on the server for every request; frontend route
guards are a convenience only.
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import Assessment, CourseOffering, FacultyAssignment, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User inactive or not found")
    return user


def require_roles(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission for this action")
        return user
    return checker


require_admin = require_roles("admin")


def can_view_offering(db: Session, user: User, offering: CourseOffering) -> bool:
    if user.role == "admin":
        return True
    if user.role == "coordinator":
        return user.department_id is not None and offering.course.department_id == user.department_id
    return db.scalar(select(FacultyAssignment.id).where(
        FacultyAssignment.offering_id == offering.id, FacultyAssignment.user_id == user.id)) is not None


def can_edit_offering(db: Session, user: User, offering: CourseOffering) -> bool:
    """Admins and instructors assigned to the offering may change its academic data."""
    if user.role == "admin":
        return True
    if user.role != "faculty":
        return False
    return db.scalar(select(FacultyAssignment.id).where(
        FacultyAssignment.offering_id == offering.id, FacultyAssignment.user_id == user.id,
        FacultyAssignment.role == "instructor")) is not None


def get_offering_for_view(offering_id: int, db: Session, user: User) -> CourseOffering:
    off = db.get(CourseOffering, offering_id)
    if not off:
        raise HTTPException(404, "Course offering not found")
    if not can_view_offering(db, user, off):
        raise HTTPException(403, "You are not assigned to this course offering")
    return off


def get_offering_for_edit(offering_id: int, db: Session, user: User) -> CourseOffering:
    off = get_offering_for_view(offering_id, db, user)
    if not can_edit_offering(db, user, off):
        raise HTTPException(403, "Only the assigned faculty or an administrator can modify this offering")
    if off.status == "closed" and user.role != "admin":
        raise HTTPException(409, "This offering is closed; ask an administrator to reopen it")
    return off


def get_assessment_for_edit(assessment_id: int, db: Session, user: User) -> Assessment:
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    get_offering_for_edit(a.offering_id, db, user)
    return a


def get_assessment_for_view(assessment_id: int, db: Session, user: User) -> Assessment:
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    get_offering_for_view(a.offering_id, db, user)
    return a
