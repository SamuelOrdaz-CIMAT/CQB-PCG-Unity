"""
generator_partition.py — Generador Partition-Pack

Paradigma bottom-up basado en Teoría de Particiones + Strip Packing.

Contraste con BSP (top-down: espacio → cortes aleatorios):
  Partition-Pack decide PRIMERO cuántas habitaciones y de qué tamaño,
  luego las empaqueta en strips horizontales con corredores insertados.

Fundamento teórico:
  - Andrews, G.E. (1976). The Theory of Partitions. Cambridge University Press.
    → Partición entera restringida: descomponer N en k partes ∈ [min, max].
  - Bruls, M., Huizing, K., van Wijk, J.J. (2000). Squarified Treemaps.
    → Empaquetamiento de áreas en rectángulos con aspect ratio controlado.

Pipeline:
  1. Elegir orientación de strips: horizontal (50%) o vertical (50%).
  2. Calcular cuántos strips caben (partición de la dimensión primaria).
  3. Distribuir la dimensión primaria entre strips (partición restringida).
  4. Insertar corredores trunk (1.8m) entre strips (70% prob, mín. 1).
  5. Dentro de cada strip, distribuir rooms (partición restringida).
  6. Insertar corredores branch (1.2m) entre rooms (60% probabilidad).
  7. Detectar pares adyacentes (rooms con muro compartido sin corredor).
  8. Si orientación vertical, transponer todas las coordenadas (x↔y, w↔h).
  9. Marcar espacio dominante y nested host.

Salida: (leaves, corridors, adjacent_pairs) — compatible con TacticalGenerator.
"""

import math
import random
from utils.layout_spec import LayoutSpec
from generators.bsp import Leaf


# Calibracion de conectividad para mantener jugabilidad comparable con BSP/Grammar.
BRANCH_GAP_CORRIDOR_PROB = 0.45
TRUNK_GAP_CORRIDOR_PROB = 0.65
MAX_STRIPS_CAP = 5
MIN_TRUNK_GAPS = 2


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _snap(v, spec: LayoutSpec):
    """Ajusta un valor a la cuadrícula de GRID_SNAP (0.10m)."""
    g = spec.geometric.grid_snap
    return round(v / g) * g


def _distribute_dimension(total, n, min_val, max_val, spec: LayoutSpec):
    """
    Particiona 'total' metros en 'n' segmentos, cada uno en [min_val, max_val].

    Usa cotas dinámicas por iteración:
      - lo_i  = max(min_val,  remaining - max_val × partes_restantes)
      - hi_i  = min(max_val,  remaining - min_val × partes_restantes)
    Esto GARANTIZA que la última parte quede dentro del rango.

    Fundamento: partición entera restringida (Andrews, 1976, Cap. 8).
    """
    if n <= 0:
        return []
    if n == 1:
        return [_snap(total, spec)]

    # Caso imposible: total < n × min
    if total < n * min_val - spec.geometric.grid_snap:
        v = _snap(total / n, spec)
        return [v] * (n - 1) + [_snap(total - v * (n - 1), spec)]

    parts = []
    remaining = total

    for i in range(n - 1):
        left = n - 1 - i  # partes que quedan después de esta

        # Cota inferior: dejar como máximo max_val para cada parte restante
        lo = max(min_val, _snap(remaining - max_val * left, spec))
        # Cota superior: dejar como mínimo min_val para cada parte restante
        hi = min(max_val, _snap(remaining - min_val * left, spec))

        if lo > hi:
            # Fallback: repartir uniformemente
            val = _snap(remaining / (left + 1), spec)
        else:
            # Centro con jitter: distribución más regular en strips y rooms
            center = (lo + hi) / 2
            jitter = (hi - lo) * 0.20
            val = _snap(max(lo, min(hi, random.gauss(center, jitter))), spec)

        parts.append(val)
        remaining = _snap(remaining - val, spec)

    # Última parte absorbe el residuo
    parts.append(_snap(remaining, spec))
    return parts


# ---------------------------------------------------------------------------
# Subdivisión de un strip en rooms
# ---------------------------------------------------------------------------

def _subdivide_strip(strip_x, strip_y, strip_w, strip_h, spec: LayoutSpec):
    """
    Divide un strip horizontal en rooms empaquetadas de izquierda a derecha,
    con corredores branch opcionales entre ellas.

    Returns: (leaves, corridors, adjacent_pairs)
    """
    min_side = spec.geometric.min_room_size
    max_side = spec.geometric.max_room_size
    branch_w = spec.functional.corridor_width_branch
    max_ar = spec.geometric.max_aspect_ratio

    sh = _snap(strip_h, spec)

    # --- Control de Aspect Ratio ---
    # Limitar ancho de rooms según la altura del strip
    effective_min_w = max(min_side, _snap(sh / max_ar, spec))
    effective_max_w = min(max_side, _snap(sh * max_ar, spec))
    if effective_min_w > effective_max_w:
        effective_min_w = min_side
        effective_max_w = max_side

    # --- Cuántas rooms caben ---
    max_rooms = int((strip_w + branch_w) / (effective_min_w + branch_w))
    min_rooms = max(1, math.ceil((strip_w + branch_w) / (effective_max_w + branch_w)))

    if max_rooms <= 1 or strip_w < 2 * effective_min_w:
        leaf = Leaf(strip_x, strip_y, _snap(strip_w, spec), sh, spec)
        return [leaf], [], []

    num_rooms = random.randint(min_rooms, max(min_rooms, max_rooms))
    if num_rooms <= 1:
        leaf = Leaf(strip_x, strip_y, _snap(strip_w, spec), sh, spec)
        return [leaf], [], []

    # --- Decidir dónde van corredores branch (calibrado para reducir dead-ends) ---
    num_gaps = num_rooms - 1
    has_branch = [random.random() < BRANCH_GAP_CORRIDOR_PROB for _ in range(num_gaps)]
    total_branch = sum(branch_w for b in has_branch if b)
    available_for_rooms = _snap(strip_w - total_branch, spec)

    # Si no cabe, quitar branches hasta que quepa
    while available_for_rooms < num_rooms * effective_min_w and any(has_branch):
        for k in range(num_gaps - 1, -1, -1):
            if has_branch[k]:
                has_branch[k] = False
                total_branch -= branch_w
                available_for_rooms = _snap(strip_w - total_branch, spec)
                break

    # Si sigue sin caber, reducir num_rooms
    while num_rooms > 1 and available_for_rooms < num_rooms * effective_min_w:
        num_rooms -= 1
        num_gaps = num_rooms - 1
        has_branch = has_branch[:num_gaps]
        total_branch = sum(branch_w for b in has_branch if b)
        available_for_rooms = _snap(strip_w - total_branch, spec)

    if num_rooms <= 1:
        leaf = Leaf(strip_x, strip_y, _snap(strip_w, spec), sh, spec)
        return [leaf], [], []

    # --- Distribuir anchos de rooms (partición restringida) ---
    room_widths = _distribute_dimension(
        available_for_rooms, num_rooms, effective_min_w, effective_max_w, spec
    )

    # --- Colocar rooms y corredores ---
    leaves = []
    corridors = []
    x = strip_x

    for i, rw in enumerate(room_widths):
        # Última room: ajustar para llenar exactamente el strip
        if i == num_rooms - 1:
            expected_end = strip_x + strip_w
            rw = _snap(expected_end - x, spec)
            if rw < effective_min_w * 0.5:
                # Demasiado pequeña: fusionar con la anterior si no excede max_side
                if leaves:
                    new_w = _snap(leaves[-1].w + rw, spec)
                    if new_w <= effective_max_w:
                        leaves[-1].w = new_w
                    else:
                        # Si excede, mejor dejarla como room separada aunque sea pequeña
                        leaf = Leaf(_snap(x, spec), _snap(strip_y, spec), _snap(rw, spec), sh, spec)
                        leaves.append(leaf)
                break

        # Mantener la alineación exacta del strip para preservar contactos y
        # adyacencias que luego el generador táctico convierte en puertas.
        leaf = Leaf(_snap(x, spec), _snap(strip_y, spec), _snap(rw, spec), sh, spec)
        leaves.append(leaf)
        x = _snap(x + rw, spec)

        if i < num_gaps and has_branch[i]:
            corridors.append({
                'x': _snap(x, spec), 'y': strip_y,
                'w': branch_w, 'h': sh,
                'orientation': 'vertical', 'type': 'branch'
            })
            x = _snap(x + branch_w, spec)

    # --- Detectar pares adyacentes (rooms sin branch entre ellas) ---
    adjacent_pairs = []
    for i in range(len(leaves) - 1):
        wall_x = _snap(leaves[i].x + leaves[i].w, spec)
        is_branch = any(
            abs(c['x'] - wall_x) < 0.05 and c['type'] == 'branch'
            for c in corridors
        )
        if not is_branch:
            shared_start = max(leaves[i].y, leaves[i + 1].y)
            shared_end = min(leaves[i].y + leaves[i].h, leaves[i + 1].y + leaves[i + 1].h)
            if shared_end - shared_start > 0.05:
                adjacent_pairs.append((
                    leaves[i], leaves[i + 1], 'vertical',
                    shared_start, shared_end, wall_x
                ))

    return leaves, corridors, adjacent_pairs


# ---------------------------------------------------------------------------
# Generador principal
# ---------------------------------------------------------------------------

def generate_partition_structure(spec: LayoutSpec = None):
    """
    Entry point: genera rooms + corridors + adjacent_pairs usando Partition-Pack.

    Returns: (leaves, corridors, adjacent_pairs)
      - leaves: list[Leaf] terminales (left_child=right_child=None)
      - corridors: list[dict] con x, y, w, h, orientation, type
      - adjacent_pairs: list de (leaf_a, leaf_b, orient, start, end, wall_coord)
    """
    if spec is None:
        spec = LayoutSpec.from_config()

    map_size = spec.geometric.map_size
    trunk_w = spec.functional.corridor_width_trunk
    min_side = spec.geometric.min_room_size
    max_side = spec.geometric.max_room_size

    # === PASO 0: Elegir orientación (50% horizontal, 50% vertical) ===
    # Todo se genera como horizontal; si vertical, se transpone al final.
    vertical = random.random() < 0.50

    # === PASO 1: Número de strips ===
    # n strips necesitan (n-1) trunk corridors.
    # Disponible para rooms: map_size - trunk_w × (n-1)
    # Cada strip ∈ [min_side, max_side], entonces:
    #   n ≥ ceil((map_size + trunk_w) / (max_side + trunk_w))
    #   n ≤ floor((map_size + trunk_w) / (min_side + trunk_w))
    min_strips = max(2, math.ceil((map_size + trunk_w) / (max_side + trunk_w)))
    max_strips = int((map_size + trunk_w) / (min_side + trunk_w))
    max_strips = min(max_strips, MAX_STRIPS_CAP)  # Cap para densidad razonable

    if min_strips > max_strips:
        max_strips = min_strips

    num_strips = random.randint(min_strips, max_strips)

    # === PASO 2: Decidir CUÁLES gaps llevan trunk corridor (variedad) ===
    # No todos los inter-strip gaps necesitan un corredor camilla.
    # Los gaps sin trunk generan adyacencia vertical directa (muros compartidos).
    # Probabilidad calibrada por gap; garantizar un backbone con >=2 trunks
    # cuando haya suficientes gaps, para evitar plantas con espina principal débil.
    num_gaps = num_strips - 1
    has_trunk = [random.random() < TRUNK_GAP_CORRIDOR_PROB for _ in range(num_gaps)]
    min_trunks_required = min(MIN_TRUNK_GAPS, num_gaps)
    current_trunks = sum(has_trunk)
    if current_trunks < min_trunks_required:
        candidates = [idx for idx, has in enumerate(has_trunk) if not has]
        random.shuffle(candidates)
        for idx in candidates[:(min_trunks_required - current_trunks)]:
            has_trunk[idx] = True

    num_trunks = sum(has_trunk)
    total_trunk_h = trunk_w * num_trunks
    available_h = _snap(map_size - total_trunk_h, spec)

    # Si se quitaron demasiados trunks, el espacio disponible puede exceder
    # la capacidad máxima de los strips actuales. Agregamos strips extra.
    while available_h > num_strips * max_side + 0.05:
        num_strips += 1
        num_gaps += 1
        has_trunk.append(False)
        
    # === PASO 3: Distribuir altura entre strips (partición restringida) ===
    strip_heights = _distribute_dimension(available_h, num_strips, min_side, max_side, spec)

    # === PASO 4: Colocar strips y trunk corridors ===
    all_leaves = []
    all_corridors = []
    all_pairs = []
    strip_leaf_groups = []  # Para detectar adyacencia vertical
    y = 0.0

    for i, sh in enumerate(strip_heights):
        # Último strip: ajustar para llenar exactamente
        if i == num_strips - 1:
            actual_sh = _snap(map_size - y, spec)
            if actual_sh > 0:
                sh = actual_sh

        strip_leaves, strip_corrs, strip_pairs = _subdivide_strip(
            0.0, _snap(y, spec), map_size, sh, spec
        )
        all_leaves.extend(strip_leaves)
        all_corridors.extend(strip_corrs)
        all_pairs.extend(strip_pairs)
        strip_leaf_groups.append(strip_leaves)

        y = _snap(y + sh, spec)

        # Trunk corridor solo donde has_trunk[i] es True
        if i < num_gaps and has_trunk[i]:
            all_corridors.append({
                'x': 0.0, 'y': _snap(y, spec),
                'w': map_size, 'h': trunk_w,
                'orientation': 'horizontal', 'type': 'trunk'
            })
            y = _snap(y + trunk_w, spec)

    # === PASO 5: Adyacencia vertical (strips sin trunk entre ellos) ===
    for i in range(num_gaps):
        if not has_trunk[i]:
            upper_leaves = strip_leaf_groups[i]
            lower_leaves = strip_leaf_groups[i + 1]
            for ul in upper_leaves:
                for ll in lower_leaves:
                    overlap_start = max(ul.x, ll.x)
                    overlap_end = min(ul.x + ul.w, ll.x + ll.w)
                    if overlap_end - overlap_start > 0.05:
                        wall_y = _snap(ul.y + ul.h, spec)
                        all_pairs.append((
                            ul, ll, 'horizontal',
                            overlap_start, overlap_end, wall_y
                        ))

    # === PASO 6: Transponer si orientación vertical ===
    if vertical:
        for leaf in all_leaves:
            leaf.x, leaf.y = leaf.y, leaf.x
            leaf.w, leaf.h = leaf.h, leaf.w
        for c in all_corridors:
            c['x'], c['y'] = c['y'], c['x']
            c['w'], c['h'] = c['h'], c['w']
            c['orientation'] = 'vertical' if c['orientation'] == 'horizontal' else 'horizontal'
        all_pairs = [
            (a, b, ('vertical' if o == 'horizontal' else 'horizontal'), s, e, w)
            for (a, b, o, s, e, w) in all_pairs
        ]

    # === PASO 7: Espacio dominante (C3) ===
    _mark_dominant(all_leaves, spec)

    # === PASO 8: Nested host (C3) ===
    _mark_nested_host(all_leaves, spec)

    return all_leaves, all_corridors, all_pairs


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
    """Reserva hojas para nested rooms (probabilidad independiente por habitación)."""
    prob = spec.functional.nested_room_prob
    if prob <= 0:
        return
    min_host = spec.geometric.min_room_size + spec.functional.corridor_width_trunk
    eligible = []
    for l in leaves:
        if l.w >= min_host and l.h >= min_host and l.room_type != 'dominant':
            eligible.append(l)
            if random.random() < prob:
                l.nested_host = True

    if eligible and not any(getattr(l, 'nested_host', False) for l in eligible):
        max(eligible, key=lambda l: l.w * l.h).nested_host = True

if __name__ == "__main__":
    import os
    import sys
    sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
    
    from utils.renderer import render_map
    from utils.tactical_generator import TacticalGenerator
    from utils.layout_spec import LayoutSpec
    from utils.exporter import enrich_and_dedupe_doors
    from utils.metrics_core import build_connectivity_graph
    
    leaves, corridors, adjacent_pairs = generate_partition_structure()
    spec = LayoutSpec.from_config()
    
    gen = TacticalGenerator(leaves, corridors, spec, adjacent_pairs=adjacent_pairs)
    rooms, doors, stats = gen.generate()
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
    render_map(rooms, corridors, doors, choke_ids=choke_ids, title="Prueba Visual: Partition Pack", 
               save_path="output/test_partition_pack.png", show=False)
    print("Test Partition-Pack generado en output/test_partition_pack.png")
