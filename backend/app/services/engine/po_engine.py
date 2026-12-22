"""PO attainment engine.

The institutional PO formula has not been confirmed. This module implements a
configurable architecture with one method, 'weighted_average':

    PO_j = sum_i(level_ij * value_i) / sum_i(level_ij)

where level_ij is the CO-PO articulation level and value_i is either the CO
attainment percentage or the CO attainment level (configurable). Results are
labelled provisional unless the configuration is approved AND the PO method has
been explicitly approved by an administrator.
"""
from dataclasses import dataclass

from app.services.engine.params import CalculationParams


@dataclass
class PoInput:
    id: int
    code: str
    title: str


@dataclass
class MappingInput:
    co_id: int
    po_id: int
    level: int


def calculate_po(co_summary: list[dict], pos: list[PoInput], mappings: list[MappingInput],
                 p: CalculationParams, config_approved: bool) -> dict:
    r = p.rounding_decimals
    is_provisional = not (config_approved and p.po.method_approved)
    out = {"method": p.po.method, "co_value": p.po.co_value, "is_provisional": is_provisional,
           "label": "Provisional - PO method not approved" if is_provisional else "Approved method",
           "pos": [], "warnings": []}
    if p.po.method == "none":
        out["warnings"].append("PO calculation is disabled in this configuration.")
        return out

    cos = {c["co_id"]: c for c in co_summary}
    allowed = set(p.po.allowed_levels)
    mapped_cos = {m.co_id for m in mappings}
    for c in co_summary:
        if c["co_id"] not in mapped_cos:
            out["warnings"].append(f"{c['code']} is not mapped to any PO.")
    if p.po.co_value == "attainment_level" and not p.attainment_levels:
        out["warnings"].append("PO uses CO attainment levels but no attainment levels are configured; "
                               "PO attainment not calculated.")
        return out

    for po in pos:
        rows = []
        num = den = 0.0
        for m in mappings:
            if m.po_id != po.id or m.co_id not in cos:
                continue
            c = cos[m.co_id]
            if m.level not in allowed:
                out["warnings"].append(f"{c['code']}-{po.code}: level {m.level} is not an allowed level {sorted(allowed)}; ignored.")
                continue
            value = c["attainment_percent"] if p.po.co_value == "attainment_percent" else c["attainment_level"]
            if value is None:
                out["warnings"].append(f"{c['code']} has no attainment value; excluded from {po.code}.")
                rows.append({"co": c["code"], "level": m.level, "co_value": None, "contribution": None})
                continue
            num += m.level * value
            den += m.level
            rows.append({"co": c["code"], "level": m.level, "co_value": value, "contribution": round(m.level * value, r)})
        value = round(num / den, r) if den else None
        if not rows:
            status = "not_mapped"
        elif value is None:
            status = "no_data"
        else:
            status = "calculated"
        out["pos"].append({
            "po_id": po.id, "code": po.code, "title": po.title, "value": value, "status": status,
            "level_sum": den, "breakdown": rows,
            "explanation": (f"{po.code} = sum(level x CO value) / sum(level) = {num:g} / {den:g} = {value}"
                            if value is not None else f"{po.code}: no mapped CO with attainment data."),
        })
    return out
