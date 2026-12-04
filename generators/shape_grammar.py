"""
generator_grammar.py — Generador Shape Grammar

Paradigma iterativo basado en reglas de producción sobre formas.

Contraste con BSP (recursivo binario) y Partition-Pack (strips bottom-up):
  Shape Grammar parte de un rectángulo inicial y aplica REGLAS de transformación
  seleccionadas probabilísticamente hasta que todas las formas son habitaciones
  válidas. No hay recursión fija ni empaquetamiento — el plano EMERGE de las reglas.

Fundamento teórico:
  - Stiny, G. & Gips, J. (1972). Shape Grammars and the Generative Specification
    of Painting and Sculpture. IFIP Congress.
    → Formalismo: forma inicial + reglas de producción → lenguaje de formas.
  - Duarte, J.P. (2005). A Discursive Grammar for Customizing Mass Housing:
    the Case of Siza's Houses at Malagueira. Automation in Construction, 14(2).
    → Aplicación a plantas arquitectónicas con restricciones dimensionales.
  - Lopes, R. et al. (2010). A Shape Grammar for Floor Plan Generation.
    Workshop on Procedural Content Generation.

Reglas de producción:
  R1: SPLIT_H_CORR  — Dividir forma horizontalmente CON corredor trunk.
  R2: SPLIT_V_CORR  — Dividir forma verticalmente   CON corredor branch.
  R3: DIVIDE_H      — Dividir forma horizontalmente SIN corredor (muro directo).
  R4: DIVIDE_V      — Dividir forma verticalmente   SIN corredor (muro directo).
  R5: TERMINAL      — Forma ya es habitación válida (no se transforma).

Precondiciones (qué regla puede aplicarse a qué forma):
  R1: h > 2×min_side + trunk_w
  R2: w > 2×min_side + branch_w
  R3: h > 2×min_side
  R4: w > 2×min_side
  R5: w ∈ [min, max] AND h ∈ [min, max]

Proceso:
  1. Inicializar cola con la forma completa (MAP_SIZE × MAP_SIZE).
  2. Mientras haya formas no-terminales en la cola:
     a. Seleccionar una forma aleatoria de la cola.
     b. Determinar reglas aplicables según precondiciones.
     c. Elegir regla por peso probabilístico.
     d. Aplicar regla: genera 1–2 formas nuevas + posible corredor.
     e. Añadir resultados a la cola.
  3. Marcar espacio dominante y nested host.

Salida: (leaves, corridors, adjacent_pairs) — compatible con TacticalGenerator.
"""

import math
import random
from generators.bsp import Leaf
from utils.layout_spec import LayoutSpec


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _snap(v, spec: LayoutSpec):
    """Ajusta un valor a la cuadrícula de grid_snap."""
    g = spec.geometric.grid_snap
    return round(v / g) * g


# ---------------------------------------------------------------------------
# Reglas de producción (Shape Grammar)
# ---------------------------------------------------------------------------

def _can_split_h_corr(shape, spec: LayoutSpec):  # Shape es un dict con x, y, w, h el cual representa una forma rectangular candidata a dividir.  R1: ¿Se puede dividir horizontalmente con corredor trunk?
    """R1: ¿Se puede dividir horizontalmente con corredor trunk?"""
    return shape['h'] > 2 * spec.geometric.min_room_size + spec.functional.corridor_width_trunk


def _can_split_v_corr(shape, spec: LayoutSpec):
    """R2: ¿Se puede dividir verticalmente con corredor branch?"""
    # Evitar branches demasiado largos: deben ser secundarios locales.
    max_branch_span = 2.0 * spec.geometric.max_room_size
    return (
        shape['w'] > 2 * spec.geometric.min_room_size + spec.functional.corridor_width_branch
        and shape['h'] <= max_branch_span
    )


def _can_divide_h(shape, spec: LayoutSpec):
    """R3: ¿Se puede dividir horizontalmente sin corredor?"""
    return shape['h'] > 2 * spec.geometric.min_room_size


def _can_divide_v(shape, spec: LayoutSpec):
    """R4: ¿Se puede dividir verticalmente sin corredor?"""
    return shape['w'] > 2 * spec.geometric.min_room_size


def _is_terminal(shape, spec: LayoutSpec):
    """R5: ¿La forma ya es una habitación válida?"""
    return (spec.geometric.min_room_size <= shape['w'] <= spec.geometric.max_room_size and
            spec.geometric.min_room_size <= shape['h'] <= spec.geometric.max_room_size)


def _apply_split_h_corr(shape, spec: LayoutSpec):
    """
    R1: Dividir horizontalmente con corredor trunk entre las dos partes.
    Returns: (shapes_nuevas, corridor_o_None, adjacent_pair_o_None)
    """
    trunk_w = spec.functional.corridor_width_trunk
    available = _snap(shape['h'] - trunk_w, spec)
    min_s = spec.geometric.min_room_size

    # Rango completo: [MIN, available-MIN].  Las piezas no necesitan estar
    # en [MIN, MAX] ya que la gramática las subdividirá después.
    lo = min_s
    hi = _snap(available - min_s, spec)
    if lo > hi:
        h1 = _snap(available / 2, spec)
    else:
        # Centro con jitter: pasillos a intervalos regulares
        center = (lo + hi) / 2
        jitter = (hi - lo) * 0.20
        h1 = _snap(max(lo, min(hi, random.gauss(center, jitter))), spec)

    h2 = _snap(available - h1, spec)

    top = {'x': shape['x'], 'y': shape['y'], 'w': shape['w'], 'h': h1}
    corr_y = _snap(shape['y'] + h1, spec)
    corridor = {
        'x': shape['x'], 'y': corr_y,
        'w': shape['w'], 'h': trunk_w,
        'orientation': 'horizontal', 'type': 'trunk'
    }
    bottom = {'x': shape['x'], 'y': _snap(corr_y + trunk_w, spec), 'w': shape['w'], 'h': h2}

    return [top, bottom], corridor, None


def _apply_split_v_corr(shape, spec: LayoutSpec):
    """
    R2: Dividir verticalmente con corredor branch entre las dos partes.
    """
    branch_w = spec.functional.corridor_width_branch
    available = _snap(shape['w'] - branch_w, spec)
    min_s = spec.geometric.min_room_size

    # Rango completo: [MIN, available-MIN].
    lo = min_s
    hi = _snap(available - min_s, spec)
    if lo > hi:
        w1 = _snap(available / 2, spec)
    else:
        # Centro con jitter: pasillos a intervalos regulares
        center = (lo + hi) / 2
        jitter = (hi - lo) * 0.20
        w1 = _snap(max(lo, min(hi, random.gauss(center, jitter))), spec)

    w2 = _snap(available - w1, spec)

    left = {'x': shape['x'], 'y': shape['y'], 'w': w1, 'h': shape['h']}
    corr_x = _snap(shape['x'] + w1, spec)
    corridor = {
        'x': corr_x, 'y': shape['y'],
        'w': branch_w, 'h': shape['h'],
        'orientation': 'vertical', 'type': 'branch'
    }
    right = {'x': _snap(corr_x + branch_w, spec), 'y': shape['y'], 'w': w2, 'h': shape['h']}

    return [left, right], corridor, None


def _apply_divide_h(shape, spec: LayoutSpec):
    """
    R3: Dividir horizontalmente SIN corredor (muro compartido → adjacent pair).
    """
    min_s = spec.geometric.min_room_size
    available = shape['h']

    lo = max(min_s, _snap(available - spec.geometric.max_room_size, spec))
    hi = min(spec.geometric.max_room_size, _snap(available - min_s, spec))
    if lo > hi:
        h1 = _snap(available / 2, spec)
    else:
        center = (lo + hi) / 2
        jitter = (hi - lo) * 0.20
        h1 = _snap(max(lo, min(hi, random.gauss(center, jitter))), spec)

    h2 = _snap(available - h1, spec)

    top = {'x': shape['x'], 'y': shape['y'], 'w': shape['w'], 'h': h1}
    bottom = {'x': shape['x'], 'y': _snap(shape['y'] + h1, spec), 'w': shape['w'], 'h': h2}

    # Adjacent pair: muro horizontal compartido
    wall_y = _snap(shape['y'] + h1, spec)
    pair_info = {
        'orient': 'horizontal',
        'start': shape['x'],
        'end': _snap(shape['x'] + shape['w'], spec),
        'coord': wall_y,
        'shapes': (top, bottom)
    }

    return [top, bottom], None, pair_info


def _apply_divide_v(shape, spec: LayoutSpec):
    """
    R4: Dividir verticalmente SIN corredor (muro compartido → adjacent pair).
    """
    min_s = spec.geometric.min_room_size
    available = shape['w']

    lo = max(min_s, _snap(available - spec.geometric.max_room_size, spec))
    hi = min(spec.geometric.max_room_size, _snap(available - min_s, spec))
    if lo > hi:
        w1 = _snap(available / 2, spec)
    else:
        center = (lo + hi) / 2
        jitter = (hi - lo) * 0.20
        w1 = _snap(max(lo, min(hi, random.gauss(center, jitter))), spec)

    w2 = _snap(available - w1, spec)

    left = {'x': shape['x'], 'y': shape['y'], 'w': w1, 'h': shape['h']}
    right = {'x': _snap(shape['x'] + w1, spec), 'y': shape['y'], 'w': w2, 'h': shape['h']}

    wall_x = _snap(shape['x'] + w1, spec)
    pair_info = {
        'orient': 'vertical',
        'start': shape['y'],
        'end': _snap(shape['y'] + shape['h'], spec),
        'coord': wall_x,
        'shapes': (left, right)
    }

    return [left, right], None, pair_info


# ---------------------------------------------------------------------------
# Generador principal
# ---------------------------------------------------------------------------

# Presupuesto de zonas — STOP se activa basándose en las dimensiones
# de la forma, no en un conteo fijo.  Esto produce más corredores
# (comparable a BSP ~18-24) y reduce choke points.
_STOP_DIM_THRESHOLD = 2.0  # × MAX_ROOM_SIZE: umbral para permitir STOP


def generate_grammar_structure(spec: LayoutSpec = None):
    """
    Entry point: genera rooms + corridors + adjacent_pairs usando Shape Grammar.

    Fase 1 — Red de corredores (gramática):
      Solo reglas R1 (split_h_corr) y R2 (split_v_corr).
      STOP se activa cuando ambas dimensiones ≤ MAX×2 (16 m), con peso
      creciente a medida que la forma se acerca al rango terminal.

    Fase 2 — Subdivisión de zonas en habitaciones (postproceso):
      Divide zonas sobredimensionadas usando R3/R4 (sin corredor).
      Genera rooms en rango [MIN_ROOM_SIZE, MAX_ROOM_SIZE].

    Returns: (leaves, corridors, adjacent_pairs)
      - leaves: list[Leaf] terminales (left_child=right_child=None)
      - corridors: list[dict] con x, y, w, h, orientation, type
      - adjacent_pairs: list de (leaf_a, leaf_b, orient, start, end, wall_coord)
    """
    if spec is None:
        spec = LayoutSpec.from_config()
    map_size = spec.geometric.map_size
    max_room = spec.geometric.max_room_size
    dim_thresh = max_room * _STOP_DIM_THRESHOLD  # 16 m

    # ══════════════════════════════════════════════════════════════════
    # FASE 1 — Red de corredores (solo R1, R2 + STOP por dimensiones)
    # ══════════════════════════════════════════════════════════════════
    queue = [{'x': 0.0, 'y': 0.0, 'w': map_size, 'h': map_size}]
    zones = []          # Formas que dejaron de subdividirse (pueden ser >MAX)
    all_corridors = []

    for _ in range(300):
        if not queue:
            break

        idx = random.randint(0, len(queue) - 1)
        shape = queue.pop(idx)  # Seleccionar forma aleatoria de la cola (no FIFO ni LIFO para más variedad)

        # ¿Ya es habitación válida? → directo a zonas terminales
        if _is_terminal(shape, spec):
            zones.append(shape)
            continue

        # Solo reglas que crean corredores
        applicable = []
        weights = []
        if _can_split_h_corr(shape, spec):
            applicable.append('split_h_corr')
            weights.append(0.50)
        if _can_split_v_corr(shape, spec):
            applicable.append('split_v_corr')
            weights.append(0.50)

        # STOP basado en dimensiones de la forma
        max_dim = max(shape['w'], shape['h'])
        can_stop = max_dim <= dim_thresh  # Ambas dims ≤ 16 m (ya que min ≤ max)

        if can_stop and applicable:
            # Peso crece cuando la forma es más pequeña
            closeness = 1.0 - (max_dim - max_room) / max(max_room, 1e-9)
            stop_weight = max(0.2, closeness * 2.0)
            applicable.append('STOP')
            weights.append(stop_weight)
        elif not applicable:
            # Sin reglas de corredor posibles → forzar zona terminal
            zones.append(shape)
            continue

        # Selección ponderada
        total_w = sum(weights)
        r = random.uniform(0, total_w)
        cumulative = 0
        chosen = applicable[0]
        for name, w in zip(applicable, weights):
            cumulative += w
            if r <= cumulative:
                chosen = name
                break

        if chosen == 'STOP':
            zones.append(shape)
            continue

        # Aplicar regla de corredor
        rules = {
            'split_h_corr': _apply_split_h_corr,
            'split_v_corr': _apply_split_v_corr,
        }
        apply_fn = rules[chosen]
        new_shapes, corridor, _ = apply_fn(shape, spec)
        queue.extend(new_shapes)
        if corridor:
            all_corridors.append(corridor)

    # Formas que quedaron en cola → zonas terminales
    zones.extend(queue)

    # ══════════════════════════════════════════════════════════════════
    # FASE 2 — Subdivisión de zonas sobredimensionadas en habitaciones
    # ══════════════════════════════════════════════════════════════════
    final_shapes = []
    sub_queue = list(zones)
    for _ in range(500):
        if not sub_queue:
            break
        s = sub_queue.pop(0)

        over_w = s['w'] > spec.geometric.max_room_size + 0.05
        over_h = s['h'] > spec.geometric.max_room_size + 0.05

        if not over_w and not over_h:
            final_shapes.append(s)
            continue

        # Dividir en el eje sobredimensionado (o el mayor)
        if over_h and (not over_w or s['h'] >= s['w']):
            parts, _, _ = _apply_divide_h(s, spec)
        else:
            parts, _, _ = _apply_divide_v(s, spec)
        sub_queue.extend(parts)

    # ══════════════════════════════════════════════════════════════════
    # FASE 3 — Conversión a Leaf + detección de adyacencia + marcas
    # ══════════════════════════════════════════════════════════════════
    leaves = []
    for s in final_shapes:
        leaves.append(Leaf(_snap(s['x'], spec), _snap(s['y'], spec),
                           _snap(s['w'], spec), _snap(s['h'], spec), spec))

    # Detectar muros compartidos (para puertas entre rooms sin corredor)
    adjacent_pairs = _detect_all_adjacent_pairs(leaves, all_corridors)

    # Marcar espacio dominante y nested host
    _mark_dominant(leaves, spec)
    _mark_nested_host(leaves, spec)

    return leaves, all_corridors, adjacent_pairs


def _detect_all_adjacent_pairs(leaves, corridors):
    """
    Detecta pares de Leafs que comparten muro sin corredor entre ellos.
    Examina bordes horizontales y verticales de cada par.
    """
    pairs = []
    # FIX: eps reducido de 0.15 → 0.05 para alinearse con BSP (boundary_eps=0.01)
    # y Partition-Pack (0.05). Con 0.15 se detectaban pares "adyacentes" separados
    # por hasta 15 cm, generando puertas en el vacío entre rooms no contiguos.
    eps = 0.05  # Tolerancia para detectar muros compartidos

    for i in range(len(leaves)):
        for j in range(i + 1, len(leaves)):
            a = leaves[i]
            b = leaves[j]

            # Verificar muro vertical compartido (a.derecha == b.izquierda o viceversa)
            wall_x = None
            if abs((a.x + a.w) - b.x) < eps:
                wall_x = round((a.x + a.w) / 0.10) * 0.10
            elif abs((b.x + b.w) - a.x) < eps:
                wall_x = round((b.x + b.w) / 0.10) * 0.10

            if wall_x is not None:
                # Verificar overlap vertical
                overlap_start = max(a.y, b.y)
                overlap_end = min(a.y + a.h, b.y + b.h)
                if overlap_end - overlap_start > eps:
                    # ¿Hay corredor branch en ese muro?
                    has_corr = any(
                        c['orientation'] == 'vertical' and
                        abs(c['x'] - wall_x) < eps and
                        c['y'] < overlap_end and c['y'] + c['h'] > overlap_start
                        for c in corridors
                    )
                    if not has_corr:
                        pairs.append((a, b, 'vertical', overlap_start, overlap_end, wall_x))
                continue  # No verificar horizontal si ya encontró vertical

            # Verificar muro horizontal compartido (a.abajo == b.arriba o viceversa)
            wall_y = None
            if abs((a.y + a.h) - b.y) < eps:
                wall_y = round((a.y + a.h) / 0.10) * 0.10
            elif abs((b.y + b.h) - a.y) < eps:
                wall_y = round((b.y + b.h) / 0.10) * 0.10

            if wall_y is not None:
                overlap_start = max(a.x, b.x)
                overlap_end = min(a.x + a.w, b.x + b.w)
                if overlap_end - overlap_start > eps:
                    has_corr = any(
                        c['orientation'] == 'horizontal' and
                        abs(c['y'] - wall_y) < eps and
                        c['x'] < overlap_end and c['x'] + c['w'] > overlap_start
                        for c in corridors
                    )
                    if not has_corr:
                        pairs.append((a, b, 'horizontal', overlap_start, overlap_end, wall_y))

    return pairs


# ---------------------------------------------------------------------------
# Marcas especiales
# ---------------------------------------------------------------------------

def _mark_dominant(leaves, spec: LayoutSpec):
    """Marca la hoja de mayor área como 'dominant' (sala de espera/recepción)."""
    min_dom = spec.functional.min_room_area_dominant
    best = None
    best_area = 0
    for l in leaves:
        a = l.w * l.h
        if a >= min_dom and a > best_area:
            best = l
            best_area = a
    if best:
        best.room_type = 'dominant'
    elif leaves:
        max(leaves, key=lambda l: l.w * l.h).room_type = 'dominant'


def _mark_nested_host(leaves, spec: LayoutSpec):
    """
    Reserva hojas para nested rooms (probabilidad independiente por habitación).
    Garantiza C3 si hay candidatos suficientes.
    """
    prob = spec.functional.nested_room_prob
    min_host = spec.geometric.min_room_size + spec.functional.corridor_width_trunk
    for l in leaves:
        if l.w >= min_host and l.h >= min_host and l.room_type != 'dominant':
            if random.random() < prob:
                l.nested_host = True

if __name__ == "__main__":
    import os
    import sys
    sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

    from utils.renderer import render_map
    from utils.tactical_generator import TacticalGenerator
    from utils.layout_spec import LayoutSpec
    from utils.exporter import enrich_and_dedupe_doors
    from utils.metrics_core import build_connectivity_graph

    leaves, corridors, adjacent_pairs = generate_grammar_structure()
    spec = LayoutSpec.from_config()

    gen = TacticalGenerator(leaves, corridors, spec, adjacent_pairs=adjacent_pairs)
    rooms, doors, _ = gen.generate()
    doors, _ = enrich_and_dedupe_doors(doors, rooms, corridors, spec.geometric.door_width)
    graph, _ = build_connectivity_graph(rooms, corridors, doors, spec.geometric.min_offset)

    choke_ids = []
    for node, neighbors in graph.items():
        if len(neighbors) <= 1:
            if node.startswith("R:"):
                try:
                    choke_ids.append(int(node.split(":", 1)[1]))
                except ValueError:
                    pass
            elif node.startswith("C:"):
                choke_ids.append(node)

    os.makedirs("output", exist_ok=True)
    render_map(rooms, corridors, doors, choke_ids=choke_ids, title="Prueba Visual: Shape Grammar",
               save_path="output/test_shape_grammar.png", show=False)
    print("Test Shape Grammar generado en output/test_shape_grammar.png")
