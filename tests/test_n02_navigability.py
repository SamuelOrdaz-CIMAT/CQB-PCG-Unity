import unittest
from itertools import combinations
from types import SimpleNamespace

import numpy as np

from tools import n02_navegabilidad as n02


def layout(doors, rooms=None, corridors=None):
    rooms = rooms or [
        {"id": 0, "x": 0.0, "y": 0.0, "w": 4.0, "h": 4.0},
        {"id": 1, "x": 4.0, "y": 0.0, "w": 4.0, "h": 4.0},
    ]
    return {
        "meta": {"bounds": {"min_x": 0, "min_y": 0, "max_x": 8.0, "max_y": 6.0}},
        "params": {"DOOR_WIDTH": 0.813},
        "rooms": rooms,
        "corridors": corridors or [],
        "doors": doors,
    }


SHARED = {"id": "d1", "type": "normal", "axis": "y", "x": 4.0, "y": 2.0, "wall": "right", "width": 0.813, "room_id": 0}


class N02GeometryTests(unittest.TestCase):
    def test_diagonal_contact_does_not_connect_components_or_astar(self):
        mask = np.array([[True, False], [False, True]])
        labels, count = n02.label_admissible(mask)
        self.assertEqual(count, 2)
        self.assertNotEqual(labels[0, 0], labels[1, 1])
        self.assertIsNone(n02.astar(mask, (0, 0), (1, 1), 1.0))

    def test_components_and_astar_agree_for_every_two_by_two_mask(self):
        # Enumera todas las configuraciones locales, también las esquinas
        # bloqueadas que originaron la revisión.
        for bits in range(16):
            mask = np.array([bool(bits & (1 << k)) for k in range(4)]).reshape(2, 2)
            labels, _ = n02.label_admissible(mask)
            for a, b in combinations(map(tuple, np.argwhere(mask)), 2):
                with self.subTest(bits=bits, a=a, b=b):
                    self.assertEqual(labels[a] == labels[b], n02.astar(mask, a, b, 1.0) is not None)

    def test_max_diameter_cannot_bridge_diagonal_only_rooms(self):
        room_a = np.array([[True, False], [False, False]])
        room_b = np.array([[False, False], [False, True]])
        L = SimpleNamespace(clearance=np.array([[0.5, -1.0], [-1.0, 0.5]]),
                            room_masks=[room_a, room_b])
        self.assertEqual(n02.components_touch(L, L.clearance >= 0.1, [0, 1])[0], 1)
        self.assertEqual(n02.max_diameter(L, [0, 1]), 0.0)

    def test_door_passes_small_but_not_wide_agent(self):
        L = n02.Layout(layout([SHARED]))
        pair = (0, 1)
        self.assertTrue(n02.evaluate(L, 0.30, pair)["pair_success"])
        self.assertTrue(n02.evaluate(L, 0.50, pair)["pair_success"])
        self.assertFalse(n02.evaluate(L, 0.80, pair)["pair_success"])

    def test_closed_door_isolates_rooms(self):
        L = n02.Layout(layout([SHARED]), doors_open=False)
        row = n02.evaluate(L, 0.30, (0, 1))
        self.assertFalse(row["pair_success"])
        self.assertFalse(row["reach_all"])
        self.assertAlmostEqual(row["reach_fraction"], 0.5)

    def test_max_diameter_is_bounded_by_door_width(self):
        L = n02.Layout(layout([SHARED]))
        d = n02.max_diameter(L, [0, 1])
        self.assertGreater(d, 0.60)
        self.assertLess(d, 0.813 - 2 * n02.MARGIN + 1e-6)

    def test_crossing_counts_one_opening(self):
        L = n02.Layout(layout([SHARED]))
        self.assertEqual(n02.evaluate(L, 0.30, (0, 1))["doors_crossed"], 1)

    def test_emergency_doors_are_ignored_like_unity(self):
        door = dict(SHARED, type="emergency")
        L = n02.Layout(layout([door]))
        self.assertFalse(n02.evaluate(L, 0.30, (0, 1))["pair_success"])

    def test_open_panel_swings_into_its_room(self):
        # puerta en el borde inferior de la habitación 1 (y = 2), hacia un corredor abajo
        rooms = [{"id": 0, "x": 0.0, "y": 2.0, "w": 4.0, "h": 4.0}]
        corr = [{"x": 0.0, "y": 0.0, "w": 8.0, "h": 2.0}]
        door = {"id": "d2", "type": "normal", "axis": "x", "x": 2.0, "y": 2.0, "wall": "bottom", "width": 0.813, "room_id": 0}
        (p, q), = n02.panel_segments([door], 0.813)
        self.assertAlmostEqual(p[0], 2.0 - 0.813 / 2)
        self.assertGreater(q[1], 2.5)  # entra en la habitación (y > 2)
        L = n02.Layout(layout([door], rooms=rooms, corridors=corr))
        t = 0.5  # punto a media hoja
        r, c = L.cell(p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
        self.assertFalse(L.free[r, c])

    def test_corridor_has_no_walls_and_connects_through_door(self):
        rooms = [{"id": 0, "x": 0.0, "y": 2.0, "w": 4.0, "h": 4.0}, {"id": 1, "x": 4.0, "y": 2.0, "w": 4.0, "h": 4.0}]
        corr = [{"x": 0.0, "y": 0.0, "w": 8.0, "h": 2.0}]
        doors = [
            {"id": "a", "type": "normal", "axis": "x", "x": 2.0, "y": 2.0, "wall": "bottom", "width": 0.813, "room_id": 0},
            {"id": "b", "type": "interior", "axis": "x", "x": 6.0, "y": 2.0, "wall": "bottom", "width": 0.813, "room_id": 1},
        ]
        L = n02.Layout(layout(doors, rooms=rooms, corridors=corr))
        row = n02.evaluate(L, 0.30, (0, 1))
        self.assertTrue(row["pair_success"])
        self.assertEqual(row["doors_crossed"], 2)
        self.assertGreater(row["tortuosity"], 1.0)

    def test_wilson_interval(self):
        lo, hi = n02.wilson(30, 30)
        self.assertAlmostEqual(hi, 1.0)
        self.assertLess(lo, 0.9)


if __name__ == "__main__":
    unittest.main()
