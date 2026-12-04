"""Manual-geometry checks of repair diagnostics; no generator or HTTP calls."""
import json
import math
import unittest
import warnings

from test_repair_burden_policy import valid_layout
from utils.evaluation_contract import evaluate_contract
from utils.layout_spec import LayoutSpec
from utils.metrics_core import calculate_metrics
from utils.tactical_repairs import RepairBurden


class RepairPropagationLocalTests(unittest.TestCase):
    def setUp(self):
        self.rooms, self.corridors, self.doors = valid_layout()
        self.spec = LayoutSpec.from_config()
        self.zeros = dict(doors_normal=0, doors_forced=0, doors_emergency=0)

    def metrics(self, stats):
        return calculate_metrics(self.rooms, self.corridors, self.doors,
                                 spec=self.spec, stats=stats)

    def assert_not_calculable(self, result):
        self.assertIsNone(result['m_repair_burden'])
        self.assertEqual(result['_calculation_routes']['m_repair_burden'], 'not_calculable')
        errors = [e for e in result['_evaluation_errors'] if e['name'] == 'm_repair_burden']
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]['error_type'], 'ValueError')
        self.assertTrue(errors[0]['message'])
        json.dumps(result, allow_nan=False)

    def test_absent_missing_and_null_are_not_known_zero_denominators(self):
        inputs = [None, {}]
        for name in self.zeros:
            missing = self.zeros.copy(); del missing[name]; inputs.append(missing)
            null = self.zeros.copy(); null[name] = None; inputs.append(null)
        for stats in inputs:
            with self.subTest(stats=stats):
                self.assert_not_calculable(self.metrics(stats))

    def test_each_nonfinite_counter_is_rejected_through_calculate_metrics(self):
        for name in self.zeros:
            for invalid in [math.nan, math.inf, -math.inf]:
                stats = self.zeros.copy(); stats[name] = invalid
                with self.subTest(counter=name, value=invalid):
                    self.assert_not_calculable(self.metrics(stats))

    def test_known_zero_denominator_remains_not_applicable(self):
        result = self.metrics(self.zeros.copy())
        self.assertIsNone(result['m_repair_burden'])
        self.assertEqual(result['_calculation_routes']['m_repair_burden'],
                         'not_applicable_zero_denominator')
        causes = [e for e in result['_evaluation_errors'] if e['name'] == 'm_repair_burden']
        self.assertEqual([e['error_type'] for e in causes], ['MetricNotApplicable'])

    def test_measured_zero_one_and_twenty_percent_keep_their_meaning(self):
        for normal, forced, emergency, expected in [(8, 0, 0, 0.0), (0, 1, 0, 1.0), (8, 1, 1, 0.2)]:
            with self.subTest(expected=expected):
                observed = self.metrics(dict(doors_normal=normal, doors_forced=forced,
                                             doors_emergency=emergency))
                self.assertAlmostEqual(observed['m_repair_burden'], expected, delta=1e-12)
                self.assertFalse(any(e['name'] == 'm_repair_burden' for e in observed['_evaluation_errors']))

    def test_real_metric_error_is_preserved_without_rejecting_technical_geometry(self):
        reports = []
        for stats in [dict(doors_normal=8, doors_forced=1, doors_emergency=1), None]:
            result = self.metrics(stats)
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', DeprecationWarning)
                reports.append(evaluate_contract(self.rooms, self.corridors, self.doors, self.spec,
                                                metrics=result, evaluation_errors=result['_evaluation_errors']))
        baseline, invalid = reports
        self.assertTrue(baseline['accepted'])
        self.assertEqual(baseline['valid_technical'], invalid['valid_technical'])
        self.assertEqual(baseline['accepted'], invalid['accepted'])
        self.assertIsNone(invalid['metrics']['m_repair_burden'])
        self.assertFalse(invalid['diagnostics_evaluable'])
        self.assertTrue(any(e.get('name') == 'm_repair_burden' and e.get('error_type') == 'ValueError'
                            for e in invalid['evaluation_errors']))
        json.dumps(invalid, allow_nan=False)

    def test_finite_inputs_with_overflowing_total_do_not_become_measured_zero(self):
        for stats in [dict(doors_normal=1e308, doors_forced=1e308, doors_emergency=0),
                      dict(doors_normal=0, doors_forced=1e308, doors_emergency=1e308)]:
            with self.subTest(stats=stats):
                with self.assertRaisesRegex(ValueError, 'totals'):
                    RepairBurden.compute_repair_burden(stats)
                self.assert_not_calculable(self.metrics(stats))


if __name__ == '__main__':
    unittest.main()
