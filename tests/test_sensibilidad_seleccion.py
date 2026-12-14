"""Las herramientas de sensibilidad reproducen las reglas existentes y cubren el espacio declarado."""
import csv
import math
import unittest
from itertools import islice
from pathlib import Path

import numpy as np

from tools import barrido_umbrales, pesos_seleccion, robustez_conjunta
from tools.analyze_contract_v3_sensitivity import _quality_pass

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "sweep_results/contract_v3/analysis/official_analysis_20260812T213200_294807Z/per_seed_metrics_combined.csv"


class BarridoUmbralesTests(unittest.TestCase):
    @unittest.skipUnless(CSV.exists(), "requiere el CSV oficial")
    def test_factor_global_coincide_con_la_herramienta_original(self):
        with open(CSV, encoding="utf-8") as fh:
            filas = list(islice(csv.DictReader(fh), 0, 600, 7))
        for factor in (0.8, 1.0, 1.2):
            for row in filas:
                with self.subTest(factor=factor, seed=row.get("seed"), algo=row.get("algorithm")):
                    esperado = _quality_pass(row, factor)
                    obtenido = barrido_umbrales.cumple(barrido_umbrales.valores(row),
                                                       {k: factor for k in barrido_umbrales.UMBRALES})
                    self.assertEqual(esperado, obtenido)

    def test_un_empate_no_cuenta_como_cambio_de_primer_lugar(self):
        base = {"bsp_baseline": 0.9, "partition_pack": 1.0, "shape_grammar": 0.8}
        empate = {"bsp_baseline": 1.0, "partition_pack": 1.0, "shape_grammar": 0.8}
        supera = {"bsp_baseline": 1.0, "partition_pack": 0.9, "shape_grammar": 0.8}
        self.assertFalse(barrido_umbrales.cambia(empate, base))
        self.assertTrue(barrido_umbrales.cambia(supera, base))


class PesosSeleccionTests(unittest.TestCase):
    def test_rejilla_recorre_el_simplex_completo(self):
        puntos = list(pesos_seleccion.rejilla(3, 4))
        self.assertEqual(len(puntos), math.comb(6, 2))
        self.assertEqual(len({tuple(p) for p in puntos}), len(puntos))
        for p in puntos:
            self.assertAlmostEqual(sum(p), 1.0)
            self.assertTrue(all(x >= 0 for x in p))

    def test_normalizacion_respeta_el_sentido_del_criterio(self):
        tiempos = {"bsp_baseline": 500.0, "partition_pack": 100.0, "shape_grammar": 150.0}
        mm = pesos_seleccion.normalizar(tiempos, False, "minmax")
        self.assertEqual(mm["partition_pack"], 1.0)
        self.assertEqual(mm["bsp_baseline"], 0.0)
        rz = pesos_seleccion.normalizar(tiempos, False, "razon")
        self.assertAlmostEqual(rz["shape_grammar"], 100.0 / 150.0)


class RobustezConjuntaTests(unittest.TestCase):
    def test_hipercubo_estratifica_cada_parametro_dentro_de_su_intervalo(self):
        n = 20
        configs = robustez_conjunta.hipercubo(n, np.random.default_rng(1))
        for k, (lo, hi) in robustez_conjunta.CONTINUOS.items():
            valores = [c[k] for c in configs]
            self.assertTrue(all(lo - 1e-9 <= v <= hi + 1e-9 for v in valores), k)
            estratos = sorted(min(n - 1, int((v - lo) / (hi - lo) * n)) for v in valores)
            # El redondeo a milésimas puede mover un valor al borde del estrato vecino.
            self.assertGreaterEqual(len(set(estratos)), n - 1, k)
        self.assertEqual({c["LOOP_GUARANTEE"] for c in configs}, {True, False})


if __name__ == "__main__":
    unittest.main()
