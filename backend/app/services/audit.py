"""Audit trail helper. Call inside the same transaction as the change it records."""
from sqlalchemy.orm import Session

from app.models import AuditLog, User


def audit(db: Session, user: User | None, action: str, entity_type: str | None = None,
          entity_id: int | None = None, offering_id: int | None = None, ip: str | None = None,
          **details) -> None:
    db.add(AuditLog(user_id=user.id if user else None, action=action, entity_type=entity_type,
                    entity_id=entity_id, offering_id=offering_id, details=details, ip_address=ip))
