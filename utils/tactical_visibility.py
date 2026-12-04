"""Ray casting y cálculo de línea de visión para evaluación táctica.

Proporciona dos clases principales:
- VisibilityCalculator: Ray casting básico y LoS entre puntos
- LosRiskCalculator: Cálculo de riesgo de línea de visión en corredores
"""

import math
from collections import defaultdict
from typing import List, Tuple, Dict, Optional
from utils.geometry_validation import finite_floats


class VisibilityCalculator:
    """Calcula visibilidad real mediante ray casting simple.
    
    Attributes:
        rooms: Lista de habitaciones (dicts con x, y, w, h)
        corridors: Lista de corredores (dicts con x, y, w, h)
        doors: Lista de puertas (dicts con x, y, room_id)
        all_walls: Lista de segmentos de pared (tuplas (x1, y1, x2, y2))
    """
    
    def __init__(self, rooms: List[Dict], corridors: List[Dict], doors: List[Dict], door_width: float = 1.0):
        self.rooms = rooms
        self.corridors = corridors
        self.doors = doors
        self.door_width, = finite_floats(door_width)
        if self.door_width <= 0:
            raise ValueError("Door width must be positive")
        self.doors_by_room = self._build_doors_by_room()
        self.all_walls = self._build_walls()
        for wall in self.all_walls:
            finite_floats(*wall)
        self.wall_data = [
            (
                wall,
                (
                    min(wall[0], wall[2]),
                    min(wall[1], wall[3]),
                    max(wall[0], wall[2]),
                    max(wall[1], wall[3]),
                ),
            )
            for wall in self.all_walls
        ]

    def _build_doors_by_room(self) -> Dict[int, List[Dict]]:
        """Indexa puertas por habitación para no escanearlas todas en cada muestra."""
        by_room = defaultdict(list)
        for door in self.doors:
            rids = door.get('room_ids')
            if not rids:
                rids = [door.get('room_id')]

            for rid in rids:
                if isinstance(rid, int):
                    by_room[rid].append(door)
                elif isinstance(rid, str) and not rid.startswith('C:'):
                    try:
                        by_room[int(rid)].append(door)
                    except ValueError:
                        pass

        return by_room

    def _exposure_doors_for_room(self, room: Dict) -> List[Dict]:
        """Return the tactical-access doors used for room dead-space."""
        rid = int(room['id'])
        room_doors = list(self.doors_by_room.get(rid, []))
        if not room_doors:
            return []

        non_interior = [door for door in room_doors if door.get('type') != 'interior']
        return non_interior or room_doors
    
    def _build_walls(self) -> List[Tuple[float, float, float, float]]:
        """Construye lista de segmentos de pared (x1, y1, x2, y2)."""
        walls = []
        
        def split_wall(x1, y1, x2, y2, door_positions):
            horizontal = abs(y1 - y2) < 1e-9
            start = min(x1, x2) if horizontal else min(y1, y2)
            end = max(x1, x2) if horizontal else max(y1, y2)
            cursor = start
            gaps = []
            for pos in sorted(door_positions):
                lo = max(start, pos - self.door_width / 2)
                hi = min(end, pos + self.door_width / 2)
                if hi > lo:
                    gaps.append((lo, hi))

            for lo, hi in gaps:
                if lo > cursor:
                    if horizontal:
                        walls.append((cursor, y1, lo, y1))
                    else:
                        walls.append((x1, cursor, x1, lo))
                cursor = max(cursor, hi)

            if cursor < end:
                if horizontal:
                    walls.append((cursor, y1, end, y1))
                else:
                    walls.append((x1, cursor, x1, end))

        def doors_on_wall(rect, wall):
            x, y, w, h = rect['x'], rect['y'], rect['w'], rect['h']
            eps = 0.08
            positions = []
            for d in self.doors:
                dx, dy = d.get('x'), d.get('y')
                if dx is None or dy is None:
                    continue
                if wall == 'top' and abs(dy - (y + h)) <= eps and x - eps <= dx <= x + w + eps:
                    positions.append(float(dx))
                elif wall == 'bottom' and abs(dy - y) <= eps and x - eps <= dx <= x + w + eps:
                    positions.append(float(dx))
                elif wall == 'left' and abs(dx - x) <= eps and y - eps <= dy <= y + h + eps:
                    positions.append(float(dy))
                elif wall == 'right' and abs(dx - (x + w)) <= eps and y - eps <= dy <= y + h + eps:
                    positions.append(float(dy))
            return positions

        # Paredes de habitaciones, dejando huecos en puertas.
        for r in self.rooms:
            x, y, w, h = r['x'], r['y'], r['w'], r['h']
            split_wall(x, y+h, x+w, y+h, doors_on_wall(r, 'top'))
            split_wall(x, y, x+w, y, doors_on_wall(r, 'bottom'))
            split_wall(x, y, x, y+h, doors_on_wall(r, 'left'))
            split_wall(x+w, y, x+w, y+h, doors_on_wall(r, 'right'))
        
        # Paredes de corredores, también con huecos donde hay puertas.
        for c in self.corridors:
            x, y, w, h = c['x'], c['y'], c['w'], c['h']
            split_wall(x, y+h, x+w, y+h, doors_on_wall(c, 'top'))
            split_wall(x, y, x+w, y, doors_on_wall(c, 'bottom'))
            split_wall(x, y, x, y+h, doors_on_wall(c, 'left'))
            split_wall(x+w, y, x+w, y+h, doors_on_wall(c, 'right'))
        
        return walls
    
    def has_line_of_sight(self, p1: Tuple[float, float], p2: Tuple[float, float], 
                         clearance: float = 0.05) -> bool:
        """Verifica si hay LoS entre p1 y p2 sin intersectar paredes.
        
        Args:
            p1: Punto inicial (x, y)
            p2: Punto final (x, y)
            clearance: Margen de separación de paredes
        
        Returns:
            True si hay línea de visión libre, False si hay obstáculo
        """
        x1, y1, x2, y2, clearance = finite_floats(*p1, *p2, clearance)
        if clearance < 0:
            raise ValueError("Visibility tolerance must be nonnegative")

        seg_bbox = (
            min(x1, x2) - clearance,
            min(y1, y2) - clearance,
            max(x1, x2) + clearance,
            max(y1, y2) + clearance,
        )

        for wall, wall_bbox in self.wall_data:
            if not self._bboxes_overlap(seg_bbox, wall_bbox):
                continue
            if self._segments_intersect((x1, y1, x2, y2), wall, clearance):
                return False

        return True

    def _bboxes_overlap(self, a: Tuple[float, float, float, float],
                        b: Tuple[float, float, float, float]) -> bool:
        return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])

    def _segments_intersect(self, seg1: Tuple, seg2: Tuple, clearance: float = 0.05) -> bool:
        """Detecta intersección entre dos segmentos con margen.
        
        Usa parametrización de líneas para detectar intersección.
        
        Args:
            seg1: Segmento 1 (x1, y1, x2, y2)
            seg2: Segmento 2 (x3, y3, x4, y4)
            clearance: Margen de consideración
        
        Returns:
            True si se intersectan, False en caso contrario
        """
        x1, y1, x2, y2, x3, y3, x4, y4, clearance = finite_floats(*seg1, *seg2, clearance)
        if clearance < 0:
            raise ValueError("Visibility tolerance must be nonnegative")
        
        denom = (y4-y3)*(x2-x1) - (x4-x3)*(y2-y1)
        if abs(denom) < 1e-10:
            # Closed collinear segments obstruct sight, including endpoint
            # contact and zero-length segments lying on a wall. Parallel but
            # displaced segments remain separate. No wall thickness is added.
            cross1 = (x3-x1)*(y2-y1) - (y3-y1)*(x2-x1)
            cross2 = (x1-x3)*(y4-y3) - (y1-y3)*(x4-x3)
            if abs(cross1) > 1e-10 or abs(cross2) > 1e-10:
                return False
            return (max(min(x1,x2), min(x3,x4)) <= min(max(x1,x2), max(x3,x4)) + 1e-10
                    and max(min(y1,y2), min(y3,y4)) <= min(max(y1,y2), max(y3,y4)) + 1e-10)
        
        t = ((x4-x3)*(y1-y3) - (y4-y3)*(x1-x3)) / denom
        u = ((x2-x1)*(y1-y3) - (y2-y1)*(x1-x3)) / denom
        
        return -clearance <= t <= 1 + clearance and -clearance <= u <= 1 + clearance
    
    def sample_visibility_in_room(self, room: Dict, num_samples: int = 10) -> float:
        """Muestrea cuánta proporción de una habitación es visible desde puertas.
        
        Crea una malla de puntos en la habitación y verifica cuántos tienen
        línea de visión hacia alguna puerta de la habitación.
        
        Args:
            room: Dict con keys 'id', 'x', 'y', 'w', 'h'
            num_samples: Número de divisiones por eje (total = num_samples²)
        
        Returns:
            Proporción de área visible [0.0, 1.0]
        """
        visible_count = 0
        total_count = 0
        
        x, y, w, h = room['x'], room['y'], room['w'], room['h']
        
        # Crear grid de muestreo
        for i in range(num_samples):
            for j in range(num_samples):
                px = x + (i + 0.5) * w / num_samples
                py = y + (j + 0.5) * h / num_samples
                total_count += 1
                
                # Buscar si hay LoS desde alguna puerta de esta habitación
                for door in self._exposure_doors_for_room(room):
                    dx, dy = door['x'], door['y']
                    if self.has_line_of_sight((px, py), (dx, dy)):
                        visible_count += 1
                        break
        
        return visible_count / total_count if total_count > 0 else 0.0


class LosRiskCalculator:
    """Calcula exposición de línea de visión en corredores.
    
    Muestrea puntos dentro de corredores y realiza ray casting para determinar
    cuánta distancia es visible sin obstáculos.
    """
    
    def __init__(self, corridors: List[Dict], doors: List[Dict], 
                 visibility_calc: VisibilityCalculator):
        self.corridors = corridors
        self.doors = doors
        self.visibility = visibility_calc
    
    def los_risk_corridor(self, corridor: Dict, num_samples: int = 8, 
                         max_visible_range: float = 50.0) -> float:
        """Calcula riesgo de LoS en un corredor por muestreo.
        
        Para cada punto muestreado en el corredor, lanza rayos en 4 direcciones
        y mide la máxima distancia visible. Normaliza con max_visible_range.
        
        Args:
            corridor: Dict con keys 'x', 'y', 'w', 'h'
            num_samples: Número de puntos a muestrear en el corredor
            max_visible_range: Distancia de referencia para normalización
        
        Returns:
            Riesgo de LoS [0.0, 1.0], donde 1.0 es máxima exposición
        """
        x, y, w, h = corridor['x'], corridor['y'], corridor['w'], corridor['h']
        
        total_risk = 0.0
        
        for i in range(num_samples):
            if w > h:  # corredor horizontal
                px = x + (i + 0.5) * w / num_samples
                py = y + h / 2
            else:  # corredor vertical
                px = x + w / 2
                py = y + (i + 0.5) * h / num_samples
            
            # Buscar máxima distancia visible sin obstáculo
            max_visible_dist = 0.0
            
            # Raycast en 4 direcciones
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                for dist in range(1, int(max_visible_range) + 1):
                    ep = (px + dx * dist, py + dy * dist)
                    if not self.visibility.has_line_of_sight((px, py), ep):
                        max_visible_dist = max(max_visible_dist, dist - 1)
                        break
                else:
                    max_visible_dist = max(max_visible_dist, max_visible_range)
            
            risk = min(1.0, max_visible_dist / max_visible_range)
            total_risk += risk
        
        return total_risk / num_samples if num_samples > 0 else 0.0
