import unittest

from tools import n02_puertas as pu
from tests.test_n02_navigability import layout

UNA = {"id": "d1", "type": "normal", "axis": "y", "x": 4.0, "y": 1.2, "wall": "right", "width": 0.813, "room_id": 0}
OTRA = {"id": "d2", "type": "normal", "axis": "y", "x": 4.0, "y": 3.0, "wall": "right", "width": 0.813, "room_id": 0}


class CierreDePuertasTests(unittest.TestCase):
    def test_puerta_unica_es_critica(self):
        _, res = pu.analizar(layout([UNA]))
        for D in pu.DIAMETROS:
            self.assertTrue(res[D]["incluida"])
            self.assertEqual(res[D]["puertas_criticas"], 1)
            self.assertEqual(res[D]["habitaciones_con_alternativa"], 0)

    def test_dos_puertas_dan_acceso_alternativo(self):
        _, res = pu.analizar(layout([UNA, OTRA]))
        for D in pu.DIAMETROS:
            self.assertEqual(res[D]["puertas"], 2)
            self.assertEqual(res[D]["puertas_criticas"], 0)
            self.assertEqual(res[D]["frac_habitaciones_con_alternativa"], 1.0)

    def test_cerrar_retira_solo_esa_puerta(self):
        data = layout([UNA, OTRA])
        quedan = pu.sin_puerta(data, "d1")["doors"]
        self.assertEqual([d["id"] for d in quedan], ["d2"])
        self.assertEqual(len(data["doors"]), 2)

    def test_plano_sin_conexion_completa_no_entra(self):
        _, res = pu.analizar(layout([]))
        self.assertFalse(res[0.30]["incluida"])


if __name__ == "__main__":
    unittest.main()
