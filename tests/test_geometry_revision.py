"""Regression cases for the documented r2 policy and verifier oracles."""
import json
import math
import unittest
import warnings
import tempfile
import sys
import io
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch

from shapely.geometry import LineString
from api.app import app
from utils.layout_spec import LayoutSpec
from utils.evaluation_contract import evaluate_contract
from utils.metrics_core import calculate_metrics, room_elongation_score, branch_trunk_connection_ratio
from utils.tactical_chokepoints import ChokePointAnalyzer
from utils.tactical_visibility import VisibilityCalculator
from tools.verify_geometry_revision import _approx, rectangle_detection_checks
from tools import verify_geometry_revision as verifier
from test_repair_burden_policy import valid_layout


class GeometryOracleTests(unittest.TestCase):
    def test_missing_dependency_blocks_verification_without_false_approvals(self):
        original=verifier.importlib.util.find_spec
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/'blocked.json'
            with patch.object(sys,'argv',['verify_geometry_revision.py','--output',str(output)]), \
                 patch.object(verifier.importlib.util,'find_spec',side_effect=lambda name: None if name=='shapely' else original(name)), \
                 redirect_stdout(io.StringIO()):
                status=verifier.main()
            report=json.loads(output.read_text(encoding='utf-8'))
        self.assertEqual(status,1)
        self.assertEqual(report['execution_status'],'blocked_missing_dependencies')
        self.assertEqual(report['cases'],[])
        self.assertEqual(report['summary']['executed'],0)
        self.assertEqual(report['summary']['passed'],0)
        self.assertEqual(report['summary']['pending'],38)

    def test_nested_numeric_tolerance_and_outside_boundary(self):
        expected = {'path': [2.0/3.0], 'count': 3}
        self.assertTrue(_approx({'path': [0.6666666666666667], 'count': 3}, expected, 1e-12))
        self.assertFalse(_approx({'path': [0.6666666667], 'count': 3}, expected, 1e-12))

    def test_structure_boolean_and_nonfinite_mismatches_do_not_pass(self):
        for actual, expected in [({'a': 1.0}, {'b': 1.0}), ([1.0,2.0],[1.0]),
                                 (True,1), (1,True), (math.nan,0.0), (math.inf,1.0),
                                 (0.0,math.nan)]:
            with self.subTest(actual=actual, expected=expected):
                self.assertFalse(_approx(actual, expected, 1e-12))

    def test_rectangle_oracle_accepts_correct_corner_clearance(self):
        detection = {'point':(0.2,0.2), 'clearance':0.2,
                     'severity':1.0-0.2/0.9, 'corridor_ids':['C:0']}
        self.assertTrue(all(rectangle_detection_checks([detection]).values()))

    def test_rectangle_oracle_rejects_wrong_clearance_outside_and_severity(self):
        good = {'point':(0.2,0.2), 'clearance':0.2,
                'severity':1.0-0.2/0.9, 'corridor_ids':['C:0']}
        for changes in [{'clearance':0.3}, {'point':(-0.2,0.2)}, {'severity':0.0},
                        {'corridor_ids':['C:1']}]:
            with self.subTest(changes=changes):
                self.assertFalse(all(rectangle_detection_checks([dict(good,**changes)]).values()))


class GeometryBoundaryTests(unittest.TestCase):
    def test_segment_intersections_agree_with_independent_geometry(self):
        calc=VisibilityCalculator([],[],[])
        cases=[((0,0,4,0),(1,0,3,0)),((0,0,4,0),(4,0,6,0)),
               ((0,0,4,0),(5,0,6,0)),((0,0,4,0),(1,1,3,1)),
               ((0,0,4,0),(2,-1,2,1)),((4,0,0,0),(3,0,1,0)),
               ((0,0,0,4),(0,2,0,6)),((0,0,0,4),(1,2,1,6))]
        for a,b in cases:
            with self.subTest(a=a,b=b):
                expected=LineString([a[:2],a[2:]]).intersects(LineString([b[:2],b[2:]]))
                self.assertEqual(calc._segments_intersect(a,b,clearance=0),expected)

    def test_wall_overlap_is_occluded_but_parallel_inside_ray_is_clear(self):
        calc=VisibilityCalculator([dict(id=1,x=0,y=0,w=4,h=4)],[],[])
        self.assertFalse(calc.has_line_of_sight((1,0),(3,0),clearance=0))
        self.assertTrue(calc.has_line_of_sight((1,1),(3,1),clearance=0))

    def test_zero_length_sight_on_wall_is_occluded(self):
        calc=VisibilityCalculator([dict(id=1,x=0,y=0,w=4,h=4)],[],[])
        self.assertFalse(calc.has_line_of_sight((2,0),(2,0),clearance=0))
        self.assertTrue(calc.has_line_of_sight((2,2),(2,2),clearance=0))

    def test_nonfinite_ray_coordinates_are_rejected_even_without_walls(self):
        calc=VisibilityCalculator([],[],[])
        for invalid in [math.nan,math.inf,-math.inf]:
            for coordinate in range(4):
                xy=[0,0,1,1];xy[coordinate]=invalid
                with self.subTest(invalid=invalid,coordinate=coordinate),self.assertRaises(ValueError):
                    calc.has_line_of_sight(xy[:2],xy[2:])

    def test_elongation_rejects_invalid_sides_and_keeps_degenerate_rules(self):
        for invalid in [math.nan,math.inf,-math.inf,-1]:
            for sides in [(4,invalid),(invalid,4)]:
                with self.subTest(sides=sides),self.assertRaises(ValueError):room_elongation_score(*sides)
        self.assertEqual(room_elongation_score(4,4),0)
        self.assertEqual(room_elongation_score(4,2),0.5)
        self.assertEqual(room_elongation_score(4,0),1)
        self.assertEqual(room_elongation_score(0,0),0)

    def test_invalid_corridor_geometry_is_rejected_before_shapely(self):
        trunk=dict(x=0,y=0,w=10,h=2,type='trunk')
        for field in ['x','y','w','h']:
            for invalid in [math.nan,math.inf,-math.inf]:
                branch=dict(x=2,y=2,w=2,h=4,type='branch');branch[field]=invalid
                with self.subTest(field=field,invalid=invalid),self.assertRaises(ValueError):
                    branch_trunk_connection_ratio([trunk,branch])
        with self.assertRaises(ValueError):branch_trunk_connection_ratio([dict(trunk,x=math.nan)])

    def test_contact_tolerance_rules_remain_fifteen_centimeters(self):
        trunk=dict(x=0,y=0,w=10,h=2,type='trunk')
        for gap,expected in [(0,1.0),(.15,1.0),(.1501,0.0)]:
            self.assertEqual(branch_trunk_connection_ratio([trunk,dict(x=2,y=2+gap,w=2,h=4,type='branch')]),expected)
        self.assertIsNone(branch_trunk_connection_ratio([trunk]))

    def test_nonfinite_negative_tolerances_and_rectangle_overflow_are_rejected(self):
        calc=VisibilityCalculator([],[],[])
        for tolerance in [math.nan,math.inf,-1]:
            with self.subTest(tolerance=tolerance):
                with self.assertRaises(ValueError):calc.has_line_of_sight((0,0),(1,1),tolerance)
                with self.assertRaises(ValueError):branch_trunk_connection_ratio([],tolerance)
                with self.assertRaises(ValueError):ChokePointAnalyzer([],[],[]).geometric_choke_points(tolerance)
        with self.assertRaises(ValueError):
            branch_trunk_connection_ratio([dict(x=1e308,y=0,w=1e308,h=2,type='trunk')])


class GeometryFailurePropagationTests(unittest.TestCase):
    def test_voronoi_failure_propagates_with_original_cause(self):
        corridor=dict(x=0,y=0,w=10,h=2,type='trunk')
        with patch('utils.tactical_chokepoints.Voronoi',side_effect=RuntimeError('injected')):
            with self.assertRaisesRegex(RuntimeError,'component 0') as context:
                ChokePointAnalyzer([],[corridor],[]).geometric_choke_points(.9)
        self.assertEqual(str(context.exception.__cause__),'injected')

    def test_partial_components_are_not_returned_as_complete_after_failure(self):
        corridors=[dict(x=0,y=0,w=10,h=2,type='trunk'),dict(x=20,y=0,w=10,h=2,type='branch')]
        from scipy.spatial import Voronoi
        calls=[]
        def fail_second(points):
            calls.append(points)
            if len(calls)==2:raise RuntimeError('second component')
            return Voronoi(points)
        with patch('utils.tactical_chokepoints.Voronoi',side_effect=fail_second):
            with self.assertRaisesRegex(RuntimeError,'component 1'):
                ChokePointAnalyzer([],corridors,[]).geometric_choke_points(.9)
        self.assertEqual(len(calls),2)

    def test_failure_is_null_with_recorded_error_not_measured_zero(self):
        rooms,corridors,doors=valid_layout();spec=LayoutSpec.from_config()
        stats=dict(doors_normal=8,doors_forced=1,doors_emergency=1)
        baseline=calculate_metrics(rooms,corridors,doors,spec,stats)
        with patch('utils.tactical_chokepoints.Voronoi',side_effect=RuntimeError('injected')):
            invalid=calculate_metrics(rooms,corridors,doors,spec,stats)
        self.assertIsNone(invalid['m_choke_pressure'])
        self.assertIsNone(invalid['_raw_choke_pressure_max'])
        self.assertIsNone(invalid['_raw_geo_choke_count'])
        self.assertEqual(invalid['_calculation_routes']['m_choke_pressure'],'not_calculable')
        errors=[e for e in invalid['_evaluation_errors'] if e['name']=='m_choke_pressure']
        self.assertEqual(len(errors),1);self.assertEqual(errors[0]['error_type'],'RuntimeError')
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',DeprecationWarning)
            a=evaluate_contract(rooms,corridors,doors,spec,metrics=baseline)
            b=evaluate_contract(rooms,corridors,doors,spec,metrics=invalid)
        self.assertTrue(a['accepted']);self.assertEqual(a['accepted'],b['accepted'])
        self.assertFalse(b['diagnostics_evaluable'])
        self.assertTrue(any(e['name']=='m_choke_pressure' for e in b['evaluation_errors']))
        json.dumps(b,allow_nan=False)

    def test_flask_response_serializes_voronoi_failure_and_keeps_acceptance(self):
        with patch('utils.tactical_chokepoints.Voronoi',side_effect=RuntimeError('injected')):
            response=app.test_client().get('/generate?seed=1027&map_size=20&max_retries=1&include_image=false')
        self.assertEqual(response.status_code,200)
        data=response.get_json();self.assertTrue(data['ok']);self.assertTrue(data['accepted'])
        self.assertIsNone(data['metrics']['m_choke_pressure'])
        self.assertFalse(data['stats']['diagnostics_evaluable'])
        self.assertTrue(any(e.get('name')=='m_choke_pressure' for e in data['evaluation']['evaluation_errors']))
        json.dumps(data,allow_nan=False)
