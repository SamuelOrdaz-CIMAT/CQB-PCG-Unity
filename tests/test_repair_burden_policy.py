import json
import math
import unittest
import warnings
from decimal import Decimal

from utils.evaluation_contract import evaluate_contract, sanitize_json_nonfinite
from utils.layout_spec import LayoutSpec
from utils.tactical_repairs import RepairBurden


def valid_layout():
    rooms = [
        {"id": 1, "x": 0.0, "y": 0.0, "w": 4.0, "h": 4.0, "room_type": "dominant"},
        {"id": 2, "x": 8.0, "y": 8.0, "w": 1.5, "h": 1.5, "nested": True, "host_id": 1},
        {"id": 3, "x": 12.0, "y": 0.0, "w": 4.0, "h": 4.0, "room_type": "normal"},
    ]
    corridors = [{"x": 4.0, "y": 0.0, "w": 1.8, "h": 4.0, "type": "trunk"}]
    doors = [
        {"x": 4.0, "y": 1.0, "axis": "y", "wall": "right", "pos": 1.0, "room_ids": [1, "C:0"]},
        {"x": 5.8, "y": 2.0, "axis": "y", "wall": "left", "pos": 2.0, "room_ids": [2, "C:0"]},
        {"x": 8.0, "y": 8.0, "axis": "x", "wall": "top", "pos": 1.0, "room_ids": [1, 2]},
        {"x": 12.0, "y": 2.0, "axis": "y", "wall": "left", "pos": 2.0, "room_ids": [3, "C:0"]},
    ]
    return rooms, corridors, doors



def valid_metrics(repair_burden=0.1):
    return {
        "m_geometric_exposure_index": 0.25,
        "m_topological_composite_index": 0.5,
        "m_alignment_diversity": 0.2,
        "e_useful_area_ratio": 0.7,
        "e_branch_trunk_connection": 0.8,
        "m_cycle_complexity": 0.25,
        "m_choke_pressure": 0.02,
        "m_repair_burden": repair_burden,
        "_raw_funnel_exp": 0.2,
        "_raw_los_risk": 0.3,
        "_raw_elongation": 0.2,
    }


def report_contains_only_finite_numbers(value):
    if isinstance(value, dict):
        return all(report_contains_only_finite_numbers(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return all(report_contains_only_finite_numbers(item) for item in value)
    if isinstance(value, float):
        return math.isfinite(value)
    return True


class RepairBurdenPolicyTests(unittest.TestCase):
    def test_eight_normal_and_two_corrective_doors_are_twenty_percent(self):
        observed = RepairBurden.compute_repair_burden({
            "doors_normal": 8,
            "doors_forced": 1,
            "doors_emergency": 1,
        })
        self.assertAlmostEqual(observed, 0.2, delta=1e-12)

    def test_missing_null_zero_and_valid_counters_remain_distinct(self):
        # Missing fields differ from observed zero counts. A null result is
        # reserved for a denominator known to be zero.
        with self.assertRaisesRegex(ValueError, "doors_normal"):
            RepairBurden.compute_repair_burden(None)
        for missing_name in ("doors_normal", "doors_forced", "doors_emergency"):
            stats = {name: 0 for name in ("doors_normal", "doors_forced", "doors_emergency")
                     if name != missing_name}
            with self.subTest(missing=missing_name):
                with self.assertRaisesRegex(ValueError, missing_name):
                    RepairBurden.compute_repair_burden(stats)
        self.assertIsNone(RepairBurden.compute_repair_burden({
            "doors_normal": 0,
            "doors_forced": 0,
            "doors_emergency": 0,
        }))
        self.assertEqual(RepairBurden.compute_repair_burden({
            "doors_normal": 0,
            "doors_forced": 1,
            "doors_emergency": 0,
        }), 1.0)
        self.assertEqual(RepairBurden.compute_repair_burden({
            "doors_normal": 8,
            "doors_forced": 0,
            "doors_emergency": 0,
        }), 0.0)
        self.assertAlmostEqual(RepairBurden.compute_repair_burden({
            "doors_normal": 8,
            "doors_forced": 1,
            "doors_emergency": 1,
        }), 0.2, delta=1e-12)
        for name in ("doors_normal", "doors_forced", "doors_emergency"):
            with self.subTest(counter=name, value=None):
                stats = {counter: 0 for counter in ("doors_normal", "doors_forced", "doors_emergency")}
                stats[name] = None
                with self.assertRaisesRegex(ValueError, name):
                    RepairBurden.compute_repair_burden(stats)

    def test_nonfinite_burden_counters_raise_for_every_counter(self):
        for name in ("doors_normal", "doors_forced", "doors_emergency"):
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(counter=name, value=value):
                    stats = {counter: 0 for counter in ("doors_normal", "doors_forced", "doors_emergency")}
                    stats[name] = value
                    with self.assertRaisesRegex(ValueError, name):
                        RepairBurden.compute_repair_burden(stats)

    def test_nonfinite_rejection_counters_raise(self):
        for name in ("doors_normal", "doors_forced", "doors_emergency", "failed_door_attempts"):
            with self.subTest(counter=name):
                with self.assertRaisesRegex(ValueError, name):
                    RepairBurden.rejection_ratio({name: float("nan")})

    def test_evaluator_and_strict_json_keep_null_error_and_contract_meaning(self):
        rooms, corridors, doors = valid_layout()
        metrics = {
            "m_geometric_exposure_index": 0.25,
            "m_topological_composite_index": 0.5,
            "m_alignment_diversity": 0.2,
            "e_useful_area_ratio": 0.7,
            "e_branch_trunk_connection": 0.8,
            "m_cycle_complexity": 0.25,
            "m_choke_pressure": 0.02,
            "m_repair_burden": None,
            "_raw_funnel_exp": 0.2,
            "_raw_los_risk": 0.3,
            "_raw_elongation": 0.2,
        }
        repair_error = {
            "stage": "metrics",
            "name": "m_repair_burden",
            "error_type": "ValueError",
            "message": "doors_forced must be a finite numeric counter",
            "calculation_path": "metrics_core.RepairBurden.compute_repair_burden",
            "affected_metrics": ["m_repair_burden"],
        }
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            report = evaluate_contract(
                rooms, corridors, doors, LayoutSpec.from_config(),
                metrics=metrics, evaluation_errors=[repair_error],
            )
        self.assertFalse(report["diagnostics_evaluable"])
        self.assertTrue(report["valid_technical"])
        self.assertTrue(report["accepted"])
        self.assertIsNone(report["metrics"]["m_repair_burden"])
        self.assertIn(repair_error, report["evaluation_errors"])
        encoded = json.dumps(report, allow_nan=False)
        decoded = json.loads(encoded)
        self.assertIsNone(decoded["metrics"]["m_repair_burden"])
        self.assertIn("m_repair_burden", [e["name"] for e in decoded["evaluation_errors"]])

    def test_precomputed_diagnostic_values_are_normalized_and_strict_json_safe(self):
        rooms, corridors, doors = valid_layout()
        test_cases = (
            ("nan", math.nan, None, False, True),
            ("positive_infinity", math.inf, None, False, True),
            ("negative_infinity", -math.inf, None, False, True),
            ("null", None, None, False, True),
            ("zero", 0.0, 0.0, True, False),
            ("finite", 0.2, 0.2, True, False),
        )
        for label, supplied, expected, evaluable, needs_cause in test_cases:
            with self.subTest(value=label), warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                report = evaluate_contract(
                    rooms, corridors, doors, LayoutSpec.from_config(),
                    metrics=valid_metrics(supplied),
                )
            self.assertEqual(report["diagnostics_evaluable"], evaluable)
            self.assertTrue(report["valid_technical"])
            self.assertTrue(report["accepted"])
            self.assertEqual(report["evaluation_contract_version"], "3.0")
            self.assertEqual(
                report["evaluation_contract_implementation_revision"],
                "3.0.1-nonfinite-diagnostic-normalization",
            )
            self.assertEqual(report["metrics"]["m_repair_burden"], expected)
            causes = [
                error for error in report["evaluation_errors"]
                if error.get("name") == "m_repair_burden"
            ]
            self.assertEqual(bool(causes), needs_cause)
            if label in ("nan", "positive_infinity", "negative_infinity"):
                self.assertEqual(causes[0]["error_type"], "MetricNotEvaluable")
                self.assertIn("non-finite", causes[0]["message"])

            response_envelope = sanitize_json_nonfinite({
                "evaluation": report,
                "metrics": {"m_repair_burden": supplied},
                "stats": {
                    "diagnostic_probe": supplied,
                    "decimal_probe": Decimal("Infinity"),
                },
            })
            encoded = json.dumps(response_envelope, allow_nan=False)
            decoded = json.loads(encoded)
            self.assertEqual(decoded["evaluation"]["metrics"]["m_repair_burden"], expected)
            self.assertEqual(decoded["metrics"]["m_repair_burden"], expected)
            self.assertEqual(decoded["stats"]["diagnostic_probe"], expected)
            self.assertTrue(report_contains_only_finite_numbers(decoded))

    def test_runtime_exception_remains_distinct_from_invalid_diagnostic(self):
        rooms, corridors, doors = valid_layout()
        execution_error = {
            "stage": "metrics",
            "name": "m_repair_burden",
            "error_type": "ValueError",
            "message": "doors_forced must be a finite numeric counter",
            "calculation_path": "metrics_core.RepairBurden.compute_repair_burden",
            "affected_metrics": ["m_repair_burden"],
        }
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            report = evaluate_contract(
                rooms, corridors, doors, LayoutSpec.from_config(),
                metrics=valid_metrics(None), evaluation_errors=[execution_error],
            )
        self.assertFalse(report["diagnostics_evaluable"])
        self.assertTrue(report["accepted"])
        self.assertEqual(
            [e["error_type"] for e in report["evaluation_errors"]
             if e.get("name") == "m_repair_burden"],
            ["ValueError"],
        )
        json.dumps(report, allow_nan=False)



if __name__ == "__main__":
    unittest.main()