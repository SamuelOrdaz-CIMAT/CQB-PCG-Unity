"""
Lógica de generación BSP idéntica al experimento original.
"""
import random
from utils.layout_spec import LayoutSpec
from utils.tactical_generator import TacticalGenerator

class Leaf:
    def __init__(self, x, y, w, h, spec: LayoutSpec, parent_split_orientation=None):
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.spec = spec
        self.left_child = None
        self.right_child = None
        self.parent_split_orientation = parent_split_orientation  # 'horizontal' or 'vertical'
        self.nested_host = False
        self.room_type = 'normal' # 'normal' or 'dominant'
        self.corridor_type = None  # 'trunk', 'branch' or None
        # Stored explicitly after split() to avoid float inference in corridor_rect()
        self.split_orientation = None      # 'horizontal' | 'vertical' | None
        self.corridor_width_used = 0.0

    def split(self, depth=0):
        if self.left_child is not None or self.right_child is not None:
            return False
        
        # Determine split orientation
        # Default: Prefer alternating direction to maximize corridor connectivity
        # IF depth < 4 (forming main veins), FORCE alternating direction.
        if depth < 4:
            if self.parent_split_orientation == 'horizontal':
                split_horizontally = False  # Must go vertical to cut across
            elif self.parent_split_orientation == 'vertical':
                split_horizontally = True   # Must go horizontal to cut across
            else:
                split_horizontally = random.choice([True, False])
        else:
            # Deeper levels: simple preference
            if self.parent_split_orientation == 'horizontal':
                split_horizontally = False
            elif self.parent_split_orientation == 'vertical':
                split_horizontally = True
            else:
                 split_horizontally = random.choice([True, False])
            
            # small chance to be random only deep
            if random.random() < 0.1:
                split_horizontally = random.choice([True, False])

        # Force direction if aspect ratio is extreme
        if self.w > self.h and self.w / self.h >= self.spec.geometric.max_aspect_ratio:
            split_horizontally = False
        elif self.h > self.w and self.h / self.w >= self.spec.geometric.max_aspect_ratio:
            split_horizontally = True

        # Profundidad < 3: Pasillo Troncal institucional.
        # Profundidad >= 3: Pasillo secundario o adyacencia directa.
        if depth < 3:
            create_corridor = True
            current_corridor_width = self.spec.functional.corridor_width_trunk
            self.corridor_type = 'trunk'
        else:
            # La dimensión perpendicular al corte es la "longitud" del pasillo.
            # Si es muy larga (> 2× MAX_ROOM_SIZE), el branch cruzaría múltiples
            # strips y se vería como una grieta estructural, no como un pasillo.
            # En ese caso, forzar adyacencia directa (sin pasillo).
            perp_dim = self.w if split_horizontally else self.h
            max_branch_span = 2.0 * self.spec.geometric.max_room_size
            if perp_dim > max_branch_span:
                # Demasiado largo para un branch → adyacencia directa
                create_corridor = False
            else:
                create_corridor = random.random() < 0.60
            current_corridor_width = self.spec.functional.corridor_width_branch if create_corridor else 0.0
            self.corridor_type = 'branch' if create_corridor else None

        # Para que ambos hijos cumplan MIN_ROOM_SIZE, hay que considerar el hueco del pasillo (si existe).
        # Dimensión total D debe cumplir: D >= MIN_ROOM_SIZE + current_corridor_width + MIN_ROOM_SIZE
        dimension = self.h if split_horizontally else self.w
        max_size = dimension - self.spec.geometric.min_room_size - current_corridor_width
        if max_size <= self.spec.geometric.min_room_size:
            # Fallback solicitado:
            # Si no se puede dividir con la regla MIN + pasillo + MIN,
            # intentar dividir a la mitad sin pasillo cuando algún lado
            # sea mayor que 2 * MIN_ROOM_SIZE.
            can_split_h = self.h > (2 * self.spec.geometric.min_room_size)
            can_split_w = self.w > (2 * self.spec.geometric.min_room_size)

            if not (can_split_h or can_split_w):
                return False

            # Priorizar la orientación ya elegida; si no es viable, usar la otra.
            if split_horizontally and can_split_h:
                split_val = self.h / 2
            elif (not split_horizontally) and can_split_w:
                split_val = self.w / 2
            elif can_split_h:
                split_horizontally = True
                split_val = self.h / 2
            else:
                split_horizontally = False
                split_val = self.w / 2

            # Snap a cuadrícula
            grid = self.spec.geometric.grid_snap
            split_val = round(split_val / grid) * grid

            current_corridor_width = 0.0
            current_orientation = 'horizontal' if split_horizontally else 'vertical'

            if split_horizontally:
                self.left_child = Leaf(self.x, self.y, self.w, split_val, self.spec, current_orientation)
                self.right_child = Leaf(self.x, self.y + split_val + current_corridor_width, self.w, self.h - split_val - current_corridor_width, self.spec, current_orientation)
            else:
                self.left_child = Leaf(self.x, self.y, split_val, self.h, self.spec, current_orientation)
                self.right_child = Leaf(self.x + split_val + current_corridor_width, self.y, self.w - split_val - current_corridor_width, self.h, self.spec, current_orientation)
            self.split_orientation = current_orientation
            self.corridor_width_used = current_corridor_width
            return True

        # Sesgar hacia el centro para particiones más regulares.
        # Un edificio real tiene pasillos a intervalos semi-regulares,
        # no a posiciones completamente aleatorias.
        center = (self.spec.geometric.min_room_size + max_size) / 2
        jitter = (max_size - self.spec.geometric.min_room_size) * 0.20
        split_val = random.gauss(center, jitter)
        split_val = max(self.spec.geometric.min_room_size, min(max_size, split_val))
        
        # Snap a cuadrícula
        grid = self.spec.geometric.grid_snap
        split_val = round(split_val / grid) * grid
        
        current_orientation = 'horizontal' if split_horizontally else 'vertical'

        if split_horizontally:
            self.left_child = Leaf(self.x, self.y, self.w, split_val, self.spec, current_orientation)
            self.right_child = Leaf(self.x, self.y + split_val + current_corridor_width, self.w, self.h - split_val - current_corridor_width, self.spec, current_orientation)
        else:
            self.left_child = Leaf(self.x, self.y, split_val, self.h, self.spec, current_orientation)
            self.right_child = Leaf(self.x + split_val + current_corridor_width, self.y, self.w - split_val - current_corridor_width, self.h, self.spec, current_orientation)
        self.split_orientation = current_orientation
        self.corridor_width_used = current_corridor_width
        return True

    def corridor_rect(self):
        """Return the corridor rectangle created by this node's split.

        Uses self.split_orientation stored during split() — no float inference.
        Returns None if the node is not split or no corridor was created.
        """
        if self.left_child is None or self.right_child is None:
            return None
        if self.corridor_width_used < 0.1:
            return None

        if self.split_orientation == 'horizontal':
            gap_y_start = self.left_child.y + self.left_child.h
            gap_height = self.right_child.y - gap_y_start
            if gap_height < 0.1:
                return None
            return {
                'x': self.x,
                'y': gap_y_start,
                'w': self.w,
                'h': gap_height,
                'orientation': 'horizontal',
                'type': getattr(self, 'corridor_type', 'branch')
            }
        else:  # vertical
            gap_x_start = self.left_child.x + self.left_child.w
            gap_width = self.right_child.x - gap_x_start
            if gap_width < 0.1:
                return None
            return {
                'x': gap_x_start,
                'y': self.y,
                'w': gap_width,
                'h': self.h,
                'orientation': 'vertical',
                'type': getattr(self, 'corridor_type', 'branch')
            }


def generate_structure_with_root(spec: LayoutSpec = None):
    """Generate BSP structure and return both root node and leaf list."""
    if spec is None:
        spec = LayoutSpec.from_config()
        
    root = Leaf(0, 0, spec.geometric.map_size, spec.geometric.map_size, spec)
    leaves = [root]
    nested_reserved = False
    nested_prob = spec.functional.nested_room_prob
    nested_target = nested_prob > 0 and random.random() < nested_prob
    max_room = spec.geometric.max_room_size

    split_queue = [(root, 0)]

    while split_queue:
        current_node, current_depth = split_queue.pop(0)

        if current_node.left_child is None and current_node.right_child is None:
            too_large = (current_node.w > max_room or current_node.h > max_room)

            if not too_large and current_depth >= 2:
                # Cada hoja tiene una probabilidad independiente de ser host,
                # hasta un límite razonable para no saturar el mapa.
                if random.random() < nested_prob:
                    min_host_side = spec.geometric.min_room_size + spec.functional.corridor_width_trunk
                    if current_node.w >= min_host_side and current_node.h >= min_host_side:
                        current_node.nested_host = True

            if current_node.split(depth=current_depth):
                leaves.append(current_node.left_child)
                leaves.append(current_node.right_child)
                split_queue.append((current_node.left_child, current_depth + 1))
                split_queue.append((current_node.right_child, current_depth + 1))

    # Identificar el Espacio Dominante (R-ROOM-2)
    min_dominant_area = spec.functional.min_room_area_dominant
    best_leaf = None
    best_area = 0
    final_leaves = [l for l in leaves if l.left_child is None and l.right_child is None]
    
    for l in final_leaves:
        area = l.w * l.h
        if area >= min_dominant_area and area > best_area:
            best_leaf = l
            best_area = area
            
    if best_leaf:
        best_leaf.room_type = 'dominant'
    elif final_leaves:
        # Fallback: Si nadie superó el umbral, forzar al más grande
        # para que siempre exista un punto focal arquitectónico.
        fallback_leaf = max(final_leaves, key=lambda l: l.w * l.h)
        fallback_leaf.room_type = 'dominant'

    return root, leaves


# validate_structure fue movida a utils/validator.py (paradigma-agnóstica).
# Re-export para compatibilidad con imports existentes.
from utils.validator import validate_structure  # noqa: F401


def self_id(leaf):
    # Helper para IDs consistentes con TacticalGenerator
    return id(leaf)


def collect_corridors(root):
    """Traverse the BSP tree and return a list of corridor rectangles."""
    corridors = []
    stack = [root]
    while stack:
        node = stack.pop()
        if node.left_child is not None and node.right_child is not None:
            rect = node.corridor_rect()
            if rect is not None:
                corridors.append(rect)
            stack.append(node.left_child)
            stack.append(node.right_child)
    return corridors


def _get_leaves(node):
    """Devuelve todas las hojas del subárbol bajo node."""
    if node.left_child is None and node.right_child is None:
        return [node]
    result = []
    if node.left_child:
        result += _get_leaves(node.left_child)
    if node.right_child:
        result += _get_leaves(node.right_child)
    return result


def collect_adjacent_leaf_pairs(root):
    """Devuelve pares exactos de hojas (leaf_A, leaf_B, orientation) que comparten
    un muro directo (sin corredor entre ellas).
    """
    pairs = []
    overlap_eps = 0.05
    boundary_eps = 0.01

    stack = [root]
    while stack:
        node = stack.pop()
        if node.left_child is not None and node.right_child is not None:
            if node.corridor_rect() is None:
                is_horiz = (node.split_orientation == 'horizontal')
                left_leaves = _get_leaves(node.left_child)
                right_leaves = _get_leaves(node.right_child)

                for ll in left_leaves:
                    for rl in right_leaves:
                        if is_horiz:
                            if abs((ll.y + ll.h) - rl.y) < boundary_eps:
                                shared_start = max(ll.x, rl.x)
                                shared_end = min(ll.x + ll.w, rl.x + rl.w)
                                if shared_end - shared_start > overlap_eps:
                                    pairs.append((ll, rl, 'horizontal',
                                                  shared_start, shared_end,
                                                  ll.y + ll.h))
                        else:
                            if abs((ll.x + ll.w) - rl.x) < boundary_eps:
                                shared_start = max(ll.y, rl.y)
                                shared_end = min(ll.y + ll.h, rl.y + rl.h)
                                if shared_end - shared_start > overlap_eps:
                                    pairs.append((ll, rl, 'vertical',
                                                  shared_start, shared_end,
                                                  ll.x + ll.w))
            stack.append(node.left_child)
            stack.append(node.right_child)

    return pairs


def generate_tactical_elements(leaves, corridors, adjacent_pairs=None, spec: LayoutSpec = None):
    """
    Delega la generación táctica de puertas e interior a la clase orientada a objetos.
    """
    if spec is None:
        spec = LayoutSpec.from_config()
    gen = TacticalGenerator(leaves, corridors, spec, adjacent_pairs=adjacent_pairs)
    return gen.generate()


if __name__ == "__main__":
    import os
    import sys
    sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
    
    from utils.renderer import render_map
    from utils.exporter import enrich_and_dedupe_doors
    from utils.metrics_core import build_connectivity_graph
    from utils.layout_spec import LayoutSpec
    
    root, leaves = generate_structure_with_root()
    corridors = collect_corridors(root)
    adjacent_pairs = collect_adjacent_leaf_pairs(root)
    
    spec = LayoutSpec.from_config()
    rooms, doors, stats = generate_tactical_elements(leaves, corridors, adjacent_pairs)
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
    render_map(rooms, corridors, doors, choke_ids=choke_ids, title="Prueba Visual: BSP Normal", 
               save_path="output/test_bsp.png", show=False)
    print("Test BSP generado en output/test_bsp.png")
