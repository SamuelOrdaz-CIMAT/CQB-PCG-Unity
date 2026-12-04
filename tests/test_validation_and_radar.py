import unittest

from tools.benchmark_algorithms import _compute_metrics
from utils.layout_spec import LayoutSpec
from utils.radar_axes import radar_axis_scores
from utils.validator import validate_structure


class ValidationAndRadarTests(unittest.TestCase):
    def test_c1_uses_door_width_as_clear_opening(self):
        spec = LayoutSpec.from_config()
        report = validate_structure([], [], [], [], spec=spec)
        self.assertTrue(report["rules"]["C1_ClearOpening"])

    def test_benchmark_detects_disconnected_graph_and_missing_beta(self):
        spec = LayoutSpec.from_config()
        rooms = [
            {"id": 1, "x": 0.0, "y": 0.0, "w": 4.0, "h": 4.0},
            {"id": 2, "x": 10.0, "y": 0.0, "w": 4.0, "h": 4.0},
        ]
        metrics = _compute_metrics(rooms, [], [], stats={}, spec=spec)

        self.assertEqual(metrics["valid_connected"], 0)
        self.assertEqual(metrics["valid_beta"], 0)
        self.assertEqual(metrics["_raw_components"], 2)
        self.assertEqual(metrics["_raw_beta"], 0)

    def test_radar_axes_use_official_thresholds(self):
        scores = radar_axis_scores(
            {
                "m_repair_burden": 0.10,
                "m_combat_exposure": 0.25,
                "m_topological_complexity": 0.5,
                "m_spatial_complexity": 0.35,
                "e_corridor_coherence": 0.75,
            },
            ndigits=None,
        )

        self.assertEqual(
            set(scores),
            {
                "exposure_balance",
                "topological_complexity",
                "spatial_richness",
                "corridor_coherence",
            },
        )
        self.assertEqual(scores["exposure_balance"], 1.0)
        self.assertEqual(scores["topological_complexity"], 1.0)
        self.assertAlmostEqual(scores["spatial_richness"], 0.35)
        self.assertEqual(scores["corridor_coherence"], 0.75)


if __name__ == "__main__":
    unittest.main()
