"""Comprobaciones documentales CQB sobre los planos de 20 m.

Contrasta los planos ya generados (N02 y C01-R2) con requisitos tomados de
fuentes públicas vigentes:

* DSA 03.OME Parte 3 Vol. 2, v2.2 (sep. 2026), cap. 5: sin distribución fija
  (5-01, 5-32); una entrada y salida por edificio y habitaciones adyacentes
  unidas por pasillos (5-32); varias entradas por habitación con una sola en
  uso (5-35); muro de 2.4 m para tiros de hasta 10 m (5-10).
* UFC 4-179-02 (2020, cambio 1 de 2025), cap. 5: combinación de pasillos,
  puertas y tamaños de habitación según el entrenamiento; paneles que crean o
  eliminan pasillos sin salida (5-2.1); paneles de 2.4 m (5-10.1).
* ATP 3-21.8 (2024): enfrentamientos urbanos a 35 m o menos y 90 % de blancos a
  50 m o menos (D-26); recinto mínimo de 12 x 15 x 7 ft para disparar AT4-CS o
  Javelin desde dentro (nota de D-14, tabla D-3).

Las comprobaciones son descriptivas: ninguna fuente fija una norma dimensional
para la planta, así que los umbrales de la ATP se usan como referencia.

Uso:
    python tools/comprobaciones_cqb.py --inputs DIR [DIR ...] --output DIR
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import platform
import sys
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx
import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n02_navegabilidad import WALL, Layout, dedupe_doors  # noqa: E402

FT = 0.3048
ATP_ROOM_W, ATP_ROOM_L, ATP_ROOM_H = 12 * FT, 15 * FT, 7 * FT  # 3.658, 4.572, 2.134 m
ATP_ENGAGE_USUAL, ATP_ENGAGE_90 = 35.0, 50.0
DSA_UFC_WALL_H = 2.4
UNITY_WALL_H = 3.0     # CQBLevelGenerator.cs, wallHeight
UNITY_DOOR_H = 2.1     # campo height de cada puerta
TOL = 0.02
RAY_POINTS = 400
RAY_DIRS = 72
RAY_STEP = 0.05
SEED = 20261214
GEN_LABEL = {"bsp_baseline": "Binary Space Partitioning",
             "partition_pack": "Partition Packing",
             "shape_grammar": "Shape Grammar"}


# ----------------------------------------------------------- helpers
def rect(r):
    return float(r["x"]), float(r["y"]), float(r["x"]) + float(r["w"]), float(r["y"]) + float(r["h"])


def touches(a, b, tol=TOL):
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ox = min(ax1, bx1) - max(ax0, bx0)
    oy = min(ay1, by1) - max(ay0, by0)
    return (ox > tol and oy > -tol) or (oy > tol and ox > -tol)


def door_ends(d):
    ids = d.get("room_ids") or [d.get("room_id")]
    return [str(i) if isinstance(i, str) else f"R:{int(i)}" for i in ids if i is not None]


def perimeter_openings(free):
    """Tramos contiguos de celdas libres sobre el borde del mapa."""
    ring = np.concatenate([free[0, :], free[1:, -1], free[-1, -2::-1], free[-2:0:-1, 0]])
    if ring.all():
        return 1
    runs = 0
    for i in range(len(ring)):
        if ring[i] and not ring[i - 1]:
            runs += 1
    return runs


def dead_end_corridors(corridors, doors, bounds):
    """Extremos de pasillo que terminan en muro: sin otro pasillo, sin borde y sin puerta."""
    rects = [rect(c) for c in corridors]
    x0b, y0b, x1b, y1b = bounds
    count = 0
    for i, c in enumerate(corridors):
        cx0, cy0, cx1, cy1 = rects[i]
        horiz = (cx1 - cx0) >= (cy1 - cy0)
        width = (cy1 - cy0) if horiz else (cx1 - cx0)
        ends = ([(cx0, cy0, cx0, cy1), (cx1, cy0, cx1, cy1)] if horiz
                else [(cx0, cy0, cx1, cy0), (cx0, cy1, cx1, cy1)])
        for k, (ex0, ey0, ex1, ey1) in enumerate(ends):
            on_border = (abs(ex0 - x0b) < TOL and abs(ex1 - x0b) < TOL) or (abs(ex0 - x1b) < TOL and abs(ex1 - x1b) < TOL) \
                or (abs(ey0 - y0b) < TOL and abs(ey1 - y0b) < TOL) or (abs(ey0 - y1b) < TOL and abs(ey1 - y1b) < TOL)
            if on_border:
                continue
            face = (ex0 - TOL, ey0 - TOL, ex1 + TOL, ey1 + TOL)
            linked = any(j != i and touches(face, rects[j], -TOL) for j in range(len(rects)))
            if linked:
                continue
            # zona terminal del pasillo: un ancho de pasillo desde el extremo
            if horiz:
                zone = (cx0 - TOL, cy0 - TOL, cx0 + width + TOL, cy1 + TOL) if k == 0 else (cx1 - width - TOL, cy0 - TOL, cx1 + TOL, cy1 + TOL)
            else:
                zone = (cx0 - TOL, cy0 - TOL, cx1 + TOL, cy0 + width + TOL) if k == 0 else (cx0 - TOL, cy1 - width - TOL, cx1 + TOL, cy1 + TOL)
            has_door = any(zone[0] <= float(d["x"]) <= zone[2] and zone[1] <= float(d["y"]) <= zone[3] for d in doors)
            if not has_door:
                count += 1
    return count


def longest_sightline(L, rng):
    """Mayor distancia en línea recta dentro del espacio libre, con puertas abiertas."""
    free = L.free
    rows, cols = np.nonzero(free)
    idx = rng.choice(len(rows), size=min(RAY_POINTS, len(rows)), replace=False)
    px = L.x0 + (cols[idx] + 0.5) * L.g
    py = L.y0 + (rows[idx] + 0.5) * L.g
    best = 0.0
    max_steps = int(math.ceil(math.hypot(L.W, L.H) / RAY_STEP)) + 1
    for a in np.linspace(0, 2 * math.pi, RAY_DIRS, endpoint=False):
        dx, dy = math.cos(a) * RAY_STEP, math.sin(a) * RAY_STEP
        alive = np.ones(len(px), dtype=bool)
        length = np.zeros(len(px))
        for s in range(1, max_steps):
            x = px + dx * s
            y = py + dy * s
            c = ((x - L.x0) / L.g).astype(int)
            r = ((y - L.y0) / L.g).astype(int)
            inside = (c >= 0) & (c < L.nx) & (r >= 0) & (r < L.ny)
            ok = np.zeros(len(px), dtype=bool)
            ok[inside] = free[r[inside], c[inside]]
            alive &= ok
            if not alive.any():
                break
            length[alive] = s * RAY_STEP
        best = max(best, float(length.max()))
    # rayos ortogonales exactos: tramos de celdas libres por fila y columna
    for arr, step in ((free, L.g), (free.T, L.g)):
        for line in arr:
            if not line.any():
                continue
            padded = np.concatenate([[0], line.astype(int), [0]])
            d = np.diff(padded)
            starts, ends = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
            best = max(best, float((ends - starts).max() - 1) * step)
    return best


def topology_hash(data):
    G = nx.Graph()
    for r in data.get("rooms") or []:
        G.add_node(f"R:{int(r['id'])}", kind="R")
    corridors = data.get("corridors") or []
    for i, _ in enumerate(corridors):
        G.add_node(f"C:{i}", kind="C")
    rects = [rect(c) for c in corridors]
    for i, j in itertools.combinations(range(len(rects)), 2):
        if touches(rects[i], rects[j]):
            G.add_edge(f"C:{i}", f"C:{j}")
    for d in dedupe_doors(data.get("doors")):
        e = door_ends(d)
        if len(e) == 2 and e[0] in G and e[1] in G:
            G.add_edge(e[0], e[1])
    return nx.weisfeiler_lehman_graph_hash(G, node_attr="kind", iterations=4)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ----------------------------------------------------------- per plan
def evaluate_plan(path, rng):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    b = data["meta"]["bounds"]
    bounds = (float(b["min_x"]), float(b["min_y"]), float(b["max_x"]), float(b["max_y"]))
    rooms = data.get("rooms") or []
    corridors = data.get("corridors") or []
    doors = dedupe_doors(data.get("doors"))
    L = Layout(data, doors_open=True)

    per_room = defaultdict(lambda: {"doors": 0, "corridor": False})
    for d in doors:
        ends = door_ends(d)
        for e in ends:
            if e.startswith("R:"):
                per_room[e]["doors"] += 1
                if any(o.startswith("C:") for o in ends if o != e):
                    per_room[e]["corridor"] = True

    n = len(rooms)
    ids = [f"R:{int(r['id'])}" for r in rooms]
    with_corr = sum(per_room[i]["corridor"] for i in ids)
    multi = sum(per_room[i]["doors"] >= 2 for i in ids)

    sides = [sorted((float(r["w"]), float(r["h"]))) for r in rooms]
    net = [(a - WALL, c - WALL) for a, c in sides]
    atp_nom = sum(a >= ATP_ROOM_W - 1e-9 and c >= ATP_ROOM_L - 1e-9 for a, c in sides)
    atp_net = sum(a >= ATP_ROOM_W - 1e-9 and c >= ATP_ROOM_L - 1e-9 for a, c in net)

    covered = np.zeros_like(L.free)
    for r in list(rooms) + list(corridors):
        covered |= L._rect(*rect(r))

    return {
        "plan": Path(path).parent.name,
        "algorithm": data["meta"]["algorithm"],
        "seed": data["stats"]["seed"],
        "map_size_m": data["params"]["MAP_SIZE"],
        "rooms": n,
        "corridors": len(corridors),
        "doors": len(doors),
        "exterior_openings": perimeter_openings(L.free),
        "rooms_with_corridor_door": with_corr,
        "rooms_with_corridor_door_frac": with_corr / n if n else float("nan"),
        "rooms_multi_door": multi,
        "rooms_multi_door_frac": multi / n if n else float("nan"),
        "dead_end_corridor_ends": dead_end_corridors(corridors, doors, bounds),
        "longest_sightline_m": round(longest_sightline(L, rng), 3),
        "rooms_atp_nominal": atp_nom,
        "rooms_atp_nominal_frac": atp_nom / n if n else float("nan"),
        "rooms_atp_net": atp_net,
        "rooms_atp_net_frac": atp_net / n if n else float("nan"),
        "min_room_side_m": round(min(a for a, _ in sides), 3) if sides else None,
        "uncovered_frac": round(1.0 - covered.mean(), 4),
        "topology_hash": topology_hash(data),
        "_free_coarse": coarse_mask(L),
        "sha256": sha(path),
    }


def coarse_mask(L, size=20.0, step=0.25):
    """Espacio libre muestreado en una malla fija de 0.25 m sobre [0, 20] m."""
    c = (np.arange(int(size / step)) + 0.5) * step
    X, Y = np.meshgrid(c, c)
    col = np.clip(((X - L.x0) / L.g).astype(int), 0, L.nx - 1)
    row = np.clip(((Y - L.y0) / L.g).astype(int), 0, L.ny - 1)
    inside = (X >= L.x0) & (X <= L.x0 + L.W) & (Y >= L.y0) & (Y <= L.y0 + L.H)
    return L.free[row, col] & inside


def jaccard_distance(a, b):
    u = np.logical_or(a, b).sum()
    return 1.0 - (np.logical_and(a, b).sum() / u if u else 1.0)


def summarize(rows):
    out = {}
    for alg in sorted({r["algorithm"] for r in rows}):
        R = [r for r in rows if r["algorithm"] == alg]
        rooms_total = sum(r["rooms"] for r in R)

        def q(key):
            v = np.array([r[key] for r in R], dtype=float)
            return {"mediana": float(np.median(v)), "min": float(v.min()), "max": float(v.max()),
                    "p05": float(np.percentile(v, 5)), "p95": float(np.percentile(v, 95))}

        hashes = Counter(r["topology_hash"] for r in R)
        masks = [r["_free_coarse"] for r in R]
        dj = [jaccard_distance(masks[i], masks[j]) for i, j in itertools.combinations(range(len(masks)), 2)]
        out[alg] = {
            "etiqueta": GEN_LABEL.get(alg, alg),
            "planos": len(R),
            "habitaciones": rooms_total,
            "accesos_exteriores": q("exterior_openings"),
            "planos_con_un_acceso": sum(r["exterior_openings"] == 1 for r in R),
            "planos_sin_acceso": sum(r["exterior_openings"] == 0 for r in R),
            "habitaciones_con_puerta_a_pasillo": sum(r["rooms_with_corridor_door"] for r in R) / rooms_total,
            "habitaciones_con_varias_puertas": sum(r["rooms_multi_door"] for r in R) / rooms_total,
            "extremos_de_pasillo_sin_salida": q("dead_end_corridor_ends"),
            "planos_con_pasillo_sin_salida": sum(r["dead_end_corridor_ends"] > 0 for r in R),
            "visual_mas_larga_m": q("longest_sightline_m"),
            "planos_visual_mayor_35m": sum(r["longest_sightline_m"] > ATP_ENGAGE_USUAL for r in R),
            "habitaciones_ATP_nominal": sum(r["rooms_atp_nominal"] for r in R) / rooms_total,
            "habitaciones_ATP_neta": sum(r["rooms_atp_net"] for r in R) / rooms_total,
            "lado_minimo_habitacion_m": q("min_room_side_m"),
            "topologias_distintas": len(hashes),
            "topologia_mas_repetida": max(hashes.values()),
            "distancia_jaccard_espacio_libre": {"mediana": float(np.median(dj)), "p05": float(np.percentile(dj, 5)),
                                                 "min": float(np.min(dj))},
            "fraccion_sin_piso": q("uncovered_frac"),
        }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inputs", nargs="+", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    a = ap.parse_args(argv)
    rng = np.random.default_rng(SEED)
    files = sorted(f for d in a.inputs for f in d.glob("*/response.json"))
    rows = []
    for f in files:
        rows.append(evaluate_plan(f, rng))
        print(f"{len(rows):3d}/{len(files)} {rows[-1]['plan']}", file=sys.stderr)
    a.output.mkdir(parents=True, exist_ok=True)
    cols = [k for k in rows[0] if not k.startswith("_")]
    with (a.output / "comprobaciones_por_plano.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    summary = {
        "descripcion": "Comprobaciones documentales CQB sobre planos de 20 m (N02 y C01-R2)",
        "fuentes": {
            "DSA 03.OME Pt 3 Vol 2 v2.2 (sep. 2026)": "cap. 5, 5-01, 5-10, 5-17, 5-32, 5-35 (pp. 5-1 a 5-10)",
            "UFC 4-179-02 (2020, cambio 1 de 13 mar. 2025)": "cap. 5, 5-2.1 (pp. 60-61), 5-10.1 (p. 63)",
            "ATP 3-21.8 (11 ene. 2024)": "D-26 (p. D-13), nota de D-14 y tabla D-3, 3-48 (p. 3-13)",
        },
        "umbrales": {"habitacion_ATP_m": [round(ATP_ROOM_W, 3), round(ATP_ROOM_L, 3), round(ATP_ROOM_H, 3)],
                     "enfrentamiento_habitual_m": ATP_ENGAGE_USUAL, "enfrentamiento_90pct_m": ATP_ENGAGE_90,
                     "altura_muro_DSA_UFC_m": DSA_UFC_WALL_H},
        "unity": {"altura_muro_m": UNITY_WALL_H, "altura_puerta_m": UNITY_DOOR_H,
                  "muro_cumple_2_4m": UNITY_WALL_H >= DSA_UFC_WALL_H,
                  "altura_cumple_ATP_2_13m": UNITY_WALL_H >= ATP_ROOM_H},
        "parametros": {"rayos_puntos": RAY_POINTS, "rayos_direcciones": RAY_DIRS, "paso_m": RAY_STEP, "semilla": SEED,
                       "rejilla_m": 0.05, "rejilla_jaccard_m": 0.25,
                       "diagonal_mapa_m": round(math.hypot(20, 20), 3)},
        "planos": len(rows),
        "por_generador": summarize(rows),
        "entorno": {"python": platform.python_version(), "numpy": np.__version__, "networkx": nx.__version__},
    }
    (a.output / "RESULTADOS_COMPROBACIONES_CQB.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary["por_generador"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
