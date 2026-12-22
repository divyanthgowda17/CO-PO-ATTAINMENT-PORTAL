from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.academic import PasswordChange, TokenOut, UserCreate, UserOut, UserUpdate
from app.services.audit import audit

router = APIRouter(tags=["auth & users"])


@router.post("/auth/login", response_model=TokenOut)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    user = db.scalar(select(User).where(func.lower(User.email) == form.username.strip().lower()))
    if not user or not verify_password(form.password, user.hashed_password):
        audit(db, user, "auth.login_failed", "user", user.id if user else None, ip=ip,
              email=form.username.strip().lower())
        db.commit()
        raise HTTPException(401, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(403, "This account is disabled")
    user.last_login_at = datetime.now(timezone.utc)
    audit(db, user, "auth.login", "user", user.id, ip=ip)
    db.commit()
    return TokenOut(access_token=create_access_token(str(user.id), user.role), user=UserOut.model_validate(user))


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/auth/change-password", status_code=204)
def change_password(body: PasswordChange, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.hashed_password):
        raise HTTPException(400, "Current password is incorrect")
    user.hashed_password = hash_password(body.new_password)
    audit(db, user, "auth.password_changed", "user", user.id)
    db.commit()


@router.get("/users", response_model=list[UserOut])
def list_users(role: str | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(User).order_by(User.full_name)
    if role:
        q = q.where(User.role == role)
    if user.role != "admin":
        # non-admins may list faculty names only (e.g. to see who teaches a course)
        q = q.where(User.role == "faculty")
    return db.scalars(q).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if db.scalar(select(User).where(func.lower(User.email) == body.email.lower())):
        raise HTTPException(409, "A user with this email already exists")
    if body.role == "coordinator" and not body.department_id:
        raise HTTPException(422, "A department coordinator must belong to a department")
    u = User(email=body.email.lower(), full_name=body.full_name, hashed_password=hash_password(body.password),
             role=body.role, department_id=body.department_id)
    db.add(u)
    db.flush()
    audit(db, admin, "user.created", "user", u.id, email=u.email, role=u.role)
    db.commit()
    return u


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    data = body.model_dump(exclude_unset=True)
    if u.id == admin.id and (data.get("is_active") is False or data.get("role", "admin") != "admin"):
        raise HTTPException(400, "You cannot deactivate or demote your own account")
    if email := (data.pop("email", None) or "").lower():
        if db.scalar(select(User).where(func.lower(User.email) == email, User.id != u.id)):
            raise HTTPException(409, "A user with this email already exists")
        u.email = email
    if "password" in data:
        pw = data.pop("password")
        if pw:
            u.hashed_password = hash_password(pw)
    for k, v in data.items():
        setattr(u, k, v)
    if u.role == "coordinator" and not u.department_id:
        raise HTTPException(422, "A department coordinator must belong to a department")
    audit(db, admin, "user.updated", "user", u.id, fields=sorted(body.model_dump(exclude_unset=True).keys()))
    db.commit()
    return u
