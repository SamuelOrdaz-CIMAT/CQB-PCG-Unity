"""N02: navegabilidad de distribuciones para agentes de base circular.

Reconstruye en 2D el espacio libre con la misma regla de construcción que
Unity (CQBLevelGenerator.cs): piso de habitaciones y corredores, muros de
0.20 m sólo en bordes de habitaciones, vanos de DOOR_WIDTH y hojas de puerta.
El espacio de configuraciones de un disco que se traslada se obtiene inflando
los obstáculos con su radio más un margen (LaValle 2006, secs. 4.3.1-4.3.2).

Uso:
    python tools/n02_navegabilidad.py --inputs DIR --output DIR [--n01 RESULTADOS_N01.json]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import json
import math
import platform
import random
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

GRID = 0.05
WALL = 0.20
DOOR_TOL = max(0.25, WALL * 1.5)
PANEL_THICKNESS = 0.08
OPEN_ANGLE = 95.0
MARGIN = 0.03
DIAMETERS = (0.30, 0.50, 0.70)
EPS = 0.001
DOOR_TYPES = {"normal", "forced", "interior", "repair", "loop", "loop_guarantee"}
# Las diagonales de A* requieren las dos celdas ortogonales libres. Por eso,
# sus componentes son exactamente las de cuatro vecinos: cada diagonal
# permitida tiene un recorrido ortogonal equivalente. Ocho vecinos sin esta
# condición unirían falsamente regiones que sólo se tocan por una esquina.
COMPONENT_NEIGHBORS = ndimage.generate_binary_structure(2, 1)
CONNECTIVITY_REVISION = "N02-R1-20261210"


# ---------------------------------------------------------------- geometry
def _door_key(d):
    if d.get("id"):
        return d["id"]
    return f"{d.get('axis')}:{round(float(d['x']), 3):.3f}:{round(float(d['y']), 3):.3f}:{d.get('type')}"


def dedupe_doors(doors):
    seen, out = set(), []
    for d in doors or []:
        if d is None or d.get("type") not in DOOR_TYPES:
            continue
        k = _door_key(d)
        if k in seen:
            continue
        seen.add(k)
        out.append(d)
    return out


def room_edges(rooms):
    edges = {}
    for r in rooms:
        x, y, w, h = (float(r[k]) for k in ("x", "y", "w", "h"))
        for wall in ("bottom", "top", "left", "right"):
            horiz = wall in ("top", "bottom")
            fc = (y if wall == "bottom" else y + h) if horiz else (x if wall == "left" else x + w)
            a0, a1 = (x, x + w) if horiz else (y, y + h)
            key = (horiz, round(fc, 3), round(a0, 3), round(a1, 3))
            edges.setdefault(key, [])
    return edges


def wall_segments(rooms, doors, door_width, doors_open=True):
    """Devuelve (segmentos de muro, vanos). Cada elemento: (horizontal, fijo, s0, s1)."""
    edges = room_edges(rooms)
    for d in doors:
        horiz = d.get("axis") == "x"
        fixed = float(d["y"] if horiz else d["x"])
        pos = float(d["x"] if horiz else d["y"])
        width = float(d.get("width") or door_width)
        for (eh, fc, a0, a1), ops in edges.items():
            if eh != horiz or abs(fc - fixed) > DOOR_TOL:
                continue
            if pos < a0 - width * 0.5 - DOOR_TOL or pos > a1 + width * 0.5 + DOOR_TOL:
                continue
            ops.append(min(max(pos, a0), a1))
    walls, openings = [], []
    for (horiz, fc, a0, a1), ops in edges.items():
        ops = sorted({round(v, 3) for v in ops})
        if not ops or not doors_open:
            walls.append((horiz, fc, a0, a1))
            if ops and not doors_open:
                openings.extend((horiz, fc, max(p - door_width / 2, a0), min(p + door_width / 2, a1)) for p in ops)
            continue
        cursor = a0
        for p in ops:
            s, e = max(p - door_width / 2, a0), min(p + door_width / 2, a1)
            if s > cursor + EPS:
                walls.append((horiz, fc, cursor, s))
            if e > s + EPS:
                openings.append((horiz, fc, s, e))
            cursor = e
        if a1 > cursor + EPS:
            walls.append((horiz, fc, cursor, a1))
    return walls, openings


def panel_segments(doors, door_width):
    """Hojas abiertas: bisagra en pos - ancho/2, giradas 95 grados hacia la habitación."""
    out = []
    for d in doors:
        w = float(d.get("width") or door_width)
        horiz = d.get("axis") == "x"
        wall = d.get("wall")
        if horiz:
            hx, hy = float(d["x"]) - w / 2, float(d["y"])
            th = math.radians(-OPEN_ANGLE if wall == "bottom" else OPEN_ANGLE)
            dx, dy = math.cos(th), -math.sin(th)          # Unity: rotación Y de (1,0,0)
        else:
            hx, hy = float(d["x"]), float(d["y"]) - w / 2
            th = math.radians(OPEN_ANGLE if wall == "left" else -OPEN_ANGLE)
            dx, dy = math.sin(th), math.cos(th)           # Unity: rotación Y de (0,0,1)
        out.append(((hx, hy), (hx + w * dx, hy + w * dy)))
    return out


class Layout:
    def __init__(self, data, doors_open=True, grid=GRID):
        self.data = data
        b = data["meta"]["bounds"]
        self.x0, self.y0 = float(b["min_x"]), float(b["min_y"])
        self.W, self.H = float(b["max_x"]) - self.x0, float(b["max_y"]) - self.y0
        self.g = grid
        self.nx, self.ny = int(math.ceil(self.W / grid)), int(math.ceil(self.H / grid))
        xs = self.x0 + (np.arange(self.nx) + 0.5) * grid
        ys = self.y0 + (np.arange(self.ny) + 0.5) * grid
        self.X, self.Y = np.meshgrid(xs, ys)  # filas = y, columnas = x
        self.rooms = data.get("rooms") or []
        self.door_width = float(data["params"]["DOOR_WIDTH"])
        self.doors = dedupe_doors(data.get("doors"))
        free = np.zeros((self.ny, self.nx), dtype=bool)
        for r in list(self.rooms) + list(data.get("corridors") or []):
            free |= self._rect(float(r["x"]), float(r["y"]), float(r["x"]) + float(r["w"]), float(r["y"]) + float(r["h"]))
        self.walls, self.openings = wall_segments(self.rooms, self.doors, self.door_width, doors_open)
        for horiz, fc, s0, s1 in self.walls:
            free &= ~self._wall_rect(horiz, fc, s0, s1)
        if doors_open:
            for p, q in panel_segments(self.doors, self.door_width):
                free &= ~self._near_segment(p, q, PANEL_THICKNESS / 2)
        self.free = free
        padded = np.pad(free, 1, constant_values=False)
        self.clearance = ndimage.distance_transform_edt(padded)[1:-1, 1:-1] * grid - grid / 2
        self.clearance[~free] = -1.0
        self.room_masks = [self._rect(float(r["x"]), float(r["y"]), float(r["x"]) + float(r["w"]), float(r["y"]) + float(r["h"]), strict=True) for r in self.rooms]
        self.opening_masks = [self._wall_rect(h, fc, s0, s1) for h, fc, s0, s1 in self._unique(self.openings)] if doors_open else []

    @staticmethod
    def _unique(items):
        seen, out = set(), []
        for h, fc, s0, s1 in items:
            k = (h, round(fc, 2), round(s0, 2), round(s1, 2))
            if k not in seen:
                seen.add(k)
                out.append((h, fc, s0, s1))
        return out

    def _rect(self, x0, y0, x1, y1, strict=False):
        if strict:
            return (self.X > x0) & (self.X < x1) & (self.Y > y0) & (self.Y < y1)
        return (self.X >= x0 - 1e-9) & (self.X <= x1 + 1e-9) & (self.Y >= y0 - 1e-9) & (self.Y <= y1 + 1e-9)

    def _wall_rect(self, horiz, fc, s0, s1):
        t = WALL / 2
        if horiz:
            return self._rect(s0, fc - t, s1, fc + t)
        return self._rect(fc - t, s0, fc + t, s1)

    def _near_segment(self, p, q, r):
        (px, py), (qx, qy) = p, q
        vx, vy = qx - px, qy - py
        L2 = vx * vx + vy * vy
        t = np.clip(((self.X - px) * vx + (self.Y - py) * vy) / L2, 0, 1)
        return (self.X - (px + t * vx)) ** 2 + (self.Y - (py + t * vy)) ** 2 <= r * r

    def cell(self, x, y):
        return int((y - self.y0) / self.g), int((x - self.x0) / self.g)

    def point(self, rc):
        r, c = rc
        return float(self.X[r, c]), float(self.Y[r, c])


# ---------------------------------------------------------------- search
def admissible(L, diameter):
    return L.clearance >= diameter / 2 + MARGIN


def astar(mask, start, goal, g):
    if not (mask[start] and mask[goal]):
        return None
    ny, nx = mask.shape
    gr, gc = goal
    h = lambda r, c: math.hypot(r - gr, c - gc) * g
    dist = {start: 0.0}
    prev = {}
    pq = [(h(*start), 0.0, start)]
    steps = [(-1, 0, 1), (1, 0, 1), (0, -1, 1), (0, 1, 1), (-1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)), (1, 1, math.sqrt(2))]
    while pq:
        f, d, u = heapq.heappop(pq)
        if u == goal:
            path = [u]
            while u in prev:
                u = prev[u]
                path.append(u)
            return d, path[::-1]
        if d > dist.get(u, math.inf):
            continue
        r, c = u
        for dr, dc, w in steps:
            v = (r + dr, c + dc)
            if not (0 <= v[0] < ny and 0 <= v[1] < nx) or not mask[v]:
                continue
            if dr and dc and not (mask[r + dr, c] and mask[r, c + dc]):
                continue  # sin cortar esquinas
            nd = d + w * g
            if nd < dist.get(v, math.inf):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd + h(*v), nd, v))
    return None


def label_admissible(mask):
    """Componentes con la misma alcanzabilidad que A* sin cortar esquinas."""
    return ndimage.label(mask, structure=COMPONENT_NEIGHBORS)


def components_touch(L, mask, room_ids):
    lab, _ = label_admissible(mask)
    best = 0
    sets = []
    for i in room_ids:
        labels = set(np.unique(lab[L.room_masks[i] & mask]).tolist()) - {0}
        sets.append(labels)
    counts = {}
    for s in sets:
        for k in s:
            counts[k] = counts.get(k, 0) + 1
    if counts:
        best = max(counts.values())
    return best, lab


def max_diameter(L, room_ids):
    """Mayor diámetro con el que todas las habitaciones indicadas comparten una componente."""
    if not room_ids:
        return None
    hi = float(L.clearance.max())
    lo = 0.0
    def ok(t):
        best, _ = components_touch(L, L.clearance >= t, room_ids)
        return best == len(room_ids)
    if not ok(lo + 1e-9):
        return 0.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if ok(mid):
            lo = mid
        else:
            hi = mid
        if hi - lo < 5e-4:
            break
    return max(0.0, 2 * (lo - MARGIN))


def endpoint_rooms(rooms):
    best, pair = -1.0, None
    centers = [(float(r["x"]) + float(r["w"]) / 2, float(r["y"]) + float(r["h"]) / 2) for r in rooms]
    for i in range(len(rooms)):
        for j in range(i + 1, len(rooms)):
            d = math.dist(centers[i], centers[j])
            if d > best + 1e-9:
                best, pair = d, (i, j)
    return pair


def best_cell(L, mask, room_index):
    m = L.room_masks[room_index] & mask
    if not m.any():
        return None
    vals = np.where(m, L.clearance, -np.inf).ravel()
    k = int(np.argmax(vals))  # primer máximo = menor índice fila, columna
    return divmod(k, L.nx)


def evaluate(L, diameter, pair):
    mask = admissible(L, diameter)
    n = len(L.rooms)
    best, _ = components_touch(L, mask, range(n))
    row = {"diameter_m": diameter, "rooms": n, "reach_all": best == n, "reach_fraction": best / n if n else None,
           "pair_success": False, "path_length_m": None, "tortuosity": None, "doors_crossed": None, "path_min_clearance_m": None,
           "endpoint_admissible": None}
    if pair is None:
        return row
    a, b = best_cell(L, mask, pair[0]), best_cell(L, mask, pair[1])
    row["endpoint_admissible"] = a is not None and b is not None
    if not row["endpoint_admissible"]:
        return row
    res = astar(mask, a, b, L.g)
    if res is None:
        return row
    length, path = res
    pa, pb = L.point(a), L.point(b)
    rr = np.array([p[0] for p in path]); cc = np.array([p[1] for p in path])
    crossed = sum(1 for om in L.opening_masks if om[rr, cc].any())
    row.update(pair_success=True, path_length_m=round(length, 4), tortuosity=round(length / math.dist(pa, pb), 4),
               doors_crossed=crossed, path_min_clearance_m=round(float(L.clearance[rr, cc].min()), 4))
    return row


# ---------------------------------------------------------------- statistics
def wilson(k, n, z=1.959964):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0, c - h), 4), round(min(1, c + h), 4)]


def boot(values, stat, rng, B=10000):
    v = [x for x in values if x is not None]
    if not v:
        return None
    s = sorted(stat([rng.choice(v) for _ in v]) for _ in range(B))
    return [round(s[int(0.025 * B)], 4), round(s[int(0.975 * B) - 1], 4)]


def boot_diff(a, b, stat, rng, B=10000):
    a = [x for x in a if x is not None]; b = [x for x in b if x is not None]
    if not a or not b:
        return None
    s = sorted(stat([rng.choice(a) for _ in a]) - stat([rng.choice(b) for _ in b]) for _ in range(B))
    return [round(s[int(0.025 * B)], 4), round(s[int(0.975 * B) - 1], 4)]


def median(v):
    return float(np.median(v))


def mean(v):
    return float(np.mean(v))


# ---------------------------------------------------------------- main
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(inputs, output, n01=None):
    output.mkdir(parents=True, exist_ok=True)
    rows, layouts = [], {}
    for f in sorted(inputs.glob("*/response.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        case = f.parent.name
        alg, seed = data["meta"]["algorithm"], int(data["stats"]["seed"])
        L = Layout(data, doors_open=True)
        layouts[case] = data
        pair = endpoint_rooms(L.rooms)
        rid = list(range(len(L.rooms)))
        d_all = max_diameter(L, rid)
        d_pair = max_diameter(L, list(pair)) if pair else None
        for D in DIAMETERS:
            r = evaluate(L, D, pair)
            r.update(case=case, algorithm=alg, seed=seed, input_sha256=sha(f), max_diameter_all_m=round(d_all, 4) if d_all is not None else None,
                     max_diameter_pair_m=round(d_pair, 4) if d_pair is not None else None, doors=len(L.doors))
            rows.append(r)
        C = Layout(data, doors_open=False)
        rc = evaluate(C, 0.30, pair)
        rows.append({**rc, "case": case, "algorithm": alg, "seed": seed, "input_sha256": sha(f), "control": "closed_doors"})
        print(f"{case}: D_all={d_all:.3f} m", flush=True)

    fields = ["case", "algorithm", "seed", "control", "diameter_m", "rooms", "doors", "reach_all", "reach_fraction", "endpoint_admissible",
              "pair_success", "path_length_m", "tortuosity", "doors_crossed", "path_min_clearance_m", "max_diameter_all_m", "max_diameter_pair_m", "input_sha256"]
    with open(output / "resultados_por_plano.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") if r.get(k) is not None else "" for k in fields})

    rng = random.Random(20261209)
    main = [r for r in rows if not r.get("control")]
    algs = sorted({r["algorithm"] for r in main})
    summary = {"per_method": {}, "differences": {}, "closed_doors_control": {}}
    per_case = {}
    for r in main:
        per_case.setdefault((r["algorithm"], r["case"]), r)
    for a in algs:
        s = {}
        dall = [r["max_diameter_all_m"] for (al, _), r in per_case.items() if al == a]
        s["n"] = len(dall)
        s["max_diameter_all_median_m"] = round(median(dall), 4)
        s["max_diameter_all_median_ci95"] = boot(dall, median, rng)
        s["max_diameter_all_range_m"] = [min(dall), max(dall)]
        for D in DIAMETERS:
            g = [r for r in main if r["algorithm"] == a and r["diameter_m"] == D]
            k = sum(r["reach_all"] for r in g)
            ps = sum(r["pair_success"] for r in g)
            tort = [r["tortuosity"] for r in g if r["pair_success"]]
            doors = [r["doors_crossed"] for r in g if r["pair_success"]]
            s[f"D{D:.2f}"] = {
                "reach_all": f"{k}/{len(g)}", "reach_all_wilson95": wilson(k, len(g)),
                "reach_fraction_mean": round(mean([r["reach_fraction"] for r in g]), 4),
                "pair_success": f"{ps}/{len(g)}", "pair_success_wilson95": wilson(ps, len(g)),
                "tortuosity_median": round(median(tort), 4) if tort else None, "tortuosity_ci95": boot(tort, median, rng), "tortuosity_n": len(tort),
                "doors_crossed_median": median(doors) if doors else None, "doors_crossed_mean": round(mean(doors), 3) if doors else None,
            }
        summary["per_method"][a] = s
        cl = [r for r in rows if r.get("control") and r["algorithm"] == a]
        summary["closed_doors_control"][a] = {"reach_all": f"{sum(r['reach_all'] for r in cl)}/{len(cl)}", "pair_success": f"{sum(r['pair_success'] for r in cl)}/{len(cl)}"}
    for i, a in enumerate(algs):
        for b in algs[i + 1:]:
            da = [r["max_diameter_all_m"] for (al, _), r in per_case.items() if al == a]
            db = [r["max_diameter_all_m"] for (al, _), r in per_case.items() if al == b]
            entry = {"max_diameter_all_median_diff_ci95": boot_diff(da, db, median, rng)}
            for D in DIAMETERS:
                ra = [float(r["reach_all"]) for r in main if r["algorithm"] == a and r["diameter_m"] == D]
                rb = [float(r["reach_all"]) for r in main if r["algorithm"] == b and r["diameter_m"] == D]
                ta = [r["tortuosity"] for r in main if r["algorithm"] == a and r["diameter_m"] == D and r["pair_success"]]
                tb = [r["tortuosity"] for r in main if r["algorithm"] == b and r["diameter_m"] == D and r["pair_success"]]
                entry[f"D{D:.2f}"] = {"reach_all_diff": round(mean(ra) - mean(rb), 4), "reach_all_diff_ci95": boot_diff(ra, rb, mean, rng),
                                      "tortuosity_median_diff_ci95": boot_diff(ta, tb, median, rng)}
            summary["differences"][f"{a} - {b}"] = entry

    if n01:
        summary["cross_validation_N01"] = cross_validate(layouts, n01)

    summary["provenance"] = {
        "script": "tools/n02_navegabilidad.py", "script_sha256": sha(__file__), "python": sys.version.split()[0], "platform": platform.platform(),
        "numpy": np.__version__, "scipy": __import__("scipy").__version__, "grid_m": GRID, "margin_m": MARGIN, "diameters_m": list(DIAMETERS),
        "bootstrap": {"B": 10000, "seed": 20261209}, "inputs": len(layouts),
        "connectivity_revision": CONNECTIVITY_REVISION,
        "connectivity": "Componentes de cuatro vecinos; equivalentes a las de A* de ocho vecinos sin cortar esquinas.",
    }
    (output / "RESULTADOS_N02.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary


def cross_validate(layouts, n01_path):
    n01 = json.loads(Path(n01_path).read_text(encoding="utf-8"))
    base = Path(n01_path).parent
    out, agree = [], 0
    for c in n01["cases"]:
        ep = json.loads((base / c["path"]).read_text(encoding="utf-8"))
        data = layouts[c["caseId"]]
        L = Layout(data, doors_open=(c["state"] == "open"))
        mask = admissible(L, 0.40)
        def snap(p):
            r0, c0 = L.cell(p["x"], p["z"])
            best = None
            for r in range(r0 - 3, r0 + 4):
                for q in range(c0 - 3, c0 + 4):
                    if 0 <= r < L.ny and 0 <= q < L.nx and mask[r, q]:
                        d = math.dist(L.point((r, q)), (p["x"], p["z"]))
                        if d <= 0.15 and (best is None or d < best[0]):
                            best = (d, (r, q))
            return best[1] if best else None
        a, b = snap(ep["start"]), snap(ep["goal"])
        res = astar(mask, a, b, L.g) if a and b else None
        found = res is not None
        n01_found = bool(c["path_found"])
        agree += found == n01_found
        ratio = round(res[0] / ep["plannedLength"], 4) if found and ep.get("plannedLength") else None
        out.append({"case": c["caseId"], "state": c["state"], "n01_path_found": n01_found, "n02_path_found": found, "endpoints_snapped": bool(a and b),
                    "n02_length_m": round(res[0], 4) if found else None, "n01_planned_m": ep.get("plannedLength"), "length_ratio_n02_n01": ratio})
    ratios = [o["length_ratio_n02_n01"] for o in out if o["length_ratio_n02_n01"]]
    return {"agreement": f"{agree}/{len(out)}", "criterion_met": agree == len(out),
            "length_ratio_median": round(median(ratios), 4) if ratios else None, "length_ratio_range": [min(ratios), max(ratios)] if ratios else None,
            "episodes": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inputs", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--n01", type=Path)
    a = ap.parse_args(argv)
    s = run(a.inputs, a.output, a.n01)
    print(json.dumps({k: v for k, v in s.items() if k != "differences"}, ensure_ascii=False, indent=1)[:4000])


if __name__ == "__main__":
    main()
