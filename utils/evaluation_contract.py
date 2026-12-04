"""Contrato compartido de evaluación para benchmark y API."""

from __future__ import annotations

import math
import numbers
from collections import defaultdict
from typing import Any, Dict, Iterable, Optional

from utils.radar_axes import radar_profile_evaluation


EVALUATION_CONTRACT_VERSION = "3.0"
EVALUATION_CONTRACT_IMPLEMENTATION_REVISION = "3.0.1-nonfinite-diagnostic-normalization"
DOOR_REFERENCE_METERS = 0.8128
GRID_ALIGNMENT_TOLERANCE = 0.001
MAP_BOUNDS_TOLERANCE = 1e-6

GENERATION_CONFIG_FLAG_NAMES = (
    "config_values_finite",
    "config_dimensions_positive",
    "config_room_bounds_ordered",
    "config_nested_bounds_ordered",
    "config_corridor_widths_ordered",
    "config_door_compatible",
    "config_aspect_ratio_valid",
    "config_probabilities_valid",
    "config_loop_type_valid",
)

TECHNICAL_STRUCTURE_FLAG_NAMES = (
    "structure_geometry_nonempty",
    "structure_geometry_finite",
    "structure_dimensions_positive",
    "structure_within_map",
    "structure_door_references",
    "structure_connected",
    "structure_door_clearance",
)

LAYOUT_PROFILE_FLAG_NAMES = (
    "structure_room_sizes",
    "structure_grid_aligned",
    "structure_trunk_requirement",
    "structure_cycle_requirement",
    "structure_dominant_requirement",
    "structure_nested_requirement",
)

OFFICIAL_LAYOUT_PROFILE = {
    "require_trunk_corridor": True,
    "require_cycle": True,
    "require_dominant_room": True,
    "require_nested_room": True,
}

CORE_CONTINUOUS_METRICS = (
    "m_longitudinal_visibility_proxy",
    "m_geometric_exposure_index",
    "m_topological_composite_index",
    "m_alignment_diversity",
    "e_useful_area_ratio",
    "e_branch_trunk_connection",
)

AUXILIARY_DIAGNOSTICS = (
    "m_repair_burden",
    "m_cycle_complexity",
    "m_choke_pressure",
)

CANONICAL_METRIC_ALIASES = {
    "m_longitudinal_visibility_proxy": "_raw_los_risk",
    "m_geometric_exposure_index": "m_combat_exposure",
    "m_topological_composite_index": "m_topological_complexity",
    "m_alignment_diversity": "m_spatial_complexity",
    "e_useful_area_ratio": "e_space_ratio",
    "e_branch_trunk_connection": "e_corridor_coherence",
}

# Compatibility exports for consumers written against contract 2.0.
OFFICIAL_STRUCTURE_PROFILE = OFFICIAL_LAYOUT_PROFILE
PRIMARY_METRICS = CORE_CONTINUOUS_METRICS


def layout_profile_for_spec(
    spec,
    overrides: Optional[Dict[str, bool]] = None,
) -> Dict[str, bool]:
    profile = {
        "require_trunk_corridor": True,
        "require_cycle": bool(spec.tactical.loop_guarantee),
        "require_dominant_room": int(spec.functional.dominant_rooms_target) > 0,
        "require_nested_room": int(spec.functional.nested_rooms_target) > 0,
    }
    profile.update(overrides or {})
    return profile


def structure_profile_for_spec(
    spec,
    overrides: Optional[Dict[str, bool]] = None,
) -> Dict[str, bool]:
    """Compatibility alias; use layout_profile_for_spec in contract 3.0."""
    return layout_profile_for_spec(spec, overrides)


def quality_profile_for_spec(spec) -> Dict[str, Dict[str, Any]]:
    return {
        "quality_funnel_exposure": {
            "source_metric": "_raw_funnel_exp",
            "mode": "max",
            "threshold": float(spec.tactical.max_funnel_exp),
        },
        "quality_los_risk": {
            "source_metric": "_raw_los_risk",
            "mode": "max",
            "threshold": float(spec.tactical.max_los_risk),
        },
        "quality_room_elongation": {
            "source_metric": "_raw_elongation",
            "mode": "max",
            "threshold": float(spec.tactical.max_room_elongation),
        },
        "quality_circulation": {
            "source_metric": "e_space_ratio",
            "derived_value": "1 - e_space_ratio",
            "mode": "max",
            "threshold": float(spec.tactical.max_circulation),
        },
        "quality_spatial_complexity": {
            "source_metric": "m_spatial_complexity",
            "mode": "min",
            "threshold": float(spec.tactical.min_spatial_complexity),
        },
        "quality_corridor_coherence": {
            "source_metric": "e_corridor_coherence",
            "mode": "min",
            "threshold": float(spec.tactical.min_corridor_coherence),
        },
        "quality_choke_ratio": {
            "source_metric": "structure_choke_ratio",
            "mode": "range",
            "threshold": [
                float(spec.tactical.min_choke_ratio),
                float(spec.tactical.max_choke_ratio),
            ],
        },
    }


def _finite_number(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _is_nonfinite_number(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    if not isinstance(value, (str, numbers.Number)):
        return False
    try:
        return not math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def sanitize_json_nonfinite(value: Any) -> Any:
    """Replace non-finite numeric leaves so response objects are strict-JSON safe."""
    if _is_nonfinite_number(value):
        return None
    if isinstance(value, dict):
        return {key: sanitize_json_nonfinite(item) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize_json_nonfinite(item) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_json_nonfinite(item) for item in value)
    return value


def _finite_metric(metrics: Dict[str, Any], key: str) -> Optional[float]:
    value = metrics.get(key)
    if not _finite_number(value):
        return None
    return float(value)


def _flag(value: Optional[bool], *, active: bool = True, details: Any = None) -> Dict[str, Any]:
    return {"value": value, "active": bool(active), "details": details}


def _active_values(flags: Dict[str, Dict[str, Any]]) -> Iterable[Optional[bool]]:
    return (item["value"] for item in flags.values() if item.get("active", True))


def _all_active(flags: Dict[str, Dict[str, Any]]) -> bool:
    values = list(_active_values(flags))
    return bool(values) and all(value is True for value in values)


def _missing_metrics(metrics: Dict[str, Any], keys: Iterable[str]) -> list[str]:
    return [key for key in keys if _finite_metric(metrics, key) is None]


def normalize_metric_names(metrics: Dict[str, Any]) -> Dict[str, Any]:
    """Expose canonical 3.0 names and historical aliases without changing values."""
    normalized = dict(metrics)
    for canonical, historical in CANONICAL_METRIC_ALIASES.items():
        if canonical not in normalized and historical in normalized:
            normalized[canonical] = normalized[historical]
        if historical not in normalized and canonical in normalized:
            normalized[historical] = normalized[canonical]
    return normalized


def _metric_error(name: str, calculation_routes: Dict[str, Any], stage: str) -> Dict[str, Any]:
    route = calculation_routes.get(name, "not_recorded")
    return {
        "stage": stage,
        "name": name,
        "error_type": "MetricNotEvaluable",
        "message": "Metric is null, missing, or non-finite.",
        "calculation_path": str(route),
        "affected_metrics": [name],
    }


def _auxiliary_metric_error(
    name: str,
    calculation_routes: Dict[str, Any],
    *,
    was_nonfinite: bool,
) -> Dict[str, Any]:
    error = _metric_error(name, calculation_routes, "diagnostics")
    if was_nonfinite:
        error["message"] = (
            "Precomputed auxiliary diagnostic was non-finite and was normalized to null."
        )
    else:
        error["message"] = "Auxiliary diagnostic is null or missing; it is not evaluable."
    return error


def _error(
    name: str,
    exc: BaseException | str,
    calculation_path: str,
    affected_metrics: Iterable[str] = (),
    stage: str = "metrics",
) -> Dict[str, Any]:
    if isinstance(exc, BaseException):
        error_type = type(exc).__name__
        message = str(exc)
    else:
        error_type = "EvaluationError"
        message = str(exc)
    return {
        "stage": stage,
        "name": name,
        "error_type": error_type,
        "message": message,
        "calculation_path": calculation_path,
        "affected_metrics": list(affected_metrics),
    }


def evaluate_config(spec) -> Dict[str, Any]:
    generation_values = {
        "map_size": spec.geometric.map_size,
        "grid_snap": spec.geometric.grid_snap,
        "door_width": spec.geometric.door_width,
        "min_offset": spec.geometric.min_offset,
        "min_room_size": spec.geometric.min_room_size,
        "max_room_size": spec.geometric.max_room_size,
        "max_aspect_ratio": spec.geometric.max_aspect_ratio,
        "min_nested_size": spec.geometric.min_nested_size,
        "corridor_width_trunk": spec.functional.corridor_width_trunk,
        "corridor_width_branch": spec.functional.corridor_width_branch,
        "min_room_area_small": spec.functional.min_room_area_small,
        "min_room_area_dominant": spec.functional.min_room_area_dominant,
        "nested_room_prob": spec.functional.nested_room_prob,
        "corridor_second_door_prob": spec.functional.corridor_second_door_prob,
    }
    metric_values = {
        "l_ref": spec.tactical.l_ref,
    }
    quality_values = {
        "min_choke_ratio": spec.tactical.min_choke_ratio,
        "max_choke_ratio": spec.tactical.max_choke_ratio,
        "max_funnel_exp": spec.tactical.max_funnel_exp,
        "max_los_risk": spec.tactical.max_los_risk,
        "max_room_elongation": spec.tactical.max_room_elongation,
        "min_spatial_complexity": spec.tactical.min_spatial_complexity,
        "min_corridor_coherence": spec.tactical.min_corridor_coherence,
        "max_circulation": spec.tactical.max_circulation,
    }
    generation_finite = all(_finite_number(value) for value in generation_values.values())
    metric_finite = all(_finite_number(value) for value in metric_values.values())
    quality_finite = all(_finite_number(value) for value in quality_values.values())
    positive_keys = (
        "map_size",
        "grid_snap",
        "door_width",
        "min_offset",
        "min_room_size",
        "max_room_size",
        "max_aspect_ratio",
        "min_nested_size",
        "corridor_width_trunk",
        "corridor_width_branch",
        "min_room_area_small",
        "min_room_area_dominant",
    )
    positive = generation_finite and all(
        float(generation_values[key]) > 0 for key in positive_keys
    )

    room_bounds = generation_finite and (
        0 < float(spec.geometric.min_room_size)
        <= float(spec.geometric.max_room_size)
        <= float(spec.geometric.map_size)
    )
    nested_bounds = generation_finite and (
        0 < float(spec.geometric.min_nested_size) <= float(spec.geometric.min_room_size)
    )
    corridor_bounds = generation_finite and (
        0 < float(spec.functional.corridor_width_branch)
        <= float(spec.functional.corridor_width_trunk)
        <= float(spec.geometric.map_size)
    )
    door_compatible = generation_finite and (
        0 < float(spec.geometric.door_width)
        <= min(
            float(spec.geometric.min_room_size),
            float(spec.functional.corridor_width_branch),
            float(spec.functional.corridor_width_trunk),
        )
    )
    probabilities = generation_finite and all(
        0 <= float(value) <= 1
        for value in (
            spec.functional.nested_room_prob,
            spec.functional.corridor_second_door_prob,
        )
    )
    quality_thresholds = quality_finite and all(
        0 <= float(value) <= 1
        for value in (
            spec.tactical.max_funnel_exp,
            spec.tactical.max_los_risk,
            spec.tactical.max_room_elongation,
            spec.tactical.min_spatial_complexity,
            spec.tactical.min_corridor_coherence,
            spec.tactical.max_circulation,
        )
    )
    choke_range = quality_finite and (
        0 <= float(spec.tactical.min_choke_ratio)
        <= float(spec.tactical.max_choke_ratio)
        <= 1
    )

    generation_flags = {
        "config_values_finite": _flag(generation_finite, details=generation_values),
        "config_dimensions_positive": _flag(positive),
        "config_room_bounds_ordered": _flag(room_bounds),
        "config_nested_bounds_ordered": _flag(nested_bounds),
        "config_corridor_widths_ordered": _flag(corridor_bounds),
        "config_door_compatible": _flag(door_compatible),
        "config_aspect_ratio_valid": _flag(
            generation_finite and float(spec.geometric.max_aspect_ratio) >= 1
        ),
        "config_probabilities_valid": _flag(probabilities),
        "config_loop_type_valid": _flag(isinstance(spec.tactical.loop_guarantee, bool)),
    }
    metric_flags = {
        "config_metric_values_finite": _flag(metric_finite, details=metric_values),
        "config_metric_references_valid": _flag(
            metric_finite and float(spec.tactical.l_ref) > 0
        ),
    }
    quality_flags = {
        "config_quality_values_finite": _flag(quality_finite, details=quality_values),
        "config_quality_thresholds_valid": _flag(quality_thresholds),
        "config_choke_range_ordered": _flag(choke_range),
    }
    flags = {**generation_flags, **metric_flags, **quality_flags}
    return {
        "flags": flags,
        "generation_flags": generation_flags,
        "metric_flags": metric_flags,
        "quality_flags": quality_flags,
        "valid_config": _all_active(generation_flags),
        "valid_metric_config": _all_active(metric_flags),
        "valid_quality_config": _all_active(quality_flags),
        "meets_door_reference_0813": bool(
            _finite_number(spec.geometric.door_width)
            and float(spec.geometric.door_width) >= DOOR_REFERENCE_METERS
        ),
        "door_reference_m": DOOR_REFERENCE_METERS,
    }


def _graph_diagnostics(rooms, corridors, doors, spec) -> Dict[str, Any]:
    graph = defaultdict(set)
    for room in rooms:
        graph[f"R:{room['id']}"]
    for index, _ in enumerate(corridors):
        graph[f"C:{index}"]

    for door in doors:
        nodes = []
        references = door.get("room_ids")
        if not references and door.get("room_id") is not None:
            references = [door.get("room_id")]
        for reference in references or []:
            if isinstance(reference, int):
                nodes.append(f"R:{reference}")
            elif isinstance(reference, str):
                nodes.append(reference if reference.startswith("C:") else f"R:{reference}")
        for first_index, first in enumerate(nodes):
            for second in nodes[first_index + 1:]:
                graph[first].add(second)
                graph[second].add(first)

    for first_index, first in enumerate(corridors):
        for second_index in range(first_index + 1, len(corridors)):
            second = corridors[second_index]
            intersects = (
                float(first["x"]) <= float(second["x"]) + float(second["w"]) + 0.02
                and float(second["x"]) <= float(first["x"]) + float(first["w"]) + 0.02
                and float(first["y"]) <= float(second["y"]) + float(second["h"]) + 0.02
                and float(second["y"]) <= float(first["y"]) + float(first["h"]) + 0.02
            )
            if intersects:
                first_node = f"C:{first_index}"
                second_node = f"C:{second_index}"
                graph[first_node].add(second_node)
                graph[second_node].add(first_node)
    node_count = len(graph)
    edge_count = sum(len(neighbors) for neighbors in graph.values()) // 2
    seen = set()
    components = 0
    for node in graph:
        if node in seen:
            continue
        components += 1
        stack = [node]
        seen.add(node)
        while stack:
            current = stack.pop()
            for neighbor in graph[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
    beta = edge_count - node_count + components if node_count else 0
    return {
        "graph": graph,
        "node_count": node_count,
        "edge_count": edge_count,
        "components": components,
        "beta": beta,
        "connected": node_count > 0 and components == 1,
    }


def _door_clearance_ok(rooms, doors) -> bool:
    clearance_margin = 0.2
    plane_tolerance = 0.1
    for door in doors:
        owner_id = door.get("room_id")
        if owner_id is None:
            continue
        room = next((item for item in rooms if item.get("id") == owner_id), None)
        if room is None:
            continue
        host_id = room.get("host_id", owner_id)
        siblings = [
            item
            for item in rooms
            if item.get("host_id") == host_id or item.get("id") == host_id
        ]
        for sibling in siblings:
            if sibling.get("id") == owner_id:
                continue
            if door.get("axis") == "x":
                obstructed = (
                    sibling["x"] - clearance_margin
                    <= door["x"]
                    <= sibling["x"] + sibling["w"] + clearance_margin
                    and abs(door["y"] - sibling["y"]) < plane_tolerance
                )
            else:
                obstructed = (
                    sibling["y"] - clearance_margin
                    <= door["y"]
                    <= sibling["y"] + sibling["h"] + clearance_margin
                    and abs(door["x"] - sibling["x"]) < plane_tolerance
                )
            if obstructed:
                return False
    return True


def _choke_ratio(rooms, corridors, doors) -> Dict[str, Any]:
    room_counts = {room["id"]: 0 for room in rooms if "id" in room}
    corridor_counts = {f"C:{index}": 0 for index in range(len(corridors))}
    for door in doors:
        for reference in door.get("room_ids", []):
            if isinstance(reference, int) and reference in room_counts:
                room_counts[reference] += 1
            elif isinstance(reference, str) and reference in corridor_counts:
                corridor_counts[reference] += 1
    for first_index, first in enumerate(corridors):
        for second_index in range(first_index + 1, len(corridors)):
            second = corridors[second_index]
            touch_x = max(first["x"], second["x"]) <= min(
                first["x"] + first["w"], second["x"] + second["w"]
            ) + 0.02
            touch_y = max(first["y"], second["y"]) <= min(
                first["y"] + first["h"], second["y"] + second["h"]
            ) + 0.02
            if touch_x and touch_y:
                corridor_counts[f"C:{first_index}"] += 1
                corridor_counts[f"C:{second_index}"] += 1
    choke_count = sum(value == 1 for value in room_counts.values()) + sum(
        value == 1 for value in corridor_counts.values()
    )
    total_units = len(rooms) + len(corridors)
    return {
        "choke_count": choke_count,
        "total_units": total_units,
        "choke_ratio": choke_count / total_units if total_units else None,
    }


def evaluate_structure(
    rooms,
    corridors,
    doors,
    spec,
    profile: Optional[Dict[str, bool]] = None,
) -> Dict[str, Any]:
    profile = layout_profile_for_spec(spec, profile)
    rectangles = list(rooms) + list(corridors)
    geometry_finite = all(
        _finite_number(item.get(key))
        for item in rectangles
        for key in ("x", "y", "w", "h")
    )
    dimensions_positive = geometry_finite and all(
        float(item["w"]) > 0 and float(item["h"]) > 0 for item in rectangles
    )
    map_size = float(spec.geometric.map_size)
    within_map = geometry_finite and all(
        float(item["x"]) >= -MAP_BOUNDS_TOLERANCE
        and float(item["y"]) >= -MAP_BOUNDS_TOLERANCE
        and float(item["x"]) + float(item["w"]) <= map_size + MAP_BOUNDS_TOLERANCE
        and float(item["y"]) + float(item["h"]) <= map_size + MAP_BOUNDS_TOLERANCE
        for item in rectangles
    )
    room_sizes = dimensions_positive and all(
        (
            float(room["w"]) >= float(spec.geometric.min_nested_size)
            and float(room["h"]) >= float(spec.geometric.min_nested_size)
        )
        if room.get("nested")
        else (
            float(spec.geometric.min_room_size) - 1e-6
            <= float(room["w"])
            <= float(spec.geometric.max_room_size) + 1e-6
            and float(spec.geometric.min_room_size) - 1e-6
            <= float(room["h"])
            <= float(spec.geometric.max_room_size) + 1e-6
        )
        for room in rooms
    )
    grid = float(spec.geometric.grid_snap)
    grid_aligned = geometry_finite and grid > 0 and all(
        abs(round(float(item[key]) / grid) * grid - float(item[key]))
        < GRID_ALIGNMENT_TOLERANCE
        for item in rectangles
        for key in ("x", "y", "w", "h")
    )

    valid_room_ids = {room.get("id") for room in rooms}
    valid_corridor_ids = {f"C:{index}" for index in range(len(corridors))}
    valid_references = valid_room_ids | valid_corridor_ids
    door_references = bool(doors) and all(
        len(set(door.get("room_ids") or [])) >= 2
        and all(reference in valid_references for reference in door.get("room_ids") or [])
        for door in doors
    )

    graph = _graph_diagnostics(rooms, corridors, doors, spec)
    trunk_present = any(corridor.get("type") == "trunk" for corridor in corridors)
    dominant_present = any(room.get("room_type") == "dominant" for room in rooms)
    nested_present = any(room.get("nested") for room in rooms)

    technical_flags = {
        "structure_geometry_nonempty": _flag(bool(rooms) and bool(rectangles)),
        "structure_geometry_finite": _flag(geometry_finite),
        "structure_dimensions_positive": _flag(dimensions_positive),
        "structure_within_map": _flag(within_map),
        "structure_door_references": _flag(door_references),
        "structure_connected": _flag(graph["connected"]),
        "structure_door_clearance": _flag(_door_clearance_ok(rooms, doors)),
    }
    layout_profile_flags = {
        "structure_room_sizes": _flag(room_sizes),
        "structure_grid_aligned": _flag(
            grid_aligned,
            details={"tolerance_m": GRID_ALIGNMENT_TOLERANCE},
        ),
        "structure_trunk_requirement": _flag(
            trunk_present,
            active=profile["require_trunk_corridor"],
        ),
        "structure_cycle_requirement": _flag(
            graph["beta"] >= 1,
            active=profile["require_cycle"],
            details={"beta": graph["beta"]},
        ),
        "structure_dominant_requirement": _flag(
            dominant_present,
            active=profile["require_dominant_room"],
        ),
        "structure_nested_requirement": _flag(
            nested_present,
            active=profile["require_nested_room"],
        ),
    }
    flags = {**technical_flags, **layout_profile_flags}
    choke = _choke_ratio(rooms, corridors, doors)
    return {
        "flags": flags,
        "technical_flags": technical_flags,
        "layout_profile_flags": layout_profile_flags,
        "valid_structure": _all_active(technical_flags),
        "meets_layout_profile": _all_active(layout_profile_flags),
        "profile": profile,
        "diagnostics": {
            "node_count": graph["node_count"],
            "edge_count": graph["edge_count"],
            "components": graph["components"],
            "beta": graph["beta"],
            **choke,
        },
    }


def evaluate_quality(
    metrics: Dict[str, Any],
    spec,
    choke_ratio: Any,
    *,
    config_valid: bool = True,
) -> Dict[str, Any]:
    values = {
        "quality_funnel_exposure": _finite_metric(metrics, "_raw_funnel_exp"),
        "quality_los_risk": _finite_metric(metrics, "m_longitudinal_visibility_proxy"),
        "quality_room_elongation": _finite_metric(metrics, "_raw_elongation"),
        "quality_circulation": (
            None
            if _finite_metric(metrics, "e_useful_area_ratio") is None
            else 1.0 - float(metrics["e_useful_area_ratio"])
        ),
        "quality_spatial_complexity": _finite_metric(metrics, "m_alignment_diversity"),
        "quality_corridor_coherence": _finite_metric(metrics, "e_branch_trunk_connection"),
        "quality_choke_ratio": float(choke_ratio) if _finite_number(choke_ratio) else None,
    }
    profile = quality_profile_for_spec(spec)
    flags = {}
    for name, value in values.items():
        mode = profile[name]["mode"]
        threshold = profile[name]["threshold"]
        if value is None:
            result = None
        elif mode == "max":
            result = value <= threshold
        elif mode == "min":
            result = value >= threshold
        else:
            result = threshold[0] <= value <= threshold[1]
        flags[name] = _flag(result, details={"value": value, "threshold": threshold})
    evaluable = bool(config_valid and all(item["value"] is not None for item in flags.values()))
    meets_profile = _all_active(flags) if evaluable else None
    return {
        "flags": flags,
        "profile": profile,
        "role": "exploratory_calibrated_profile",
        "quality_evaluable": evaluable,
        "meets_exploratory_quality_profile": meets_profile,
        "meets_quality_profile": meets_profile,
    }


def _metrics_evaluable(metrics: Dict[str, Any]) -> bool:
    return not _missing_metrics(metrics, CORE_CONTINUOUS_METRICS)


def evaluate_contract(
    rooms,
    corridors,
    doors,
    spec,
    *,
    generator_stats: Optional[Dict[str, Any]] = None,
    generated: bool = True,
    metrics: Optional[Dict[str, Any]] = None,
    scenario_report: Optional[Dict[str, Any]] = None,
    structure_profile: Optional[Dict[str, bool]] = None,
    evaluation_errors: Optional[list[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    errors = list(evaluation_errors or [])
    metrics_out = dict(metrics or {})
    if generated and metrics is None:
        try:
            from utils.metrics_core import calculate_metrics

            metrics_out = calculate_metrics(
                rooms,
                corridors,
                doors,
                spec,
                stats=generator_stats,
            )
        except Exception as exc:
            errors.append(
                _error(
                    "calculate_metrics",
                    exc,
                    "utils.metrics_core.calculate_metrics",
                    stage="metrics",
                )
            )
            metrics_out = {}
    errors.extend(metrics_out.pop("_evaluation_errors", []) or [])
    calculation_routes = metrics_out.pop("_calculation_routes", {}) or {}
    metrics_out = normalize_metric_names(metrics_out)
    nonfinite_metric_names = {
        name for name, value in metrics_out.items() if _is_nonfinite_number(value)
    }
    for name in nonfinite_metric_names:
        metrics_out[name] = None

    try:
        config = evaluate_config(spec)
    except Exception as exc:
        errors.append(_error("evaluate_config", exc, "utils.evaluation_contract.evaluate_config", stage="config"))
        config = {
            "flags": {"config_evaluation_completed": _flag(False)},
            "generation_flags": {"config_evaluation_completed": _flag(False)},
            "metric_flags": {"config_metric_evaluation_completed": _flag(False)},
            "quality_flags": {"config_quality_evaluation_completed": _flag(False)},
            "valid_config": False,
            "valid_metric_config": False,
            "valid_quality_config": False,
            "meets_door_reference_0813": False,
            "door_reference_m": DOOR_REFERENCE_METERS,
        }
    try:
        structure = evaluate_structure(rooms, corridors, doors, spec, structure_profile)
    except Exception as exc:
        errors.append(_error("evaluate_structure", exc, "utils.evaluation_contract.evaluate_structure", stage="structure"))
        structure = {
            "flags": {"structure_evaluation_completed": _flag(False)},
            "technical_flags": {"structure_evaluation_completed": _flag(False)},
            "layout_profile_flags": {"layout_profile_evaluation_completed": _flag(False)},
            "valid_structure": False,
            "meets_layout_profile": False,
            "profile": structure_profile or OFFICIAL_LAYOUT_PROFILE,
            "diagnostics": {
                "node_count": 0,
                "edge_count": 0,
                "components": 0,
                "beta": 0,
                "choke_count": 0,
                "total_units": 0,
                "choke_ratio": None,
            },
        }
    metrics_evaluable = bool(
        generated
        and config["valid_metric_config"]
        and _metrics_evaluable(metrics_out)
    )
    diagnostics_evaluable = bool(
        generated and not _missing_metrics(metrics_out, AUXILIARY_DIAGNOSTICS)
    )
    quality = evaluate_quality(
        metrics_out,
        spec,
        structure["diagnostics"].get("choke_ratio"),
        config_valid=config["valid_quality_config"],
    )
    if not generated:
        quality["quality_evaluable"] = False
        quality["meets_exploratory_quality_profile"] = None
        quality["meets_quality_profile"] = None

    existing_error_names = {item.get("name") for item in errors}
    for metric_name in _missing_metrics(metrics_out, CORE_CONTINUOUS_METRICS):
        if generated and metric_name not in existing_error_names:
            errors.append(_metric_error(metric_name, calculation_routes, "metrics"))
            existing_error_names.add(metric_name)
    for metric_name in _missing_metrics(metrics_out, AUXILIARY_DIAGNOSTICS):
        if generated and metric_name not in existing_error_names:
            errors.append(_auxiliary_metric_error(
                metric_name,
                calculation_routes,
                was_nonfinite=metric_name in nonfinite_metric_names,
            ))
            existing_error_names.add(metric_name)
    for flag_name, flag in quality["flags"].items():
        if generated and flag["value"] is None and flag_name not in existing_error_names:
            source_name = {
                "quality_funnel_exposure": "_raw_funnel_exp",
                "quality_los_risk": "m_longitudinal_visibility_proxy",
                "quality_room_elongation": "_raw_elongation",
                "quality_circulation": "e_useful_area_ratio",
                "quality_spatial_complexity": "m_alignment_diversity",
                "quality_corridor_coherence": "e_branch_trunk_connection",
                "quality_choke_ratio": "structure_choke_ratio",
            }[flag_name]
            errors.append(_metric_error(source_name, calculation_routes, "quality"))

    radar = radar_profile_evaluation(metrics_out)

    if scenario_report is None or not scenario_report.get("enabled", False):
        scenario_evaluable = True
        valid_scenario = True
        normalized_scenario = {
            "enabled": False,
            "evaluable": True,
            "pass": True,
            "reason": "No scenario requested.",
        }
    else:
        normalized_scenario = dict(scenario_report)
        scenario_evaluable = bool(normalized_scenario.get("evaluable", True))
        valid_scenario = bool(scenario_evaluable and normalized_scenario.get("pass", False))
        for item in normalized_scenario.get("evaluation_errors", []) or []:
            errors.append(item)

    valid_technical = bool(
        generated and config["valid_config"] and structure["valid_structure"]
    )
    accepted = bool(generated and valid_technical and valid_scenario)
    radar_profile = radar["radar_profile_seed"]
    penalized_score = (
        None
        if radar_profile is None
        else float(radar_profile) * float(valid_technical)
    )

    report = {
        "evaluation_contract_version": EVALUATION_CONTRACT_VERSION,
        "evaluation_contract_implementation_revision": EVALUATION_CONTRACT_IMPLEMENTATION_REVISION,
        "generated": bool(generated),
        "evaluable": metrics_evaluable,
        "metrics_evaluable": metrics_evaluable,
        "diagnostics_evaluable": diagnostics_evaluable,
        "quality_evaluable": bool(quality["quality_evaluable"]),
        "scenario_evaluable": scenario_evaluable,
        "valid_config": bool(config["valid_config"]),
        "valid_metric_config": bool(config["valid_metric_config"]),
        "valid_quality_config": bool(config["valid_quality_config"]),
        "valid_structure": bool(structure["valid_structure"]),
        "valid_technical": valid_technical,
        "valid_computational": valid_technical,
        "meets_layout_profile": bool(structure["meets_layout_profile"]),
        "meets_exploratory_quality_profile": quality[
            "meets_exploratory_quality_profile"
        ],
        "meets_quality_profile": quality["meets_quality_profile"],
        "valid_scenario": valid_scenario,
        "accepted": accepted,
        "meets_door_reference_0813": config["meets_door_reference_0813"],
        "config": config,
        "structure": structure,
        "quality": quality,
        "scenario": normalized_scenario,
        "metrics": metrics_out,
        "radar_evaluable": bool(radar["radar_evaluable"]),
        "radar_role": "exploratory_visual_summary",
        "radar_axes": radar["radar_axes"],
        "radar_profile_seed": radar_profile,
        "penalized_score_seed": penalized_score,
        "calculation_routes": calculation_routes,
        "evaluation_errors": errors,
        "deprecated_aliases": {
            "valid_computational": valid_technical,
            "valid_all": int(valid_technical),
            "is_valid": valid_technical,
            "valid_c8": (
                None
                if quality["meets_quality_profile"] is None
                else int(quality["meets_quality_profile"])
            ),
            "warning": (
                "Use valid_technical, meets_layout_profile, and "
                "meets_exploratory_quality_profile; aliases are retained only for migration."
            ),
        },
    }
    return sanitize_json_nonfinite(report)
