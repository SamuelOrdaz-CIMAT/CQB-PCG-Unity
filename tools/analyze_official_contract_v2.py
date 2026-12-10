"""Audit and summarize the 600 official runs under evaluation contract 2.0.

This tool is read-only with respect to benchmark inputs. It combines the 50 m and
80 m per-seed files, verifies the experimental design, and reports Wilson 95%
intervals for rates plus percentile-bootstrap 95% intervals for continuous means.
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
    "valid_computational",
    "quality_evaluable",
    "meets_quality_profile",
    "accepted",
)
CONTINUOUS_FIELDS = (
    "generation_ms",
    "rooms",
    "corridors",
    "doors",
    "m_combat_exposure",
    "m_topological_complexity",
    "m_spatial_complexity",
    "m_cycle_complexity",
    "m_choke_pressure",
    "m_repair_burden",
    "m_funnel_exp",
    "m_funnel_exp_geom",
    "m_los_risk",
    "m_room_elongation",
    "funnel_count_geom",
    "funnel_count_los",
    "funnel_rejections",
    "e_space_ratio",
    "e_corridor_coherence",
    "radar_exposure_balance",
    "radar_topological_complexity",
    "radar_spatial_richness",
    "radar_corridor_coherence",
    "radar_profile_seed",
    "penalized_score_seed",
)
JSON_FLAG_FIELDS = ("config_flags", "structure_flags", "quality_flags")
BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 20260807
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
    "utils/tactical_chokepoints.py",
    "utils/tactical_generator.py",
    "utils/validator.py",
)
HISTORICAL_EXCLUDED_FIELDS = {
    "algorithm",
    "seed",
    "generation_ms",
    "valid_sizes",
    "valid_funnel",
    "valid_connected",
    "valid_beta",
    "valid_c8",
    "valid_all",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze the official 50 m and 80 m contract 2.0 benchmarks."
    )
    parser.add_argument("--scale-50-run", required=True, type=Path)
    parser.add_argument("--scale-80-run", required=True, type=Path)
    parser.add_argument("--historical-scale-50-run", type=Path)
    parser.add_argument("--historical-scale-80-run", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--expected-seeds", type=int, default=100)
    parser.add_argument("--seed-start", type=int, default=0)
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
    checks = {
        "summary_contract_2_0": summary.get("evaluation_contract_version") == "2.0",
        "summary_scale": _as_float(summary.get("map_size")) == expected_scale,
        "summary_seed_count": _as_int(summary.get("num_seeds")) == expected_seeds,
        "summary_seed_start": _as_int(summary.get("seed_start")) == seed_start,
        "summary_algorithms": tuple(summary.get("algorithms", [])) == EXPECTED_ALGORITHMS,
        "manifest_contract_2_0": manifest.get("evaluation_contract_version") == "2.0",
        "manifest_scale": manifest.get("scales") == [expected_scale],
        "manifest_seeds": manifest.get("seeds") == expected_seed_list,
        "manifest_algorithms": tuple(manifest.get("algorithms", [])) == EXPECTED_ALGORITHMS,
        "manifest_source_fingerprint": bool(
            manifest.get("source_fingerprint", {}).get("identifier")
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
    return {
        "passed": not missing and not changed,
        "missing": missing,
        "changed": changed,
        "paths_checked": list(CRITICAL_SOURCE_PATHS),
    }


def _values_equal(first: str, second: str) -> bool:
    first_number = _as_float(first)
    second_number = _as_float(second)
    if first_number is not None and second_number is not None:
        return math.isclose(first_number, second_number, rel_tol=1e-12, abs_tol=1e-12)
    return first == second


def _compare_historical(
    current_rows: List[Dict[str, str]],
    historical_runs: Dict[float, Path],
) -> Dict[str, Any]:
    historical_rows = []
    input_sha256 = {}
    for scale, run_dir in historical_runs.items():
        path = run_dir / "per_seed_metrics.csv"
        input_sha256[str(path.resolve())] = _sha256(path)
        for row in _read_csv(path):
            row = dict(row)
            row["_historical_scale"] = str(scale)
            historical_rows.append(row)

    current_index = {
        (row.get("algorithm"), _as_float(row.get("map_size")), _as_int(row.get("seed"))): row
        for row in current_rows
    }
    missing_keys = []
    formula_differences = Counter()
    group_classification = defaultdict(lambda: Counter({
        "historical_valid_current_valid": 0,
        "historical_valid_current_invalid": 0,
        "historical_invalid_current_valid": 0,
        "historical_invalid_current_invalid": 0,
    }))
    changed_seeds = defaultdict(list)
    compared_fields = set()

    for historical in historical_rows:
        algorithm = historical.get("algorithm")
        scale = _as_float(historical.get("_historical_scale"))
        seed = _as_int(historical.get("seed"))
        current = current_index.get((algorithm, scale, seed))
        if current is None:
            missing_keys.append([algorithm, scale, seed])
            continue
        fields = [
            field
            for field in historical
            if field not in HISTORICAL_EXCLUDED_FIELDS
            and not field.startswith("_")
            and field in current
        ]
        compared_fields.update(fields)
        for field in fields:
            if not _values_equal(historical.get(field, ""), current.get(field, "")):
                formula_differences[field] += 1

        old_valid = _as_int(historical.get("valid_all")) == 1
        new_valid = _as_int(current.get("valid_computational")) == 1
        old_label = "valid" if old_valid else "invalid"
        new_label = "valid" if new_valid else "invalid"
        group_key = f"{algorithm}@{scale:g}"
        group_classification[group_key][f"historical_{old_label}_current_{new_label}"] += 1
        if old_valid != new_valid:
            changed_seeds[group_key].append(seed)

    expected_keys = {
        (row.get("algorithm"), _as_float(row.get("map_size")), _as_int(row.get("seed")))
        for row in current_rows
    }
    historical_keys = {
        (
            row.get("algorithm"),
            _as_float(row.get("_historical_scale")),
            _as_int(row.get("seed")),
        )
        for row in historical_rows
    }
    extra_current_keys = sorted(
        [list(key) for key in expected_keys - historical_keys],
        key=str,
    )
    return {
        "passed_formula_equivalence": (
            not missing_keys and not extra_current_keys and not formula_differences
        ),
        "historical_rows": len(historical_rows),
        "current_rows": len(current_rows),
        "fields_compared": sorted(compared_fields),
        "formula_differences": dict(formula_differences),
        "missing_current_keys": missing_keys,
        "extra_current_keys": extra_current_keys,
        "classification_confusion": {
            key: dict(value) for key, value in sorted(group_classification.items())
        },
        "changed_classification_seeds": {
            key: value for key, value in sorted(changed_seeds.items())
        },
        "input_sha256": input_sha256,
    }


def _summarize_group(rows: List[Dict[str, str]], group_key: str) -> Dict[str, Any]:
    generated_rows = [row for row in rows if _as_int(row.get("generated")) == 1]
    quality_rows = [row for row in rows if _as_int(row.get("quality_evaluable")) == 1]
    denominators = {
        "generated": len(rows),
        "metrics_evaluable": len(generated_rows),
        "valid_computational": len(rows),
        "quality_evaluable": len(generated_rows),
        "meets_quality_profile": len(quality_rows),
        "accepted": len(rows),
    }
    rates = {}
    for field in RATE_FIELDS:
        successes = sum(_as_int(row.get(field)) == 1 for row in rows)
        rates[field] = _rate(successes, denominators[field])

    distributions = {
        field: _distribution(_finite_values(generated_rows, field), group_key, field)
        for field in CONTINUOUS_FIELDS
    }
    radar_conditional_rows = [
        row for row in generated_rows if _as_int(row.get("valid_computational")) == 1
    ]
    distributions["radar_profile_seed_conditional_valid"] = _distribution(
        _finite_values(radar_conditional_rows, "radar_profile_seed"),
        group_key,
        "radar_profile_seed_conditional_valid",
    )
    return {
        "rows": len(rows),
        "rates": rates,
        "errors": _error_counts(rows),
        "null_counts_generated": {
            field: len(generated_rows) - len(_finite_values(generated_rows, field))
            for field in CONTINUOUS_FIELDS
        },
        "invalid_computational_causes": _failure_causes(
            rows,
            ("config_flags", "structure_flags"),
            "valid_computational",
        ),
        "quality_profile_failure_causes": _failure_causes(
            quality_rows,
            ("quality_flags",),
            "meets_quality_profile",
        ),
        "flags": {field: _flag_counts(generated_rows, field) for field in JSON_FLAG_FIELDS},
        "distributions": distributions,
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
            rate_changes[field] = None if value_50 is None or value_80 is None else value_80 - value_50
        metric_changes = {}
        for field in CONTINUOUS_FIELDS:
            value_50 = at_50["distributions"][field]["mean"]
            value_80 = at_80["distributions"][field]["mean"]
            metric_changes[field] = None if value_50 is None or value_80 is None else value_80 - value_50
        comparisons[algorithm] = {
            "rate_change_80_minus_50": rate_changes,
            "mean_change_80_minus_50": metric_changes,
        }
    return comparisons


def _fmt(value: Optional[float], digits: int = 3) -> str:
    return "NA" if value is None else f"{value:.{digits}f}"


def _write_markdown(report: Dict[str, Any], path: Path) -> None:
    lines = [
        "# Analisis oficial del contrato de evaluacion 2.0",
        "",
        f"- Corridas: `{report['audit']['observed_total']}/{report['audit']['expected_total']}`",
        f"- Auditoria del diseno: `{'APROBADA' if report['audit']['passed'] else 'FALLIDA'}`",
        f"- Bootstrap: `{BOOTSTRAP_RESAMPLES}` remuestras; semilla base `{BOOTSTRAP_SEED}`",
        "",
        "## Tasas principales",
        "",
        "| Metodo | Escala | Generadas | Validez computacional [IC95% Wilson] | Calidad [IC95% Wilson] | Aceptadas |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, group in report["groups"].items():
        algorithm, scale = key.split("@", 1)
        valid = group["rates"]["valid_computational"]
        quality = group["rates"]["meets_quality_profile"]
        generated = group["rates"]["generated"]
        accepted = group["rates"]["accepted"]
        valid_ci = valid["wilson_95"] or [None, None]
        quality_ci = quality["wilson_95"] or [None, None]
        lines.append(
            f"| {algorithm} | {scale} m | {generated['numerator']}/{generated['denominator']} | "
            f"{_fmt(valid['rate'])} [{_fmt(valid_ci[0])}, {_fmt(valid_ci[1])}] | "
            f"{_fmt(quality['rate'])} [{_fmt(quality_ci[0])}, {_fmt(quality_ci[1])}] | "
            f"{accepted['numerator']}/{accepted['denominator']} |"
        )

    lines.extend([
        "",
        "## Metricas seleccionadas",
        "",
        "| Metodo | Escala | Radar en validas n/media [bootstrap 95%] | Radar en todas | Coherencia | Reparacion |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for key, group in report["groups"].items():
        algorithm, scale = key.split("@", 1)
        radar = group["distributions"]["radar_profile_seed_conditional_valid"]
        radar_all = group["distributions"]["radar_profile_seed"]
        coherence = group["distributions"]["e_corridor_coherence"]
        repair = group["distributions"]["m_repair_burden"]
        radar_ci = radar["bootstrap_mean_95"] or [None, None]
        lines.append(
            f"| {algorithm} | {scale} m | {radar['n']}/{_fmt(radar['mean'])} "
            f"[{_fmt(radar_ci[0])}, {_fmt(radar_ci[1])}] | "
            f"{_fmt(radar_all['mean'])} | {_fmt(coherence['mean'])} | {_fmt(repair['mean'], 5)} |"
        )

    lines.extend(["", "## Causas de invalidez", ""])
    for key, group in report["groups"].items():
        causes = group["invalid_computational_causes"]
        rendered = ", ".join(f"{name}={count}" for name, count in causes.items()) or "ninguna"
        lines.append(f"- `{key}`: {rendered}.")

    lines.extend(["", "## Fallos del perfil de calidad", ""])
    for key, group in report["groups"].items():
        causes = group["quality_profile_failure_causes"]
        rendered = ", ".join(f"{name}={count}" for name, count in causes.items()) or "ninguno"
        lines.append(f"- `{key}`: {rendered}.")

    historical = report.get("historical_comparison")
    if historical:
        lines.extend([
            "",
            "## Comparacion con la clasificacion historica",
            "",
            f"- Equivalencia de formulas y valores comunes: `{'APROBADA' if historical['passed_formula_equivalence'] else 'FALLIDA'}`.",
            f"- Campos numericos comparados: `{len(historical['fields_compared'])}`.",
            f"- Diferencias de formula o valor: `{sum(historical['formula_differences'].values())}`.",
            "",
            "| Metodo y escala | Validas antes | Validas contrato 2.0 | Clasificaciones cambiadas |",
            "|---|---:|---:|---:|",
        ])
        for key, confusion in historical["classification_confusion"].items():
            old_valid = (
                confusion["historical_valid_current_valid"]
                + confusion["historical_valid_current_invalid"]
            )
            new_valid = (
                confusion["historical_valid_current_valid"]
                + confusion["historical_invalid_current_valid"]
            )
            changed = (
                confusion["historical_valid_current_invalid"]
                + confusion["historical_invalid_current_valid"]
            )
            lines.append(f"| {key} | {old_valid}/100 | {new_valid}/100 | {changed} |")

    lines.extend([
        "",
        "## Interpretacion",
        "",
        "La validez computacional expresa cumplimiento del contrato del prototipo; no demuestra validez normativa, tactica, operacional, pedagogica ni humana.",
        "El perfil de calidad y el radar se reportan por separado. La seleccion final debe triangular factibilidad, estabilidad entre escalas, distribuciones metricas y carga de reparacion.",
        "El radar principal se promedia solo entre distribuciones computacionalmente validas; la media sobre todas las generadas se conserva como descripcion secundaria.",
        "Como el benchmark no solicito un escenario runtime, `accepted` coincide con `valid_computational`.",
        "Los datos completos, banderas, errores, intervalos y cambios entre escalas permanecen en `official_analysis.json`.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    if bool(args.historical_scale_50_run) != bool(args.historical_scale_80_run):
        raise SystemExit("Provide both historical run paths or neither one.")
    run_50 = _resolve_run_dir(args.scale_50_run)
    run_80 = _resolve_run_dir(args.scale_80_run)
    input_files = [run_50 / "per_seed_metrics.csv", run_80 / "per_seed_metrics.csv"]
    rows = _read_csv(input_files[0]) + _read_csv(input_files[1])

    artifact_audits = {
        "50": _audit_run_artifacts(
            run_50,
            50.0,
            args.expected_seeds,
            args.seed_start,
        ),
        "80": _audit_run_artifacts(
            run_80,
            80.0,
            args.expected_seeds,
            args.seed_start,
        ),
    }
    critical_source_audit = _audit_critical_sources(
        artifact_audits["50"],
        artifact_audits["80"],
    )
    historical_comparison = None
    if args.historical_scale_50_run and args.historical_scale_80_run:
        historical_comparison = _compare_historical(
            rows,
            {
                50.0: _resolve_run_dir(args.historical_scale_50_run),
                80.0: _resolve_run_dir(args.historical_scale_80_run),
            },
        )

    grouped: Dict[Tuple[str, float], List[Dict[str, str]]] = defaultdict(list)
    for row in rows:
        scale = _as_float(row.get("map_size"))
        if scale is not None:
            grouped[(row.get("algorithm", ""), scale)].append(row)

    groups = {
        f"{algorithm}@{scale:g}": _summarize_group(
            grouped.get((algorithm, scale), []),
            f"{algorithm}@{scale:g}",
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
        and (
            historical_comparison is None
            or historical_comparison["passed_formula_equivalence"]
        )
    )
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
        "bootstrap_base_seed": BOOTSTRAP_SEED,
        "input_runs": {
            "50": str(run_50.resolve()),
            "80": str(run_80.resolve()),
        },
        "audit": design_audit,
        "groups": groups,
        "scale_comparisons": _scale_comparisons(groups),
        "historical_comparison": historical_comparison,
    }

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = args.output_dir / f"official_analysis_{timestamp}"
    output.mkdir(parents=True, exist_ok=False)
    _write_csv(rows, output / "per_seed_metrics_combined.csv")
    (output / "official_analysis.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    _write_markdown(report, output / "official_report.md")

    print(f"Audit passed: {report['audit']['passed']}")
    print(f"Rows: {report['audit']['observed_total']}/{report['audit']['expected_total']}")
    print(f"Output: {output}")
    if not report["audit"]["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
