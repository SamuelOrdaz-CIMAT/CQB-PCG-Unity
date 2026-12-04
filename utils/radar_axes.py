"""Sintesis radial exploratoria; no produce una clasificacion oficial."""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable


RADAR_EXPOSURE_CENTER = 0.25
RADAR_EXPOSURE_TOLERANCE = 0.15
RADAR_TOPOLOGICAL_CENTER = 0.50
RADAR_TOPOLOGICAL_TOLERANCE = 0.30
RADAR_PROFILE_WEIGHTS = {
    "exposure_balance": 0.25,
    "topological_complexity": 0.15,
    "spatial_richness": 0.30,
    "corridor_coherence": 0.30,
}

RADAR_AXES = (
    {
        "index": 1,
        "key": "exposure_balance",
        "label": "Balance del indice geometrico",
        "symbol": "R_BE",
        "source_metric": "m_geometric_exposure_index",
    },
    {
        "index": 2,
        "key": "topological_complexity",
        "label": "Indice topologico compuesto",
        "symbol": "R_CT",
        "source_metric": "m_topological_composite_index",
    },
    {
        "index": 3,
        "key": "spatial_richness",
        "label": "Diversidad de alineaciones",
        "symbol": "R_RE",
        "source_metric": "m_alignment_diversity",
    },
    {
        "index": 4,
        "key": "corridor_coherence",
        "label": "Conexion ramal-troncal",
        "symbol": "R_CP",
        "source_metric": "e_branch_trunk_connection",
    },
)

DIAGNOSTIC_METRICS = (
    "m_repair_burden",
    "m_cycle_complexity",
    "m_choke_pressure",
    "_raw_cycle_count",
    "_raw_choke_pressure_max",
    "_raw_geo_choke_count",
)


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def metric_value(metrics: Dict[str, Any], keys: str | Iterable[str], default: float = 0.0) -> float:
    if isinstance(keys, str):
        keys = (keys,)
    for key in keys:
        value = metrics.get(key)
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return float(default)


def radar_axis_scores(metrics: Dict[str, Any], ndigits: int | None = 4) -> Dict[str, float]:
    """Calcula los cuatro ejes oficiales del radar CQB en [0, 1]."""
    exposure = metric_value(
        metrics,
        ("m_geometric_exposure_index", "m_combat_exposure"),
        default=1.0,
    )
    topological = metric_value(
        metrics,
        ("m_topological_composite_index", "m_topological_complexity"),
        default=0.0,
    )
    spatial = metric_value(
        metrics,
        ("m_alignment_diversity", "m_spatial_complexity"),
        default=0.0,
    )
    coherence = metric_value(
        metrics,
        ("e_branch_trunk_connection", "e_corridor_coherence"),
        default=0.0,
    )

    values = {
        "exposure_balance": clamp01(
            1.0 - abs(exposure - RADAR_EXPOSURE_CENTER) / RADAR_EXPOSURE_TOLERANCE
        ),
        "topological_complexity": clamp01(
            1.0 - abs(topological - RADAR_TOPOLOGICAL_CENTER) / RADAR_TOPOLOGICAL_TOLERANCE
        ),
        "spatial_richness": clamp01(spatial),
        "corridor_coherence": clamp01(coherence),
    }
    if ndigits is None:
        return values
    return {key: round(value, ndigits) for key, value in values.items()}


def radar_profile_evaluation(metrics: Dict[str, Any], ndigits: int | None = 4) -> Dict[str, Any]:
    required = {
        "m_geometric_exposure_index": "m_combat_exposure",
        "m_topological_composite_index": "m_topological_complexity",
        "m_alignment_diversity": "m_spatial_complexity",
        "e_branch_trunk_connection": "e_corridor_coherence",
    }
    values = {}
    for key, historical in required.items():
        value = metrics.get(key, metrics.get(historical))
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            numeric = float("nan")
        if not math.isfinite(numeric):
            return {
                "radar_evaluable": False,
                "radar_axes": {axis["key"]: None for axis in RADAR_AXES},
                "radar_profile_seed": None,
                "missing_metrics": [
                    item
                    for item, legacy in required.items()
                    if not _is_finite(metrics.get(item, metrics.get(legacy)))
                ],
            }
        values[key] = numeric
    axes = radar_axis_scores(values, ndigits=None)
    profile = sum(axes[key] * weight for key, weight in RADAR_PROFILE_WEIGHTS.items())
    if ndigits is not None:
        axes = {key: round(value, ndigits) for key, value in axes.items()}
        profile = round(profile, ndigits)
    return {
        "radar_evaluable": True,
        "radar_axes": axes,
        "radar_profile_seed": profile,
        "missing_metrics": [],
    }


def _is_finite(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False
