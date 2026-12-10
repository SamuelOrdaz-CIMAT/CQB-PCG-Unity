"""Ejecuta el piloto del contrato de evaluacion 3.0.

Por defecto realiza 60 corridas: 10 semillas, tres generadores y dos escalas.
No sustituye las 600 corridas oficiales ni el barrido paramétrico posterior.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import shlex
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np


ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.benchmark_algorithms import (
    ALGORITHMS,
    MetricRow,
    _compute_metrics,
    _metric_row_from_failure,
    _metric_row_from_success,
    _run_generation,
    temporary_cfg_overrides,
)
from utils.evaluation_contract import EVALUATION_CONTRACT_VERSION
from utils.layout_spec import LayoutSpec
from utils.run_manifest import build_manifest, write_manifest


DEFAULT_ALGORITHMS = ("bsp_baseline", "partition_pack", "shape_grammar")
DEFAULT_SCALES = (50.0, 80.0)
CONTINUOUS_METRICS = (
    "m_longitudinal_visibility_proxy",
    "m_geometric_exposure_index",
    "m_topological_composite_index",
    "m_alignment_diversity",
    "e_useful_area_ratio",
    "e_branch_trunk_connection",
)


def _finite_values(rows: Iterable[MetricRow], field: str) -> List[float]:
    values = []
    for row in rows:
        value = getattr(row, field)
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(numeric):
            values.append(numeric)
    return values


def _wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> Optional[List[float]]:
    if total <= 0:
        return None
    proportion = successes / total
    denominator = 1.0 + z * z / total
    center = (proportion + z * z / (2.0 * total)) / denominator
    half_width = z * math.sqrt(
        proportion * (1.0 - proportion) / total + z * z / (4.0 * total * total)
    ) / denominator
    return [max(0.0, center - half_width), min(1.0, center + half_width)]


def _bootstrap_interval(values: List[float], seed: int = 20260807) -> Optional[List[float]]:
    if not values:
        return None
    if len(values) == 1:
        return [values[0], values[0]]
    generator = np.random.default_rng(seed)
    array = np.asarray(values, dtype=float)
    samples = generator.choice(array, size=(2000, len(array)), replace=True).mean(axis=1)
    lower, upper = np.quantile(samples, [0.025, 0.975])
    return [float(lower), float(upper)]


def _rate(successes: int, total: int) -> Dict[str, Any]:
    return {
        "numerator": successes,
        "denominator": total,
        "rate": successes / total if total else None,
        "wilson_95": _wilson_interval(successes, total),
    }


def _flag_counts(rows: Iterable[MetricRow], field: str) -> Dict[str, Dict[str, int]]:
    counts: Dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        try:
            flags = json.loads(getattr(row, field) or "{}")
        except json.JSONDecodeError:
            continue
        for name, report in flags.items():
            value = report.get("value") if isinstance(report, dict) else report
            active = report.get("active", True) if isinstance(report, dict) else True
            label = "null" if value is None else ("true" if value else "false")
            counts[name][label] += 1
            counts[name]["active"] += int(bool(active))
            counts[name]["total"] += 1
    return {name: dict(counter) for name, counter in sorted(counts.items())}


def _error_counts(rows: Iterable[MetricRow]) -> Dict[str, Any]:
    counts = Counter()
    examples: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        try:
            errors = json.loads(row.evaluation_errors or "[]")
        except json.JSONDecodeError:
            errors = []
        for error in errors:
            key = " | ".join(
                str(error.get(item, ""))
                for item in ("stage", "name", "error_type", "message")
            )
            counts[key] += 1
            examples.setdefault(key, error)
    return {
        "total": sum(counts.values()),
        "by_error": [
            {"count": count, "error": examples[key]}
            for key, count in counts.most_common()
        ],
    }


def _invalid_causes(rows: Iterable[MetricRow]) -> Dict[str, int]:
    causes = Counter()
    for row in rows:
        if not row.generated or row.valid_technical:
            continue
        for field in ("config_flags", "technical_structure_flags"):
            try:
                flags = json.loads(getattr(row, field) or "{}")
            except json.JSONDecodeError:
                continue
            for name, report in flags.items():
                if field == "config_flags" and name.startswith(
                    ("config_metric_", "config_quality_", "config_choke_")
                ):
                    continue
                if report.get("active", True) and report.get("value") is not True:
                    causes[name] += 1
    return dict(causes.most_common())


def _legacy_proxy(row: MetricRow) -> int:
    values = (
        row.valid_sizes,
        row.valid_connected,
        row.valid_beta,
        row.valid_funnel,
        row.valid_c8,
    )
    return int(all(value == 1 for value in values))


def _distribution(values: List[float]) -> Dict[str, Any]:
    return {
        "n": len(values),
        "mean": statistics.fmean(values) if values else None,
        "stdev": statistics.pstdev(values) if len(values) > 1 else None,
        "median": statistics.median(values) if values else None,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
        "bootstrap_mean_95": _bootstrap_interval(values),
    }


def _summarize_group(rows: List[MetricRow]) -> Dict[str, Any]:
    requested = sum(row.requested for row in rows)
    generated_rows = [row for row in rows if row.generated]
    generated = len(generated_rows)
    metrics_evaluable = sum(row.metrics_evaluable for row in rows)
    diagnostics_evaluable = sum(row.diagnostics_evaluable for row in rows)
    valid_technical = sum(row.valid_technical for row in rows)
    valid_computational = sum(row.valid_computational for row in rows)
    meets_layout_profile = sum(row.meets_layout_profile for row in rows)
    quality_evaluable = sum(row.quality_evaluable for row in rows)
    meets_quality = sum(
        row.meets_exploratory_quality_profile == 1 for row in rows
    )
    accepted = sum(row.accepted for row in rows)
    radar_main = _finite_values(generated_rows, "radar_profile_seed")
    radar_conditional = _finite_values(
        [row for row in generated_rows if row.valid_technical],
        "radar_profile_seed",
    )
    repair = _finite_values(generated_rows, "m_repair_burden")
    legacy_values = [_legacy_proxy(row) for row in rows]
    differences = sum(
        legacy != row.valid_technical
        for legacy, row in zip(legacy_values, rows)
    )

    return {
        "requested": requested,
        "generated": generated,
        "errors": _error_counts(rows),
        "rates": {
            "generated_rate": _rate(generated, requested),
            "metrics_evaluable_rate": _rate(metrics_evaluable, generated),
            "diagnostics_evaluable_rate": _rate(diagnostics_evaluable, generated),
            "valid_technical_rate": _rate(valid_technical, requested),
            "valid_computational_rate": _rate(valid_computational, requested),
            "meets_layout_profile_rate": _rate(meets_layout_profile, generated),
            "quality_evaluable_rate": _rate(quality_evaluable, generated),
            "meets_exploratory_quality_profile_rate": _rate(
                meets_quality,
                quality_evaluable,
            ),
            "meets_quality_profile_rate": _rate(meets_quality, quality_evaluable),
            "accepted_rate": _rate(accepted, requested),
        },
        "technical_structure_flags": _flag_counts(
            generated_rows,
            "technical_structure_flags",
        ),
        "layout_profile_flags": _flag_counts(generated_rows, "layout_profile_flags"),
        "structure_flags": _flag_counts(generated_rows, "structure_flags"),
        "quality_flags": _flag_counts(generated_rows, "quality_flags"),
        "null_metrics": {
            metric: generated - len(_finite_values(generated_rows, metric))
            for metric in CONTINUOUS_METRICS
        },
        "radar_main": _distribution(radar_main),
        "radar_conditional_valid_technical": _distribution(radar_conditional),
        "radar_conditional_valid_computational": _distribution(radar_conditional),
        "repair_burden": _distribution(repair),
        "invalid_causes": _invalid_causes(rows),
        "legacy_contract_comparison": {
            "legacy_proxy_valid": sum(legacy_values),
            "contract_3_valid_technical": valid_technical,
            "different_classifications": differences,
            "legacy_proxy_definition": "valid_sizes AND valid_connected AND valid_beta AND valid_funnel AND valid_c8",
        },
    }


def _write_csv(rows: List[MetricRow], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].__dict__.keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(row.__dict__)


def _write_flags_csv(rows: List[MetricRow], path: Path) -> None:
    fieldnames = (
        "algorithm",
        "map_size",
        "seed",
        "phase",
        "flag",
        "active",
        "value",
        "details",
    )
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            for phase, source in (
                ("config", row.config_flags),
                ("technical_structure", row.technical_structure_flags),
                ("layout_profile", row.layout_profile_flags),
                ("exploratory_quality", row.quality_flags),
            ):
                try:
                    flags = json.loads(source or "{}")
                except json.JSONDecodeError:
                    flags = {}
                for name, report in flags.items():
                    writer.writerow({
                        "algorithm": row.algorithm,
                        "map_size": row.map_size,
                        "seed": row.seed,
                        "phase": phase,
                        "flag": name,
                        "active": report.get("active", True),
                        "value": report.get("value"),
                        "details": json.dumps(report.get("details"), ensure_ascii=False),
                    })


def _write_errors_json(rows: List[MetricRow], path: Path) -> None:
    errors = []
    for row in rows:
        try:
            row_errors = json.loads(row.evaluation_errors or "[]")
        except json.JSONDecodeError:
            row_errors = [{
                "stage": "serialization",
                "name": "evaluation_errors",
                "error_type": "JSONDecodeError",
                "message": "The per-seed error field could not be decoded.",
                "calculation_path": "tools.run_evaluation_pilot._write_errors_json",
                "affected_metrics": [],
            }]
        for error in row_errors:
            errors.append({
                "algorithm": row.algorithm,
                "map_size": row.map_size,
                "seed": row.seed,
                **error,
            })
    path.write_text(json.dumps(errors, indent=2, ensure_ascii=False), encoding="utf-8")


def _write_markdown(summary: Dict[str, Any], path: Path) -> None:
    lines = [
        "# Piloto del contrato de evaluacion 3.0",
        "",
        f"- Contrato: `{EVALUATION_CONTRACT_VERSION}`",
        f"- Generado (UTC): `{summary['generated_at_utc']}`",
        f"- Corridas solicitadas: `{summary['requested_total']}`",
        "",
        "| Metodo | Escala | Generadas | Errores | Validez tecnica | Perfil espacial | Calidad exploratoria | Radar exploratorio condicional (n/media) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, report in summary["groups"].items():
        method, scale = key.split("@", 1)
        rates = report["rates"]
        conditional = report["radar_conditional_valid_technical"]
        lines.append(
            f"| {method} | {scale} | {report['generated']}/{report['requested']} | "
            f"{report['errors']['total']} | "
            f"{rates['valid_technical_rate']['numerator']}/{rates['valid_technical_rate']['denominator']} "
            f"({rates['valid_technical_rate']['rate']}) | "
            f"{rates['meets_layout_profile_rate']['numerator']}/{rates['meets_layout_profile_rate']['denominator']} "
            f"({rates['meets_layout_profile_rate']['rate']}) | "
            f"{rates['meets_exploratory_quality_profile_rate']['numerator']}/{rates['meets_exploratory_quality_profile_rate']['denominator']} "
            f"({rates['meets_exploratory_quality_profile_rate']['rate']}) | "
            f"{conditional['n']}/{conditional['mean']} |"
        )
    lines.extend([
        "",
        "Los detalles agregados están en `summary_metrics.json`; las banderas y errores por corrida se conservan por separado.",
        "El radar y el perfil de calidad son exploratorios; no establecen una clasificacion oficial.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Piloto reproducible del contrato de evaluacion 3.0.")
    parser.add_argument("--algorithms", nargs="+", default=list(DEFAULT_ALGORITHMS))
    parser.add_argument("--scales", nargs="+", type=float, default=list(DEFAULT_SCALES))
    parser.add_argument("--num-seeds", type=int, default=10)
    parser.add_argument("--seed-start", type=int, default=0)
    parser.add_argument("--output-dir", default="sweep_results/pilot_contract_v3")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    missing_dependencies = [
        dependency
        for dependency in ("numpy", "pandas", "matplotlib", "networkx", "shapely")
        if importlib.util.find_spec(dependency) is None
    ]
    if missing_dependencies:
        raise SystemExit(
            "Pilot not executed; missing dependencies: "
            + ", ".join(missing_dependencies)
        )
    unknown = [name for name in args.algorithms if name not in ALGORITHMS]
    if unknown:
        raise SystemExit(f"Algoritmos desconocidos: {', '.join(unknown)}")
    if args.num_seeds <= 0:
        raise SystemExit("--num-seeds debe ser mayor que cero")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    version_slug = EVALUATION_CONTRACT_VERSION.replace(".", "_")
    output_path = Path(args.output_dir) / f"pilot_contract_v{version_slug}_{timestamp}"
    output_path.mkdir(parents=True, exist_ok=False)
    rows: List[MetricRow] = []

    for scale in args.scales:
        for algorithm_name in args.algorithms:
            algorithm = ALGORITHMS[algorithm_name]
            overrides = {**algorithm.overrides, "MAP_SIZE": float(scale)}
            for offset in range(args.num_seeds):
                seed = args.seed_start + offset
                try:
                    rooms, corridors, doors, elapsed_ms, stats, spec = _run_generation(
                        seed,
                        overrides,
                        algorithm_name,
                    )
                    values = _compute_metrics(rooms, corridors, doors, stats=stats, spec=spec)
                    rows.append(
                        _metric_row_from_success(
                            algorithm_name,
                            seed,
                            elapsed_ms,
                            rooms,
                            corridors,
                            doors,
                            values,
                            spec,
                        )
                    )
                except Exception as exc:
                    with temporary_cfg_overrides(overrides):
                        spec = LayoutSpec.from_config()
                    rows.append(_metric_row_from_failure(algorithm_name, seed, spec, exc))
                print(f"{algorithm_name} scale={scale:g} seed={seed} complete")

    grouped: Dict[Tuple[str, float], List[MetricRow]] = defaultdict(list)
    for row in rows:
        grouped[(row.algorithm, row.map_size)].append(row)
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_contract_version": EVALUATION_CONTRACT_VERSION,
        "requested_total": len(rows),
        "algorithms": list(args.algorithms),
        "scales": list(args.scales),
        "num_seeds": args.num_seeds,
        "seed_start": args.seed_start,
        "groups": {
            f"{algorithm}@{scale:g}": _summarize_group(group_rows)
            for (algorithm, scale), group_rows in sorted(grouped.items())
        },
    }

    _write_csv(rows, output_path / "per_seed_metrics.csv")
    _write_flags_csv(rows, output_path / "per_seed_flags.csv")
    _write_errors_json(rows, output_path / "evaluation_errors.json")
    (output_path / "summary_metrics.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    _write_markdown(summary, output_path / "pilot_report.md")

    manifest_spec = LayoutSpec.from_config()
    write_manifest(
        output_path / "run_manifest.json",
        build_manifest(
            ROOT_DIR,
            shlex.join(sys.argv),
            manifest_spec,
            algorithms=list(args.algorithms),
            scales=[float(scale) for scale in args.scales],
            seeds=list(range(args.seed_start, args.seed_start + args.num_seeds)),
            extra={
                "pilot": True,
                "algorithms": list(args.algorithms),
                "scales": list(args.scales),
                "num_seeds": args.num_seeds,
                "seed_start": args.seed_start,
                "requested_total": len(rows),
            },
        ),
    )
    print(f"Pilot output: {output_path}")


if __name__ == "__main__":
    main()
