import re
from typing import Dict, Optional, Tuple

from utils.layout_spec import LayoutSpec


def _num(value: str) -> float:
    return float(value.replace(",", "."))


def _find_first_int(text: str, patterns):
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None


def _find_first_float(text: str, patterns):
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return _num(match.group(1))
    return None


def parse_layout_instruction(
    instruction: str,
    base_spec: Optional[LayoutSpec] = None,
) -> Tuple[LayoutSpec, Dict]:
    """Parse simple ES/EN layout instructions into a LayoutSpec.

    The parser is intentionally conservative: it only changes fields when a
    clear pattern is found and reports every applied change.
    """
    spec = base_spec or LayoutSpec.from_config()
    text = (instruction or "").strip().lower()

    report = {
        "raw_instruction": instruction,
        "applied": {},
        "warnings": [],
    }

    if not text:
        report["warnings"].append("Instruccion vacia; se devuelve spec base sin cambios.")
        return spec, report

    dominant = _find_first_int(text, [
        r"(\d+)\s*(?:habitaciones?\s*)?(?:dominantes?|main)",
    ])
    normal = _find_first_int(text, [
        r"(\d+)\s*(?:habitaciones?\s*)?(?:normales?|comunes?)",
    ])
    nested = _find_first_int(text, [
        r"(\d+)\s*(?:habitaciones?\s*)?(?:anidad[oa]s?|nested|servicios?)",
    ])

    if dominant is not None:
        spec.functional.dominant_rooms_target = max(0, dominant)
        report["applied"]["functional.dominant_rooms_target"] = spec.functional.dominant_rooms_target
    if normal is not None:
        spec.functional.normal_rooms_target = max(0, normal)
        report["applied"]["functional.normal_rooms_target"] = spec.functional.normal_rooms_target
    if nested is not None:
        spec.functional.nested_rooms_target = max(0, nested)
        report["applied"]["functional.nested_rooms_target"] = spec.functional.nested_rooms_target

    map_size = _find_first_float(text, [
        r"(?:mapa|map_size|canvas)\s*(?:de|=|:)?\s*(\d+(?:[\.,]\d+)?)\s*m",
    ])
    if map_size is not None:
        spec.geometric.map_size = max(20.0, min(120.0, map_size))
        report["applied"]["geometric.map_size"] = spec.geometric.map_size

    min_room = _find_first_float(text, [
        r"(?:habitacion|min_room|cuarto)\s*(?:min(?:ima|imo)?|>=|de)?\s*(\d+(?:[\.,]\d+)?)\s*m",
    ])
    if min_room is not None:
        spec.geometric.min_room_size = max(2.5, min(12.0, min_room))
        report["applied"]["geometric.min_room_size"] = spec.geometric.min_room_size

    max_room = _find_first_float(text, [
        r"(?:habitacion|max_room|cuarto)\s*(?:max(?:ima|imo)?|<=|de)?\s*(\d+(?:[\.,]\d+)?)\s*m",
    ])
    if max_room is not None:
        spec.geometric.max_room_size = max(spec.geometric.min_room_size, min(20.0, max_room))
        report["applied"]["geometric.max_room_size"] = spec.geometric.max_room_size

    door_width = _find_first_float(text, [
        r"(?:puerta|door(?:\s+width)?)\s*(?:de|=|:)?\s*(\d+(?:[\.,]\d+)?)\s*m",
    ])
    if door_width is not None:
        spec.geometric.door_width = max(0.813, min(1.50, door_width))
        report["applied"]["geometric.door_width"] = spec.geometric.door_width

    trunk = _find_first_float(text, [
        r"(?:pasillo\s+troncal|trunk\s+corridor)\s*(?:de|=|:)?\s*(\d+(?:[\.,]\d+)?)\s*m",
    ])
    if trunk is not None:
        spec.functional.corridor_width_trunk = max(1.20, min(3.00, trunk))
        report["applied"]["functional.corridor_width_trunk"] = spec.functional.corridor_width_trunk

    branch = _find_first_float(text, [
        r"(?:pasillo\s+secundario|branch\s+corridor)\s*(?:de|=|:)?\s*(\d+(?:[\.,]\d+)?)\s*m",
    ])
    if branch is not None:
        spec.functional.corridor_width_branch = max(0.90, min(2.00, branch))
        report["applied"]["functional.corridor_width_branch"] = spec.functional.corridor_width_branch

    beta_min = _find_first_int(text, [
        r"(?:beta|b)\s*(?:>=|>|=)\s*(\d+)",
        r"(?:beta|b)\s*(?:al\s+menos|min(?:imo)?)\s*(\d+)",
    ])
    if beta_min is not None:
        report["applied"]["tactical.beta_min_target"] = max(0, beta_min)
        report["warnings"].append("beta_min_target se reporta como objetivo; no existe campo directo en LayoutSpec.")

    max_los = _find_first_float(text, [
        r"(?:los\s*risk|riesgo\s+los)\s*(?:<=|<|=)\s*(\d+(?:[\.,]\d+)?)",
    ])
    if max_los is not None:
        spec.tactical.max_los_risk = max(0.10, min(1.0, max_los))
        report["applied"]["tactical.max_los_risk"] = spec.tactical.max_los_risk

    max_funnel = _find_first_float(text, [
        r"(?:funnel(?:\s*exp(?:osure)?)?|embudo)\s*(?:<=|<|=)\s*(\d+(?:[\.,]\d+)?)",
    ])
    if max_funnel is not None:
        spec.tactical.max_funnel_exp = max(0.10, min(1.0, max_funnel))
        report["applied"]["tactical.max_funnel_exp"] = spec.tactical.max_funnel_exp

    max_elongation = _find_first_float(text, [
        r"(?:elongacion|elongation|habitaciones?\s+alargadas?)\s*(?:<=|<|=)\s*(\d+(?:[\.,]\d+)?)",
        r"(?:dead\s*space|dsi|espacio\s+muerto)\s*(?:<=|<|=)\s*(\d+(?:[\.,]\d+)?)",
    ])
    if max_elongation is not None:
        spec.tactical.max_room_elongation = max(0.05, min(1.0, max_elongation))
        report["applied"]["tactical.max_room_elongation"] = spec.tactical.max_room_elongation
        if "dead" in text or "dsi" in text or "espacio muerto" in text:
            report["warnings"].append(
                "m_dead_space fue sustituida por m_room_elongation en el pipeline actual."
            )

    max_circ = _find_first_float(text, [
        r"(?:circulation|circulacion)\s*(?:<=|<|=)\s*(\d+(?:[\.,]\d+)?)",
    ])
    if max_circ is not None:
        spec.tactical.max_circulation = max(0.05, min(0.9, max_circ))
        report["applied"]["tactical.max_circulation"] = spec.tactical.max_circulation

    loop_off = re.search(r"(?:sin\s+loop|loop\s*=\s*false|no\s+loop)", text)
    loop_on = re.search(r"(?:con\s+loop|loop\s*=\s*true|loop\s+guarantee)", text)
    if loop_off:
        spec.tactical.loop_guarantee = False
        report["applied"]["tactical.loop_guarantee"] = False
    elif loop_on:
        spec.tactical.loop_guarantee = True
        report["applied"]["tactical.loop_guarantee"] = True

    if not report["applied"]:
        report["warnings"].append("No se detectaron patrones aplicables; se mantiene spec base.")

    return spec, report
