"""Regression tests for a clean installation of the published software."""
from pathlib import Path
import tempfile
import unittest

from tools import c01_r2, c01_study, robustez_benchmark as rb, reproducir_pesos_r2 as r2


class EntregaTests(unittest.TestCase):
    def test_600_claves_conservadas(self):
        self.assertEqual(len(rb.cargar_oficial()), 600)

    def test_csv_incompleto_o_duplicado_se_rechaza(self):
        lines = rb.OFICIAL.read_bytes().splitlines(keepends=True)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "incompleto.csv"
            for b in [lines[:-1], lines[:-1] + [lines[1]]]:
                path.write_bytes(b"".join(b))
                with self.assertRaises(ValueError):
                    rb.cargar_oficial(path)

    def test_resumen_original_distribuido(self):
        self.assertEqual(c01_study.sha(c01_r2.ORIGINAL), c01_r2.ORIGINAL_SHA)
        self.assertEqual(len(c01_study.load(c01_r2.ORIGINAL)["cases"]), 90)

    def test_r2_no_admite_muestra_r1(self):
        with self.assertRaises(ValueError):
            r2.preparar(c01_study.load(c01_r2.ORIGINAL)["cases"], None)


if __name__ == "__main__":
    unittest.main()
