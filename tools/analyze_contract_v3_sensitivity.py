"""Sensitivity audit for contract 3.0 outputs.

This tool does not select an algorithm. It exposes how calibrated weights,
thresholds, and layout requirements change descriptive results.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import config as cfg


EXPOSURE_WEIGHT_SCENARIOS = {
    "equal": (1 / 3, 1 / 3, 1 / 3),
    "funnel_emphasis": (0.50, 0.25, 0.25),
    "visibility_emphasis": (0.25, 0.50, 0.25),
    "elongation_emphasis": (0.25, 0.25, 0.50),
}

TOPOLOGICAL_WEIGHT_SCENARIOS = {
    "depth_30": 0.30,
    "depth_50": 0.50,
    "depth_70": 0.70,
}

LAYOUT_FLAGS = (
    "structure_room_sizes",
    "structure_grid_aligned",
    "structure_trunk_requirement",
    "structure_cycle_requirement",
    "structure_dominant_requirement",
    "structure_nested_requirement",
)


def _number(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _mean(values: Iterable[Optional[float]]) -> Optional[float]:
    finite = [value for value in values if value is not None]
    return statistics.fmean(finite) if finite else None


def _rate(successes: int, total: int) -> Optional[float]:
    return successes / total if total else None


def _weighted(values: Tuple[float, ...], weights: Tuple[float, ...]) -> float:
    if len(values) != len(weights):
        raise ValueError("values and weights must have the same length")
    if not math.isclose(sum(weights), 1.0, abs_tol=1e-9):
        raise ValueError("weights must sum to one")
    return sum(value * weight for value, weight in zip(values, weights))


def _group_rows(rows: Iterable[Dict[str, str]]) -> Dict[Tuple[str, float], List[Dict[str, str]]]:
    grouped: Dict[Tuple[str, float], List[Dict[str, str]]] = defaultdict(list)
    for row in rows:
        scale = _number(row.get("map_size"))
        if scale is None:
            continue
        grouped[(row.get("algorithm", "unknown"), scale)].append(row)
    return dict(grouped)


def _layout_profile_pass(row: Dict[str, str], ignored: Optional[str] = None) -> bool:
    try:
        flags = json.loads(row.get("layout_profile_flags") or "{}")
    except json.JSONDecodeError:
        return False
    active = []
    for name in LAYOUT_FLAGS:
        if name == ignored:
            continue
        report = flags.get(name, {})
        if report.get("active", True):
            active.append(report.get("value") is True)
    return bool(active) and all(active)


def _quality_pass(row: Dict[str, str], factor: float) -> Optional[bool]:
    values = {
        "funnel": _number(row.get("m_funnel_exp")),
        "visibility": _number(row.get("m_longitudinal_visibility_proxy")),
        "elongation": _number(row.get("m_room_elongation")),
        "circulation": (
            None
            if _number(row.get("e_useful_area_ratio")) is None
            else 1.0 - float(row["e_useful_area_ratio"])
        ),
        "alignment": _number(row.get("m_alignment_diversity")),
        "branch_trunk": _number(row.get("e_branch_trunk_connection")),
        "choke_ratio": _number(row.get("structure_choke_ratio")),
    }
    if any(value is None for value in values.values()):
        return None

    max_factor = factor
    min_factor = 2.0 - factor
    max_thresholds = {
        "funnel": min(1.0, cfg.MAX_FUNNEL_EXP * max_factor),
        "visibility": min(1.0, cfg.MAX_LOS_RISK * max_factor),
        "elongation": min(1.0, cfg.MAX_ROOM_ELONGATION * max_factor),
        "circulation": min(1.0, cfg.MAX_CIRCULATION * max_factor),
    }
    min_thresholds = {
        "alignment": max(0.0, cfg.MIN_SPATIAL_COMPLEXITY * min_factor),
        "branch_trunk": max(0.0, cfg.MIN_CORRIDOR_COHERENCE * min_factor),
    }
    choke_min = max(0.0, cfg.MIN_CHOKE_RATIO * min_factor)
    choke_max = min(1.0, cfg.MAX_CHOKE_RATIO * max_factor)
    return bool(
        all(values[name] <= threshold for name, threshold in max_thresholds.items())
        and all(values[name] >= threshold for name, threshold in min_thresholds.items())
        and choke_min <= values["choke_ratio"] <= choke_max
    )


def analyze(rows: List[Dict[str, str]]) -> Dict[str, Any]:
    grouped = _group_rows(rows)
    groups: Dict[str, Any] = {}
    for (algorithm, scale), group_rows in sorted(grouped.items()):
        key = f"{algorithm}@{scale:g}"
        exposure = {}
        for scenario, weights in EXPOSURE_WEIGHT_SCENARIOS.items():
            values = []
            for row in group_rows:
                components = (
                    _number(row.get("m_funnel_exp")),
                    _number(row.get("m_longitudinal_visibility_proxy")),
                    _number(row.get("m_room_elongation")),
                )
                if all(value is not None for value in components):
                    values.append(_weighted(components, weights))
            exposure[scenario] = {"n": len(values), "mean": _mean(values)}

        topological = {}
        for scenario, depth_weight in TOPOLOGICAL_WEIGHT_SCENARIOS.items():
            values = []
            for row in group_rows:
                depth = _number(row.get("m_norm_depth"))
                between = _number(row.get("m_between_max"))
                if depth is not None and between is not None:
                    values.append(_weighted((depth, between), (depth_weight, 1 - depth_weight)))
            topological[scenario] = {"n": len(values), "mean": _mean(values)}

        layout = {
            "full_profile": _rate(
                sum(_layout_profile_pass(row) for row in group_rows),
                len(group_rows),
            )
        }
        for flag in LAYOUT_FLAGS:
            layout[f"without_{flag}"] = _rate(
                sum(_layout_profile_pass(row, ignored=flag) for row in group_rows),
                len(group_rows),
            )

        quality = {}
        for name, factor in (("strict_20pct", 0.8), ("baseline", 1.0), ("lenient_20pct", 1.2)):
            results = [_quality_pass(row, factor) for row in group_rows]
            evaluable = [result for result in results if result is not None]
            quality[name] = {
                "evaluable": len(evaluable),
                "pass": sum(result is True for result in evaluable),
                "rate": _rate(sum(result is True for result in evaluable), len(evaluable)),
            }

        groups[key] = {
            "rows": len(group_rows),
            "valid_technical_rate": _rate(
                sum(row.get("valid_technical") == "1" for row in group_rows),
                len(group_rows),
            ),
            "layout_requirement_ablation": layout,
            "quality_threshold_sensitivity": quality,
            "exposure_weight_sensitivity": exposure,
            "topological_weight_sensitivity": topological,
        }

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "analysis_role": "sensitivity_diagnostic_not_algorithm_selection",
        "rows": len(rows),
        "groups": groups,
    }


def _format(value: Optional[float]) -> str:
    return "N/A" if value is None else f"{value:.3f}"


def write_markdown(report: Dict[str, Any], path: Path) -> None:
    lines = [
        "# Auditoria de sensibilidad del contrato 3.0",
        "",
        "Este informe es diagnostico. No selecciona automaticamente un generador.",
        "",
        "| Grupo | Validez tecnica | Perfil completo | Sin recinto anidado | Calidad estricta | Calidad base | Calidad flexible |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, group in report["groups"].items():
        layout = group["layout_requirement_ablation"]
        quality = group["quality_threshold_sensitivity"]
        lines.append(
            f"| {key} | {_format(group['valid_technical_rate'])} | "
            f"{_format(layout['full_profile'])} | "
            f"{_format(layout['without_structure_nested_requirement'])} | "
            f"{_format(quality['strict_20pct']['rate'])} | "
            f"{_format(quality['baseline']['rate'])} | "
            f"{_format(quality['lenient_20pct']['rate'])} |"
        )
    lines.extend([
        "",
        "Los escenarios de pesos completos y la ablacion de cada requisito estan en `sensitivity_analysis.json`.",
        "Cambios amplios entre escenarios indican dependencia de decisiones calibradas y deben discutirse como limitacion.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audita sensibilidad de resultados 3.0")
    parser.add_argument("--input-csv", required=True)
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = Path(args.input_csv)
    output_dir = Path(args.output_dir)
    with input_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit("The input CSV contains no rows.")
    output_dir.mkdir(parents=True, exist_ok=False)
    report = analyze(rows)
    (output_dir / "sensitivity_analysis.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    write_markdown(report, output_dir / "sensitivity_report.md")
    print(f"Sensitivity output: {output_dir}")


if __name__ == "__main__":
    main()
