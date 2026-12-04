"""
Benchmark A/B para comparar algoritmos de generacion de mapas con mismas semillas.

Genera metricas base, ejes del radar CQB, validacion post-reparacion y
resumen agregado por algoritmo.

Uso rapido:
    python benchmark_algorithms.py --num-seeds 300

Algoritmos disponibles:
    - bsp_baseline
    - bsp_no_loop
    - bsp_more_secondary_doors
    - partition_pack
    - shape_grammar
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import shlex
import statistics
import sys
import time
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Add parent directory to path to allow importing from the root (config, utils, etc)
sys.path.append(str(Path(__file__).resolve().parent.parent))

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

import config as cfg
import generators.bsp as generator
import pandas as pd



@dataclass
class MetricRow:
    algorithm: str
    seed: int
    map_size: float
    configuration: str
    requested: int
    generated: int
    generation_ms: Optional[float]
    rooms: int
    corridors: int
    doors: int
    graph_nodes: int
    graph_edges: int
    graph_components: int
    graph_beta: int
    structure_choke_ratio: Optional[float]
    trunk_count: int
    branch_count: int
    doors_normal: int
    doors_forced: int
    doors_emergency: int
    doors_loop_guarantee: int
    doors_nested_forced: int
    m_norm_depth: Optional[float]
    m_between_max: Optional[float]
    m_longitudinal_visibility_proxy: Optional[float]
    m_geometric_exposure_index: Optional[float]
    m_topological_composite_index: Optional[float]
    m_alignment_diversity: Optional[float]
    e_useful_area_ratio: Optional[float]
    e_branch_trunk_connection: Optional[float]
    m_combat_exposure: Optional[float]
    m_topological_complexity: Optional[float]
    m_spatial_complexity: Optional[float]
    m_cycle_complexity: Optional[float]
    m_choke_pressure: Optional[float]
    m_repair_burden: Optional[float]
    m_funnel_exp: Optional[float]
    m_funnel_exp_geom: Optional[float]
    m_los_risk: Optional[float]
    m_room_elongation: Optional[float]
    funnel_count_geom: Optional[int]
    funnel_count_los: Optional[int]
    funnel_rejections: int
    e_space_ratio: Optional[float]
    e_corridor_coherence: Optional[float]
    metrics_evaluable: int
    diagnostics_evaluable: int
    quality_evaluable: int
    scenario_evaluable: int
    valid_config: int
    valid_metric_config: int
    valid_quality_config: int
    valid_structure: int
    valid_technical: int
    valid_computational: int
    meets_layout_profile: int
    meets_exploratory_quality_profile: Optional[int]
    meets_quality_profile: Optional[int]
    valid_scenario: int
    accepted: int
    radar_evaluable: int
    radar_exposure_balance: Optional[float]
    radar_topological_complexity: Optional[float]
    radar_spatial_richness: Optional[float]
    radar_corridor_coherence: Optional[float]
    radar_profile_seed: Optional[float]
    penalized_score_seed: Optional[float]
    evaluation_errors: str
    config_flags: str
    structure_flags: str
    technical_structure_flags: str
    layout_profile_flags: str
    quality_flags: str
    valid_sizes: Optional[int]
    valid_funnel: Optional[int]
    valid_connected: Optional[int]
    valid_beta: Optional[int]
    valid_c8: Optional[int]
    valid_all: int


@dataclass
class AlgorithmSpec:
    name: str
    description: str
    overrides: Dict[str, object]


ALGORITHMS: Dict[str, AlgorithmSpec] = {
    "bsp_baseline": AlgorithmSpec(
        name="bsp_baseline",
        description="Configuración actual del generador BSP",
        overrides={},
    ),
    "bsp_no_loop": AlgorithmSpec(
        name="bsp_no_loop",
        description="BSP sin garantía de ciclo (LOOP_GUARANTEE=False)",
        overrides={"LOOP_GUARANTEE": False},
    ),
    "bsp_more_secondary_doors": AlgorithmSpec(
        name="bsp_more_secondary_doors",
        description="BSP con mayor probabilidad de segunda puerta a corredor",
        overrides={"CORRIDOR_SECOND_DOOR_PROB": 0.45},
    ),
    "partition_pack": AlgorithmSpec(
        name="partition_pack",
        description="Partition-Pack: partición de áreas + strip packing (bottom-up)",
        overrides={},
    ),
    "shape_grammar": AlgorithmSpec(
        name="shape_grammar",
        description="Shape Grammar: reglas de producción iterativas sobre formas",
        overrides={},
    ),
}


@contextmanager
def temporary_cfg_overrides(overrides: Dict[str, object]):
    original_values = {}
    try:
        for key, value in overrides.items():
            original_values[key] = getattr(cfg, key)
            setattr(cfg, key, value)
        yield
    finally:
        for key, value in original_values.items():
            setattr(cfg, key, value)


from utils.evaluation_contract import EVALUATION_CONTRACT_VERSION, evaluate_contract
from utils.exporter import enrich_and_dedupe_doors
from utils.layout_spec import LayoutSpec
from utils.radar_axes import RADAR_AXES
from utils.run_manifest import build_manifest, write_manifest


def _compute_metrics(
    rooms: List[dict],
    corridors: List[dict],
    doors: List[dict],
    stats: dict = None,
    spec: LayoutSpec = None,
    precomputed_metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    spec = spec or LayoutSpec.from_config()
    evaluation = evaluate_contract(
        rooms,
        corridors,
        doors,
        spec,
        generator_stats=stats,
        generated=True,
        metrics=precomputed_metrics,
    )
    metrics = evaluation["metrics"]
    structure_flags = evaluation["structure"]["flags"]
    quality_flags = evaluation["quality"]["flags"]

    def value(key):
        raw = metrics.get(key)
        try:
            numeric = float(raw)
        except (TypeError, ValueError):
            return None
        return numeric if math.isfinite(numeric) else None

    def quality_alias(key):
        raw = quality_flags[key]["value"]
        return None if raw is None else int(raw)

    return {
        "graph_nodes": int(evaluation["structure"]["diagnostics"]["node_count"]),
        "graph_edges": int(evaluation["structure"]["diagnostics"]["edge_count"]),
        "graph_components": int(evaluation["structure"]["diagnostics"]["components"]),
        "graph_beta": int(evaluation["structure"]["diagnostics"]["beta"]),
        "structure_choke_ratio": evaluation["structure"]["diagnostics"]["choke_ratio"],
        "trunk_count": int(metrics.get("_raw_trunk_count", 0) or 0),
        "branch_count": int(metrics.get("_raw_branch_count", 0) or 0),
        "doors_normal": int((stats or {}).get("doors_normal", 0)),
        "doors_forced": int((stats or {}).get("doors_forced", 0)),
        "doors_emergency": int((stats or {}).get("doors_emergency", 0)),
        "doors_loop_guarantee": int((stats or {}).get("doors_loop_guarantee", 0)),
        "doors_nested_forced": int((stats or {}).get("doors_nested_forced", 0)),
        "m_norm_depth": value("_raw_norm_depth"),
        "m_between_max": value("_raw_between_max"),
        "m_longitudinal_visibility_proxy": value("m_longitudinal_visibility_proxy"),
        "m_geometric_exposure_index": value("m_geometric_exposure_index"),
        "m_topological_composite_index": value("m_topological_composite_index"),
        "m_alignment_diversity": value("m_alignment_diversity"),
        "e_useful_area_ratio": value("e_useful_area_ratio"),
        "e_branch_trunk_connection": value("e_branch_trunk_connection"),
        "m_combat_exposure": value("m_combat_exposure"),
        "m_topological_complexity": value("m_topological_complexity"),
        "m_spatial_complexity": value("m_spatial_complexity"),
        "m_cycle_complexity": value("m_cycle_complexity"),
        "m_choke_pressure": value("m_choke_pressure"),
        "m_repair_burden": value("m_repair_burden"),
        "e_space_ratio": value("e_space_ratio"),
        "e_corridor_coherence": value("e_corridor_coherence"),
        "m_funnel_exp": value("_raw_funnel_exp"),
        "m_funnel_exp_geom": value("_raw_funnel_exp_geom"),
        "funnel_count_geom": metrics.get("_raw_funnel_count_geom"),
        "funnel_count_los": metrics.get("_raw_funnel_count_los"),
        "funnel_rejections": int((stats or {}).get("rejected_fatal_funnel", 0)),
        "m_los_risk": value("_raw_los_risk"),
        "m_room_elongation": value("_raw_elongation"),
        "e_circulation": None if value("e_space_ratio") is None else 1.0 - value("e_space_ratio"),
        "valid_sizes": int(structure_flags["structure_room_sizes"]["value"]),
        "valid_connected": int(structure_flags["structure_connected"]["value"]),
        "valid_beta": int(structure_flags["structure_cycle_requirement"]["value"]),
        "valid_funnel": quality_alias("quality_funnel_exposure"),
        "valid_c8": evaluation["deprecated_aliases"]["valid_c8"],
        "valid_all": int(evaluation["valid_computational"]),
        "_raw_beta": evaluation["structure"]["diagnostics"]["beta"],
        "_raw_components": evaluation["structure"]["diagnostics"]["components"],
        "_evaluation": evaluation,
    }


def _metric_row_from_success(
    algorithm: str,
    seed: int,
    generation_ms: float,
    rooms: List[dict],
    corridors: List[dict],
    doors: List[dict],
    values: Dict[str, Any],
    spec: LayoutSpec,
) -> MetricRow:
    evaluation = values["_evaluation"]
    axes = evaluation["radar_axes"]
    return MetricRow(
        algorithm=algorithm,
        seed=seed,
        map_size=float(spec.geometric.map_size),
        configuration=json.dumps(spec.to_dict(), ensure_ascii=False, sort_keys=True),
        requested=1,
        generated=1,
        generation_ms=generation_ms,
        rooms=len(rooms),
        corridors=len(corridors),
        doors=len(doors),
        graph_nodes=values["graph_nodes"],
        graph_edges=values["graph_edges"],
        graph_components=values["graph_components"],
        graph_beta=values["graph_beta"],
        structure_choke_ratio=values["structure_choke_ratio"],
        trunk_count=values["trunk_count"],
        branch_count=values["branch_count"],
        doors_normal=values["doors_normal"],
        doors_forced=values["doors_forced"],
        doors_emergency=values["doors_emergency"],
        doors_loop_guarantee=values["doors_loop_guarantee"],
        doors_nested_forced=values["doors_nested_forced"],
        m_norm_depth=values["m_norm_depth"],
        m_between_max=values["m_between_max"],
        m_longitudinal_visibility_proxy=values["m_longitudinal_visibility_proxy"],
        m_geometric_exposure_index=values["m_geometric_exposure_index"],
        m_topological_composite_index=values["m_topological_composite_index"],
        m_alignment_diversity=values["m_alignment_diversity"],
        e_useful_area_ratio=values["e_useful_area_ratio"],
        e_branch_trunk_connection=values["e_branch_trunk_connection"],
        m_combat_exposure=values["m_combat_exposure"],
        m_topological_complexity=values["m_topological_complexity"],
        m_spatial_complexity=values["m_spatial_complexity"],
        m_cycle_complexity=values["m_cycle_complexity"],
        m_choke_pressure=values["m_choke_pressure"],
        m_repair_burden=values["m_repair_burden"],
        m_funnel_exp=values["m_funnel_exp"],
        m_funnel_exp_geom=values["m_funnel_exp_geom"],
        m_los_risk=values["m_los_risk"],
        m_room_elongation=values["m_room_elongation"],
        funnel_count_geom=values["funnel_count_geom"],
        funnel_count_los=values["funnel_count_los"],
        funnel_rejections=values["funnel_rejections"],
        e_space_ratio=values["e_space_ratio"],
        e_corridor_coherence=values["e_corridor_coherence"],
        metrics_evaluable=int(evaluation["metrics_evaluable"]),
        diagnostics_evaluable=int(evaluation["diagnostics_evaluable"]),
        quality_evaluable=int(evaluation["quality_evaluable"]),
        scenario_evaluable=int(evaluation["scenario_evaluable"]),
        valid_config=int(evaluation["valid_config"]),
        valid_metric_config=int(evaluation["valid_metric_config"]),
        valid_quality_config=int(evaluation["valid_quality_config"]),
        valid_structure=int(evaluation["valid_structure"]),
        valid_technical=int(evaluation["valid_technical"]),
        valid_computational=int(evaluation["valid_computational"]),
        meets_layout_profile=int(evaluation["meets_layout_profile"]),
        meets_exploratory_quality_profile=(
            None
            if evaluation["meets_exploratory_quality_profile"] is None
            else int(evaluation["meets_exploratory_quality_profile"])
        ),
        meets_quality_profile=(
            None
            if evaluation["meets_quality_profile"] is None
            else int(evaluation["meets_quality_profile"])
        ),
        valid_scenario=int(evaluation["valid_scenario"]),
        accepted=int(evaluation["accepted"]),
        radar_evaluable=int(evaluation["radar_evaluable"]),
        radar_exposure_balance=axes["exposure_balance"],
        radar_topological_complexity=axes["topological_complexity"],
        radar_spatial_richness=axes["spatial_richness"],
        radar_corridor_coherence=axes["corridor_coherence"],
        radar_profile_seed=evaluation["radar_profile_seed"],
        penalized_score_seed=evaluation["penalized_score_seed"],
        evaluation_errors=json.dumps(evaluation["evaluation_errors"], ensure_ascii=False),
        config_flags=json.dumps(evaluation["config"]["flags"], ensure_ascii=False),
        structure_flags=json.dumps(evaluation["structure"]["flags"], ensure_ascii=False),
        technical_structure_flags=json.dumps(
            evaluation["structure"]["technical_flags"],
            ensure_ascii=False,
        ),
        layout_profile_flags=json.dumps(
            evaluation["structure"]["layout_profile_flags"],
            ensure_ascii=False,
        ),
        quality_flags=json.dumps(evaluation["quality"]["flags"], ensure_ascii=False),
        valid_sizes=values["valid_sizes"],
        valid_funnel=values["valid_funnel"],
        valid_connected=values["valid_connected"],
        valid_beta=values["valid_beta"],
        valid_c8=values["valid_c8"],
        valid_all=values["valid_all"],
    )


def _metric_row_from_failure(
    algorithm: str,
    seed: int,
    spec: LayoutSpec,
    exc: BaseException,
) -> MetricRow:
    error = {
        "stage": "generation",
        "name": "benchmark_generation",
        "error_type": type(exc).__name__,
        "message": str(exc),
        "calculation_path": "tools.benchmark_algorithms._run_generation",
        "affected_metrics": [],
    }
    evaluation = evaluate_contract(
        [],
        [],
        [],
        spec,
        generated=False,
        evaluation_errors=[error],
    )
    axes = evaluation["radar_axes"]
    return MetricRow(
        algorithm=algorithm,
        seed=seed,
        map_size=float(spec.geometric.map_size),
        configuration=json.dumps(spec.to_dict(), ensure_ascii=False, sort_keys=True),
        requested=1,
        generated=0,
        generation_ms=None,
        rooms=0,
        corridors=0,
        doors=0,
        graph_nodes=0,
        graph_edges=0,
        graph_components=0,
        graph_beta=0,
        structure_choke_ratio=None,
        trunk_count=0,
        branch_count=0,
        doors_normal=0,
        doors_forced=0,
        doors_emergency=0,
        doors_loop_guarantee=0,
        doors_nested_forced=0,
        m_norm_depth=None,
        m_between_max=None,
        m_longitudinal_visibility_proxy=None,
        m_geometric_exposure_index=None,
        m_topological_composite_index=None,
        m_alignment_diversity=None,
        e_useful_area_ratio=None,
        e_branch_trunk_connection=None,
        m_combat_exposure=None,
        m_topological_complexity=None,
        m_spatial_complexity=None,
        m_cycle_complexity=None,
        m_choke_pressure=None,
        m_repair_burden=None,
        m_funnel_exp=None,
        m_funnel_exp_geom=None,
        m_los_risk=None,
        m_room_elongation=None,
        funnel_count_geom=None,
        funnel_count_los=None,
        funnel_rejections=0,
        e_space_ratio=None,
        e_corridor_coherence=None,
        metrics_evaluable=0,
        diagnostics_evaluable=0,
        quality_evaluable=0,
        scenario_evaluable=int(evaluation["scenario_evaluable"]),
        valid_config=int(evaluation["valid_config"]),
        valid_metric_config=int(evaluation["valid_metric_config"]),
        valid_quality_config=int(evaluation["valid_quality_config"]),
        valid_structure=0,
        valid_technical=0,
        valid_computational=0,
        meets_layout_profile=0,
        meets_exploratory_quality_profile=None,
        meets_quality_profile=None,
        valid_scenario=int(evaluation["valid_scenario"]),
        accepted=0,
        radar_evaluable=0,
        radar_exposure_balance=axes["exposure_balance"],
        radar_topological_complexity=axes["topological_complexity"],
        radar_spatial_richness=axes["spatial_richness"],
        radar_corridor_coherence=axes["corridor_coherence"],
        radar_profile_seed=None,
        penalized_score_seed=None,
        evaluation_errors=json.dumps(evaluation["evaluation_errors"], ensure_ascii=False),
        config_flags=json.dumps(evaluation["config"]["flags"], ensure_ascii=False),
        structure_flags=json.dumps(evaluation["structure"]["flags"], ensure_ascii=False),
        technical_structure_flags=json.dumps(
            evaluation["structure"]["technical_flags"],
            ensure_ascii=False,
        ),
        layout_profile_flags=json.dumps(
            evaluation["structure"]["layout_profile_flags"],
            ensure_ascii=False,
        ),
        quality_flags=json.dumps(evaluation["quality"]["flags"], ensure_ascii=False),
        valid_sizes=None,
        valid_funnel=None,
        valid_connected=None,
        valid_beta=None,
        valid_c8=None,
        valid_all=0,
    )


def _run_generation(    seed: int,
    overrides: Dict[str, object],
    generator_name: str = "bsp",
) -> Tuple[List[dict], List[dict], List[dict], float, dict, LayoutSpec]:
    with temporary_cfg_overrides(overrides):
        random.seed(seed)
        spec = LayoutSpec.from_config()
        start = time.perf_counter()
        if generator_name.startswith("partition_pack"):
            from generators.partition_pack import generate_partition_structure
            leaves, corridors, adjacent_pairs = generate_partition_structure(spec=spec)
        elif generator_name.startswith("shape_grammar"):
            from generators.shape_grammar import generate_grammar_structure
            leaves, corridors, adjacent_pairs = generate_grammar_structure(spec=spec)
        else:
            root, leaves = generator.generate_structure_with_root(spec=spec)
            corridors = generator.collect_corridors(root)
            adjacent_pairs = generator.collect_adjacent_leaf_pairs(root)
        rooms, doors, stats = generator.generate_tactical_elements(leaves, corridors, adjacent_pairs, spec=spec)
        # Enriquecer puertas con room_ids (spatial discovery) para grafo correcto
        doors, _ = enrich_and_dedupe_doors(doors, rooms, corridors, spec.geometric.door_width)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
    return rooms, corridors, doors, elapsed_ms, stats, spec


def _percentile(sorted_values: List[float], percentile_value: float) -> Optional[float]:
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]

    index = (len(sorted_values) - 1) * percentile_value
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return sorted_values[int(index)]
    lower_value = sorted_values[lower]
    upper_value = sorted_values[upper]
    fraction = index - lower
    return lower_value + (upper_value - lower_value) * fraction


def _aggregate_metric(rows: List[MetricRow], field: str) -> Dict[str, float]:
    values = []
    for row in rows:
        value = getattr(row, field)
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(numeric):
            values.append(numeric)
    sorted_values = sorted(values)
    return {
        "n": len(values),
        "mean": statistics.fmean(values) if values else None,
        "stdev": statistics.pstdev(values) if len(values) > 1 else None,
        "median": statistics.median(values) if values else None,
        "p10": _percentile(sorted_values, 0.10),
        "p90": _percentile(sorted_values, 0.90),
    }


def _write_per_seed_csv(rows: List[MetricRow], output_file: Path) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].__dict__.keys())

    with output_file.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row.__dict__)


def _write_summary_csv(summary: Dict[str, Dict[str, float]], output_file: Path) -> None:
    sorted_algorithms = sorted(summary.keys())
    if not sorted_algorithms:
        return

    fieldnames = ["algorithm"] + list(next(iter(summary.values())).keys())

    with output_file.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for algorithm in sorted_algorithms:
            row = {"algorithm": algorithm}
            row.update(summary[algorithm])
            writer.writerow(row)


def _build_summary(rows: List[MetricRow]) -> Dict[str, Dict[str, float]]:
    from collections import defaultdict
    grouped: Dict[str, List[MetricRow]] = defaultdict(list)
    for row in rows:
        grouped[row.algorithm].append(row)

    summary: Dict[str, Dict[str, float]] = {}
    for algorithm, algorithm_rows in grouped.items():
        metric_visibility = _aggregate_metric(
            algorithm_rows,
            "m_longitudinal_visibility_proxy",
        )
        metric_exposure = _aggregate_metric(
            algorithm_rows,
            "m_geometric_exposure_index",
        )
        metric_topological = _aggregate_metric(
            algorithm_rows,
            "m_topological_composite_index",
        )
        metric_alignment = _aggregate_metric(algorithm_rows, "m_alignment_diversity")
        metric_useful_area = _aggregate_metric(algorithm_rows, "e_useful_area_ratio")
        metric_branch_trunk = _aggregate_metric(
            algorithm_rows,
            "e_branch_trunk_connection",
        )
        metric_combat = _aggregate_metric(algorithm_rows, "m_combat_exposure")
        metric_topo = _aggregate_metric(algorithm_rows, "m_topological_complexity")
        metric_spatial = _aggregate_metric(algorithm_rows, "m_spatial_complexity")
        metric_cycle = _aggregate_metric(algorithm_rows, "m_cycle_complexity")
        metric_choke = _aggregate_metric(algorithm_rows, "m_choke_pressure")
        metric_repair = _aggregate_metric(algorithm_rows, "m_repair_burden")
        metric_funnel = _aggregate_metric(algorithm_rows, "m_funnel_exp")
        metric_funnel_geom = _aggregate_metric(algorithm_rows, "m_funnel_exp_geom")
        metric_los = _aggregate_metric(algorithm_rows, "m_los_risk")
        metric_elongation = _aggregate_metric(algorithm_rows, "m_room_elongation")
        metric_funnel_count = _aggregate_metric(algorithm_rows, "funnel_count_los")
        metric_funnel_rejections = _aggregate_metric(algorithm_rows, "funnel_rejections")
        metric_generation = _aggregate_metric(algorithm_rows, "generation_ms")
        metric_space_ratio = _aggregate_metric(algorithm_rows, "e_space_ratio")
        metric_corridor_coherence = _aggregate_metric(algorithm_rows, "e_corridor_coherence")
        
        requested = sum(row.requested for row in algorithm_rows)
        generated = sum(row.generated for row in algorithm_rows)
        metrics_evaluable = sum(row.metrics_evaluable for row in algorithm_rows)
        diagnostics_evaluable = sum(row.diagnostics_evaluable for row in algorithm_rows)
        valid_technical = sum(row.valid_technical for row in algorithm_rows)
        valid_computational = sum(row.valid_computational for row in algorithm_rows)
        meets_layout_profile = sum(row.meets_layout_profile for row in algorithm_rows)
        quality_evaluable = sum(row.quality_evaluable for row in algorithm_rows)
        meets_quality = sum(
            int(row.meets_quality_profile)
            for row in algorithm_rows
            if row.meets_quality_profile is not None
        )
        accepted = sum(row.accepted for row in algorithm_rows)
        radar_main = _aggregate_metric(algorithm_rows, "radar_profile_seed")
        radar_conditional = _aggregate_metric(
            [row for row in algorithm_rows if row.valid_computational],
            "radar_profile_seed",
        )
        penalized = _aggregate_metric(algorithm_rows, "penalized_score_seed")

        def rate(numerator, denominator):
            return numerator / denominator if denominator else None

        summary[algorithm] = {
            "requested_numerator": requested,
            "requested_denominator": requested,
            "generated_numerator": generated,
            "generated_denominator": requested,
            "generated_rate": rate(generated, requested),
            "metrics_evaluable_numerator": metrics_evaluable,
            "metrics_evaluable_denominator": generated,
            "metrics_evaluable_rate": rate(metrics_evaluable, generated),
            "diagnostics_evaluable_numerator": diagnostics_evaluable,
            "diagnostics_evaluable_denominator": generated,
            "diagnostics_evaluable_rate": rate(diagnostics_evaluable, generated),
            "valid_technical_numerator": valid_technical,
            "valid_technical_denominator": requested,
            "valid_technical_rate": rate(valid_technical, requested),
            "valid_computational_numerator": valid_computational,
            "valid_computational_denominator": requested,
            "valid_computational_rate": rate(valid_computational, requested),
            "meets_layout_profile_numerator": meets_layout_profile,
            "meets_layout_profile_denominator": generated,
            "meets_layout_profile_rate": rate(meets_layout_profile, generated),
            "quality_evaluable_numerator": quality_evaluable,
            "quality_evaluable_denominator": generated,
            "quality_evaluable_rate": rate(quality_evaluable, generated),
            "meets_quality_profile_numerator": meets_quality,
            "meets_quality_profile_denominator": quality_evaluable,
            "meets_quality_profile_rate": rate(meets_quality, quality_evaluable),
            "accepted_numerator": accepted,
            "accepted_denominator": requested,
            "accepted_rate": rate(accepted, requested),
            "valid_all_rate": rate(valid_computational, requested),
            "radar_profile_main_n": radar_main["n"],
            "radar_profile_main_mean": radar_main["mean"],
            "radar_profile_conditional_n": radar_conditional["n"],
            "radar_profile_conditional_mean": radar_conditional["mean"],
            "penalized_score_n": penalized["n"],
            "penalized_score_mean": penalized["mean"],
            "m_longitudinal_visibility_proxy_mean": metric_visibility["mean"],
            "m_geometric_exposure_index_mean": metric_exposure["mean"],
            "m_topological_composite_index_mean": metric_topological["mean"],
            "m_alignment_diversity_mean": metric_alignment["mean"],
            "e_useful_area_ratio_mean": metric_useful_area["mean"],
            "e_branch_trunk_connection_mean": metric_branch_trunk["mean"],
            "m_combat_exposure_mean": metric_combat["mean"],
            "m_topological_complexity_mean": metric_topo["mean"],
            "m_spatial_complexity_mean": metric_spatial["mean"],
            "m_cycle_complexity_mean": metric_cycle["mean"],
            "m_choke_pressure_mean": metric_choke["mean"],
            "m_repair_burden_mean": metric_repair["mean"],
            "m_funnel_exp_mean": metric_funnel["mean"],
            "m_funnel_exp_geom_mean": metric_funnel_geom["mean"],
            "m_los_risk_mean": metric_los["mean"],
            "m_room_elongation_mean": metric_elongation["mean"],
            "funnel_count_los_mean": metric_funnel_count["mean"],
            "funnel_rejections_mean": metric_funnel_rejections["mean"],
            "generation_ms_mean": metric_generation["mean"],
            "e_space_ratio_mean": metric_space_ratio["mean"],
            "e_corridor_coherence_mean": metric_corridor_coherence["mean"],
        }
    
    return summary


def _plot_metrics(summary: Dict[str, Dict[str, float]], output_path: Path) -> None:
    """Genera y guarda una gráfica comparativa agrupada por categorías de métricas."""
    metrics_groups = {
        "Metricas base del radar (0-1)": [
            "m_combat_exposure_mean",
            "m_topological_complexity_mean",
            "m_spatial_complexity_mean",
            "e_corridor_coherence_mean",
        ],
        "Diagnosticos y validez (0-1)": [
            "m_funnel_exp_mean",
            "m_los_risk_mean",
            "m_room_elongation_mean",
            "m_cycle_complexity_mean",
            "m_choke_pressure_mean",
            "m_repair_burden_mean",
            "e_space_ratio_mean",
            "valid_all_rate",
        ],
        "Performance (ms)": ["generation_ms_mean"]
    }
    bounded_groups = {
        "Metricas base del radar (0-1)",
        "Diagnosticos y validez (0-1)",
    }

    fig, axes = plt.subplots(2, 3, figsize=(22, 12))
    fig.suptitle("Comparativa de Métricas por Algoritmo", fontsize=18, fontweight='bold', y=0.96)

    algorithms = list(summary.keys())
    # Colores visualmente distinguibles
    colors = plt.colormaps['tab10'].colors
    legend_handles = [
        mpatches.Patch(facecolor=colors[i % len(colors)], edgecolor='black', label=alg)
        for i, alg in enumerate(algorithms)
    ]

    for idx, (group_name, metric_keys) in enumerate(metrics_groups.items()):
        ax = axes[idx // 3, idx % 3]
        
        x = np.arange(len(metric_keys))
        width = 0.8 / max(1, len(algorithms))
        
        for i, alg in enumerate(algorithms):
            vals = [
                np.nan if summary[alg].get(m) is None else summary[alg].get(m)
                for m in metric_keys
            ]
            offset = (i - len(algorithms)/2 + 0.5) * width
            
            # Dibujar barras
            bars = ax.bar(x + offset, vals, width, label=alg, color=colors[i % len(colors)], edgecolor='black', linewidth=0.5)
            
            # Agregar etiquetas numéricas sobre cada barra
            finite_vals = [value for value in vals if np.isfinite(value)]
            for bar in bars:
                yval = bar.get_height()
                if not np.isfinite(yval):
                    continue
                text_offset = 0.02 if group_name in bounded_groups else (0.03 * max(finite_vals) if finite_vals and max(finite_vals) > 0 else 0.02)
                ax.text(bar.get_x() + bar.get_width()/2.0, yval + text_offset,
                        f'{yval:.2f}' if yval < 10 else f'{yval:.1f}', 
                        ha='center', va='bottom', fontsize=9, rotation=90)

        ax.set_title(group_name, fontsize=14, pad=15)
        ax.set_xticks(x)
        
        # Simplificación de los nombres de métricas para la gráfica
        labels = [(m[:-5] if m.endswith("_mean") else m).replace("score_final", "score_tactical").replace("score_", "score\n").replace("valid_all_rate", "validity_rate") for m in metric_keys]
        ax.set_xticklabels(labels, rotation=35, ha="right", fontsize=11)
        
        ax.grid(axis='y', linestyle='--', alpha=0.7)
        if group_name in bounded_groups:
            # Estas métricas están definidas en [0,1]; mantener eje fijo evita lecturas engañosas.
            ax.set_ylim(0, 1.05)
        else:
            ax.set_ylim(0, ax.get_ylim()[1] * 1.35)

    if legend_handles:
        fig.legend(
            legend_handles,
            algorithms,
            title="Algoritmos",
            loc="upper center",
            bbox_to_anchor=(0.5, 0.915),
            ncol=max(1, len(algorithms)),
            fontsize=11,
            title_fontsize=12,
            frameon=True,
        )

    plt.tight_layout(pad=3.0, rect=(0, 0, 1, 0.90))
    
    plot_path = output_path / "metrics_comparison.png"
    plt.savefig(plot_path, dpi=300, bbox_inches='tight')
    plt.close()


def _plot_correlations(rows: List[MetricRow], output_path: Path) -> None:
    """Genera un mapa de calor de correlación entre todas las métricas calculadas.

    Mejor manejo de tipos, eliminación de columnas constantes/NaN y anotación
    con contraste de color para mejorar legibilidad.
    """
    # Construir DataFrame robusto a partir de MetricRow
    data = []
    for r in rows:
        row_dict = {}
        for k, v in r.__dict__.items():
            if k == "seed":
                continue
            try:
                val = float(v)
            except (TypeError, ValueError):
                continue
            row_dict[k] = val
        data.append(row_dict)

    df = pd.DataFrame(data)
    if df.empty:
        return

    # Eliminar columnas vacías o de varianza nula (no informativas)
    df = df.dropna(axis=1, how="all")
    df = df.loc[:, df.nunique(dropna=True) > 1]
    if df.shape[1] == 0:
        return

    # Calcular matriz de correlación
    corr = df.corr()
    cols = corr.columns.tolist()

    # Ajustar figura en función del número de métricas
    w = max(8, len(cols) * 0.6)
    h = max(6, len(cols) * 0.6)
    fig, ax = plt.subplots(figsize=(w, h))
    im = ax.imshow(corr.values, cmap='RdBu_r', vmin=-1, vmax=1)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    # Etiquetas
    ax.set_xticks(range(len(cols)))
    ax.set_yticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=90)
    ax.set_yticklabels(cols)

    # Anotar valores con contraste (valores altos en blanco)
    for i in range(len(cols)):
        for j in range(len(cols)):
            v = corr.iloc[i, j]
            color = 'white' if abs(v) > 0.6 else 'black'
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", color=color, fontsize=8)

    ax.set_title("Matriz de Correlación de Métricas (Consolidado)", fontsize=14, fontweight='bold')
    plt.tight_layout()
    corr_path = output_path / "metrics_correlation.png"
    plt.savefig(corr_path, dpi=300, bbox_inches='tight')
    plt.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark comparativo de algoritmos de generación.")
    parser.add_argument(
        "--algorithms",
        nargs="+",
        default=["bsp_baseline", "bsp_no_loop"],
        help=f"Lista de algoritmos a ejecutar. Disponibles: {', '.join(sorted(ALGORITHMS.keys()))}",
    )
    parser.add_argument("--num-seeds", type=int, default=300, help="Cantidad de semillas por algoritmo.")
    parser.add_argument("--seed-start", type=int, default=0, help="Semilla inicial (inclusive).")
    parser.add_argument("--map-size", type=float, help="MAP_SIZE de la corrida, sin editar config.py.")
    parser.add_argument(
        "--output-dir",
        default="benchmark_results",
        help="Directorio raíz para guardar resultados.",
    )
    parser.add_argument(
        "--sweep-param",
        help="Nombre del parámetro de config.py para realizar un barrido (ej: CORRIDOR_WIDTH).",
    )
    parser.add_argument(
        "--sweep-values",
        nargs="+",
        help="Valores para el barrido de parámetros.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # --- Lógica de Selección de Algoritmos Base ---
    requested_algorithms = []
    unknown = []
    for algorithm_name in args.algorithms:
        if algorithm_name not in ALGORITHMS:
            unknown.append(algorithm_name)
        else:
            requested_algorithms.append(ALGORITHMS[algorithm_name])

    if unknown:
        available = ", ".join(sorted(ALGORITHMS.keys()))
        raise SystemExit(
            f"Algoritmos desconocidos: {', '.join(unknown)}. Disponibles: {available}"
        )

    global_overrides = {}
    if args.map_size is not None:
        global_overrides["MAP_SIZE"] = float(args.map_size)

    # --- Lógica de Barrido de Parámetros ---
    active_algorithms = []
    if args.sweep_param and args.sweep_values:
        print(f"=== Iniciando Barrido Multi-Algoritmo: {args.sweep_param} ===")
        for base_spec in requested_algorithms:
            for val_str in args.sweep_values:
                # Intentar convertir a tipo numérico si es posible
                try:
                    val = float(val_str)
                    if val == int(val): val = int(val)
                except ValueError:
                    val = val_str
                
                # Combinar overrides del base con el nuevo parámetro del barrido
                new_overrides = base_spec.overrides.copy()
                new_overrides.update(global_overrides)
                new_overrides[args.sweep_param] = val
                
                spec_name = f"{base_spec.name}_{val_str}"
                active_algorithms.append(AlgorithmSpec(
                    name=spec_name,
                    description=f"{base_spec.description} | {args.sweep_param}={val}",
                    overrides=new_overrides
                ))
    else:
        active_algorithms = [
            AlgorithmSpec(
                name=base_spec.name,
                description=base_spec.description,
                overrides={**base_spec.overrides, **global_overrides},
            )
            for base_spec in requested_algorithms
        ]

    if args.num_seeds <= 0:
        raise SystemExit("--num-seeds debe ser mayor que 0")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = Path(args.output_dir) / f"run_{timestamp}"
    output_path.mkdir(parents=True, exist_ok=True)

    print("=== Benchmark de algoritmos ===")
    print(f"Salida: {output_path}")
    print(f"Algoritmos: {[spec.name for spec in active_algorithms]}")
    print(f"Semillas por algoritmo: {args.num_seeds}")
    print(f"MAP_SIZE efectivo: {args.map_size if args.map_size is not None else cfg.MAP_SIZE}")

    rows: List[MetricRow] = []

    for spec in active_algorithms:
        print(f"\n--- Ejecutando {spec.name} ({spec.description}) ---")
        failures = 0
        progress_step = max(1, min(10, args.num_seeds))
        for offset in range(args.num_seeds):
            seed = args.seed_start + offset
            try:
                rooms, corridors, doors, elapsed_ms, stats, run_spec = _run_generation(
                    seed, spec.overrides, spec.name
                )
                metrics = _compute_metrics(rooms, corridors, doors, stats=stats, spec=run_spec)
                rows.append(
                    _metric_row_from_success(
                        spec.name,
                        seed,
                        elapsed_ms,
                        rooms,
                        corridors,
                        doors,
                        metrics,
                        run_spec,
                    )
                )
            except Exception as exc:
                failures += 1
                print(f"  seed={seed} ERROR: {exc}")
                with temporary_cfg_overrides(spec.overrides):
                    failure_spec = LayoutSpec.from_config()
                rows.append(_metric_row_from_failure(spec.name, seed, failure_spec, exc))

            done = offset + 1
            if done == args.num_seeds or done % progress_step == 0:
                print(f"  progreso {spec.name}: {done}/{args.num_seeds} semillas")

        completed = args.num_seeds - failures
        print(f"Completado {completed}/{args.num_seeds} semillas")

    if not rows:
        raise SystemExit("No hubo ejecuciones válidas para generar resultados.")

    summary = _build_summary(rows)

    per_seed_csv = output_path / "per_seed_metrics.csv"
    summary_csv = output_path / "summary_metrics.csv"
    summary_json = output_path / "summary_metrics.json"

    _write_per_seed_csv(rows, per_seed_csv)
    _write_summary_csv(summary, summary_csv)
    _plot_metrics(summary, output_path)
    _plot_correlations(rows, output_path)

    payload = {
        "generated_at": datetime.now().isoformat(),
        "evaluation_contract_version": EVALUATION_CONTRACT_VERSION,
        "algorithms": [spec.name for spec in active_algorithms],
        "num_seeds": args.num_seeds,
        "seed_start": args.seed_start,
        "map_size": args.map_size if args.map_size is not None else cfg.MAP_SIZE,
        "summary": summary,
    }
    with summary_json.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)

    with temporary_cfg_overrides(global_overrides):
        manifest_spec = LayoutSpec.from_config()
    write_manifest(
        output_path / "run_manifest.json",
        build_manifest(
            Path(__file__).resolve().parent.parent,
            shlex.join(sys.argv),
            manifest_spec,
            algorithms=[item.name for item in active_algorithms],
            scales=[float(args.map_size if args.map_size is not None else cfg.MAP_SIZE)],
            seeds=list(range(args.seed_start, args.seed_start + args.num_seeds)),
            extra={
                "algorithms": [item.name for item in active_algorithms],
                "num_seeds": args.num_seeds,
                "seed_start": args.seed_start,
                "map_size": args.map_size if args.map_size is not None else cfg.MAP_SIZE,
            },
        ),
    )

    print("\n=== Resumen descriptivo (sin ranking automatico) ===")
    for algorithm_name, values in sorted(summary.items()):
        def formatted(key: str, digits: int = 3, suffix: str = "") -> str:
            value = values.get(key)
            if value is None:
                return "N/A"
            return f"{value:.{digits}f}{suffix}"

        print(f"\n{algorithm_name.upper()}")
        print(f"   {'-'*30}")
        valid_rate = values["valid_technical_rate"]
        profile_rate = values["meets_layout_profile_rate"]
        print(f"   VALID_TECHNICAL={valid_rate*100:.1f}%" if valid_rate is not None else "   VALID_TECHNICAL=N/A")
        print(f"   LAYOUT_PROFILE={profile_rate*100:.1f}%" if profile_rate is not None else "   LAYOUT_PROFILE=N/A")
        print("   [SALIDAS CONTINUAS]")
        print(f"       Exposure={formatted('m_geometric_exposure_index_mean')} | Topology={formatted('m_topological_composite_index_mean')} | Alignment={formatted('m_alignment_diversity_mean')} | BranchTrunk={formatted('e_branch_trunk_connection_mean')}")
        print(f"   [COMPONENTES] Funnel={formatted('m_funnel_exp_mean')} | Visibility={formatted('m_longitudinal_visibility_proxy_mean')} | Elong={formatted('m_room_elongation_mean')}")
        print(f"   [AUX] DIAGNOSTICOS:")
        print(f"       Cycles={formatted('m_cycle_complexity_mean')} | Choke={formatted('m_choke_pressure_mean')} | Space_Ratio={formatted('e_space_ratio_mean')}")
        print(f"   [T] RENDIMIENTO:")
        print(f"       Gen_Mean={formatted('generation_ms_mean', 1, ' ms')}")
        print(f"   {'-'*30}")


    print(f"\nArchivo por semilla: {per_seed_csv}")
    print(f"Archivo resumen CSV: {summary_csv}")
    print(f"Archivo resumen JSON: {summary_json}")
    print(f"Gráfica comparativa PNG: {output_path / 'metrics_comparison.png'}")
    print(f"Gráfica de correlación PNG: {output_path / 'metrics_correlation.png'}")

    print("\n--- RADAR EXPLORATORIO ---")
    for axis in RADAR_AXES:
        print(f"{axis['symbol']}: {axis['label']} <- {axis['source_metric']}")
    print("\n--- DIAGNOSTICOS AUXILIARES ---")
    print("m_repair_burden: dependencia del postproceso; no es eje directo del radar.")
    print("m_cycle_complexity: ciclos/rutas alternativas; no es eje directo del radar.")
    print("m_choke_pressure: presion de cuello de botella; no es eje directo del radar.")
    print("e_space_ratio: eficiencia de area util; contexto arquitectonico.")
    print("El radar es una sintesis visual y no establece un ranking oficial.")
    print("-----------------------------------------------\n")


if __name__ == "__main__":
    main()
