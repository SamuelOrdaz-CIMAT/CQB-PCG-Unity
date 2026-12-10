import unittest
from types import SimpleNamespace

import numpy as np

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
            self.assertEqual(res[D]["habitaciones_persistentes_componente_principal"], 0)

    def test_dos_puertas_conservan_la_componente_principal(self):
        _, res = pu.analizar(layout([UNA, OTRA]))
        for D in pu.DIAMETROS:
            self.assertEqual(res[D]["puertas"], 2)
            self.assertEqual(res[D]["puertas_criticas"], 0)
            self.assertEqual(res[D]["frac_habitaciones_persistentes_componente_principal"], 1.0)

    def test_diagonal_contact_does_not_join_principal_components(self):
        masks = [np.array([[True, False], [False, False]]),
                 np.array([[False, False], [False, True]])]
        L = SimpleNamespace(clearance=np.array([[1.0, -1.0], [-1.0, 1.0]]), room_masks=masks)
        self.assertEqual(pu.habitaciones_componente_principal(L, 0.30), set())

    def test_persistence_does_not_imply_alternative_paths_from_fixed_origin(self):
        # A--B--C es un árbol: B sigue en la componente mayor al cerrar
        # cualquiera de sus dos enlaces, pero no tiene rutas redundantes.
        masks = []
        for c in (0, 2, 4):
            mask = np.zeros((1, 5), dtype=bool)
            mask[0, c] = True
            masks.append(mask)
        left_closed = SimpleNamespace(clearance=np.array([[1., -1., 1., 1., 1.]]), room_masks=masks)
        right_closed = SimpleNamespace(clearance=np.array([[1., 1., 1., -1., 1.]]), room_masks=masks)
        left = pu.habitaciones_componente_principal(left_closed, 0.30)
        right = pu.habitaciones_componente_principal(right_closed, 0.30)
        self.assertEqual(left, {1, 2})
        self.assertEqual(right, {0, 1})
        self.assertEqual(left & right, {1})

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
