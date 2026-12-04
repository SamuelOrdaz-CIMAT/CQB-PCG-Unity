import unittest
import json

from tools.analyze_contract_v3_sensitivity import analyze
from utils.metrics_core import (
    alignment_diversity,
    branch_trunk_connection_ratio,
    corridor_length_proxy,
    room_elongation_score,
    weighted_pair,
)
from utils.tactical_repairs import RepairBurden


class MetricConstructTests(unittest.TestCase):
    def test_room_elongation_is_monotonic_at_constant_area(self):
        square = room_elongation_score(4.0, 4.0)
        moderate = room_elongation_score(8.0, 2.0)
        elongated = room_elongation_score(16.0, 1.0)

        self.assertEqual(square, 0.0)
        self.assertLess(square, moderate)
        self.assertLess(moderate, elongated)

    def test_corridor_length_proxy_is_monotonic_and_bounded(self):
        values = [
            corridor_length_proxy(length, 1.2, 15.0)
            for length in (1.2, 5.0, 10.0, 15.0, 30.0)
        ]

        self.assertEqual(values[0], 0.0)
        self.assertEqual(values[-1], 1.0)
        self.assertEqual(values, sorted(values))
        self.assertTrue(all(0.0 <= value <= 1.0 for value in values))

    def test_alignment_diversity_detects_repeated_strips(self):
        aligned = [
            {"x": 0.0, "y": 0.0, "w": 4.0, "h": 4.0},
            {"x": 4.0, "y": 0.0, "w": 4.0, "h": 4.0},
            {"x": 8.0, "y": 0.0, "w": 4.0, "h": 4.0},
        ]
        varied = [
            {"x": 0.0, "y": 0.0, "w": 3.0, "h": 4.0},
            {"x": 4.0, "y": 5.0, "w": 4.0, "h": 5.0},
            {"x": 9.0, "y": 11.0, "w": 5.0, "h": 6.0},
        ]

        self.assertLess(
            alignment_diversity(aligned, 0.1),
            alignment_diversity(varied, 0.1),
        )

    def test_branch_trunk_ratio_has_expected_direction_and_null_case(self):
        trunk = {"x": 0.0, "y": 0.0, "w": 10.0, "h": 2.0, "type": "trunk"}
        touching = {"x": 2.0, "y": 2.0, "w": 2.0, "h": 5.0, "type": "branch"}
        detached = {"x": 20.0, "y": 20.0, "w": 2.0, "h": 5.0, "type": "branch"}

        self.assertIsNone(branch_trunk_connection_ratio([trunk]))
        self.assertEqual(branch_trunk_connection_ratio([trunk, touching]), 1.0)
        self.assertEqual(
            branch_trunk_connection_ratio([trunk, touching, detached]),
            0.5,
        )

    def test_explicit_weight_changes_composite_in_expected_direction(self):
        first_low = weighted_pair(0.2, 0.8, 0.2)
        first_high = weighted_pair(0.2, 0.8, 0.8)

        self.assertGreater(first_low, first_high)
        with self.assertRaises(ValueError):
            weighted_pair(0.2, 0.8, 1.1)

    def test_repair_burden_is_monotonic_and_null_without_denominator(self):
        none = RepairBurden.compute_repair_burden({
            "doors_normal": 0, "doors_forced": 0, "doors_emergency": 0,
        })
        low = RepairBurden.compute_repair_burden(
            {"doors_normal": 9, "doors_forced": 1, "doors_emergency": 0}
        )
        high = RepairBurden.compute_repair_burden(
            {"doors_normal": 5, "doors_forced": 4, "doors_emergency": 1}
        )

        self.assertIsNone(none)
        self.assertLess(low, high)
        self.assertEqual(high, 0.5)

    def test_sensitivity_ablation_keeps_profile_decisions_visible(self):
        flags = {
            name: {"active": True, "value": name != "structure_nested_requirement"}
            for name in (
                "structure_room_sizes",
                "structure_grid_aligned",
                "structure_trunk_requirement",
                "structure_cycle_requirement",
                "structure_dominant_requirement",
                "structure_nested_requirement",
            )
        }
        row = {
            "algorithm": "example",
            "map_size": "50",
            "valid_technical": "1",
            "layout_profile_flags": json.dumps(flags),
            "m_funnel_exp": "0.2",
            "m_longitudinal_visibility_proxy": "0.3",
            "m_room_elongation": "0.2",
            "e_useful_area_ratio": "0.7",
            "m_alignment_diversity": "0.2",
            "e_branch_trunk_connection": "0.8",
            "structure_choke_ratio": "0.1",
            "m_norm_depth": "0.4",
            "m_between_max": "0.6",
        }

        group = analyze([row])["groups"]["example@50"]

        self.assertEqual(group["layout_requirement_ablation"]["full_profile"], 0.0)
        self.assertEqual(
            group["layout_requirement_ablation"][
                "without_structure_nested_requirement"
            ],
            1.0,
        )
        self.assertEqual(group["quality_threshold_sensitivity"]["baseline"]["rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
