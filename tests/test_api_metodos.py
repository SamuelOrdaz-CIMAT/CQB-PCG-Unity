"""La API ejecuta el método solicitado con el mismo despacho que el benchmark."""
import unittest

from api import service
from api.app import app
from tools.benchmark_algorithms import _run_generation
from utils.layout_spec import LayoutSpec


def _cajas(items):
    return sorted(tuple(round(float(item[k]), 3) for k in ("x", "y", "w", "h")) for item in items)


class ApiMetodosTests(unittest.TestCase):
    def test_unknown_algorithm_is_rejected_not_replaced(self):
        with self.assertRaises(service.UnsupportedAlgorithmError):
            service.normalize_algo("wave_function_collapse")
        response = app.test_client().get("/generate?seed=1&map_size=20&algo=desconocido")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.get_json()["ok"])

    def test_health_lists_three_methods_with_shape_grammar_default(self):
        payload = app.test_client().get("/health").get_json()
        self.assertEqual(payload["default_algorithm"], "shape_grammar")
        self.assertEqual(sorted(payload["algorithms"]),
                         ["bsp_baseline", "partition_pack", "shape_grammar"])

    def test_api_matches_benchmark_generation_for_each_method(self):
        for algo in service.SUPPORTED_ALGORITHMS:
            with self.subTest(algo=algo):
                spec = LayoutSpec.from_config()
                service.apply_map_size(spec, 20.0)
                plan = service.generate_cqb_plan(
                    seed=2000, algo=algo, max_retries=1, min_score=0.0, spec=spec,
                )
                rooms, corridors, doors, *_ = _run_generation(2000, {"MAP_SIZE": 20.0}, algo)
                self.assertEqual(plan["meta"]["algorithm"], algo)
                self.assertEqual(plan["meta"]["requested_algorithm"], algo)
                self.assertEqual(_cajas(plan["rooms"]), _cajas(rooms))
                self.assertEqual(_cajas(plan["corridors"]), _cajas(corridors))
                self.assertEqual(len(plan["doors"]), len(doors))


if __name__ == "__main__":
    unittest.main()
