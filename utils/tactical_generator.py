# HeurÃ­stico para generar elementos tÃ¡cticos (habitaciones funcionales, puertas, loops)
import random
from utils.layout_spec import LayoutSpec

class TacticalGenerator:
    """
    AbstracciÃ³n orientada a objetos para generar los elementos tÃ¡cticos
    (habitaciones funcionales, puertas, loops) a partir de una estructura BSP cruda.
    """
    def __init__(self, leaves, corridors, spec: LayoutSpec, adjacent_pairs=None):
        self.leaves = leaves
        self.corridors = corridors
        self.spec = spec
        self.adjacent_pairs = self._dedup_adjacent_pairs(adjacent_pairs) if adjacent_pairs else []

        self.doors = []
        self.rooms_data = []
        self.leaf_id_map = {}
        self.room_id_counter = 0
        self.nested_room_specs = {} # host_id -> [list of nested rects]
        self._funnel_pair_count = 0

        # EstadÃ­sticas de reparaciÃ³n
        self.stats = {
            "doors_normal": 0,
            "doors_forced": 0,
            "doors_emergency": 0,
            "doors_loop_guarantee": 0,
            "doors_nested_forced": 0,
            "failed_door_attempts": 0,
            "rejected_fatal_funnel": 0,
            "rejected_nested_obstruction": 0,
            "rejected_wall_clearance": 0,
        }

    def _dedup_adjacent_pairs(self, pairs, grid=0.05):
        seen = set()
        out = []
        for item in pairs:
            ll, rl, orient, s0, s1, wallc = item
            center = round((s0 + s1) / 2 / grid) * grid
            wc     = round(wallc / grid) * grid
            key = (id(ll), id(rl), orient, center, wc)
            if key in seen:
                continue
            seen.add(key)
            out.append(item)
        return out

    def is_opposite_wall(self, w1, w2, axis):
        if axis == 'x':
            return (w1 == 'top' and w2 == 'bottom') or (w1 == 'bottom' and w2 == 'top')
        if axis == 'y':
            return (w1 == 'left' and w2 == 'right') or (w1 == 'right' and w2 == 'left')
        return False

    def _opposite_wall(self, wall):
        return {'top': 'bottom', 'bottom': 'top', 'left': 'right', 'right': 'left'}.get(wall, wall)

    def _funnel_pairs_added_by(self, new_pos, axis, wall):
        added = 0
        for d in self.doors:
            if d.get('axis') != axis:
                continue
            if not self.is_opposite_wall(wall, d.get('wall'), axis):
                continue
            if abs(d.get('pos', 0) - new_pos) < self.spec.geometric.min_offset:
                added += 1
        return added

    def _register_door(self, door):
        self._funnel_pair_count += self._funnel_pairs_added_by(
            door.get('pos', 0),
            door.get('axis'),
            door.get('wall'),
        )
        self.doors.append(door)

    def _register_doors(self, doors):
        for door in doors:
            self._register_door(door)

    def is_valid_offset(self, new_pos, axis, wall, room_id):
        # 1. Control de fatal funnel: se permiten algunos casos de entrenamiento,
        # pero se rechaza la puerta si el cupo tactico quedaria excedido.
        added_funnels = self._funnel_pairs_added_by(new_pos, axis, wall)
        if added_funnels:
            projected_exp = (self._funnel_pair_count + added_funnels) / max(1, len(self.doors) + 1)
            if projected_exp > self.spec.tactical.max_funnel_exp:
                self.stats['rejected_fatal_funnel'] += 1
                return False

        # 2. Nested Room obstruction check (Crucial)
        # Avoid placing doors on segments occupied by nested rooms
        if room_id in self.nested_room_specs:
            for nr in self.nested_room_specs[room_id]:
                margin = 0.2 # Security margin
                if axis == 'x': # Top/Bottom wall
                    if nr['x'] - margin <= new_pos <= nr['x'] + nr['w'] + margin:
                        self.stats['rejected_nested_obstruction'] += 1
                        return False
                else: # Left/Right wall
                    if nr['y'] - margin <= new_pos <= nr['y'] + nr['h'] + margin:
                        self.stats['rejected_nested_obstruction'] += 1
                        return False
        return True

    def _check_wall_clearance(self, dx, dy, wall, room_id):
        """Verifica que la puerta no quede obstruida por un muro perpendicular
        de otra habitaciÃ³n o corredor adyacente.

        Una puerta necesita espacio libre (clearance) para que la hoja pueda
        abrirse sin chocar con un muro perpendicular.
        TambiÃ©n verifica contra nested rooms pre-calculados (nested_room_specs)
        para que las phases 1-3 no coloquen puertas donde un nested room las bloquearÃ¡.
        """
        clearance = 0.2  # Margen mÃ­nimo de operatividad de la hoja

        for r in self.rooms_data:
            if r['id'] == room_id:
                continue
            rx, ry, rw, rh = r['x'], r['y'], r['w'], r['h']

            if wall in ('top', 'bottom'):  # Puerta en muro horizontal
                for wall_x in [rx, rx + rw]:
                    if abs(dx - wall_x) < clearance:
                        if ry - clearance <= dy <= ry + rh + clearance:
                            return False
            else:  # Puerta en muro vertical
                for wall_y in [ry, ry + rh]:
                    if abs(dy - wall_y) < clearance:
                        if rx - clearance <= dx <= rx + rw + clearance:
                            return False

        # Verificar contra corredores
        for c in self.corridors:
            cx, cy, cw, ch = c['x'], c['y'], c['w'], c['h']
            if wall in ('top', 'bottom'):
                for wall_x in [cx, cx + cw]:
                    if abs(dx - wall_x) < clearance:
                        if cy - clearance <= dy <= cy + ch + clearance:
                            return False
            else:
                for wall_y in [cy, cy + ch]:
                    if abs(dy - wall_y) < clearance:
                        if cx - clearance <= dx <= cx + cw + clearance:
                            return False

        # BUG 2 FIX: Verificar contra nested rooms pre-calculados.
        # Las phases 1-3 corren ANTES de phase_4 (que materializa los nested rooms),
        # por lo que rooms_data aÃºn no los contiene. Sin este check, una puerta de
        # corredor o adyacente puede quedar obstruida por el muro del nested room.
        for host_id, nr_list in self.nested_room_specs.items():
            for nr in nr_list:
                nx, ny, nw, nh = nr['x'], nr['y'], nr['w'], nr['h']
                if wall in ('top', 'bottom'):
                    for wall_x in [nx, nx + nw]:
                        if abs(dx - wall_x) < clearance:
                            if ny - clearance <= dy <= ny + nh + clearance:
                                return False
                else:
                    for wall_y in [ny, ny + nh]:
                        if abs(dy - wall_y) < clearance:
                            if nx - clearance <= dx <= nx + nw + clearance:
                                return False

        return True

    def room_has_door_on_wall(self, room_id, wall):
        return any(d['room_id'] == room_id and d.get('wall') == wall for d in self.doors)

    def walls_touching_corridors(self, room_leaf):
        touching = []
        seen_walls = set()
        rx, ry, rw, rh = room_leaf.x, room_leaf.y, room_leaf.w, room_leaf.h
        overlap_eps = 0.05
        boundary_eps = 0.05

        for c in self.corridors:
            cx, cy, cw, ch = c['x'], c['y'], c['w'], c['h']
            ov_x_lo = max(rx, cx)
            ov_x_hi = min(rx + rw, cx + cw)
            ov_y_lo = max(ry, cy)
            ov_y_hi = min(ry + rh, cy + ch)

            ov_x = ov_x_hi - ov_x_lo > overlap_eps
            ov_y = ov_y_hi - ov_y_lo > overlap_eps

            if abs((rx + rw) - cx) < boundary_eps and ov_y and 'right' not in seen_walls:
                touching.append(('right', ov_y_lo, ov_y_hi)); seen_walls.add('right')
            if abs(rx - (cx + cw)) < boundary_eps and ov_y and 'left' not in seen_walls:
                touching.append(('left', ov_y_lo, ov_y_hi)); seen_walls.add('left')
            if abs((ry + rh) - cy) < boundary_eps and ov_x and 'top' not in seen_walls:
                touching.append(('top', ov_x_lo, ov_x_hi)); seen_walls.add('top')
            if abs(ry - (cy + ch)) < boundary_eps and ov_x and 'bottom' not in seen_walls:
                touching.append(('bottom', ov_x_lo, ov_x_hi)); seen_walls.add('bottom')
        return touching

    def place_door(self, room_id, leaf, wall, forced=False, clamp_lo=None, clamp_hi=None):
        if self.room_has_door_on_wall(room_id, wall):
            return False

        margin = self.spec.geometric.door_width / 2 + 0.2

        if wall in ['top', 'bottom']:
            axis = 'x'
            dim = leaf.w
            base = leaf.x
            lo_local = (clamp_lo - base) if clamp_lo is not None else 0.0
            hi_local = (clamp_hi - base) if clamp_hi is not None else dim
        else:
            axis = 'y'
            dim = leaf.h
            base = leaf.y
            lo_local = (clamp_lo - base) if clamp_lo is not None else 0.0
            hi_local = (clamp_hi - base) if clamp_hi is not None else dim

        safe_lo = max(margin, lo_local + margin)
        safe_hi = min(dim - margin, hi_local - margin)

        if safe_lo > safe_hi:
            if clamp_lo is not None or clamp_hi is not None:
                mid_clamp = (lo_local + hi_local) / 2
                mid_clamped = max(margin, min(dim - margin, mid_clamp))
                if mid_clamped < lo_local - 0.01 or mid_clamped > hi_local + 0.01:
                    return False
                safe_lo = safe_hi = mid_clamped
            else:
                safe_lo, safe_hi = margin, dim - margin

        # SelecciÃ³n arquitectÃ³nica: priorizar el centro del tramo Ãºtil
        # (o centro del contacto con corredor), luego explorar simÃ©tricamente.
        mid = (safe_lo + safe_hi) / 2
        anchor = mid
        if clamp_lo is not None and clamp_hi is not None:
            anchor = max(safe_lo, min(safe_hi, ((clamp_lo + clamp_hi) / 2) - base))

        grid = self.spec.geometric.grid_snap
        q1 = safe_lo + (safe_hi - safe_lo) * 0.25
        q3 = safe_lo + (safe_hi - safe_lo) * 0.75
        raw_candidates = [anchor, mid, q1, q3, safe_lo, safe_hi]
        for i in range(1, 16):
            step = i * grid
            raw_candidates.append(anchor - step)
            raw_candidates.append(anchor + step)

        unique = []
        seen = set()
        for lp in raw_candidates:
            if lp < safe_lo - 1e-9 or lp > safe_hi + 1e-9:
                continue
            key = round(lp / max(grid, 1e-6), 4)
            if key in seen:
                continue
            seen.add(key)
            unique.append(lp)

        unique.sort(key=lambda lp: (abs(lp - anchor), abs(lp - mid)))

        local_pos = None
        for lp in unique:
            gp = base + lp
            if self.is_valid_offset(gp, axis, wall, room_id):
                local_pos = lp
                break

        if local_pos is None:
            # No candidate passed validation â€” reject this placement
            self.stats['failed_door_attempts'] += 1
            return False

        global_pos = base + local_pos

        if wall == 'left':    dx, dy = leaf.x, global_pos
        elif wall == 'right': dx, dy = leaf.x + leaf.w, global_pos
        elif wall == 'bottom':dx, dy = global_pos, leaf.y
        elif wall == 'top':   dx, dy = global_pos, leaf.y + leaf.h

        # Strict boundary check for the "door line" coordinate
        boundary_eps = 0.01
        if dx <= boundary_eps or dx >= self.spec.geometric.map_size - boundary_eps or \
           dy <= boundary_eps or dy >= self.spec.geometric.map_size - boundary_eps:
            self.stats['failed_door_attempts'] += 1
            return False

        # Wall clearance: verificar que no haya muros perpendiculares obstruyendo
        if not self._check_wall_clearance(dx, dy, wall, room_id):
            self.stats['rejected_wall_clearance'] += 1
            return False

        # Contabilizar segÃºn tipo de puerta
        if forced:
            self.stats['doors_forced'] += 1
        else:
            self.stats['doors_normal'] += 1

        self._register_door({
            'room_id': room_id, 'wall': wall, 'axis': axis,
            'pos': global_pos, 'x': dx, 'y': dy,
            'type': 'forced' if forced else 'normal', 'forced': forced
        })
        return True

    def build_rooms(self):
        for l in self.leaves:
            if l.left_child is None and l.right_child is None:
                self.leaf_id_map[id(l)] = self.room_id_counter
                self.rooms_data.append({
                    'id': self.room_id_counter,
                    'x': l.x, 'y': l.y, 'w': l.w, 'h': l.h,
                    'nested_host': getattr(l, 'nested_host', False),
                    'room_type': getattr(l, 'room_type', 'normal')
                })
                self.room_id_counter += 1

    def phase_0_precalc_nested(self):
        """Calcula posiciones de nested rooms antes de poner puertas."""
        grid = self.spec.geometric.grid_snap
        min_nested = self.spec.geometric.min_nested_size
        for r in self.rooms_data:
            if r.get('nested_host'):
                nw = max(min_nested, round((r['w'] * random.uniform(0.3, 0.45)) / grid) * grid)
                nh = max(min_nested, round((r['h'] * random.uniform(0.3, 0.45)) / grid) * grid)
                if nw > r['w'] * 0.7 or nh > r['h'] * 0.7: continue

                corner = random.choice(['bl', 'br', 'tl', 'tr'])
                if corner == 'bl': nx, ny = r['x'], r['y']
                elif corner == 'br': nx, ny = r['x'] + r['w'] - nw, r['y']
                elif corner == 'tl': nx, ny = r['x'], r['y'] + r['h'] - nh
                else: nx, ny = r['x'] + r['w'] - nw, r['y'] + r['h'] - nh

                spec = {
                    'x': round(nx/grid)*grid, 'y': round(ny/grid)*grid,
                    'w': nw, 'h': nh, 'corner': corner
                }
                if r['id'] not in self.nested_room_specs:
                    self.nested_room_specs[r['id']] = []
                self.nested_room_specs[r['id']].append(spec)

    def phase_1_corridor_doors(self):
        second_door_prob = self.spec.functional.corridor_second_door_prob
        for l in self.leaves:
            if l.left_child is not None or l.right_child is not None:
                continue
            rid = self.leaf_id_map[id(l)]
            wall_options = self.walls_touching_corridors(l)
            if wall_options:
                random.shuffle(wall_options)
                wall, ov_lo, ov_hi = wall_options[0]
                self.place_door(rid, l, wall, clamp_lo=ov_lo, clamp_hi=ov_hi)

                if second_door_prob > 0 and len(wall_options) > 1 and random.random() < second_door_prob:
                    wall2, ov_lo2, ov_hi2 = wall_options[1]
                    self.place_door(rid, l, wall2, clamp_lo=ov_lo2, clamp_hi=ov_hi2)

    def phase_2_adjacent_doors(self):
        door_margin = self.spec.geometric.door_width / 2 + 0.2
        min_shared_len = self.spec.geometric.door_width + 0.4

        for pair in self.adjacent_pairs:
            ll, rl, orientation, shared_start, shared_end, wall_coord = pair
            shared_len = shared_end - shared_start
            if shared_len < min_shared_len: continue

            lid = self.leaf_id_map[id(ll)]
            rid_r = self.leaf_id_map[id(rl)]
            if orientation == 'horizontal': axis, wall_l, wall_r = 'x', 'top', 'bottom'
            else: axis, wall_l, wall_r = 'y', 'right', 'left'

            if self.room_has_door_on_wall(lid, wall_l) or self.room_has_door_on_wall(rid_r, wall_r):
                continue

            valid_lo = shared_start + door_margin
            valid_hi = shared_end - door_margin
            if valid_lo > valid_hi: continue

            center = (shared_start + shared_end) / 2
            grid = self.spec.geometric.grid_snap
            q1 = valid_lo + (valid_hi - valid_lo) * 0.25
            q3 = valid_lo + (valid_hi - valid_lo) * 0.75
            raw_candidates = [center, q1, q3, valid_lo, valid_hi]
            for i in range(1, 16):
                step = i * grid
                raw_candidates.append(center - step)
                raw_candidates.append(center + step)

            candidates = []
            seen = set()
            for cp in raw_candidates:
                if cp < valid_lo - 1e-9 or cp > valid_hi + 1e-9:
                    continue
                key = round(cp / max(grid, 1e-6), 4)
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(cp)
            candidates.sort(key=lambda cp: abs(cp - center))

            # Check for nested room obstructions in BOTH rooms
            chosen_pos = next((cp for cp in candidates if
                              self.is_valid_offset(cp, axis, wall_l, lid) and
                              self.is_valid_offset(cp, axis, wall_r, rid_r)), None)

            if chosen_pos is None: continue

            dx, dy = (chosen_pos, wall_coord) if orientation == 'horizontal' else (wall_coord, chosen_pos)

            # Wall clearance: verificar que la puerta no quede obstruida por muros perpendiculares
            if not self._check_wall_clearance(dx, dy, wall_l, lid):
                continue
            if not self._check_wall_clearance(dx, dy, wall_r, rid_r):
                continue

            self._register_doors([
                {'room_id': lid, 'wall': wall_l, 'axis': axis, 'pos': chosen_pos, 'x': dx, 'y': dy, 'type': 'interior', 'forced': False},
                {'room_id': rid_r, 'wall': wall_r, 'axis': axis, 'pos': chosen_pos, 'x': dx, 'y': dy, 'type': 'interior', 'forced': False}
            ])

    def phase_3_emergency_doors(self):
        rooms_with_any_door = set(d['room_id'] for d in self.doors)
        for l in self.leaves:
            if l.left_child is not None or l.right_child is not None:
                continue
            rid = self.leaf_id_map[id(l)]
            if rid not in rooms_with_any_door:
                for wall in ['top', 'bottom', 'left', 'right']:
                    if self.place_door(rid, l, wall, forced=True):
                        # place_door contabiliza forced; reclasificamos como emergency
                        # para que las categorÃ­as de reparaciÃ³n sean excluyentes.
                        self.stats['doors_forced'] -= 1
                        self.stats['doors_emergency'] += 1
                        self.doors[-1]['type'] = 'emergency'
                        break

    def phase_4_nested_rooms(self):
        """Crea las habitaciones reales usando los specs pre-calculados.

        BUG 1 FIX:
        - Antes: la puerta del nested room SIEMPRE iba en muro top/bottom con axis='x',
          lo que podÃ­a colocarla contra el borde del mapa o un muro exterior.
        - Ahora: se construye una lista de muros candidatos ordenados por preferencia
          (el muro que da hacia el interior del host primero, luego los laterales),
          y se prueban mÃºltiples posiciones y muros hasta encontrar uno vÃ¡lido.
        - axis se deriva del muro elegido, no hardcodeado a 'x'.
        - Si ningÃºn candidato pasa el clearance check, se fuerza el mejor disponible
          como Ãºltimo recurso (el nested DEBE tener puerta para no quedar aislado).
        """
        new_rooms = []
        for host_id, specs in self.nested_room_specs.items():
            host = next((r for r in self.rooms_data if r['id'] == host_id), None)
            for nr in specs:
                nid = self.room_id_counter
                self.room_id_counter += 1

                new_room = {
                    'id': nid, 'x': nr['x'], 'y': nr['y'], 'w': nr['w'], 'h': nr['h'],
                    'nested': True, 'host_id': host_id
                }
                new_rooms.append(new_room)

                # --- BUG 1 FIX: Construir lista de muros candidatos ---
                # Cada candidato: (wall, axis, dx, dy, pos, [alt_positions])
                # Orden: muro hacia interior del host > muros laterales > muro exterior
                corner = nr.get('corner', 'bl')
                # Muro principal (que da hacia el interior del host)
                if corner in ['bl', 'br']:
                    primary = ('top',    'x', nr['x'] + nr['w'] / 2, nr['y'] + nr['h'])
                else:
                    primary = ('bottom', 'x', nr['x'] + nr['w'] / 2, nr['y'])

                # Muros laterales
                lateral_l = ('left',  'y', nr['x'],          nr['y'] + nr['h'] / 2)
                lateral_r = ('right', 'y', nr['x'] + nr['w'], nr['y'] + nr['h'] / 2)

                # Muro opuesto (exterior)
                if corner in ['bl', 'br']:
                    opposite = ('bottom', 'x', nr['x'] + nr['w'] / 2, nr['y'])
                else:
                    opposite = ('top',    'x', nr['x'] + nr['w'] / 2, nr['y'] + nr['h'])

                wall_candidates = [primary, lateral_l, lateral_r, opposite]

                # Para cada muro candidato, generar mÃºltiples posiciones a lo largo del muro
                def _door_candidates_for(wall, axis, dx_base, dy_base):
                    """Devuelve lista de (dx, dy) a probar para este muro."""
                    pts = [(dx_base, dy_base)]
                    if axis == 'x':   # muro horizontal â†’ variar x
                        for frac in [0.35, 0.65, 0.25, 0.75]:
                            pts.append((nr['x'] + nr['w'] * frac, dy_base))
                    else:             # muro vertical â†’ variar y
                        for frac in [0.35, 0.65, 0.25, 0.75]:
                            pts.append((dx_base, nr['y'] + nr['h'] * frac))
                    return pts

                chosen_wall = chosen_axis = chosen_dx = chosen_dy = chosen_pos = None

                for (wall, axis, dx_base, dy_base) in wall_candidates:
                    for (dx, dy) in _door_candidates_for(wall, axis, dx_base, dy_base):
                        if self._check_wall_clearance(dx, dy, wall, nid):
                            chosen_wall = wall
                            chosen_axis = axis
                            chosen_dx   = dx
                            chosen_dy   = dy
                            chosen_pos  = dx if axis == 'x' else dy
                            break
                    if chosen_wall is not None:
                        break

                # Ãšltimo recurso: forzar con la posiciÃ³n del muro principal
                if chosen_wall is None:
                    wall, axis, dx_base, dy_base = primary
                    chosen_wall  = wall
                    chosen_axis  = axis
                    chosen_dx    = dx_base
                    chosen_dy    = dy_base
                    chosen_pos   = dx_base if axis == 'x' else dy_base

                # Registrar puerta del nested room
                self._register_door({
                    'room_id': nid, 'wall': chosen_wall, 'axis': chosen_axis,
                    'x': chosen_dx, 'y': chosen_dy, 'pos': chosen_pos,
                    'type': 'interior', 'forced': True
                })
                # Vincular tambiÃ©n al host para que no sea Choke Point
                self._register_door({
                    'room_id': host_id,
                    'wall': self._opposite_wall(chosen_wall),
                    'axis': chosen_axis,
                    'x': chosen_dx, 'y': chosen_dy, 'pos': chosen_pos,
                    'type': 'interior', 'forced': True
                })
                self.stats['doors_nested_forced'] += 2
        self.rooms_data.extend(new_rooms)

    def _compute_beta(self):
        """Calcula el nÃºmero ciclomÃ¡tico Î² del grafo actual (rooms+corridors, doors+overlaps)."""
        from collections import defaultdict
        graph = defaultdict(set)
        # Nodos
        for r in self.rooms_data:
            graph[f"R:{r['id']}"]
        for i, _ in enumerate(self.corridors):
            graph[f"C:{i}"]
        # Aristas por puertas (posiciÃ³n -> nodos)
        pos_nodes = defaultdict(set)
        eps = 0.05
        for d in self.doors:
            dx, dy = d['x'], d['y']
            nodes = set()
            for r in self.rooms_data:
                if (r['x'] - eps <= dx <= r['x'] + r['w'] + eps) and \
                   (r['y'] - eps <= dy <= r['y'] + r['h'] + eps):
                    nodes.add(f"R:{r['id']}")
            for i, c in enumerate(self.corridors):
                if (c['x'] - eps <= dx <= c['x'] + c['w'] + eps) and \
                   (c['y'] - eps <= dy <= c['y'] + c['h'] + eps):
                    nodes.add(f"C:{i}")
            nodes_list = list(nodes)
            for a in range(len(nodes_list)):
                for b in range(a+1, len(nodes_list)):
                    graph[nodes_list[a]].add(nodes_list[b])
                    graph[nodes_list[b]].add(nodes_list[a])
        # Aristas por contacto entre corredores
        for i, c1 in enumerate(self.corridors):
            for j, c2 in enumerate(self.corridors):
                if i >= j: continue
                ov_x = max(c1['x'], c2['x']) <= min(c1['x']+c1['w'], c2['x']+c2['w']) + 0.02
                ov_y = max(c1['y'], c2['y']) <= min(c1['y']+c1['h'], c2['y']+c2['h']) + 0.02
                if ov_x and ov_y:
                    graph[f"C:{i}"].add(f"C:{j}")
                    graph[f"C:{j}"].add(f"C:{i}")
        V = len(graph)
        E = sum(len(v) for v in graph.values()) // 2
        # Contar componentes conexas (BFS)
        visited = set()
        k = 0
        for n in graph:
            if n in visited: continue
            k += 1
            queue = [n]
            visited.add(n)
            while queue:
                cur = queue.pop(0)
                for nb in graph[cur]:
                    if nb not in visited:
                        visited.add(nb)
                        queue.append(nb)
        return E - V + k

    def phase_5_loop_guarantee(self):
        """Si LOOP_GUARANTEE estÃ¡ activo y Î² < 1, fuerza una puerta adicional
        entre un par adyacente sin puerta para crear al menos un ciclo."""
        if not self.spec.tactical.loop_guarantee:
            return
        beta = self._compute_beta()
        if beta >= 1:
            return
        # Intentar agregar una puerta entre pares adyacentes que no tienen puerta
        door_margin = self.spec.geometric.door_width / 2 + 0.2
        min_shared_len = self.spec.geometric.door_width + 0.4
        for pair in self.adjacent_pairs:
            ll, rl, orientation, shared_start, shared_end, wall_coord = pair
            shared_len = shared_end - shared_start
            if shared_len < min_shared_len:
                continue
            lid = self.leaf_id_map.get(id(ll))
            rid_r = self.leaf_id_map.get(id(rl))
            if lid is None or rid_r is None:
                continue
            if orientation == 'horizontal':
                wall_l, wall_r = 'top', 'bottom'
            else:
                wall_l, wall_r = 'right', 'left'
            # Saltar si ya tienen puerta en ese muro
            if self.room_has_door_on_wall(lid, wall_l) and self.room_has_door_on_wall(rid_r, wall_r):
                continue
            valid_lo = shared_start + door_margin
            valid_hi = shared_end - door_margin
            if valid_lo > valid_hi:
                continue

            # BUG 5 FIX: generar mÃºltiples candidatos (como phase_2_adjacent_doors)
            # en vez de solo usar el punto central, que puede fallar el clearance check.
            center = (shared_start + shared_end) / 2
            axis = 'x' if orientation == 'horizontal' else 'y'
            grid = self.spec.geometric.grid_snap
            q1 = valid_lo + (valid_hi - valid_lo) * 0.25
            q3 = valid_lo + (valid_hi - valid_lo) * 0.75
            raw_candidates = [center, q1, q3, valid_lo, valid_hi]
            for i in range(1, 16):
                raw_candidates.append(center - i * grid)
                raw_candidates.append(center + i * grid)

            candidates = []
            seen_cp = set()
            for cp in raw_candidates:
                if cp < valid_lo - 1e-9 or cp > valid_hi + 1e-9:
                    continue
                key = round(cp / max(grid, 1e-6), 4)
                if key in seen_cp:
                    continue
                seen_cp.add(key)
                candidates.append(cp)
            candidates.sort(key=lambda cp: abs(cp - center))

            chosen_pos = None
            for cp in candidates:
                dx, dy = (cp, wall_coord) if orientation == 'horizontal' else (wall_coord, cp)
                if (self._check_wall_clearance(dx, dy, wall_l, lid) and
                        self._check_wall_clearance(dx, dy, wall_r, rid_r)):
                    chosen_pos = cp
                    break

            if chosen_pos is None:
                continue

            dx, dy = (chosen_pos, wall_coord) if orientation == 'horizontal' else (wall_coord, chosen_pos)
            self._register_doors([
                {'room_id': lid, 'wall': wall_l, 'axis': axis, 'pos': chosen_pos,
                 'x': dx, 'y': dy, 'type': 'loop_guarantee', 'forced': True},
                {'room_id': rid_r, 'wall': wall_r, 'axis': axis, 'pos': chosen_pos,
                 'x': dx, 'y': dy, 'type': 'loop_guarantee', 'forced': True}
            ])
            self.stats['doors_loop_guarantee'] += 2
            # Verificar si ahora Î² â‰¥ 1
            if self._compute_beta() >= 1:
                return
        # Fallback: intentar con puertas directas a corredores
        for l in self.leaves:
            if l.left_child is not None or l.right_child is not None:
                continue
            rid = self.leaf_id_map.get(id(l))
            if rid is None:
                continue
            wall_options = self.walls_touching_corridors(l)
            for wall, ov_lo, ov_hi in wall_options:
                if self.room_has_door_on_wall(rid, wall):
                    continue
                if self.place_door(rid, l, wall, forced=True, clamp_lo=ov_lo, clamp_hi=ov_hi):
                    # place_door cuenta esto como forced, pero es una puerta de CICLO
                    # (garantía de loop), no una reparación de conectividad. Se
                    # reclasifica como loop_guarantee para que no aumente
                    # m_repair_burden (N_loop es una adicion deliberada).
                    self.stats['doors_forced'] -= 1
                    self.stats['doors_loop_guarantee'] += 1
                    self.doors[-1]['type'] = 'loop_guarantee'
                    if self._compute_beta() >= 1:
                        return

    def generate(self):
        self.build_rooms()
        self.phase_0_precalc_nested() # Pre-CÃ¡lculo
        self.phase_1_corridor_doors()
        self.phase_2_adjacent_doors()
        self.phase_3_emergency_doors()
        self.phase_5_loop_guarantee() # GarantÃ­a de ciclo (antes de nested para no sesgar Î²)
        self.phase_4_nested_rooms()
        for r in self.rooms_data:
            if 'nested_host' in r: del r['nested_host']
        return self.rooms_data, self.doors, self.stats
