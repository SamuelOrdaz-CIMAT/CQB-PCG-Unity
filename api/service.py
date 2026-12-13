from __future__ import annotations

import base64
import json
import math
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


import generators.bsp as bsp_generator
from generators.partition_pack import generate_partition_structure
from generators.shape_grammar import generate_grammar_structure
from utils.evaluation_contract import (
    EVALUATION_CONTRACT_VERSION,
    evaluate_contract,
    sanitize_json_nonfinite,
)
from utils.exporter import compute_bounds, enrich_and_dedupe_doors
from utils.funnel_events import build_funnel_events
from utils.layout_spec import LayoutSpec
from utils.radar_axes import radar_axis_scores as compute_radar_axis_scores
from utils.renderer import render_map
from utils.spec_parser import parse_layout_instruction


OUTPUT_DIR = ROOT_DIR / "output"
# Shape Grammar es el método predeterminado; la API ejecuta el método pedido.
RUNTIME_ALGORITHM = "shape_grammar"
SUPPORTED_ALGORITHMS = ("bsp_baseline", "partition_pack", "shape_grammar")

ALGO_ALIASES = {
    "": RUNTIME_ALGORITHM,
    "shape_grammar": "shape_grammar",
    "grammar": "shape_grammar",
    "bsp": "bsp_baseline",
    "bsp_baseline": "bsp_baseline",
    "binary_space_partitioning": "bsp_baseline",
    "partition": "partition_pack",
    "partition_pack": "partition_pack",
}

OUTPUT_FOLDERS = {name: name for name in SUPPORTED_ALGORITHMS}


class UnsupportedAlgorithmError(ValueError):
    """Método de generación desconocido; no se sustituye por otro."""


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def apply_map_size(spec: LayoutSpec, value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    try:
        map_size = float(value)
    except (TypeError, ValueError):
        return None
    spec.geometric.map_size = clamp(map_size, 20.0, 120.0)
    return spec.geometric.map_size


def bool_value(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("1", "true", "yes", "si", "on")


def normalize_algo(value: Optional[str]) -> str:
    key = str(value or RUNTIME_ALGORITHM).strip().lower().replace("-", "_").replace(" ", "_")
    if key not in ALGO_ALIASES:
        raise UnsupportedAlgorithmError(
            f"Método no admitido: {value!r}. Use uno de {', '.join(SUPPORTED_ALGORITHMS)}."
        )
    return ALGO_ALIASES[key]


def output_algo_folder(algo: str) -> str:
    return OUTPUT_FOLDERS[normalize_algo(algo)]


def _rel_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT_DIR).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _output_url_for(rel_path: str) -> Optional[str]:
    rel = rel_path.replace("\\", "/")
    if rel == "output" or rel.startswith("output/"):
        return "/output/" + rel.removeprefix("output/").lstrip("/")
    return None


def _build_map_id(algo: str, seed: int) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    return f"{algo}_{seed}_{ts}"


def _metric(metrics: Dict[str, Any], *keys: str, default: float = 0.0) -> float:
    for key in keys:
        value = metrics.get(key)
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return default


def _optional_metric(metrics: Dict[str, Any], *keys: str) -> Optional[float]:
    for key in keys:
        value = metrics.get(key)
        if value is None:
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(numeric):
            return numeric
    return None


def _metrics_with_compat_aliases(metrics: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(metrics)
    out.setdefault("m_funnel_exp", metrics.get("_raw_funnel_exp"))
    out.setdefault("m_los_risk", metrics.get("_raw_los_risk"))
    out.setdefault("m_room_elongation", metrics.get("_raw_elongation"))
    out.setdefault("m_cycles", metrics.get("_raw_cycle_count"))
    out.setdefault("m_repair_burden", metrics.get("_raw_repair_burden"))
    return out


def score_breakdown(metrics: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "funnel_exp": metrics.get("_raw_funnel_exp", metrics.get("m_funnel_exp")),
        "los_risk": metrics.get("_raw_los_risk", metrics.get("m_los_risk")),
        "room_elongation": metrics.get("_raw_elongation", metrics.get("m_room_elongation")),
        "cycle_count": metrics.get("_raw_cycle_count", metrics.get("m_cycles")),
        "cycle_complexity": metrics.get("m_cycle_complexity"),
        "spatial_complexity": metrics.get("m_spatial_complexity"),
        "corridor_coherence": metrics.get("e_corridor_coherence"),
        "repair_burden": metrics.get("_raw_repair_burden", metrics.get("m_repair_burden")),
    }


def radar_axis_scores(metrics: Dict[str, Any]) -> Dict[str, float]:
    return compute_radar_axis_scores(metrics)


def _first_int(text: str, patterns) -> Optional[int]:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            if match.lastindex:
                return int(match.group(1))
            return 1
    return None


def normalize_scenario(value: Optional[str]) -> str:
    key = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "fatal_funnel": "fatal_funnel",
        "single_fatal_funnel": "fatal_funnel",
        "fatal_funnel_single": "fatal_funnel",
        "novice_funnel": "fatal_funnel",
        "funnel_novice": "fatal_funnel",
        "umbral_expuesto": "fatal_funnel",
        "embudo": "fatal_funnel",
        "embudo_fatal": "fatal_funnel",
    }
    return aliases.get(key, "")


def normalize_difficulty(value: Optional[str]) -> str:
    key = str(value or "").strip().lower()
    if key in ("novato", "novatos", "principiante", "principiantes", "basic", "basico", "básico", "novice"):
        return "novice"
    if key in ("intermedio", "intermediate"):
        return "intermediate"
    if key in ("avanzado", "advanced"):
        return "advanced"
    if re.search(r"\b(novatos?|principiantes?|novice|b[aá]sico)\b", key, flags=re.IGNORECASE):
        return "novice"
    if re.search(r"\b(intermedio|intermediate)\b", key, flags=re.IGNORECASE):
        return "intermediate"
    if re.search(r"\b(avanzado|advanced)\b", key, flags=re.IGNORECASE):
        return "advanced"
    return ""


def normalize_funnel_kind(value: Optional[str]) -> str:
    key = str(value or "any").strip().lower().replace("-", "_")
    if key in ("cross", "canonico", "canónico", "puerta_pasillo_puerta"):
        return "cross"
    if key in ("through", "room", "cuarto", "cuarto_profundo"):
        return "through"
    if key in ("enfilade", "enfilada", "linea", "linea_de_tiro"):
        return "enfilade"
    return "any"


def build_generation_control(
    instruction: str = "",
    scenario: Optional[str] = None,
    target_funnels: Optional[int] = None,
    funnel_kind: Optional[str] = None,
    difficulty: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a scenario-level acceptance contract for generated maps.

    This is intentionally separate from LayoutSpec. LayoutSpec controls geometry
    and thresholds; this object controls the didactic scenario selected after
    generation, for example "20 m map with exactly one pertinent funnel".
    """
    text = str(instruction or "").strip().lower()
    scenario_norm = normalize_scenario(scenario)
    difficulty_norm = normalize_difficulty(difficulty)
    funnel_kind_norm = normalize_funnel_kind(funnel_kind)

    if not scenario_norm and re.search(r"(fatal\s+funnel|funnel|embudo)", text, flags=re.IGNORECASE):
        scenario_norm = "fatal_funnel"

    if not difficulty_norm:
        difficulty_norm = normalize_difficulty(text)

    parsed_target = _first_int(text, [
        r"(\d+)\s*(?:fatal\s+)?funnels?",
        r"(\d+)\s*(?:embudos?|funnels?)",
        r"(?:un|una)\s+solo\s+(?:fatal\s+)?funnel",
        r"(?:un|una)\s+(?:fatal\s+)?funnel",
        r"(?:un|una)\s+solo\s+embudo",
        r"(?:un|una)\s+embudo",
    ])

    if target_funnels == "":
        target_funnels = None

    if target_funnels is None:
        target_funnels = parsed_target

    if scenario_norm == "fatal_funnel" and target_funnels is None:
        target_funnels = 1 if difficulty_norm == "novice" else 1

    enabled = bool(scenario_norm)
    try:
        target_value = max(0, int(target_funnels)) if target_funnels is not None else None
    except (TypeError, ValueError):
        target_value = None

    return {
        "enabled": enabled,
        "scenario": scenario_norm,
        "difficulty": difficulty_norm or None,
        "target_funnels": target_value,
        "funnel_kind": funnel_kind_norm,
    }


def evaluate_generation_control(
    funnel_data: Dict[str, Any],
    metrics: Dict[str, Any],
    control: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    if not control or not control.get("enabled"):
        return {
            "enabled": False,
            "evaluable": True,
            "pass": True,
            "reason": "Sin control de escenario.",
            "evaluation_errors": [],
        }

    scenario = control.get("scenario")
    if scenario != "fatal_funnel":
        return {
            "enabled": True,
            "evaluable": True,
            "scenario": scenario,
            "pass": False,
            "reason": f"Escenario no soportado: {scenario}",
            "evaluation_errors": [],
        }

    target = control.get("target_funnels")
    kind = normalize_funnel_kind(control.get("funnel_kind"))
    difficulty = control.get("difficulty")
    events = list(funnel_data.get("events") or [])
    pertinent = [e for e in events if e.get("pertinent")]

    if kind == "cross":
        selected = [e for e in pertinent if e.get("enfilade_kind") == "cross"]
    elif kind == "through":
        selected = [e for e in pertinent if e.get("enfilade_kind") == "through"]
    elif kind == "enfilade":
        selected = [e for e in pertinent if e.get("on_enfilade")]
    else:
        selected = pertinent

    actual = len(selected)
    if target is None:
        target_ok = actual > 0
    elif kind in ("cross", "through"):
        target_ok = actual == int(target) and len(pertinent) == int(target)
    else:
        target_ok = actual == int(target)

    novice_checks = {}
    evaluation_errors = []
    evaluable = True
    if difficulty == "novice":
        # A novice scenario should isolate one readable problem and avoid an
        # otherwise saturated layout. These are selection thresholds, not doctrine.
        required_metrics = {
            "los_risk_ok": (_optional_metric(metrics, "m_los_risk", "_raw_los_risk"), 0.75, "max"),
            "choke_pressure_ok": (_optional_metric(metrics, "m_choke_pressure"), 0.08, "max"),
            "corridor_coherence_ok": (_optional_metric(metrics, "e_corridor_coherence"), 0.50, "min"),
        }
        for name, (value, threshold, mode) in required_metrics.items():
            if value is None:
                novice_checks[name] = None
                evaluable = False
                evaluation_errors.append({
                    "stage": "scenario",
                    "name": name,
                    "error_type": "MetricNotEvaluable",
                    "message": "Required scenario metric is null or non-finite.",
                    "calculation_path": "api.service.evaluate_generation_control",
                    "affected_metrics": [name.removesuffix("_ok")],
                })
            elif mode == "max":
                novice_checks[name] = value <= threshold
            else:
                novice_checks[name] = value >= threshold
    novice_ok = evaluable and all(value is True for value in novice_checks.values()) if novice_checks else True

    passes = bool(evaluable and target_ok and novice_ok)
    reason = "OK"
    if not evaluable:
        reason = "scenario_metrics_not_evaluable"
    elif not target_ok:
        reason = (
            f"funnel_count={actual}, total_pertinent={len(pertinent)}, "
            f"target={target}, kind={kind}"
        )
    elif not novice_ok:
        failed = [name for name, ok in novice_checks.items() if not ok]
        reason = "novice_checks_failed=" + ",".join(failed)

    return {
        "enabled": True,
        "evaluable": evaluable,
        "scenario": scenario,
        "difficulty": difficulty,
        "funnel_kind": kind,
        "target_funnels": target,
        "actual_funnels": actual,
        "total_pertinent_funnels": len(pertinent),
        "pass": passes,
        "reason": reason,
        "novice_checks": novice_checks,
        "evaluation_errors": evaluation_errors,
    }


def compute_runtime_scenario_score(metrics: Dict[str, Any], spec: LayoutSpec) -> Dict[str, Any]:
    """Calcula el puntaje runtime sin sustituir métricas no evaluables."""
    eps = 1e-9

    max_funnel = max(float(spec.tactical.max_funnel_exp), eps)
    max_los = max(float(spec.tactical.max_los_risk), eps)
    max_elongation = max(float(spec.tactical.max_room_elongation), eps)

    required = {
        "funnel": _optional_metric(metrics, "_raw_funnel_exp", "m_funnel_exp"),
        "los": _optional_metric(metrics, "_raw_los_risk", "m_los_risk"),
        "elongation": _optional_metric(metrics, "_raw_elongation", "m_room_elongation"),
        "repair": _optional_metric(metrics, "_raw_repair_burden", "m_repair_burden"),
        "cycle_complexity": _optional_metric(metrics, "m_cycle_complexity"),
        "spatial": _optional_metric(metrics, "m_spatial_complexity"),
        "coherence": _optional_metric(metrics, "e_corridor_coherence"),
    }
    missing = [name for name, value in required.items() if value is None]
    if missing:
        return {
            "evaluable": False,
            "score": None,
            "evaluation_errors": [{
                "stage": "scenario",
                "name": "runtime_scenario_score",
                "error_type": "MetricNotEvaluable",
                "message": "Required runtime score metrics are null or non-finite.",
                "calculation_path": "api.service.compute_runtime_scenario_score",
                "affected_metrics": missing,
            }],
        }

    funnel = required["funnel"]
    los = required["los"]
    elongation = required["elongation"]
    repair = required["repair"]

    s_funnel = 1.0 - clamp(funnel / max_funnel, 0.0, 1.0)
    s_los = 1.0 - clamp(los / max_los, 0.0, 1.0)
    s_elongation = 1.0 - clamp(elongation / max_elongation, 0.0, 1.0)
    s_repair = 1.0 - clamp(repair, 0.0, 1.0)

    cycle_complexity = required["cycle_complexity"]
    s_cycles = clamp(cycle_complexity, 0.0, 1.0)

    min_spatial = max(float(spec.tactical.min_spatial_complexity), eps)
    min_coherence = max(float(spec.tactical.min_corridor_coherence), eps)
    s_spatial = clamp(required["spatial"] / min_spatial, 0.0, 1.0)
    s_coherence = clamp(required["coherence"] / min_coherence, 0.0, 1.0)

    weighted = (
        0.22 * s_funnel
        + 0.20 * s_los
        + 0.16 * s_elongation
        + 0.14 * s_cycles
        + 0.14 * s_spatial
        + 0.09 * s_coherence
        + 0.05 * s_repair
    )
    return {
        "evaluable": True,
        "score": round(clamp(weighted, 0.0, 1.0), 4),
        "evaluation_errors": [],
    }


def compute_tactical_score(metrics: Dict[str, Any], spec: LayoutSpec) -> Optional[float]:
    """Alias temporal del puntaje runtime."""
    return compute_runtime_scenario_score(metrics, spec)["score"]


def evaluate_generated_layout(
    rooms,
    corridors,
    doors,
    spec: LayoutSpec,
    *,
    generator_stats: Optional[Dict[str, Any]] = None,
    generated: bool = True,
    metrics: Optional[Dict[str, Any]] = None,
    scenario_report: Optional[Dict[str, Any]] = None,
    evaluation_errors: Optional[list[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Punto único de evaluación utilizado por la API runtime."""
    return evaluate_contract(
        rooms,
        corridors,
        doors,
        spec,
        generator_stats=generator_stats,
        generated=generated,
        metrics=metrics,
        scenario_report=scenario_report,
        evaluation_errors=evaluation_errors,
    )


def _with_runtime_score_requirement(
    scenario_report: Dict[str, Any],
    runtime_score_report: Dict[str, Any],
    min_score: float,
    required: bool,
) -> Dict[str, Any]:
    report = dict(scenario_report)
    report.setdefault("evaluation_errors", [])
    if not required:
        return report
    report["enabled"] = True
    report["runtime_score_required"] = True
    report["runtime_scenario_score"] = runtime_score_report["score"]
    report["min_score"] = min_score
    report["runtime_score_ok"] = (
        None
        if not runtime_score_report["evaluable"]
        else runtime_score_report["score"] >= min_score
    )
    report["evaluation_errors"] = (
        list(report["evaluation_errors"])
        + list(runtime_score_report["evaluation_errors"])
    )
    report["evaluable"] = bool(
        report.get("evaluable", True) and runtime_score_report["evaluable"]
    )
    report["pass"] = bool(
        report["evaluable"]
        and report.get("pass", True)
        and report["runtime_score_ok"] is True
    )
    if not runtime_score_report["evaluable"]:
        report["reason"] = "runtime_score_not_evaluable"
    elif report["runtime_score_ok"] is not True:
        report["reason"] = "runtime_score_below_minimum"
    return report


def _generate_structure(algo: str, spec: LayoutSpec):
    """Mismo despacho que ``tools.benchmark_algorithms._run_generation``."""
    if algo == "partition_pack":
        return generate_partition_structure(spec=spec)
    if algo == "shape_grammar":
        return generate_grammar_structure(spec=spec)
    if algo == "bsp_baseline":
        root, leaves = bsp_generator.generate_structure_with_root(spec=spec)
        return (
            leaves,
            bsp_generator.collect_corridors(root),
            bsp_generator.collect_adjacent_leaf_pairs(root),
        )
    raise UnsupportedAlgorithmError(f"Método no admitido: {algo!r}.")


def _render_reference_image(
    rooms,
    corridors,
    doors,
    choke_ids,
    funnel_events,
    algo: str,
    seed: int,
    map_id: str,
    spec: LayoutSpec,
    image_mode: str = "path",
    image_dir: Optional[Path | str] = None,
) -> Dict[str, Any]:
    out_dir = Path(image_dir) if image_dir else OUTPUT_DIR / "api" / algo / "imagenes"
    if not out_dir.is_absolute():
        out_dir = ROOT_DIR / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    abs_path = out_dir / f"{map_id}.png"
    rel_path = _rel_path(abs_path)

    render_map(
        rooms,
        corridors,
        doors,
        choke_ids=choke_ids,
        funnel_events=funnel_events,
        title=f"Mapa Tactico API {algo.upper()} (seed={seed})",
        save_path=str(abs_path),
        show=False,
        map_size=spec.geometric.map_size,
    )

    payload = {
        "id": map_id,
        "path": rel_path,
        "url": _output_url_for(rel_path),
        "mime": "image/png",
    }

    if image_mode == "base64":
        payload["base64"] = base64.b64encode(abs_path.read_bytes()).decode("ascii")

    return payload


def generate_cqb_plan(
    seed: Optional[int] = None,
    algo: str = RUNTIME_ALGORITHM,
    strict: bool = False,
    max_retries: int = 50,
    min_score: float = 0.40,
    spec: Optional[LayoutSpec] = None,
    include_image: bool = False,
    image_mode: str = "path",
    image_dir: Optional[Path | str] = None,
    generation_control: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    requested_algo = str(algo or RUNTIME_ALGORITHM).strip() or RUNTIME_ALGORITHM
    algo = normalize_algo(algo)
    image_mode = image_mode if image_mode in ("path", "base64") else "path"

    if seed is None:
        seed = random.randrange(0, 10**9)
    else:
        seed = int(seed)
    base_seed = int(seed)
    selected_seed = base_seed
    last_generated_seed: Optional[int] = None

    max_attempts = int(clamp(int(max_retries), 1, 200))
    min_score = clamp(float(min_score), 0.0, 1.0)
    spec = spec or LayoutSpec.from_config()
    generation_control = generation_control or {"enabled": False}
    attempts = 0
    evaluation_report: Dict[str, Any] = {}
    metrics: Dict[str, Any] = {}
    runtime_score_report = {"evaluable": False, "score": None, "evaluation_errors": []}
    generator_stats: Dict[str, Any] = {}
    rooms_data, corridors, doors = [], [], []
    funnel_data: Dict[str, Any] = {"events": [], "summary": {}}
    scenario_report = evaluate_generation_control(funnel_data, metrics, generation_control)
    generation_errors = []
    generated = False

    while attempts < max_attempts:
        attempts += 1
        selected_seed = base_seed + (attempts - 1)
        random.seed(selected_seed)
        try:
            leaves, corridors, pairs = _generate_structure(algo, spec)
            rooms_data, raw_doors, generator_stats = bsp_generator.generate_tactical_elements(
                leaves,
                corridors,
                pairs,
                spec=spec,
            )
            generator_stats = dict(generator_stats or {})
            doors, removed = enrich_and_dedupe_doors(
                raw_doors,
                rooms_data,
                corridors,
                spec.geometric.door_width,
            )
            generator_stats["deduped_doors_removed"] = removed
            generated = True
            last_generated_seed = selected_seed
        except Exception as exc:
            generated = False
            generation_errors.append({
                "stage": "generation",
                "name": "generate_cqb_plan",
                "error_type": type(exc).__name__,
                "message": str(exc),
                "calculation_path": "api.service.generate_cqb_plan",
                "affected_metrics": [],
                "attempt": attempts,
                "seed": selected_seed,
            })
            continue

        evaluation_report = evaluate_generated_layout(
            rooms_data,
            corridors,
            doors,
            spec,
            generator_stats=generator_stats,
            generated=True,
            evaluation_errors=generation_errors,
        )
        metrics = evaluation_report["metrics"]
        runtime_score_report = compute_runtime_scenario_score(metrics, spec)

        try:
            funnel_data = build_funnel_events(rooms_data, corridors, doors, spec)
            scenario_report = evaluate_generation_control(funnel_data, metrics, generation_control)
        except Exception as exc:
            scenario_report = {
                "enabled": bool(generation_control.get("enabled")),
                "evaluable": False,
                "pass": False,
                "reason": "scenario_evaluation_error",
                "evaluation_errors": [{
                    "stage": "scenario",
                    "name": "build_funnel_events",
                    "error_type": type(exc).__name__,
                    "message": str(exc),
                    "calculation_path": "utils.funnel_events.build_funnel_events",
                    "affected_metrics": [],
                }],
            }

        scenario_report = _with_runtime_score_requirement(
            scenario_report,
            runtime_score_report,
            min_score,
            required=bool(strict),
        )
        evaluation_report = evaluate_generated_layout(
            rooms_data,
            corridors,
            doors,
            spec,
            generator_stats=generator_stats,
            generated=True,
            metrics=metrics,
            scenario_report=scenario_report,
            evaluation_errors=evaluation_report["evaluation_errors"],
        )

        if evaluation_report["accepted"]:
            break

    if last_generated_seed is not None:
        selected_seed = last_generated_seed
    if evaluation_report:
        known_errors = {
            json.dumps(item, sort_keys=True, ensure_ascii=False)
            for item in evaluation_report.get("evaluation_errors", [])
        }
        for item in generation_errors:
            key = json.dumps(item, sort_keys=True, ensure_ascii=False)
            if key not in known_errors:
                evaluation_report.setdefault("evaluation_errors", []).append(item)
                known_errors.add(key)

    bounds = compute_bounds(rooms_data + corridors)
    if not evaluation_report:
        evaluation_report = evaluate_generated_layout(
            rooms_data,
            corridors,
            doors,
            spec,
            generator_stats=generator_stats,
            generated=generated,
            scenario_report=scenario_report,
            evaluation_errors=generation_errors,
        )
        metrics = evaluation_report["metrics"]
    map_id = _build_map_id(algo, int(selected_seed))
    metrics_out = _metrics_with_compat_aliases(metrics)
    runtime_score = runtime_score_report["score"]

    export_data = {
        "ok": bool(evaluation_report["accepted"]),
        "request_completed": True,
        "generated": bool(evaluation_report["generated"]),
        "accepted": bool(evaluation_report["accepted"]),
        "schema_version": "1.3",
        "evaluation_contract_version": EVALUATION_CONTRACT_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "meta": {
            "map_id": map_id,
            "title": f"Plano Tactico Generado por API ({algo.upper()})",
            "algorithm": algo,
            "requested_algorithm": requested_algo,
            "bounds": bounds,
            "generation_control": generation_control,
        },
        "params": {
            "MAP_SIZE": spec.geometric.map_size,
            "MIN_ROOM_SIZE": spec.geometric.min_room_size,
            "MAX_ROOM_SIZE": spec.geometric.max_room_size,
            "CORRIDOR_WIDTH_TRUNK": spec.functional.corridor_width_trunk,
            "CORRIDOR_WIDTH_BRANCH": spec.functional.corridor_width_branch,
            "DOOR_WIDTH": spec.geometric.door_width,
            "strict": bool(strict),
            "min_score": min_score,
            "max_retries": max_attempts,
        },
        "stats": {
            "room_count": len(rooms_data),
            "door_count": len(doors),
            "corridor_count": len(corridors),
            "seed": selected_seed,
            "base_seed": base_seed,
            "attempts": attempts,
            "generated": evaluation_report["generated"],
            "evaluable": evaluation_report["evaluable"],
            "metrics_evaluable": evaluation_report["metrics_evaluable"],
            "diagnostics_evaluable": evaluation_report["diagnostics_evaluable"],
            "quality_evaluable": evaluation_report["quality_evaluable"],
            "scenario_evaluable": evaluation_report["scenario_evaluable"],
            "valid_technical": evaluation_report["valid_technical"],
            "valid_computational": evaluation_report["valid_computational"],
            "meets_layout_profile": evaluation_report["meets_layout_profile"],
            "meets_exploratory_quality_profile": evaluation_report[
                "meets_exploratory_quality_profile"
            ],
            "meets_quality_profile": evaluation_report["meets_quality_profile"],
            "valid_scenario": evaluation_report["valid_scenario"],
            "accepted": evaluation_report["accepted"],
            "is_valid_academic": evaluation_report["valid_technical"],
            "strict_pass": evaluation_report["accepted"],
            "scenario_pass": evaluation_report["valid_scenario"],
            "scenario_report": scenario_report,
            "runtime_scenario_score": runtime_score,
            "scenario_score": runtime_score,
            "tactical_score": runtime_score,
            "score_breakdown": score_breakdown(metrics),
            "failure_reason": None,
            "generator_stats": generator_stats,
        },
        "evaluation": evaluation_report,
        "validation": {
            "is_valid": evaluation_report["deprecated_aliases"]["is_valid"],
            "valid_all": evaluation_report["deprecated_aliases"]["valid_all"],
            "valid_c8": evaluation_report["deprecated_aliases"]["valid_c8"],
            "warning": evaluation_report["deprecated_aliases"]["warning"],
        },
        "metrics": metrics_out,
        "radar_axes": evaluation_report["radar_axes"],
        "radar_profile_seed": evaluation_report["radar_profile_seed"],
        "penalized_score_seed": evaluation_report["penalized_score_seed"],
        "rooms": rooms_data,
        "corridors": corridors,
        "doors": doors,
        "funnel_events": funnel_data["events"],
        "funnel_summary": funnel_data["summary"],
        "push_points": [],
    }

    if include_image:
        choke_ids = []
        export_data["reference_image"] = _render_reference_image(
            rooms=rooms_data,
            corridors=corridors,
            doors=doors,
            choke_ids=choke_ids,
            funnel_events=funnel_data["events"],
            algo=algo,
            seed=int(selected_seed),
            map_id=map_id,
            spec=spec,
            image_mode=image_mode,
            image_dir=image_dir,
        )

    if not evaluation_report["generated"]:
        export_data["stats"]["failure_reason"] = "generation_failed"
    elif not evaluation_report["valid_technical"]:
        export_data["stats"]["failure_reason"] = (
            f"No se alcanzo validez tecnica en {max_attempts} intentos."
        )
    elif not evaluation_report["valid_scenario"]:
        export_data["stats"]["failure_reason"] = (
            f"No se alcanzo el control de escenario en {max_attempts} intentos "
            f"({scenario_report.get('reason', 'sin detalle')})."
        )

    if not evaluation_report["accepted"]:
        export_data["error"] = (
            export_data["stats"].get("failure_reason")
            or "La distribucion generada no fue aceptada por el contrato de evaluacion."
        )

    return sanitize_json_nonfinite(export_data)


def run_batch_pipeline(
    algo: str = RUNTIME_ALGORITHM,
    count: int = 5,
    base_seed: Optional[int] = None,
    strict: bool = False,
    max_retries: int = 50,
    min_score: float = 0.40,
    instruction: str = "",
    map_size: Optional[float] = None,
    scenario: str = "",
    target_funnels: Optional[int] = None,
    funnel_kind: str = "",
    difficulty: str = "",
    command: str = "generate_batch",
) -> Dict[str, Any]:
    algo = normalize_algo(algo)
    count = int(clamp(int(count), 1, 100))

    spec = LayoutSpec.from_config()
    parse_report = None
    if str(instruction or "").strip():
        spec, parse_report = parse_layout_instruction(str(instruction).strip(), spec)
    applied_map_size = apply_map_size(spec, map_size)
    generation_control = build_generation_control(
        instruction=str(instruction or ""),
        scenario=scenario,
        target_funnels=target_funnels,
        funnel_kind=funnel_kind,
        difficulty=difficulty,
    )

    algo_folder = output_algo_folder(algo)
    json_dir = OUTPUT_DIR / algo_folder / "json"
    image_dir = OUTPUT_DIR / algo_folder / "imagenes"
    json_dir.mkdir(parents=True, exist_ok=True)
    image_dir.mkdir(parents=True, exist_ok=True)

    items = []
    for idx in range(1, count + 1):
        seed = (int(base_seed) + (idx - 1)) if base_seed is not None else None
        plan = generate_cqb_plan(
            seed=seed,
            algo=algo,
            strict=bool(strict),
            max_retries=max_retries,
            min_score=min_score,
            spec=spec,
            include_image=True,
            image_mode="path",
            image_dir=image_dir,
            generation_control=generation_control,
        )

        if parse_report is not None:
            plan["meta"]["instruction"] = str(instruction or "")
            plan["meta"]["parse_report"] = parse_report

        json_path = json_dir / f"plano_tactico_{idx:02d}.json"
        json_path.write_text(json.dumps(plan, indent=4, ensure_ascii=False), encoding="utf-8")

        rel_json_path = _rel_path(json_path)
        items.append({
            "index": idx,
            "map_id": plan.get("meta", {}).get("map_id"),
            "seed": plan.get("stats", {}).get("seed"),
            "json_path": rel_json_path,
            "image_path": plan.get("reference_image", {}).get("path"),
            "image_url": plan.get("reference_image", {}).get("url"),
            "strict_pass": plan.get("stats", {}).get("strict_pass"),
            "generated": plan.get("stats", {}).get("generated"),
            "valid_computational": plan.get("stats", {}).get("valid_computational"),
            "valid_scenario": plan.get("stats", {}).get("valid_scenario"),
            "accepted": plan.get("stats", {}).get("accepted"),
            "scenario_score": plan.get("stats", {}).get("scenario_score"),
            "tactical_score": plan.get("stats", {}).get("tactical_score"),
        })

    return {
        "ok": True,
        "command": command,
        "algo": algo,
        "count": count,
        "strict": bool(strict),
        "min_score": float(min_score),
        "max_retries": int(max_retries),
        "output_root": f"output/{algo_folder}",
        "instruction": str(instruction or ""),
        "map_size": applied_map_size,
        "parse_report": parse_report,
        "generation_control": generation_control,
        "items": items,
    }


def read_json_file(path: Path | str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def map_item_from_json(json_abs_path: Path, rel_json_path: str, algo: str) -> Dict[str, Any]:
    data = read_json_file(json_abs_path)
    meta = data.get("meta", {}) if isinstance(data, dict) else {}
    stats = data.get("stats", {}) if isinstance(data, dict) else {}

    image_path = None
    ref_img = data.get("reference_image") if isinstance(data, dict) else None
    if isinstance(ref_img, dict):
        image_path = ref_img.get("path")

    if not image_path:
        image_candidate = rel_json_path.replace("/json/", "/imagenes/").rsplit(".", 1)[0] + ".png"
        image_abs = ROOT_DIR / image_candidate.replace("/", os.sep)
        if image_abs.is_file():
            image_path = image_candidate

    return {
        "path": rel_json_path,
        "algo": algo,
        "map_id": meta.get("map_id"),
        "title": meta.get("title"),
        "seed": stats.get("seed"),
        "strict_pass": stats.get("strict_pass"),
        "tactical_score": stats.get("tactical_score"),
        "image_path": image_path,
        "image_url": _output_url_for(image_path) if image_path else None,
    }


def _is_under(path: Path, root: Path) -> bool:
    try:
        return os.path.commonpath([str(path.resolve()), str(root.resolve())]) == str(root.resolve())
    except ValueError:
        return False


def resolve_output_file(path_value: str) -> Optional[Path]:
    if not path_value:
        return None
    candidate = Path(str(path_value).replace("\\", "/"))
    if not candidate.is_absolute():
        candidate = OUTPUT_DIR / candidate
    candidate = candidate.resolve()
    if not _is_under(candidate, OUTPUT_DIR):
        return None
    if not candidate.is_file():
        return None
    return candidate


def resolve_saved_map_abs_path(path_value: str) -> Optional[Path]:
    if not path_value:
        return None

    candidate = Path(str(path_value).replace("\\", "/"))
    if not candidate.is_absolute():
        candidate = ROOT_DIR / candidate
    candidate = candidate.resolve()

    if not _is_under(candidate, OUTPUT_DIR):
        return None
    if not candidate.is_file():
        return None
    if candidate.suffix.lower() != ".json":
        return None
    return candidate


def list_saved_maps(algo: str = "all", limit: int = 200) -> Dict[str, Any]:
    algo_param = str(algo or "all").lower().replace("-", "_")
    algo_options = list(SUPPORTED_ALGORITHMS)

    if algo_param == "all":
        algo_list = algo_options
    else:
        algo_list = [normalize_algo(algo_param)]

    limit = int(clamp(int(limit), 1, 1000))
    items = []
    evaluation_errors = []

    for algo_name in algo_list:
        json_dir = OUTPUT_DIR / output_algo_folder(algo_name) / "json"
        if not json_dir.is_dir():
            continue
        for json_abs_path in sorted(json_dir.glob("*.json")):
            rel_json_path = _rel_path(json_abs_path)
            try:
                items.append(map_item_from_json(json_abs_path, rel_json_path, algo_name))
            except Exception as exc:
                evaluation_errors.append({
                    "stage": "saved_map",
                    "name": "map_item_from_json",
                    "error_type": type(exc).__name__,
                    "message": str(exc),
                    "calculation_path": "api.service.list_saved_maps",
                    "affected_metrics": [],
                    "path": rel_json_path,
                })

    items.sort(key=lambda item: item.get("path", ""), reverse=True)
    items = items[:limit]

    return {
        "ok": True,
        "count": len(items),
        "items": items,
        "evaluation_errors": evaluation_errors,
    }


def load_saved_map(
    path: str = "",
    map_id: str = "",
    include_image: bool = False,
    image_mode: str = "path",
) -> tuple[Dict[str, Any], int]:
    image_mode = image_mode if image_mode in ("path", "base64") else "path"
    abs_path = resolve_saved_map_abs_path(path) if path else None
    evaluation_errors = []

    if abs_path is None and map_id:
        for candidate in OUTPUT_DIR.rglob("*.json"):
            try:
                data = read_json_file(candidate)
            except Exception as exc:
                evaluation_errors.append({
                    "stage": "saved_map",
                    "name": "read_json_file",
                    "error_type": type(exc).__name__,
                    "message": str(exc),
                    "calculation_path": "api.service.load_saved_map.map_id_search",
                    "affected_metrics": [],
                    "path": _rel_path(candidate),
                })
            if isinstance(data, dict) and data.get("meta", {}).get("map_id") == map_id:
                abs_path = candidate
                break

    if abs_path is None:
        return {
            "ok": False,
            "error": "Saved map not found. Provide valid path or map_id.",
            "evaluation_errors": evaluation_errors,
        }, 404

    try:
        data = read_json_file(abs_path)
    except Exception as ex:
        return {"ok": False, "error": f"Could not read saved map JSON: {ex}"}, 500

    rel_json_path = _rel_path(abs_path)
    data.setdefault("meta", {})
    data["meta"]["source"] = "saved"
    data["meta"]["source_path"] = rel_json_path
    data["load_evaluation_errors"] = evaluation_errors

    if include_image:
        ref = data.get("reference_image")
        path_from_json = ref.get("path") if isinstance(ref, dict) else None
        if not path_from_json:
            path_from_json = rel_json_path.replace("/json/", "/imagenes/").rsplit(".", 1)[0] + ".png"

        abs_img = ROOT_DIR / path_from_json.replace("/", os.sep)
        if abs_img.is_file() and _is_under(abs_img, OUTPUT_DIR):
            data["reference_image"] = {
                "id": data.get("meta", {}).get("map_id") or abs_path.stem,
                "path": path_from_json,
                "url": _output_url_for(path_from_json),
                "mime": "image/png",
            }
            if image_mode == "base64":
                data["reference_image"]["base64"] = base64.b64encode(abs_img.read_bytes()).decode("ascii")

    data["ok"] = True
    return data, 200
