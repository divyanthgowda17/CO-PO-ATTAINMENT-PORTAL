"""Resolve which calculation configuration applies to an offering."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CalculationConfig, CourseOffering
from app.services.engine.params import CalculationParams


def get_params_for_offering(db: Session, off: CourseOffering) -> tuple[CalculationParams, CalculationConfig | None]:
    """Offering-specific config, else the institution default, else built-in sample defaults."""
    cfg = None
    if off.calculation_config_id:
        cfg = db.get(CalculationConfig, off.calculation_config_id)
    if cfg is None:
        cfg = db.scalar(select(CalculationConfig).where(CalculationConfig.is_default.is_(True))
                        .order_by(CalculationConfig.id.desc()))
    params = CalculationParams.model_validate(cfg.params) if cfg else CalculationParams()
    return params, cfg
