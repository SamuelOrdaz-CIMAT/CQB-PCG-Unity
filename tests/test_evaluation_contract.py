import copy
import unittest
import warnings
from pathlib import Path

from api import service
from tools.benchmark_algorithms import _compute_metrics
from utils.evaluation_contract import DOOR_REFERENCE_METERS, evaluate_contract, evaluate_structure
from utils.layout_spec import LayoutSpec
from utils.run_manifest import build_manifest


def valid_layout():
    rooms = [
        {"id": 1, "x": 0.0, "y": 0.0, "w": 4.0, "h": 4.0, "room_type": "dominant"},
        {"id": 2, "x": 8.0, "y": 8.0, "w": 1.5, "h": 1.5, "nested": True, "host_id": 1},
        {"id": 3, "x": 12.0, "y": 0.0, "w": 4.0, "h": 4.0, "room_type": "normal"},
    ]
    corridors = [
        {"x": 4.0, "y": 0.0, "w": 1.8, "h": 4.0, "type": "trunk"},
    ]
    doors = [
        {"x": 4.0, "y": 1.0, "axis": "y", "wall": "right", "pos": 1.0, "room_ids": [1, "C:0"]},
        {"x": 5.8, "y": 2.0, "axis": "y", "wall": "left", "pos": 2.0, "room_ids": [2, "C:0"]},
        {"x": 8.0, "y": 8.0, "axis": "x", "wall": "top", "pos": 1.0, "room_ids": [1, 2]},
        {"x": 12.0, "y": 2.0, "axis": "y", "wall": "left", "pos": 2.0, "room_ids": [3, "C:0"]},
    ]
    return rooms, corridors, doors


def valid_metrics():
    return {
        "m_combat_exposure": 0.25,
        "m_topological_complexity": 0.50,
        "m_spatial_complexity": 0.20,
        "m_cycle_complexity": 0.25,
        "m_choke_pressure": 0.02,
        "m_repair_burden": 0.10,
        "e_space_ratio": 0.70,
        "e_corridor_coherence": 0.80,
        "_raw_funnel_exp": 0.20,
        "_raw_los_risk": 0.30,
        "_raw_elongation": 0.20,
    }


class EvaluationContractTests(unittest.TestCase):
    def setUp(self):
        self.spec = LayoutSpec.from_config()
        self.rooms, self.corridors, self.doors = valid_layout()

    def evaluate(self, **kwargs):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            return evaluate_contract(
                self.rooms,
                self.corridors,
                self.doors,
                self.spec,
                metrics=valid_metrics(),
                **kwargs,
            )

    def test_positive_contract(self):
        report = self.evaluate()

        self.assertTrue(report["generated"])
        self.assertTrue(report["metrics_evaluable"])
        self.assertTrue(report["quality_evaluable"])
        self.assertTrue(report["valid_config"])
        self.assertTrue(report["valid_structure"])
        self.assertTrue(report["valid_technical"])
        self.assertTrue(report["valid_computational"])
        self.assertTrue(report["meets_layout_profile"])
        self.assertTrue(report["meets_exploratory_quality_profile"])
        self.assertTrue(report["meets_quality_profile"])
        self.assertTrue(report["accepted"])
        self.assertEqual(report["deprecated_aliases"]["valid_all"], 1)
        self.assertEqual(report["deprecated_aliases"]["is_valid"], True)
        self.assertEqual(report["deprecated_aliases"]["valid_c8"], 1)

    def test_door_reference_is_informative_at_exact_boundary(self):
        self.spec.geometric.door_width = DOOR_REFERENCE_METERS
        exact = self.evaluate()
        self.spec.geometric.door_width = DOOR_REFERENCE_METERS - 0.0001
        below = self.evaluate()

        self.assertTrue(exact["valid_config"])
        self.assertTrue(exact["meets_door_reference_0813"])
        self.assertTrue(below["valid_config"])
        self.assertFalse(below["meets_door_reference_0813"])

    def test_null_quality_metric_is_not_zero_or_failure(self):
        metrics = valid_metrics()
        metrics["_raw_los_risk"] = None
        metrics["m_combat_exposure"] = None
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            report = evaluate_contract(
                self.rooms,
                self.corridors,
                self.doors,
                self.spec,
                metrics=metrics,
            )

        self.assertFalse(report["metrics_evaluable"])
        self.assertFalse(report["quality_evaluable"])
        self.assertIsNone(report["metrics"]["m_combat_exposure"])
        self.assertNotEqual(report["metrics"]["m_combat_exposure"], 0)
        self.assertIsNone(report["meets_quality_profile"])
        self.assertIsNone(report["radar_profile_seed"])
        self.assertIsNone(report["penalized_score_seed"])
        self.assertTrue(
            any(
                error["name"] == "m_longitudinal_visibility_proxy"
                for error in report["evaluation_errors"]
            )
        )

    def test_null_scenario_metric_rejects_scenario_only(self):
        scenario = {
            "enabled": True,
            "evaluable": False,
            "pass": False,
            "evaluation_errors": [{
                "stage": "scenario",
                "name": "m_los_risk",
                "error_type": "MetricNotEvaluable",
                "message": "null",
                "calculation_path": "test",
                "affected_metrics": ["m_los_risk"],
            }],
        }
        report = self.evaluate(scenario_report=scenario)

        self.assertTrue(report["valid_computational"])
        self.assertFalse(report["scenario_evaluable"])
        self.assertFalse(report["valid_scenario"])
        self.assertFalse(report["accepted"])
        self.assertTrue(report["generated"])
        self.assertNotEqual(report["generated"], report["accepted"])

    def test_quality_failure_does_not_change_computational_validity(self):
        metrics = valid_metrics()
        metrics["_raw_funnel_exp"] = 0.95
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            report = evaluate_contract(
                self.rooms,
                self.corridors,
                self.doors,
                self.spec,
                metrics=metrics,
            )

        self.assertTrue(report["valid_structure"])
        self.assertTrue(report["valid_computational"])
        self.assertTrue(report["quality_evaluable"])
        self.assertFalse(report["meets_quality_profile"])

    def test_disconnected_layout_is_structurally_invalid(self):
        doors = [self.doors[0]]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            report = evaluate_contract(
                self.rooms,
                self.corridors,
                doors,
                self.spec,
                metrics=valid_metrics(),
            )

        self.assertFalse(report["structure"]["flags"]["structure_connected"]["value"])
        self.assertFalse(report["valid_structure"])
        self.assertFalse(report["valid_computational"])

    def test_grid_alignment_tolerance_boundary(self):
        rooms_inside = copy.deepcopy(self.rooms)
        rooms_inside[0]["x"] = 0.0009
        rooms_outside = copy.deepcopy(self.rooms)
        rooms_outside[0]["x"] = 0.0011

        inside = evaluate_structure(rooms_inside, self.corridors, self.doors, self.spec)
        outside = evaluate_structure(rooms_outside, self.corridors, self.doors, self.spec)

        self.assertTrue(inside["flags"]["structure_grid_aligned"]["value"])
        self.assertFalse(outside["flags"]["structure_grid_aligned"]["value"])
        self.assertTrue(outside["valid_structure"])
        self.assertFalse(outside["meets_layout_profile"])

    def test_layout_profile_failure_does_not_change_technical_validity(self):
        rooms = [room for room in self.rooms if not room.get("nested")]
        doors = [
            door
            for door in self.doors
            if 2 not in (door.get("room_ids") or [])
        ]
        report = evaluate_contract(
            rooms,
            self.corridors,
            doors,
            self.spec,
            metrics=valid_metrics(),
        )

        self.assertTrue(report["valid_structure"])
        self.assertTrue(report["valid_technical"])
        self.assertFalse(report["meets_layout_profile"])
        self.assertFalse(
            report["structure"]["layout_profile_flags"][
                "structure_nested_requirement"
            ]["value"]
        )

    def test_invalid_quality_config_does_not_change_technical_validity(self):
        self.spec.tactical.max_los_risk = 1.1
        report = self.evaluate()

        self.assertTrue(report["valid_config"])
        self.assertTrue(report["valid_technical"])
        self.assertFalse(report["valid_quality_config"])
        self.assertFalse(report["quality_evaluable"])
        self.assertIsNone(report["meets_exploratory_quality_profile"])

    def test_canonical_metric_names_are_exposed_from_historical_inputs(self):
        report = self.evaluate()

        expected = {
            "m_longitudinal_visibility_proxy": 0.30,
            "m_geometric_exposure_index": 0.25,
            "m_topological_composite_index": 0.50,
            "m_alignment_diversity": 0.20,
            "e_useful_area_ratio": 0.70,
            "e_branch_trunk_connection": 0.80,
        }
        for name, value in expected.items():
            self.assertEqual(report["metrics"][name], value)

    def test_benchmark_and_api_use_equivalent_contract(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            benchmark = _compute_metrics(
                self.rooms,
                self.corridors,
                self.doors,
                stats={},
                spec=self.spec,
                precomputed_metrics=valid_metrics(),
            )["_evaluation"]
            api_report = service.evaluate_generated_layout(
                self.rooms,
                self.corridors,
                self.doors,
                self.spec,
                generator_stats={},
                metrics=valid_metrics(),
            )

        for key in (
            "evaluation_contract_version",
            "generated",
            "metrics_evaluable",
            "quality_evaluable",
            "valid_config",
            "valid_structure",
            "valid_technical",
            "valid_computational",
            "meets_layout_profile",
            "meets_exploratory_quality_profile",
            "meets_quality_profile",
            "valid_scenario",
            "accepted",
        ):
            self.assertEqual(benchmark[key], api_report[key], key)
        self.assertEqual(benchmark["config"]["flags"], api_report["config"]["flags"])
        self.assertEqual(benchmark["structure"]["flags"], api_report["structure"]["flags"])
        self.assertEqual(benchmark["quality"]["flags"], api_report["quality"]["flags"])
        for metric in valid_metrics():
            self.assertEqual(benchmark["metrics"].get(metric), api_report["metrics"].get(metric), metric)

    def test_manifest_contains_contract_profiles_and_hashes(self):
        root = Path(__file__).resolve().parents[1]
        manifest = build_manifest(
            root,
            "python tools/run_evaluation_pilot.py",
            self.spec,
            algorithms=["bsp_baseline", "partition_pack", "shape_grammar"],
            scales=[50.0, 80.0],
            seeds=list(range(10)),
            extra={"pilot": True},
        )

        self.assertEqual(manifest["evaluation_contract_version"], "3.0")
        self.assertTrue(manifest["created_at_utc"].endswith("+00:00"))
        self.assertTrue(manifest["version_identifier"])
        self.assertIn("project_state", manifest)
        self.assertIn("configuration", manifest)
        self.assertIn("structure_profile", manifest)
        self.assertIn("layout_profile", manifest)
        self.assertIn("quality_profile", manifest)
        self.assertEqual(
            manifest["quality_profile_role"],
            "exploratory_calibrated_profile",
        )
        self.assertEqual(manifest["scales"], [50.0, 80.0])
        self.assertEqual(manifest["seeds"], list(range(10)))
        hashed_paths = {item["path"] for item in manifest["source_fingerprint"]["files"]}
        self.assertIn("requirements.txt", hashed_paths)
        self.assertIn("utils/evaluation_contract.py", hashed_paths)
        self.assertFalse(any(path.startswith(".venv/") for path in hashed_paths))
        self.assertFalse(any(path.startswith("sweep_results/") for path in hashed_paths))
        self.assertFalse(any(path.startswith("respaldo/") for path in hashed_paths))


if __name__ == "__main__":
    unittest.main()
