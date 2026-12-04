"""Deteccion de fatal funnels para el escenario de adiestramiento (Unity).

Definicion doctrinal (NTOA TROS 2023; ATP 3-06/MCTP 12-10B 2022;
docs/GLOSARIO_CQB_CON_FUENTES.md):

  Fatal funnel = cruzar un umbral te expone a fuego desde una posicion que
  ya domina ese punto. La unidad es UNA puerta + quien la cubre desde el otro
  lado de la linea de tiro.

Dos tipos reconocidos (ambos doctrinales):

  CROSS      room_a != room_b   puerta-pasillo-puerta
             El defensor esta en otro cuarto; la linea de tiro cruza el pasillo.
             Es el caso canonico y PRIORITARIO para el escenario.

  THROUGH    room_a == room_b   cuarto profundo con dos puertas opuestas
             El cuarto actua como embudo; entras dominado desde el fondo.
             Valido pero secundario frente a CROSS.

EXCLUIDOS:
  - Cuartos con 1 sola puerta -> choke (callejon sin salida), no funnel.
    Ya medido por choke_pressure en metrics_core.

NOTA: la metrica del radar `funnel_exp` (utils/metrics_core.py) NO se toca;
mide "umbrales alineados con LoS" como proxy a nivel layout y no distingue
cross de through. detect_enfilade_pairs() conserva ese calculo para paridad.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Dict, List, Optional

from utils.layout_spec import LayoutSpec
from utils.tactical_visibility import VisibilityCalculator

# ── Calibracion (mapa 50 m, cuartos 3.8-10 m) ────────────────────────────────
MIN_DEPTH     = 4.0   # m: profundidad minima de exposicion al entrar
MIN_DOMINATED = 0.45  # fraccion minima del cuarto con LoS al umbral
MIN_SEVERITY  = 0.30  # severidad minima para marcar pertinente
MIN_ENFILADE  = 6.0   # m: largo minimo de enfilada real (no pasillo delgado)
GRID          = 7     # muestreo NxN dentro del cuarto para 'dominated'

_OPPOSITE_WALLS = {
    ("top", "bottom"), ("bottom", "top"),
    ("left", "right"),  ("right", "left"),
}


# ── Helpers internos ──────────────────────────────────────────────────────────

def _room_of(door, rooms_by_id):
    rid = door.get("room_id")
    if rid is None:
        rids = door.get("room_ids") or []
        rid = rids[0] if rids else None
    try:
        return rooms_by_id.get(int(rid))
    except (TypeError, ValueError):
        return None


def _entry_axis(wall: str) -> str:
    return "y" if wall in ("top", "bottom") else "x"


def _infer_wall(door, room) -> Optional[str]:
    if door.get("wall") in ("top", "bottom", "left", "right"):
        return door["wall"]
    x, y, w, h = room["x"], room["y"], room["w"], room["h"]
    dx, dy = float(door.get("x", 0)), float(door.get("y", 0))
    eps = 0.15
    if abs(dy - y)       <= eps: return "bottom"
    if abs(dy - (y + h)) <= eps: return "top"
    if abs(dx - x)       <= eps: return "left"
    if abs(dx - (x + w)) <= eps: return "right"
    return None


def _doors_per_room(doors) -> Dict[int, int]:
    """Cuenta puertas por room_id (excluyendo interiores)."""
    count: Dict[int, int] = defaultdict(int)
    for d in doors:
        if d.get("type") == "interior":
            continue
        rid = d.get("room_id")
        if rid is not None:
            try:
                count[int(rid)] += 1
            except (TypeError, ValueError):
                pass
    return count


# ── Detector de enfiladas (proxy radar; tambien detecta casos CROSS) ──────────

def detect_enfilade_pairs(rooms, corridors, doors, spec: LayoutSpec,
                          min_lane: float = 0.0) -> List[Dict[str, Any]]:
    """Pares de puertas en muros opuestos, alineadas y con LoS.

    Es el mismo calculo que metrics_core.funnel_exp (paridad con el radar).
    Con min_lane > 0 filtra enfiladas triviales de pasillo delgado.

    Clasifica cada par como:
      kind='cross'   si room_a != room_b  (puerta-pasillo-puerta canonico)
      kind='through' si room_a == room_b  (cuarto de paso con dos puertas)
    """
    if not doors:
        return []
    try:
        vis = VisibilityCalculator(rooms, corridors, doors,
                                   door_width=spec.geometric.door_width)
        use_rc = True
    except Exception:
        vis, use_rc = None, False

    min_off = spec.geometric.min_offset
    out: List[Dict[str, Any]] = []
    for i in range(len(doors)):
        d1 = doors[i]
        for j in range(i + 1, len(doors)):
            d2 = doors[j]
            w1, w2 = d1.get("wall"), d2.get("wall")
            if (w1, w2) not in _OPPOSITE_WALLS:
                continue
            p1 = d1.get("pos", d1.get("x") if d1.get("axis") == "x" else d1.get("y"))
            p2 = d2.get("pos", d2.get("x") if d2.get("axis") == "x" else d2.get("y"))
            if p1 is None or p2 is None or abs(p1 - p2) >= min_off:
                continue
            a = (float(d1.get("x", 0)), float(d1.get("y", 0)))
            b = (float(d2.get("x", 0)), float(d2.get("y", 0)))
            lane = math.hypot(b[0] - a[0], b[1] - a[1])
            if lane < min_lane:
                continue
            if use_rc and not vis.has_line_of_sight(a, b, clearance=0.1):
                continue
            ra, rb = d1.get("room_id"), d2.get("room_id")
            out.append({
                "door_a": d1.get("id"), "door_b": d2.get("id"),
                "ax": a[0], "ay": a[1], "bx": b[0], "by": b[1],
                "room_a": ra, "room_b": rb,
                "fire_lane": round(lane, 3),
                "kind": "cross" if ra != rb else "through",
            })
    return out


# Alias para compatibilidad con tools/ de diagnostico.
detect_funnel_events = detect_enfilade_pairs


# ── Detector por umbral (posicion del centinela) ──────────────────────────────

def detect_threshold_funnels(rooms, corridors, doors, spec: LayoutSpec,
                             grid: int = GRID) -> List[Dict[str, Any]]:
    """Severidad de exposicion por puerta de entrada a un cuarto.

    EXCLUYE cuartos con 1 sola puerta (son chokes, no funnels).
    """
    if not doors or not rooms:
        return []
    try:
        vis = VisibilityCalculator(rooms, corridors, doors,
                                   door_width=spec.geometric.door_width)
    except Exception:
        return []

    rooms_by_id = {int(r["id"]): r for r in rooms if "id" in r}
    door_count  = _doors_per_room(doors)
    l_ref = max(float(spec.geometric.max_room_size), 1e-6)
    events: List[Dict[str, Any]] = []

    for d in doors:
        if d.get("type") == "interior":
            continue
        room = _room_of(d, rooms_by_id)
        if room is None:
            continue

        # Cuartos con 1 puerta = choke, no fatal funnel.
        if door_count.get(int(room["id"]), 0) <= 1:
            continue

        wall = _infer_wall(d, room)
        if wall is None:
            continue

        x, y, w, h = room["x"], room["y"], room["w"], room["h"]
        tx, ty = float(d.get("x", 0)), float(d.get("y", 0))
        axis  = _entry_axis(wall)
        depth = h if axis == "y" else w

        if wall == "bottom": ex, ey = tx, y + h
        elif wall == "top":  ex, ey = tx, y
        elif wall == "left": ex, ey = x + w, ty
        else:                ex, ey = x, ty

        # Fraccion dominada + point of domination.
        visible = 0
        best_pt, best_dist = None, -1.0
        for i in range(grid):
            for j in range(grid):
                px = x + (i + 0.5) * w / grid
                py = y + (j + 0.5) * h / grid
                if vis.has_line_of_sight((px, py), (tx, ty)):
                    visible += 1
                    dist = math.hypot(px - tx, py - ty)
                    if dist > best_dist:
                        best_dist, best_pt = dist, (px, py)

        total     = grid * grid
        dominated = visible / total if total else 0.0
        norm_depth = min(1.0, depth / l_ref)
        severity   = round(norm_depth * dominated, 4)

        sx, sy = best_pt if best_pt else (x + w / 2, y + h / 2)
        events.append({
            "door": d.get("id"),
            "room": room["id"],
            "wall": wall,
            "axis": axis,
            "tx": round(tx, 3), "ty": round(ty, 3),
            "ex": round(ex, 3), "ey": round(ey, 3),
            "depth": round(depth, 3),
            "dominated": round(dominated, 3),
            "severity": severity,
            "sentry_x": round(sx, 3), "sentry_y": round(sy, 3),
        })
    return events


# ── Eventos curados para la API ───────────────────────────────────────────────

def build_funnel_events(rooms, corridors, doors, spec: LayoutSpec,
                        min_depth: float     = MIN_DEPTH,
                        min_dominated: float = MIN_DOMINATED,
                        min_severity: float  = MIN_SEVERITY,
                        min_enfilade: float  = MIN_ENFILADE) -> Dict[str, Any]:
    """Fatal funnels curados para el JSON de /generate (escenario Unity).

    Prioridad del primary:
      1. cross pertinente con enfilada real  (puerta-pasillo-puerta, canonico)
      2. through pertinente con enfilada real
      3. cualquier pertinente
      4. cualquier evento (fallback)
    Desempate por (severity desc, enfilade_len desc).
    """
    thresholds = detect_threshold_funnels(rooms, corridors, doors, spec)

    # Cruzar con enfiladas reales (cross primero, luego through).
    enf_cross   = detect_enfilade_pairs(rooms, corridors, doors, spec,
                                        min_lane=min_enfilade)
    # Indice puerta -> mejor enfilada (max fire_lane)
    door_enf: Dict[Any, Dict] = {}
    for p in sorted(enf_cross, key=lambda e: e["fire_lane"]):
        for did in (p["door_a"], p["door_b"]):
            cur = door_enf.get(did)
            if cur is None or p["fire_lane"] > cur["fire_lane"]:
                door_enf[did] = p

    for e in thresholds:
        info = door_enf.get(e["door"])
        e["on_enfilade"] = info is not None
        e["enfilade_len"]  = round(info["fire_lane"], 3) if info else 0.0
        e["enfilade_kind"] = info["kind"] if info else None
        if info:
            e["enf_x1"] = round(info["ax"], 3); e["enf_y1"] = round(info["ay"], 3)
            e["enf_x2"] = round(info["bx"], 3); e["enf_y2"] = round(info["by"], 3)
        # Para la simulacion "fatal funnel" usamos los casos dibujados en la
        # hoja LaTeX: enfilada cross o through. Un umbral profundo sin par de
        # vano alineado se conserva como diagnostico, pero no cuenta como
        # caso pertinente del escenario.
        e["pertinent"] = (e["on_enfilade"]
                          and e["depth"]     >= min_depth
                          and e["dominated"] >= min_dominated
                          and e["severity"]  >= min_severity)

    pertinent = [e for e in thresholds if e["pertinent"]]

    # Capas de prioridad para el primary.
    def _pool(evs, cross_only, on_enf):
        return [e for e in evs
                if (not cross_only or e.get("enfilade_kind") == "cross")
                and (not on_enf   or e["on_enfilade"])]

    pool = (  _pool(pertinent,  cross_only=True,  on_enf=True)
           or _pool(pertinent,  cross_only=False, on_enf=True)
           or pertinent
           or thresholds)

    primary_key = None
    if pool:
        best = max(pool, key=lambda e: (e["severity"], e["enfilade_len"]))
        primary_key = (best["door"], best["room"])

    for e in thresholds:
        e["primary"] = (e["door"], e["room"]) == primary_key

    thresholds.sort(key=lambda e: (not e["primary"], -e["severity"]))

    n_cross  = sum(1 for e in thresholds if e.get("enfilade_kind") == "cross")
    n_through = sum(1 for e in thresholds if e["on_enfilade"]
                    and e.get("enfilade_kind") == "through")
    prim = next((e for e in thresholds if e["primary"]), None)

    return {
        "events": thresholds,
        "summary": {
            "doors_evaluated":    len(thresholds),
            "pertinent_count":    len(pertinent),
            "enfilade_cross":     n_cross,
            "enfilade_through":   n_through,
            "has_primary":        primary_key is not None,
            "primary_kind":       prim.get("enfilade_kind") if prim else None,
            "max_severity":       max((e["severity"] for e in thresholds), default=0.0),
            "min_depth":          min_depth,
            "min_dominated":      min_dominated,
            "min_severity":       min_severity,
            "min_enfilade":       min_enfilade,
        },
    }
