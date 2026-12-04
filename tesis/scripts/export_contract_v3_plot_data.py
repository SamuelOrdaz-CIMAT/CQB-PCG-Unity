"""Export simplified plot tables for the thesis results chapter.

This script is presentation-only: it reads the official combined per-seed CSV,
validates the frozen 3 x 2 x 100 design, and writes small CSV files intended for
pgfplots. It never reruns generators or mutates benchmark results.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = (
    REPO_ROOT
    / "sweep_results"
    / "contract_v3"
    / "analysis"
    / "official_analysis_20260812T213200_294807Z"
    / "per_seed_metrics_combined.csv"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "tesis" / "plot_data"

EXPECTED_ALGORITHMS = ("bsp_baseline", "partition_pack", "shape_grammar")
EXPECTED_SCALES = (50.0, 80.0)
EXPECTED_ROWS_PER_GROUP = 100

VALIDITY_FIELDS = (
    ("valid_technical", "Validez tecnica"),
    ("meets_layout_profile", "Perfil espacial"),
    ("meets_exploratory_quality_profile", "Calidad exploratoria"),
)

DISTRIBUTION_FIELDS = (
    ("m_repair_burden", "repair_burden"),
    ("e_branch_trunk_connection", "corridor_coherence"),
    ("generation_ms", "generation_ms"),
)

SUMMARY_FIELDS = (
    "m_longitudinal_visibility_proxy",
    "m_geometric_exposure_index",
    "m_topological_composite_index",
    "m_alignment_diversity",
    "e_useful_area_ratio",
    "e_branch_trunk_connection",
    "m_repair_burden",
    "m_cycle_complexity",
    "m_choke_pressure",
    "structure_choke_ratio",
    "m_funnel_exp",
    "m_los_risk",
    "m_room_elongation",
    "e_space_ratio",
    "generation_ms",
    "radar_profile_seed",
)

INVALIDITY_CATEGORIES = (
    ("valid", "Tecnicamente valida"),
    ("disconnected_only", "No valida: desconexion"),
    ("other_invalid", "Otras causas tecnicas"),
)

GENERATION_CONFIG_FLAGS = (
    "config_values_finite", "config_dimensions_positive",
    "config_room_bounds_ordered", "config_nested_bounds_ordered",
    "config_corridor_widths_ordered", "config_door_compatible",
    "config_aspect_ratio_valid", "config_probabilities_valid",
    "config_loop_type_valid",
)
TECHNICAL_STRUCTURE_FLAGS = (
    "structure_geometry_nonempty", "structure_geometry_finite",
    "structure_dimensions_positive", "structure_within_map",
    "structure_door_references", "structure_connected", "structure_door_clearance",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export official contract plot data for thesis pgfplots."
    )
    parser.add_argument("--input-csv", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--expected-rows-per-group", type=int, default=100)
    return parser.parse_args()


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: Iterable[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        writer.writerows(rows)


def as_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def as_int(value: Any) -> int | None:
    number = as_float(value)
    return None if number is None else int(number)


def fmt_float(value: float | None, digits: int = 6) -> str:
    if value is None:
        return ""
    if digits == 0:
        return f"{value:.0f}"
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


def group_key(row: dict[str, str]) -> tuple[str, float]:
    scale = as_float(row.get("map_size"))
    if scale is None:
        raise ValueError("Found row with missing/non-finite map_size")
    return row.get("algorithm", ""), scale


def group_label(algorithm: str, scale: float) -> str:
    return f"{algorithm}@{scale:g}m"


def wilson_interval(successes: int, total: int) -> tuple[float, float]:
    if total <= 0:
        raise ValueError("Wilson interval requires a positive denominator")
    z = 1.959963984540054
    p = successes / total
    denominator = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denominator
    half_width = (
        z
        * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total))
        / denominator
    )
    return max(0.0, center - half_width), min(1.0, center + half_width)


def decode_flags(row: dict[str, str], field: str) -> dict[str, Any]:
    try:
        value = json.loads(row.get(field) or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def validate_design(rows: list[dict[str, str]], expected_rows_per_group: int) -> None:
    expected_total = len(EXPECTED_ALGORITHMS) * len(EXPECTED_SCALES) * expected_rows_per_group
    if len(rows) != expected_total:
        raise ValueError(f"Expected {expected_total} rows, found {len(rows)}")

    grouped: dict[tuple[str, float], list[dict[str, str]]] = defaultdict(list)
    seen: Counter[tuple[str, float, int]] = Counter()
    for row in rows:
        algorithm, scale = group_key(row)
        seed = as_int(row.get("seed"))
        if seed is None:
            raise ValueError("Found row with missing/non-finite seed")
        grouped[(algorithm, scale)].append(row)
        seen[(algorithm, scale, seed)] += 1

    expected_seeds = set(range(expected_rows_per_group))
    for algorithm in EXPECTED_ALGORITHMS:
        for scale in EXPECTED_SCALES:
            current = grouped.get((algorithm, scale), [])
            seeds = {as_int(row.get("seed")) for row in current}
            if len(current) != expected_rows_per_group or seeds != expected_seeds:
                raise ValueError(
                    f"Invalid design for {group_label(algorithm, scale)}: "
                    f"{len(current)} rows, seeds={sorted(seeds)}"
                )

    duplicates = [key for key, count in seen.items() if count != 1]
    if duplicates:
        raise ValueError(f"Duplicate algorithm/scale/seed keys: {duplicates[:5]}")


def quantile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q
    lower = math.floor(pos)
    upper = math.ceil(pos)
    if lower == upper:
        return ordered[lower]
    weight = pos - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def finite_values(rows: list[dict[str, str]], field: str) -> list[float]:
    values = []
    for row in rows:
        number = as_float(row.get(field))
        if number is not None:
            values.append(number)
    return values


def _binary_state(row: dict[str, str], name: str) -> bool:
    value = as_float(row.get(name))
    if value not in (0.0, 1.0):
        raise ValueError(f"Missing or non-binary state: {name}")
    return bool(value)


def _primary_flags(row: dict[str, str], field: str, required: tuple[str, ...]) -> dict:
    try:
        flags = json.loads(row[field])
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Missing or malformed primary flags: {field}") from exc
    if not isinstance(flags, dict) or not set(required).issubset(flags):
        raise ValueError(f"Incomplete primary flags: {field}")
    selected = flags if field == "technical_structure_flags" else {
        name: flags[name] for name in required
    }
    for name, flag in selected.items():
        if not isinstance(flag, dict) or type(flag.get("active")) is not bool:
            raise ValueError(f"Invalid active flag: {field}.{name}")
        value = flag.get("value")
        if type(value) is not bool and not (value is None and not flag["active"]):
            raise ValueError(f"Non-evaluable or malformed flag: {field}.{name}")
    return selected


def technical_failures(row: dict[str, str]) -> list[str]:
    """Validate primary technical evidence; keep quality/layout profiles separate."""
    config = _primary_flags(row, "config_flags", GENERATION_CONFIG_FLAGS)
    structure = _primary_flags(row, "technical_structure_flags", TECHNICAL_STRUCTURE_FLAGS)
    config_failed = [name for name, f in config.items() if f["active"] and not f["value"]]
    structure_failed = [name for name, f in structure.items() if f["active"] and not f["value"]]
    generated = _binary_state(row, "generated")
    valid_config = _binary_state(row, "valid_config")
    valid_structure = _binary_state(row, "valid_structure")
    valid = _binary_state(row, "valid_technical")
    if valid_config != (not config_failed) or valid_structure != (not structure_failed):
        raise ValueError("Technical states contradict their primary flags")
    if valid != (generated and valid_config and valid_structure):
        raise ValueError("valid_technical contradicts generated/config/structure")
    failures = config_failed + structure_failed
    if not generated:
        failures.append("not_generated")
    return sorted(failures)


def invalidity_category(row: dict[str, str]) -> str:
    failures = technical_failures(row)
    if not failures:
        return "valid"
    return "disconnected_only" if failures == ["structure_connected"] else "other_invalid"


def export_validity(rows: list[dict[str, str]], output_dir: Path) -> None:
    output_rows: list[dict[str, Any]] = []
    for algorithm in EXPECTED_ALGORITHMS:
        for scale in EXPECTED_SCALES:
            current = [row for row in rows if group_key(row) == (algorithm, scale)]
            for field, label in VALIDITY_FIELDS:
                successes = sum(as_int(row.get(field)) == 1 for row in current)
                lower, upper = wilson_interval(successes, len(current))
                output_rows.append(
                    {
                        "algorithm": algorithm,
                        "map_size": fmt_float(scale, 0),
                        "group": group_label(algorithm, scale),
                        "metric": field,
                        "metric_label": label,
                        "n": len(current),
                        "successes": successes,
                        "rate": fmt_float(successes / len(current)),
                        "wilson_low": fmt_float(lower),
                        "wilson_high": fmt_float(upper),
                        "error_low": fmt_float(successes / len(current) - lower),
                        "error_high": fmt_float(upper - successes / len(current)),
                    }
                )
    write_csv(
        output_dir / "validity_plot.csv",
        output_rows,
        (
            "algorithm",
            "map_size",
            "group",
            "metric",
            "metric_label",
            "n",
            "successes",
            "rate",
            "wilson_low",
            "wilson_high",
            "error_low",
            "error_high",
        ),
    )


def export_distribution(rows: list[dict[str, str]], output_dir: Path) -> None:
    output_rows: list[dict[str, Any]] = []
    for row in rows:
        algorithm, scale = group_key(row)
        generation_ms = as_float(row.get("generation_ms"))
        out = {
            "algorithm": algorithm,
            "map_size": fmt_float(scale, 0),
            "group": group_label(algorithm, scale),
            "seed": row.get("seed", ""),
            "valid_technical": row.get("valid_technical", ""),
            "meets_layout_profile": row.get("meets_layout_profile", ""),
            "generation_ms_log10": fmt_float(math.log10(generation_ms), 8)
            if generation_ms and generation_ms > 0
            else "",
        }
        for source, target in DISTRIBUTION_FIELDS:
            out[target] = fmt_float(as_float(row.get(source)), 8)
        output_rows.append(out)
    write_csv(
        output_dir / "distribution_plot.csv",
        output_rows,
        (
            "algorithm",
            "map_size",
            "group",
            "seed",
            "valid_technical",
            "meets_layout_profile",
            "repair_burden",
            "corridor_coherence",
            "generation_ms",
            "generation_ms_log10",
        ),
    )


def export_invalidity(rows: list[dict[str, str]], output_dir: Path) -> None:
    output_rows: list[dict[str, Any]] = []
    diagnostics: list[dict[str, Any]] = []
    for algorithm in EXPECTED_ALGORITHMS:
        for scale in EXPECTED_SCALES:
            current = [row for row in rows if group_key(row) == (algorithm, scale)]
            counts = Counter()
            for row in current:
                failures = technical_failures(row)
                category = ("valid" if not failures else "disconnected_only"
                            if failures == ["structure_connected"] else "other_invalid")
                counts[category] += 1
                if failures:
                    diagnostics.append({
                        "algorithm": algorithm, "map_size": fmt_float(scale, 0),
                        "seed": row.get("seed", ""), "category": category,
                        "technical_failures": json.dumps(failures, ensure_ascii=False),
                    })
            for category, label in INVALIDITY_CATEGORIES:
                count = counts.get(category, 0)
                output_rows.append(
                    {
                        "algorithm": algorithm,
                        "map_size": fmt_float(scale, 0),
                        "group": group_label(algorithm, scale),
                        "category": category,
                        "category_label": label,
                        "n": len(current),
                        "count": count,
                        "rate": fmt_float(count / len(current)),
                    }
                )
    write_csv(
        output_dir / "invalidity_plot.csv",
        output_rows,
        (
            "algorithm",
            "map_size",
            "group",
            "category",
            "category_label",
            "n",
            "count",
            "rate",
        ),
    )
    write_csv(output_dir / "invalidity_diagnostics.csv", diagnostics,
              ("algorithm", "map_size", "seed", "category", "technical_failures"))


def export_metric_summary(rows: list[dict[str, str]], output_dir: Path) -> None:
    output_rows: list[dict[str, Any]] = []
    for algorithm in EXPECTED_ALGORITHMS:
        for scale in EXPECTED_SCALES:
            current = [row for row in rows if group_key(row) == (algorithm, scale)]
            for metric in SUMMARY_FIELDS:
                values = finite_values(current, metric)
                output_rows.append(
                    {
                        "algorithm": algorithm,
                        "map_size": fmt_float(scale, 0),
                        "group": group_label(algorithm, scale),
                        "metric": metric,
                        "n": len(values),
                        "mean": fmt_float(statistics.fmean(values) if values else None),
                        "sd": fmt_float(statistics.stdev(values) if len(values) > 1 else None),
                        "min": fmt_float(min(values) if values else None),
                        "q1": fmt_float(quantile(values, 0.25)),
                        "median": fmt_float(quantile(values, 0.50)),
                        "q3": fmt_float(quantile(values, 0.75)),
                        "max": fmt_float(max(values) if values else None),
                    }
                )
    write_csv(
        output_dir / "metric_summary_plot.csv",
        output_rows,
        (
            "algorithm",
            "map_size",
            "group",
            "metric",
            "n",
            "mean",
            "sd",
            "min",
            "q1",
            "median",
            "q3",
            "max",
        ),
    )


def export_quality_failures(rows: list[dict[str, str]], output_dir: Path) -> None:
    output_rows: list[dict[str, Any]] = []
    for algorithm in EXPECTED_ALGORITHMS:
        for scale in EXPECTED_SCALES:
            current = [row for row in rows if group_key(row) == (algorithm, scale)]
            failures: Counter[str] = Counter()
            for row in current:
                if as_int(row.get("meets_exploratory_quality_profile")) == 1:
                    continue
                for name, report in decode_flags(row, "quality_flags").items():
                    if isinstance(report, dict) and report.get("active", True):
                        if report.get("value") is False:
                            failures[name] += 1
            for metric, count in failures.most_common():
                output_rows.append(
                    {
                        "algorithm": algorithm,
                        "map_size": fmt_float(scale, 0),
                        "group": group_label(algorithm, scale),
                        "metric": metric,
                        "failed_count": count,
                        "n": len(current),
                        "failed_rate": fmt_float(count / len(current)),
                    }
                )
    write_csv(
        output_dir / "quality_failure_plot.csv",
        output_rows,
        (
            "algorithm",
            "map_size",
            "group",
            "metric",
            "failed_count",
            "n",
            "failed_rate",
        ),
    )


def main() -> None:
    args = parse_args()
    rows = read_rows(args.input_csv)
    validate_design(rows, args.expected_rows_per_group)

    export_validity(rows, args.output_dir)
    export_distribution(rows, args.output_dir)
    export_invalidity(rows, args.output_dir)
    export_metric_summary(rows, args.output_dir)
    export_quality_failures(rows, args.output_dir)

    print(f"Validated rows: {len(rows)}")
    print(f"Validated groups: {len(EXPECTED_ALGORITHMS) * len(EXPECTED_SCALES)}")
    print(f"Rows per group: {args.expected_rows_per_group}")
    print(f"Output directory: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
