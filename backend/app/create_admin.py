"""Creates the first administrator of an empty portal (or resets an administrator's password).

    python -m app.create_admin admin@college.edu "Full Name"

The password is asked for, or taken from ADMIN_PASSWORD.
"""
import argparse
import getpass
import os
import sys

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User
from app.services.audit import audit


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("email")
    ap.add_argument("name")
    a = ap.parse_args()
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("New password: ")
    if len(password) < 8:
        sys.exit("The password needs at least 8 characters.")
    email = a.email.strip().lower()
    with SessionLocal() as db:
        u = db.scalar(select(User).where(func.lower(User.email) == email))
        if u and u.role != "admin":
            sys.exit("That address belongs to an account that is not an administrator.")
        created = u is None
        u = u or User(email=email, full_name=a.name, role="admin")
        u.hashed_password, u.is_active = hash_password(password), True
        db.add(u)
        db.flush()
        audit(db, None, "user.created" if created else "user.password_reset", "user", u.id, email=email, source="command line")
        db.commit()
    print(f"Administrator {email} {'created' if created else 'updated'}.")


if __name__ == "__main__":
    main()
