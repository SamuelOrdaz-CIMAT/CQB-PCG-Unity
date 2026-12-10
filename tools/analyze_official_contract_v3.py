"""Audit and summarize the 600 official runs under evaluation contract 3.0.

This tool never modifies benchmark inputs. It verifies the 3 x 2 x 100 design,
checks run manifests and source fingerprints, and reports Wilson 95% intervals
for rates plus deterministic percentile-bootstrap 95% intervals for means.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np


EXPECTED_ALGORITHMS = ("bsp_baseline", "partition_pack", "shape_grammar")
EXPECTED_SCALES = (50.0, 80.0)
RATE_FIELDS = (
    "generated",
    "metrics_evaluable",
    "diagnostics_evaluable",
    "valid_technical",
    "meets_layout_profile",
    "quality_evaluable",
    "meets_exploratory_quality_profile",
    "accepted",
)
CANONICAL_FIELDS = (
    "m_longitudinal_visibility_proxy",
    "m_geometric_exposure_index",
    "m_topological_composite_index",
    "m_alignment_diversity",
    "e_useful_area_ratio",
    "e_branch_trunk_connection",
)
CONNECTIVITY_FIELDS = (
    "graph_nodes",
    "graph_edges",
    "graph_components",
    "graph_beta",
    "m_norm_depth",
    "m_between_max",
)
AUXILIARY_FIELDS = (
    "m_repair_burden",
    "m_cycle_complexity",
    "m_choke_pressure",
    "structure_choke_ratio",
)
COMPONENT_FIELDS = (
    "m_funnel_exp",
    "m_funnel_exp_geom",
    "m_los_risk",
    "m_room_elongation",
    "e_space_ratio",
)
PROCESS_FIELDS = (
    "generation_ms",
    "rooms",
    "corridors",
    "doors",
    "trunk_count",
    "branch_count",
    "doors_normal",
    "doors_forced",
    "doors_emergency",
    "doors_loop_guarantee",
    "doors_nested_forced",
)
CONTINUOUS_FIELDS = (
    *CANONICAL_FIELDS,
    *CONNECTIVITY_FIELDS,
    *AUXILIARY_FIELDS,
    *COMPONENT_FIELDS,
    *PROCESS_FIELDS,
)
JSON_FLAG_FIELDS = (
    "config_flags",
    "technical_structure_flags",
    "layout_profile_flags",
    "quality_flags",
)
BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 20260812
CRITICAL_SOURCE_PATHS = (
    "config.py",
    "generators/bsp.py",
    "generators/partition_pack.py",
    "generators/shape_grammar.py",
    "tools/benchmark_algorithms.py",
    "utils/evaluation_contract.py",
    "utils/layout_spec.py",
    "utils/metrics_core.py",
    "utils/radar_axes.py",
    "utils/run_manifest.py",
    "utils/tactical_chokepoints.py",
    "utils/tactical_generator.py",
    "utils/tactical_repairs.py",
    "utils/validator.py",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze official 50 m and 80 m contract 3.0 benchmarks."
    )
    parser.add_argument("--scale-50-run", required=True, type=Path)
    parser.add_argument("--scale-80-run", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--expected-seeds", type=int, default=100)
    parser.add_argument("--seed-start", type=int, default=0)
    parser.add_argument(
        "--expected-source-id",
        help="Optional frozen source fingerprint required in both manifests.",
    )
    return parser.parse_args()


def _resolve_run_dir(path: Path) -> Path:
    if (path / "per_seed_metrics.csv").is_file():
        return path
    candidates = sorted(
        candidate
        for candidate in path.glob("run_*")
        if (candidate / "per_seed_metrics.csv").is_file()
    )
    if not candidates:
        raise FileNotFoundError(f"No completed benchmark run found under {path}")
    return candidates[-1]


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> Dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def _write_csv(rows: Sequence[Dict[str, str]], path: Path) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _as_float(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _as_int(value: Any) -> Optional[int]:
    number = _as_float(value)
    return None if number is None else int(number)


def _finite_values(rows: Iterable[Dict[str, str]], field: str) -> List[float]:
    values = []
    for row in rows:
        number = _as_float(row.get(field))
        if number is not None:
            values.append(number)
    return values


def _wilson_interval(successes: int, total: int) -> Optional[List[float]]:
    if total <= 0:
        return None
    z = 1.959963984540054
    proportion = successes / total
    denominator = 1.0 + z * z / total
    center = (proportion + z * z / (2.0 * total)) / denominator
    half_width = z * math.sqrt(
        proportion * (1.0 - proportion) / total
        + z * z / (4.0 * total * total)
    ) / denominator
    return [max(0.0, center - half_width), min(1.0, center + half_width)]


def _bootstrap_seed(group_key: str, field: str) -> int:
    payload = f"{BOOTSTRAP_SEED}|{group_key}|{field}".encode("utf-8")
    offset = int.from_bytes(hashlib.sha256(payload).digest()[:4], "big")
    return (BOOTSTRAP_SEED + offset) % (2**32)


def _distribution(values: List[float], group_key: str, field: str) -> Dict[str, Any]:
    if not values:
        return {
            "n": 0,
            "mean": None,
            "stdev": None,
            "median": None,
            "p10": None,
            "p90": None,
            "min": None,
            "max": None,
            "bootstrap_mean_95": None,
        }
    array = np.asarray(values, dtype=float)
    if len(values) == 1:
        interval = [values[0], values[0]]
    else:
        generator = np.random.default_rng(_bootstrap_seed(group_key, field))
        samples = generator.choice(
            array,
            size=(BOOTSTRAP_RESAMPLES, len(array)),
            replace=True,
        ).mean(axis=1)
        lower, upper = np.quantile(samples, [0.025, 0.975])
        interval = [float(lower), float(upper)]
    return {
        "n": len(values),
        "mean": statistics.fmean(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else None,
        "median": statistics.median(values),
        "p10": float(np.quantile(array, 0.10)),
        "p90": float(np.quantile(array, 0.90)),
        "min": min(values),
        "max": max(values),
        "bootstrap_mean_95": interval,
    }


def _rate(successes: int, total: int) -> Dict[str, Any]:
    return {
        "numerator": successes,
        "denominator": total,
        "rate": successes / total if total else None,
        "wilson_95": _wilson_interval(successes, total),
    }


def _decode_flags(row: Dict[str, str], field: str) -> Dict[str, Any]:
    try:
        value = json.loads(row.get(field) or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def _flag_counts(rows: Iterable[Dict[str, str]], field: str) -> Dict[str, Any]:
    counts: Dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        for name, report in _decode_flags(row, field).items():
            if isinstance(report, dict):
                value = report.get("value")
                active = bool(report.get("active", True))
            else:
                value = report
                active = True
            label = "null" if value is None else ("true" if value else "false")
            counts[name][label] += 1
            counts[name]["active"] += int(active)
            counts[name]["total"] += 1
    return {name: dict(counter) for name, counter in sorted(counts.items())}


def _failure_causes(
    rows: Iterable[Dict[str, str]],
    flag_fields: Sequence[str],
    gate_field: str,
) -> Dict[str, int]:
    causes = Counter()
    for row in rows:
        if _as_int(row.get(gate_field)) != 0:
            continue
        for field in flag_fields:
            for name, report in _decode_flags(row, field).items():
                if not isinstance(report, dict):
                    continue
                if report.get("active", True) and report.get("value") is not True:
                    causes[name] += 1
    return dict(causes.most_common())


def _error_counts(rows: Iterable[Dict[str, str]]) -> Dict[str, Any]:
    counts = Counter()
    for row in rows:
        try:
            errors = json.loads(row.get("evaluation_errors") or "[]")
        except json.JSONDecodeError:
            counts["invalid evaluation_errors JSON"] += 1
            continue
        for error in errors if isinstance(errors, list) else []:
            key = " | ".join(
                str(error.get(item, ""))
                for item in ("stage", "name", "error_type", "message")
            )
            counts[key] += 1
    return {"total": sum(counts.values()), "by_error": dict(counts.most_common())}


def _audit_design(
    rows: List[Dict[str, str]],
    expected_seeds: int,
    seed_start: int,
) -> Dict[str, Any]:
    issues = []
    expected_seed_set = set(range(seed_start, seed_start + expected_seeds))
    expected_total = len(EXPECTED_ALGORITHMS) * len(EXPECTED_SCALES) * expected_seeds
    if len(rows) != expected_total:
        issues.append(f"Expected {expected_total} rows, found {len(rows)}")

    keys = Counter()
    groups: Dict[Tuple[str, float], List[Dict[str, str]]] = defaultdict(list)
    for row in rows:
        algorithm = row.get("algorithm", "")
        scale = _as_float(row.get("map_size"))
        seed = _as_int(row.get("seed"))
        if scale is None or seed is None:
            issues.append("A row has a missing/non-finite map_size or seed")
            continue
        keys[(algorithm, scale, seed)] += 1
        groups[(algorithm, scale)].append(row)

    duplicates = [str(key) for key, count in keys.items() if count != 1]
    if duplicates:
        issues.append(f"Duplicate design keys: {', '.join(duplicates[:10])}")

    group_audit = {}
    for algorithm in EXPECTED_ALGORITHMS:
        for scale in EXPECTED_SCALES:
            group_rows = groups.get((algorithm, scale), [])
            seeds = {_as_int(row.get("seed")) for row in group_rows}
            missing = sorted(expected_seed_set - seeds)
            extra = sorted(seed for seed in seeds - expected_seed_set if seed is not None)
            key = f"{algorithm}@{scale:g}"
            group_audit[key] = {
                "rows": len(group_rows),
                "missing_seeds": missing,
                "extra_seeds": extra,
            }
            if len(group_rows) != expected_seeds or missing or extra:
                issues.append(f"Design mismatch in {key}")

    unknown_algorithms = sorted(
        {row.get("algorithm", "") for row in rows} - set(EXPECTED_ALGORITHMS)
    )
    unknown_scales = sorted(
        {
            scale
            for row in rows
            if (scale := _as_float(row.get("map_size"))) is not None
        }
        - set(EXPECTED_SCALES)
    )
    if unknown_algorithms:
        issues.append(f"Unexpected algorithms: {unknown_algorithms}")
    if unknown_scales:
        issues.append(f"Unexpected scales: {unknown_scales}")
    return {
        "passed": not issues,
        "expected_total": expected_total,
        "observed_total": len(rows),
        "issues": issues,
        "groups": group_audit,
    }


def _audit_run_artifacts(
    run_dir: Path,
    expected_scale: float,
    expected_seeds: int,
    seed_start: int,
    expected_source_id: Optional[str],
) -> Dict[str, Any]:
    required_names = (
        "per_seed_metrics.csv",
        "summary_metrics.csv",
        "summary_metrics.json",
        "run_manifest.json",
    )
    issues = []
    hashes = {}
    for name in required_names:
        path = run_dir / name
        if not path.is_file():
            issues.append(f"Missing required artifact: {path}")
        else:
            hashes[name] = _sha256(path)
    if issues:
        return {"passed": False, "issues": issues, "sha256": hashes}

    summary = _read_json(run_dir / "summary_metrics.json")
    manifest = _read_json(run_dir / "run_manifest.json")
    expected_seed_list = list(range(seed_start, seed_start + expected_seeds))
    source_id = manifest.get("source_fingerprint", {}).get("identifier")
    checks = {
        "summary_contract_3_0": summary.get("evaluation_contract_version") == "3.0",
        "summary_scale": _as_float(summary.get("map_size")) == expected_scale,
        "summary_seed_count": _as_int(summary.get("num_seeds")) == expected_seeds,
        "summary_seed_start": _as_int(summary.get("seed_start")) == seed_start,
        "summary_algorithms": tuple(summary.get("algorithms", [])) == EXPECTED_ALGORITHMS,
        "manifest_contract_3_0": manifest.get("evaluation_contract_version") == "3.0",
        "manifest_scale": manifest.get("scales") == [expected_scale],
        "manifest_seeds": manifest.get("seeds") == expected_seed_list,
        "manifest_algorithms": tuple(manifest.get("algorithms", [])) == EXPECTED_ALGORITHMS,
        "manifest_source_fingerprint": bool(source_id),
        "expected_source_fingerprint": (
            expected_source_id is None or source_id == expected_source_id
        ),
    }
    issues.extend(name for name, passed in checks.items() if not passed)
    source_hashes = {
        item["path"]: item["sha256"]
        for item in manifest.get("source_fingerprint", {}).get("files", [])
        if item.get("path") in CRITICAL_SOURCE_PATHS
    }
    return {
        "passed": not issues,
        "issues": issues,
        "checks": checks,
        "sha256": hashes,
        "source_fingerprint": source_id,
        "critical_source_sha256": source_hashes,
    }


def _audit_critical_sources(
    audit_50: Dict[str, Any],
    audit_80: Dict[str, Any],
) -> Dict[str, Any]:
    hashes_50 = audit_50.get("critical_source_sha256", {})
    hashes_80 = audit_80.get("critical_source_sha256", {})
    missing = [
        path
        for path in CRITICAL_SOURCE_PATHS
        if path not in hashes_50 or path not in hashes_80
    ]
    changed = [
        path
        for path in CRITICAL_SOURCE_PATHS
        if path in hashes_50 and path in hashes_80 and hashes_50[path] != hashes_80[path]
    ]
    source_ids_match = (
        audit_50.get("source_fingerprint")
        and audit_50.get("source_fingerprint") == audit_80.get("source_fingerprint")
    )
    return {
        "passed": not missing and not changed and bool(source_ids_match),
        "source_ids_match": bool(source_ids_match),
        "missing": missing,
        "changed": changed,
        "paths_checked": list(CRITICAL_SOURCE_PATHS),
    }


def _rate_denominator(field: str, rows: List[Dict[str, str]]) -> int:
    if field in ("metrics_evaluable", "diagnostics_evaluable", "quality_evaluable"):
        return sum(_as_int(row.get("generated")) == 1 for row in rows)
    if field == "meets_exploratory_quality_profile":
        return sum(_as_int(row.get("quality_evaluable")) == 1 for row in rows)
    return len(rows)


def _summarize_group(rows: List[Dict[str, str]], group_key: str) -> Dict[str, Any]:
    generated_rows = [row for row in rows if _as_int(row.get("generated")) == 1]
    valid_rows = [row for row in generated_rows if _as_int(row.get("valid_technical")) == 1]
    rates = {}
    for field in RATE_FIELDS:
        denominator = _rate_denominator(field, rows)
        eligible_rows = rows
        if field == "meets_exploratory_quality_profile":
            eligible_rows = [
                row for row in rows if _as_int(row.get("quality_evaluable")) == 1
            ]
        successes = sum(_as_int(row.get(field)) == 1 for row in eligible_rows)
        rates[field] = _rate(successes, denominator)

    generated_distributions = {
        field: _distribution(_finite_values(generated_rows, field), group_key, field)
        for field in CONTINUOUS_FIELDS
    }
    valid_distributions = {
        field: _distribution(
            _finite_values(valid_rows, field),
            group_key,
            f"{field}_conditional_valid_technical",
        )
        for field in CONTINUOUS_FIELDS
    }
    return {
        "rows": len(rows),
        "generated_rows": len(generated_rows),
        "valid_technical_rows": len(valid_rows),
        "rates": rates,
        "errors": _error_counts(rows),
        "null_counts_generated": {
            field: len(generated_rows) - len(_finite_values(generated_rows, field))
            for field in CONTINUOUS_FIELDS
        },
        "technical_failure_causes": _failure_causes(
            rows,
            ("config_flags", "technical_structure_flags"),
            "valid_technical",
        ),
        "layout_profile_failure_causes": _failure_causes(
            generated_rows,
            ("layout_profile_flags",),
            "meets_layout_profile",
        ),
        "exploratory_quality_failure_causes": _failure_causes(
            generated_rows,
            ("quality_flags",),
            "meets_exploratory_quality_profile",
        ),
        "flags": {
            field: _flag_counts(generated_rows, field) for field in JSON_FLAG_FIELDS
        },
        "distributions_generated": generated_distributions,
        "distributions_conditional_valid_technical": valid_distributions,
    }


def _scale_comparisons(groups: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    comparisons = {}
    for algorithm in EXPECTED_ALGORITHMS:
        at_50 = groups[f"{algorithm}@50"]
        at_80 = groups[f"{algorithm}@80"]
        rate_changes = {}
        for field in RATE_FIELDS:
            value_50 = at_50["rates"][field]["rate"]
            value_80 = at_80["rates"][field]["rate"]
            rate_changes[field] = (
                None if value_50 is None or value_80 is None else value_80 - value_50
            )
        metric_changes = {}
        for field in CONTINUOUS_FIELDS:
            value_50 = at_50["distributions_generated"][field]["mean"]
            value_80 = at_80["distributions_generated"][field]["mean"]
            metric_changes[field] = (
                None if value_50 is None or value_80 is None else value_80 - value_50
            )
        comparisons[algorithm] = {
            "rate_change_80_minus_50": rate_changes,
            "generated_mean_change_80_minus_50": metric_changes,
        }
    return comparisons


def _fmt(value: Optional[float], digits: int = 3) -> str:
    return "NA" if value is None else f"{value:.{digits}f}"


def _mean_ci_cell(distribution: Dict[str, Any], digits: int = 3) -> str:
    interval = distribution.get("bootstrap_mean_95") or [None, None]
    return (
        f"{distribution['n']}/{_fmt(distribution.get('mean'), digits)} "
        f"[{_fmt(interval[0], digits)}, {_fmt(interval[1], digits)}]"
    )


def _render_causes(causes: Dict[str, int]) -> str:
    return ", ".join(f"{name}={count}" for name, count in causes.items()) or "ninguna"


def _write_markdown(report: Dict[str, Any], path: Path) -> None:
    lines = [
        "# Analisis oficial del contrato de evaluacion 3.0",
        "",
        f"- Corridas: `{report['audit']['observed_total']}/{report['audit']['expected_total']}`",
        f"- Auditoria integral: `{'APROBADA' if report['audit']['passed'] else 'FALLIDA'}`",
        f"- Bootstrap: `{BOOTSTRAP_RESAMPLES}` remuestras; semilla base `{BOOTSTRAP_SEED}`",
        f"- Huella de fuentes: `{report['source_fingerprint']}`",
        "",
        "## Tasas principales",
        "",
        "| Metodo | Escala | Validez tecnica [IC95% Wilson] | Perfil espacial [IC95% Wilson] | Calidad exploratoria [IC95% Wilson] |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for key, group in report["groups"].items():
        algorithm, scale = key.split("@", 1)
        rendered = []
        for field in (
            "valid_technical",
            "meets_layout_profile",
            "meets_exploratory_quality_profile",
        ):
            rate = group["rates"][field]
            interval = rate["wilson_95"] or [None, None]
            rendered.append(
                f"{rate['numerator']}/{rate['denominator']} = {_fmt(rate['rate'])} "
                f"[{_fmt(interval[0])}, {_fmt(interval[1])}]"
            )
        lines.append(
            f"| {algorithm} | {scale} m | {rendered[0]} | {rendered[1]} | {rendered[2]} |"
        )

    lines.extend([
        "",
        "## Seis salidas continuas canonicas",
        "",
        "Cada celda muestra `n/media [IC bootstrap 95%]` sobre todas las distribuciones generadas.",
        "",
        "| Metodo | Escala | Visibilidad longitudinal | Exposicion geometrica | Indice topologico |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for key, group in report["groups"].items():
        algorithm, scale = key.split("@", 1)
        dist = group["distributions_generated"]
        lines.append(
            f"| {algorithm} | {scale} m | "
            f"{_mean_ci_cell(dist['m_longitudinal_visibility_proxy'])} | "
            f"{_mean_ci_cell(dist['m_geometric_exposure_index'])} | "
            f"{_mean_ci_cell(dist['m_topological_composite_index'])} |"
        )
    lines.extend([
        "",
        "| Metodo | Escala | Diversidad de alineaciones | Area util | Conexion ramal-troncal |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for key, group in report["groups"].items():
        algorithm, scale = key.split("@", 1)
        dist = group["distributions_generated"]
        lines.append(
            f"| {algorithm} | {scale} m | "
            f"{_mean_ci_cell(dist['m_alignment_diversity'])} | "
            f"{_mean_ci_cell(dist['e_useful_area_ratio'])} | "
            f"{_mean_ci_cell(dist['e_branch_trunk_connection'])} |"
        )

    lines.extend([
        "",
        "## Diagnosticos auxiliares",
        "",
        "| Metodo | Escala | Carga de reparacion | Complejidad ciclica | Presion de cuello | Componentes del grafo |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for key, group in report["groups"].items():
        algorithm, scale = key.split("@", 1)
        dist = group["distributions_generated"]
        lines.append(
            f"| {algorithm} | {scale} m | "
            f"{_mean_ci_cell(dist['m_repair_burden'], 5)} | "
            f"{_mean_ci_cell(dist['m_cycle_complexity'])} | "
            f"{_mean_ci_cell(dist['m_choke_pressure'], 5)} | "
            f"{_mean_ci_cell(dist['graph_components'])} |"
        )

    lines.extend(["", "## Causas por capa", ""])
    for key, group in report["groups"].items():
        lines.append(
            f"- `{key}`: tecnicas: {_render_causes(group['technical_failure_causes'])}; "
            f"perfil espacial: {_render_causes(group['layout_profile_failure_causes'])}; "
            f"calidad exploratoria: {_render_causes(group['exploratory_quality_failure_causes'])}."
        )

    lines.extend([
        "",
        "## Cambio observado de 50 m a 80 m",
        "",
        "| Metodo | Delta validez tecnica | Delta perfil espacial | Delta reparacion media | Delta conexion ramal-troncal |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for algorithm, values in report["scale_comparisons"].items():
        rates = values["rate_change_80_minus_50"]
        metrics = values["generated_mean_change_80_minus_50"]
        lines.append(
            f"| {algorithm} | {_fmt(rates['valid_technical'])} | "
            f"{_fmt(rates['meets_layout_profile'])} | "
            f"{_fmt(metrics['m_repair_burden'], 5)} | "
            f"{_fmt(metrics['e_branch_trunk_connection'])} |"
        )

    lines.extend([
        "",
        "## Interpretacion permitida",
        "",
        "`valid_technical` expresa factibilidad tecnica de la distribucion postprocesada dentro del contrato del prototipo. No demuestra cumplimiento normativo ni validez tactica, operacional, pedagogica o humana.",
        "",
        "`meets_layout_profile` y `meets_exploratory_quality_profile` son resultados separados. El segundo depende de umbrales calibrados y no constituye una escala universal de calidad.",
        "",
        "Las distribuciones condicionadas a validez tecnica se conservan en `official_analysis.json` como analisis secundario. La seleccion de un generador debe triangular factibilidad, estabilidad entre escalas, salidas continuas, cumplimiento del perfil y carga correctiva; el radar no establece un ranking oficial.",
        "",
        "Los dos tamanos evaluados permiten describir sensibilidad observada a la escala, no una ley general de escalabilidad.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    run_50 = _resolve_run_dir(args.scale_50_run)
    run_80 = _resolve_run_dir(args.scale_80_run)
    input_files = [run_50 / "per_seed_metrics.csv", run_80 / "per_seed_metrics.csv"]
    rows = _read_csv(input_files[0]) + _read_csv(input_files[1])

    artifact_audits = {
        "50": _audit_run_artifacts(
            run_50, 50.0, args.expected_seeds, args.seed_start, args.expected_source_id
        ),
        "80": _audit_run_artifacts(
            run_80, 80.0, args.expected_seeds, args.seed_start, args.expected_source_id
        ),
    }
    critical_source_audit = _audit_critical_sources(
        artifact_audits["50"], artifact_audits["80"]
    )
    grouped: Dict[Tuple[str, float], List[Dict[str, str]]] = defaultdict(list)
    for row in rows:
        scale = _as_float(row.get("map_size"))
        if scale is not None:
            grouped[(row.get("algorithm", ""), scale)].append(row)
    groups = {
        f"{algorithm}@{scale:g}": _summarize_group(
            grouped.get((algorithm, scale), []), f"{algorithm}@{scale:g}"
        )
        for algorithm in EXPECTED_ALGORITHMS
        for scale in EXPECTED_SCALES
    }

    design_audit = _audit_design(rows, args.expected_seeds, args.seed_start)
    design_audit["artifact_audits"] = artifact_audits
    design_audit["critical_source_audit"] = critical_source_audit
    design_audit["passed"] = (
        design_audit["passed"]
        and all(audit["passed"] for audit in artifact_audits.values())
        and critical_source_audit["passed"]
        and all(group["errors"]["total"] == 0 for group in groups.values())
    )
    source_fingerprint = artifact_audits["50"].get("source_fingerprint")
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_contract_version": "3.0",
        "analysis_role": "descriptive_with_exploratory_sensitivity_separate",
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
        "bootstrap_base_seed": BOOTSTRAP_SEED,
        "source_fingerprint": source_fingerprint,
        "input_runs": {"50": str(run_50.resolve()), "80": str(run_80.resolve())},
        "audit": design_audit,
        "groups": groups,
        "scale_comparisons": _scale_comparisons(groups),
    }

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = args.output_dir / f"official_analysis_{timestamp}"
    output.mkdir(parents=True, exist_ok=False)
    _write_csv(rows, output / "per_seed_metrics_combined.csv")
    (output / "official_analysis.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _write_markdown(report, output / "official_report.md")
    print(f"Audit passed: {report['audit']['passed']}")
    print(f"Rows: {report['audit']['observed_total']}/{report['audit']['expected_total']}")
    print(f"Output: {output}")
    if not report["audit"]["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
