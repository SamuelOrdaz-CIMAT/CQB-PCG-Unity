"""Independent hand-calculated checks for core geometric metric routines.

Run from the CQB root with:
    python -B tools/verify_geometry_revision.py --output output/new_revision.json

The JSON record is written under output/ and includes inputs, expected and
observed results, tolerances, source hashes, dependency versions, and failures.
This verifier itself runs no generator, API, or official experiment. Its focal
fixtures do not certify exhaustive geometric correctness or tactical quality.
"""

from __future__ import annotations

from datetime import datetime, timezone
import argparse
import hashlib
import json
import math
import os
from importlib.metadata import PackageNotFoundError, version as package_version
from pathlib import Path
import platform
import sys
import importlib.util
from unittest.mock import patch

DEPENDENCIES = ("shapely", "networkx", "scipy")


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DEFAULT_OUTPUT = ROOT / "output" / "revision_geometrica_r2_20261108" / "geometria_r2.json"
VERIFIER_REVISION = "2026-11-08-recursive-tolerance-rectangle-oracle-r2"
SOURCE_PATHS = [
    "utils/metrics_core.py",
    "utils/tactical_visibility.py",
    "utils/tactical_chokepoints.py",
    "utils/tactical_repairs.py",
    "utils/tactical_graph.py",
    "utils/geometry_validation.py",
    "utils/layout_spec.py",
    "utils/evaluation_contract.py",
    "api/service.py",
    "tests/test_metric_constructs.py",
    "tests/test_repair_burden_policy.py",
    "tests/test_geometry_revision.py",
    "tools/verify_geometry_revision.py",
]


def _normalize(value):
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if isinstance(value, dict):
        return {str(k): _normalize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_normalize(v) for v in value]
    if hasattr(value, "item"):
        return _normalize(value.item())
    return value


def _approx(actual, expected, tolerance):
    if isinstance(expected, bool):
        return isinstance(actual, bool) and actual == expected
    if isinstance(expected, dict):
        return (isinstance(actual, dict) and actual.keys() == expected.keys()
                and all(_approx(actual[key], value, tolerance)
                        for key, value in expected.items()))
    if isinstance(expected, (list, tuple)):
        return (isinstance(actual, type(expected)) and len(actual) == len(expected)
                and all(_approx(a, e, tolerance) for a, e in zip(actual, expected)))
    if isinstance(expected, float):
        return not isinstance(actual, bool) and isinstance(actual, (int, float)) and math.isfinite(actual) and math.isclose(
            float(actual), expected, rel_tol=0.0, abs_tol=tolerance
        )
    if isinstance(expected, int):
        return isinstance(actual, int) and not isinstance(actual, bool) and actual == expected
    return actual == expected


def rectangle_detection_checks(detections):
    """Analytic consistency only; it does not certify detection completeness."""
    observed = {"interior": True, "clearance": True, "threshold": True,
                "severity": True, "corridor_ids": True}
    for detection in detections:
        x, y = detection["point"]
        distance = min(x, 10.0-x, y, 2.0-y)
        observed["interior"] &= 0.0 < x < 10.0 and 0.0 < y < 2.0
        observed["clearance"] &= math.isclose(detection["clearance"], distance, abs_tol=1e-10, rel_tol=0.0)
        observed["threshold"] &= 0.0 <= detection["clearance"] < 0.9
        observed["severity"] &= math.isclose(detection["severity"], 1.0-distance/0.9, abs_tol=1e-10, rel_tol=0.0)
        observed["corridor_ids"] &= detection["corridor_ids"] == ["C:0"]
    return {key: bool(value) for key, value in observed.items()}


def _rooms_and_doors(edges):
    node_ids = sorted({node for edge in edges for node in edge})
    rooms = [
        {"id": node, "x": float(node * 3), "y": 0.0, "w": 1.0, "h": 1.0}
        for node in node_ids
    ]
    doors = [
        {
            "x": float(i + 1),
            "y": 0.5,
            "room_ids": [left, right],
        }
        for i, (left, right) in enumerate(edges)
    ]
    return rooms, doors


def _cycle_summary(edges):
    rooms, doors = _rooms_and_doors(edges)
    graph, _ = build_connectivity_graph(rooms, [], doors)
    nodes = set(graph)
    seen = set()
    components = 0
    for node in nodes:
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
    edge_count = sum(len(neighbors) for neighbors in graph.values()) // 2
    # Independent cyclomatic number: E - V + C.
    measured = calculate_metrics(rooms, [], doors, spec=LayoutSpec(), stats={})
    return {"vertices": len(nodes), "edges": edge_count, "components": components,
            "cycle_rank": edge_count - len(nodes) + components,
            "metric_cycle_count": measured["_raw_cycle_count"]}


def _metrics_for_area(rooms, corridors):
    spec = LayoutSpec()
    spec.geometric.map_size = 20.0
    return calculate_metrics(rooms, corridors, [], spec=spec, stats={})


def _case(name, inputs, expected, callback, tolerance=0.0,
          expected_exception=None, finding=None, injected_failure=False):
    try:
        actual = callback()
        observed_exception = None
    except Exception as exc:  # Preserve outcome instead of stopping at first defect.
        actual = None
        observed_exception = type(exc).__name__

    if expected_exception:
        passed = observed_exception == expected_exception
    elif observed_exception is not None:
        passed = False
    else:
        passed = _approx(actual, expected, tolerance)

    case_status = (
        "approved" if passed else
        "execution_error" if observed_exception else
        "discrepancy"
    )
    return {
        "name": name,
        "case_status": case_status,
        "inputs": _normalize(inputs),
        "expected": _normalize(expected),
        "observed": _normalize(actual),
        "observed_exception": observed_exception,
        "tolerance_absolute": tolerance,
        "expected_exception": expected_exception,
        "pass": passed,
        "injected_failure": injected_failure,
        "finding": finding,
    }


def run_cases():
    global LayoutSpec, build_connectivity_graph, calculate_metrics
    global room_elongation_score, branch_trunk_connection_ratio
    global ChokePointAnalyzer, RepairBurden, VisibilityCalculator
    global chokepoints_module, networkx, scipy, shapely

    import networkx
    import scipy
    import shapely
    from utils.layout_spec import LayoutSpec
    from utils.metrics_core import (
        branch_trunk_connection_ratio,
        build_connectivity_graph,
        calculate_metrics,
        room_elongation_score,
    )
    from utils.tactical_chokepoints import ChokePointAnalyzer
    from utils.tactical_repairs import RepairBurden
    from utils.tactical_visibility import VisibilityCalculator
    import utils.tactical_chokepoints as chokepoints_module

    cases = []

    triangle = [(1, 2), (2, 3), (3, 1)]
    cases.append(_case(
        "connectivity_triangle_cycle_rank",
        {"door_edges": triangle},
        {"vertices": 3, "edges": 3, "components": 1, "cycle_rank": 1,
         "metric_cycle_count": 1},
        lambda: _cycle_summary(triangle),
        finding="Expected cycle count computed independently as E - V + C = 3 - 3 + 1 = 1.",
    ))

    tree = [(1, 2), (2, 3)]
    cases.append(_case(
        "connectivity_tree_no_cycle",
        {"door_edges": tree},
        {"vertices": 3, "edges": 2, "components": 1, "cycle_rank": 0,
         "metric_cycle_count": 0},
        lambda: _cycle_summary(tree),
        finding="Expected cycle count computed independently as E - V + C = 2 - 3 + 1 = 0.",
    ))

    cases.append(_case(
        "connectivity_empty_graph",
        {"rooms": [], "corridors": [], "doors": []},
        {"vertices": 0, "edges": 0, "components": 0, "cycle_rank": 0,
         "metric_cycle_count": 0},
        lambda: _cycle_summary([]),
        finding="Empty graph: E - V + C = 0 - 0 + 0 = 0 by convention.",
    ))

    adjacent_rooms = [
        {"id": 1, "x": 0.0, "y": 0.0, "w": 4.0, "h": 4.0},
        {"id": 2, "x": 4.0, "y": 0.0, "w": 4.0, "h": 4.0},
    ]
    shared_door = [{"x": 4.0, "y": 2.0, "room_ids": [1, 2]}]
    open_los = VisibilityCalculator(adjacent_rooms, [], shared_door, door_width=1.0)
    cases.append(_case(
        "visibility_through_door_gap",
        {"rooms": adjacent_rooms, "doors": shared_door,
         "p1": [2.0, 2.0], "p2": [6.0, 2.0], "door_width": 1.0},
        True,
        lambda: open_los.has_line_of_sight((2.0, 2.0), (6.0, 2.0)),
    ))

    cases.append(_case(
        "visibility_occluded_by_remaining_wall",
        {"rooms": adjacent_rooms, "doors": shared_door,
         "p1": [2.0, 0.5], "p2": [6.0, 0.5], "door_width": 1.0},
        False,
        lambda: open_los.has_line_of_sight((2.0, 0.5), (6.0, 0.5)),
    ))

    empty_visibility = VisibilityCalculator([], [], [])
    cases.append(_case(
        "visibility_empty_scene",
        {"rooms": [], "corridors": [], "doors": [], "p1": [0, 0], "p2": [1, 1]},
        True,
        lambda: empty_visibility.has_line_of_sight((0.0, 0.0), (1.0, 1.0)),
        finding="An empty scene has no modeled wall obstruction; this checks ray routine behavior only.",
    ))

    room_on_ray = [{"id": 1, "x": 0.0, "y": 0.0, "w": 4.0, "h": 4.0}]
    collinear_wall_visibility = VisibilityCalculator(room_on_ray, [], [])
    cases.append(_case(
        "visibility_ray_collinear_with_wall_is_occluded",
        {"rooms": room_on_ray, "doors": [], "p1": [1.0, 0.0], "p2": [3.0, 0.0]},
        False,
        lambda: collinear_wall_visibility.has_line_of_sight((1.0, 0.0), (3.0, 0.0)),
        tolerance=0.0,
        finding="A segment lying on the room's bottom wall should be occluded; parallel/collinear segments currently take the denom≈0 false branch.",
    ))

    cases.append(_case(
        "visibility_nonfinite_endpoint_rejected",
        {"rooms": [], "corridors": [], "doors": [], "p1": ["NaN", 0], "p2": [1, 1]},
        None,
        lambda: empty_visibility.has_line_of_sight((float("nan"), 0.0), (1.0, 1.0)),
        expected_exception="ValueError",
        finding="Expected input validation; a returned boolean for NaN would silently treat undefined geometry as visible.",
    ))

    for label, dimensions, expected in [
        ("square", (4.0, 4.0), 0.0),
        ("two_to_one", (4.0, 2.0), 0.5),
        ("zero_short_side", (4.0, 0.0), 1.0),
        ("zero_by_zero", (0.0, 0.0), 0.0),
    ]:
        cases.append(_case(
            f"elongation_{label}", {"width": dimensions[0], "height": dimensions[1]},
            expected, lambda dimensions=dimensions: room_elongation_score(*dimensions),
            tolerance=1e-12,
        ))

    cases.append(_case(
        "elongation_nan_rejected",
        {"width": 4.0, "height": "NaN"}, None,
        lambda: room_elongation_score(4.0, float("nan")),
        expected_exception="ValueError",
        finding="Expected input validation for non-finite dimensions.",
    ))

    area_rooms = [{"id": 1, "x": 0.0, "y": 0.0, "w": 4.0, "h": 3.0}]
    area_corridors = [{"x": 4.0, "y": 0.0, "w": 2.0, "h": 3.0, "type": "trunk"}]
    cases.append(_case(
        "areas_use_sum_of_rectangular_areas",
        {"rooms": area_rooms, "corridors": area_corridors,
         "room_area": 12.0, "corridor_area": 6.0},
        2.0 / 3.0,
        lambda: _metrics_for_area(area_rooms, area_corridors)["e_useful_area_ratio"],
        tolerance=1e-12,
        finding="Independent rectangle areas: 12/(12+6). Overlap is intentionally absent in this fixture.",
    ))

    cases.append(_case(
        "areas_empty_zero_denominator_documented_fallback",
        {"rooms": [], "corridors": []}, 0.0,
        lambda: _metrics_for_area([], [])["e_useful_area_ratio"],
        tolerance=0.0,
        finding="Appendix documents zero for zero net area; this is a sentinel, not an observed area proportion.",
    ))

    cases.append(_case(
        "areas_nonfinite_room_rejected",
        {"rooms": [{"id": 1, "x": 0, "y": 0, "w": "NaN", "h": 3}], "corridors": []},
        None,
        lambda: _metrics_for_area(
            [{"id": 1, "x": 0.0, "y": 0.0, "w": float("nan"), "h": 3.0}], []
        )["e_useful_area_ratio"],
        expected_exception="ValueError",
        finding="Expected finite geometry validation before area aggregation.",
    ))

    trunk = {"x": 0.0, "y": 0.0, "w": 10.0, "h": 2.0, "type": "trunk"}
    branch_touch = {"x": 2.0, "y": 2.0, "w": 2.0, "h": 4.0, "type": "branch"}
    branch_at_tolerance = {"x": 2.0, "y": 2.15, "w": 2.0, "h": 4.0, "type": "branch"}
    branch_beyond = {"x": 2.0, "y": 2.1501, "w": 2.0, "h": 4.0, "type": "branch"}
    cases.extend([
        _case("branch_trunk_exact_touch", {"trunk": trunk, "branch": branch_touch}, 1.0,
              lambda: branch_trunk_connection_ratio([trunk, branch_touch]), tolerance=0.0),
        _case("branch_trunk_tolerance_boundary_0_15m",
              {"trunk": trunk, "branch": branch_at_tolerance, "tolerance": 0.15}, 1.0,
              lambda: branch_trunk_connection_ratio([trunk, branch_at_tolerance]), tolerance=0.0),
        _case("branch_trunk_just_beyond_tolerance",
              {"trunk": trunk, "branch": branch_beyond, "tolerance": 0.15}, 0.0,
              lambda: branch_trunk_connection_ratio([trunk, branch_beyond]), tolerance=0.0),
        _case("branch_trunk_no_branches_null", {"corridors": [trunk]}, None,
              lambda: branch_trunk_connection_ratio([trunk]), tolerance=0.0),
        _case("branch_trunk_nonfinite_rejected",
              {"trunk": trunk, "branch_x": "NaN"}, None,
              lambda: branch_trunk_connection_ratio([
                  trunk, {"x": float("nan"), "y": 2.0, "w": 2.0, "h": 4.0, "type": "branch"}
              ]), expected_exception="ValueError",
              finding="Expected finite geometry validation before Shapely intersection."),
    ])

    cases.extend([
        _case("repair_burden_twenty_percent_repairs",
              {"doors_normal": 8, "doors_forced": 1, "doors_emergency": 1,
               "doors_loop_guarantee": 4, "doors_nested_forced": 2},
              0.2,
              lambda: RepairBurden.compute_repair_burden({
                  "doors_normal": 8, "doors_forced": 1, "doors_emergency": 1,
                  "doors_loop_guarantee": 4, "doors_nested_forced": 2
              }), tolerance=1e-12,
              finding="Independent calculation: (1+1)/(8+1+1)=0.2; deliberate additions excluded."),
        _case("repair_burden_no_denominator_null",
              {"doors_normal": 0, "doors_forced": 0, "doors_emergency": 0}, None,
              lambda: RepairBurden.compute_repair_burden({
                  "doors_normal": 0, "doors_forced": 0, "doors_emergency": 0
              }), tolerance=0.0),
        _case("repair_burden_missing_counter_rejected",
              {"doors_normal": 0, "doors_forced": 0}, None,
              lambda: RepairBurden.compute_repair_burden({
                  "doors_normal": 0, "doors_forced": 0
              }), expected_exception="ValueError",
              finding="Missing count is distinct from an observed zero; null is reserved for a known zero denominator."),
        _case("repair_burden_all_repairs_boundary",
              {"doors_normal": 0, "doors_forced": 2, "doors_emergency": 0}, 1.0,
              lambda: RepairBurden.compute_repair_burden({
                  "doors_normal": 0, "doors_forced": 2, "doors_emergency": 0
              }), tolerance=0.0),
        _case("repair_burden_nonfinite_rejected", {"doors_normal": 2, "doors_forced": "NaN", "doors_emergency": 0}, None,
              lambda: RepairBurden.compute_repair_burden(
                  {"doors_normal": 2, "doors_forced": float("nan"), "doors_emergency": 0}
              ), expected_exception="ValueError",
              finding="Expected validation that repair counters are finite."),
    ])
    for counter in ("doors_normal", "doors_forced", "doors_emergency"):
        for label, value in (("nan", float("nan")), ("positive_infinity", float("inf")),
                             ("negative_infinity", float("-inf"))):
            stats = {name: 0 for name in ("doors_normal", "doors_forced", "doors_emergency")}
            stats[counter] = value
            case_inputs = {name: 0 for name in ("doors_normal", "doors_forced", "doors_emergency")}
            case_inputs[counter] = label
            cases.append(_case(
                f"repair_burden_{counter}_{label}_rejected",
                case_inputs, None,
                lambda stats=stats: RepairBurden.compute_repair_burden(stats),
                expected_exception="ValueError",
                finding="Non-finite count must raise ValueError, never become zero or a numeric metric.",
            ))

    chain_rooms, chain_doors = _rooms_and_doors([(1, 2), (2, 3)])
    chain = ChokePointAnalyzer(chain_rooms, [], chain_doors)
    expected_pressures = {"R:1": 0.0, "R:2": 2.0 / 3.0, "R:3": 0.0}
    cases.append(_case(
        "choke_topology_only_three_node_path",
        {"rooms": chain_rooms, "door_edges": [(1, 2), (2, 3)], "corridors": [],
         "safe_corridor_width": 2.0},
        expected_pressures,
        lambda: chain.choke_pressure(safe_corridor_width=2.0),
        tolerance=1e-12,
        finding="Independent NetworkX definition: center betweenness=1, degree=2, redundancy=1/3; pressure=2/3.",
    ))

    wide_corridor = [{"x": 0.0, "y": 0.0, "w": 10.0, "h": 2.0, "type": "trunk"}]
    def _rectangle_detection_consistency():
        detections = ChokePointAnalyzer([], wide_corridor, []).geometric_choke_points(0.9)
        return rectangle_detection_checks(detections)
    cases.append(_case(
        "voronoi_rectangle_detection_geometric_consistency",
        {"corridors": wide_corridor, "clearance_threshold": 0.9},
        {"interior": True, "clearance": True, "threshold": True, "severity": True, "corridor_ids": True},
        _rectangle_detection_consistency,
        tolerance=0.0,
        finding="Analytic point-to-rectangle-boundary consistency, not completeness or a universal definition of choke. An empty result is allowed; no detection count is asserted.",
    ))

    narrow_corridor = [{"x": 0.0, "y": 0.0, "w": 10.0, "h": 0.8, "type": "trunk"}]
    def _voronoi_fault_result():
        analyzer = ChokePointAnalyzer([], narrow_corridor, [])
        with patch.object(chokepoints_module, "Voronoi", side_effect=RuntimeError("injected Voronoi failure")):
            return analyzer.geometric_choke_points(0.6)

    cases.append(_case(
        "voronoi_failure_propagates_instead_of_no_detections",
        {"corridors": narrow_corridor, "clearance_threshold": 0.6,
         "fault_injection": "Voronoi constructor raises RuntimeError"},
        None,
        _voronoi_fault_result,
        tolerance=0.0,
        expected_exception="RuntimeError",
        finding="Fault injection checks the explicit r2 failure policy, not the Voronoi calculation.",
        injected_failure=True,
    ))

    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    source_hashes = {relative: hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
                     for relative in SOURCE_PATHS}
    missing = [name for name in DEPENDENCIES if importlib.util.find_spec(name) is None]
    # Do not reuse the original pending fixtures, whose oracles predated r2.
    # With a missing dependency nothing is promoted to an executed approval.
    cases = [] if missing else run_cases()
    summary = {
        "cases": 38,
        "executed": len(cases),
        "passed": sum(case["pass"] is True for case in cases),
        "failed": sum(case["pass"] is False for case in cases),
        "discrepancies": sum(case["case_status"] == "discrepancy" for case in cases),
        "execution_errors": sum(case["case_status"] == "execution_error" for case in cases),
        "pending": 38 - len(cases),
    }
    report = {
        "title": "Focal geometry checks with reconciled r2 oracles",
        "command": "python -B " + " ".join(sys.argv),
        "working_directory": str(ROOT),
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "contract_version": "3.0; later development revision",
        "verifier_revision": VERIFIER_REVISION,
        "execution_status": "blocked_missing_dependencies" if missing else "executed",
        "missing_dependencies": missing,
        "runtime": {"python": platform.python_version(), "platform": platform.platform(),
                    **{name: "unavailable" if name in missing else package_version(name)
                       for name in DEPENDENCIES}},
        "source_sha256": source_hashes,
        "scope_note": "Focal functions and injected failure handling, not exhaustive geometry verification or a reproduction of the official runs. The rectangle oracle checks consistency, not completeness.",
        "summary": summary,
        "cases": cases,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    print("record=" + str(output_path))
    return 0 if not missing and summary["failed"] == 0 and summary["pending"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
