import unittest

from api.app import app
from api.service import apply_map_size, build_generation_control, evaluate_generation_control, normalize_algo
from utils.layout_spec import LayoutSpec


class GenerationControlTests(unittest.TestCase):
    def test_unaccepted_response_is_not_ok_and_reports_last_retry_seed(self):
        client = app.test_client()
        response = client.get(
            "/generate?seed=1000&map_size=20&scenario=fatal_funnel"
            "&target_funnels=99&difficulty=novice&funnel_kind=cross&max_retries=2"
        )
        payload = response.get_json()

        self.assertEqual(response.status_code, 422)
        self.assertFalse(payload["ok"])
        self.assertTrue(payload["generated"])
        self.assertFalse(payload["accepted"])
        self.assertFalse(payload["stats"]["accepted"])
        self.assertEqual(payload["evaluation_contract_version"], "3.0")
        self.assertIn("valid_technical", payload["stats"])
        self.assertIn("meets_layout_profile", payload["stats"])
        self.assertIn("meets_exploratory_quality_profile", payload["stats"])
        self.assertEqual(
            payload["stats"]["valid_computational"],
            payload["stats"]["valid_technical"],
        )
        self.assertEqual(payload["stats"]["attempts"], 2)
        self.assertEqual(payload["stats"]["seed"], 1001)
        self.assertTrue(payload["error"])

    def test_requested_algorithm_is_kept_and_shape_grammar_is_default(self):
        self.assertEqual(normalize_algo(None), "shape_grammar")
        self.assertEqual(normalize_algo("shape_grammar"), "shape_grammar")
        self.assertEqual(normalize_algo("grammar"), "shape_grammar")
        self.assertEqual(normalize_algo("bsp"), "bsp_baseline")
        self.assertEqual(normalize_algo("partition_pack"), "partition_pack")
        self.assertEqual(normalize_algo("Partition-Pack"), "partition_pack")

    def test_apply_map_size_clamps_and_updates_spec(self):
        spec = LayoutSpec.from_config()

        applied = apply_map_size(spec, 20)

        self.assertEqual(applied, 20)
        self.assertEqual(spec.geometric.map_size, 20)

    def test_instruction_builds_novice_single_funnel_control(self):
        control = build_generation_control(
            instruction="mapa de 20 m con un solo fatal funnel para novatos"
        )

        self.assertTrue(control["enabled"])
        self.assertEqual(control["scenario"], "fatal_funnel")
        self.assertEqual(control["difficulty"], "novice")
        self.assertEqual(control["target_funnels"], 1)
        self.assertEqual(control["funnel_kind"], "any")

    def test_exact_single_funnel_passes_novice_control(self):
        control = build_generation_control(
            scenario="fatal_funnel",
            target_funnels=1,
            difficulty="novice",
        )
        funnel_data = {
            "events": [
                {"pertinent": True, "on_enfilade": False, "enfilade_kind": None},
                {"pertinent": False, "on_enfilade": False, "enfilade_kind": None},
            ],
            "summary": {"pertinent_count": 1},
        }
        metrics = {
            "m_los_risk": 0.40,
            "m_choke_pressure": 0.02,
            "e_corridor_coherence": 1.0,
        }

        report = evaluate_generation_control(funnel_data, metrics, control)

        self.assertTrue(report["pass"])
        self.assertEqual(report["actual_funnels"], 1)
        self.assertEqual(report["total_pertinent_funnels"], 1)

    def test_extra_funnels_fail_exact_target(self):
        control = build_generation_control(
            scenario="fatal_funnel",
            target_funnels=1,
            difficulty="novice",
        )
        funnel_data = {
            "events": [
                {"pertinent": True, "on_enfilade": False, "enfilade_kind": None},
                {"pertinent": True, "on_enfilade": False, "enfilade_kind": None},
            ],
            "summary": {"pertinent_count": 2},
        }
        metrics = {
            "m_los_risk": 0.40,
            "m_choke_pressure": 0.02,
            "e_corridor_coherence": 1.0,
        }

        report = evaluate_generation_control(funnel_data, metrics, control)

        self.assertFalse(report["pass"])
        self.assertEqual(report["actual_funnels"], 2)

    def test_cross_target_rejects_extra_through_funnels(self):
        control = build_generation_control(
            scenario="fatal_funnel",
            target_funnels=1,
            difficulty="novice",
            funnel_kind="cross",
        )
        funnel_data = {
            "events": [
                {"pertinent": True, "on_enfilade": True, "enfilade_kind": "cross"},
                {"pertinent": True, "on_enfilade": True, "enfilade_kind": "through"},
            ],
            "summary": {"pertinent_count": 2},
        }
        metrics = {
            "m_los_risk": 0.40,
            "m_choke_pressure": 0.02,
            "e_corridor_coherence": 1.0,
        }

        report = evaluate_generation_control(funnel_data, metrics, control)

        self.assertFalse(report["pass"])
        self.assertEqual(report["actual_funnels"], 1)
        self.assertEqual(report["total_pertinent_funnels"], 2)


if __name__ == "__main__":
    unittest.main()
