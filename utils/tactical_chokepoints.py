"""Cálculo de choke points y presión de paso.

Analiza la topología del layout para identificar y cuantificar cuellos de botella
mediante centralidad de intermediación, anchura de pasillos y redundancia de rutas.
"""

from typing import List, Dict, Tuple, Set
import networkx as nx
import math
from shapely.geometry import Polygon, Point, MultiPolygon
from shapely.ops import unary_union
from scipy.spatial import Voronoi
from utils.geometry_validation import finite_floats, rectangle_values


CHOKE_REDUNDANCY_REFERENCE = 3.0
VORONOI_BOUNDARY_SAMPLE_STEP = 0.3
LOCAL_MINIMUM_NEIGHBORHOOD = 1.5
CHOKE_MERGE_DISTANCE = 0.5


class ChokePointAnalyzer:
    """Calcula un proxy de concentracion de paso geometrico-topologica.
    
    Combina estrechamiento, intermediacion y redundancia. La salida no demuestra
    riesgo tactico u operacional sin validacion externa.
    
    Attributes:
        rooms: Lista de habitaciones
        corridors: Lista de corredores
        doors: Lista de puertas
        graph: Grafo networkx de conectividad
    """
    
    def __init__(self, rooms: List[Dict], corridors: List[Dict], doors: List[Dict]):
        self.rooms = rooms
        self.corridors = corridors
        self.doors = doors
        self.graph = self._build_graph()
    
    def _build_graph(self) -> nx.Graph:
        """Construye grafo topológico (nodos=habitaciones/corredores, aristas=puertas)."""
        G = nx.Graph()
        
        # Agregar nodos
        for r in self.rooms:
            G.add_node(f"R:{r['id']}")
        
        for i in range(len(self.corridors)):
            G.add_node(f"C:{i}")
        
        # Aristas por puertas (conecta habitaciones/corredores en posición de puerta)
        door_set = set()
        
        for d in self.doors:
            # Usar la metadata 'room_ids' que ya viene de enrich_and_dedupe_doors
            # (contiene tanto R:id como C:id si es un corredor)
            if 'room_ids' in d:
                nodes_list = []
                for rid in d['room_ids']:
                    if isinstance(rid, str) and rid.startswith("C:"):
                        nodes_list.append(rid)
                    else:
                        nodes_list.append(f"R:{rid}")
                        
                nodes_list = sorted(list(set(nodes_list)))
                for a in range(len(nodes_list)):
                    for b in range(a + 1, len(nodes_list)):
                        door_set.add((nodes_list[a], nodes_list[b]))
            else:
                # Fallback por si la puerta no tiene room_ids pre-calculados
                eps = 0.1
                dx, dy = d.get('x', 0), d.get('y', 0)
                nodes = set()
                for r in self.rooms:
                    if (r['x'] - eps <= dx <= r['x'] + r['w'] + eps and
                        r['y'] - eps <= dy <= r['y'] + r['h'] + eps):
                        nodes.add(f"R:{r['id']}")
                for i, c in enumerate(self.corridors):
                    if (c['x'] - eps <= dx <= c['x'] + c['w'] + eps and
                        c['y'] - eps <= dy <= c['y'] + c['h'] + eps):
                        nodes.add(f"C:{i}")
                nodes_list = sorted(list(nodes))
                for a in range(len(nodes_list)):
                    for b in range(a + 1, len(nodes_list)):
                        door_set.add((nodes_list[a], nodes_list[b]))
        
        for u, v in door_set:
            G.add_edge(u, v)
        
        # Aristas entre corredores adyacentes
        for i, c1 in enumerate(self.corridors):
            for j, c2 in enumerate(self.corridors):
                if i >= j:
                    continue
                if self._corridors_adjacent(c1, c2):
                    G.add_edge(f"C:{i}", f"C:{j}")
        
        return G
    
    def _corridors_adjacent(self, c1: Dict, c2: Dict) -> bool:
        """Verifica si dos corredores se tocan.
        
        Args:
            c1: Primer corredor
            c2: Segundo corredor
        
        Returns:
            True si los corredores se solapan o tocan
        """
        eps = 0.05
        x1_min, x1_max = c1['x'], c1['x'] + c1['w']
        y1_min, y1_max = c1['y'], c1['y'] + c1['h']
        x2_min, x2_max = c2['x'], c2['x'] + c2['w']
        y2_min, y2_max = c2['y'], c2['y'] + c2['h']
        
        ov_x = max(x1_min, x2_min) <= min(x1_max, x2_max) + eps
        ov_y = max(y1_min, y2_min) <= min(y1_max, y2_max) + eps
        
        return ov_x and ov_y
    
    def betweenness_centrality(self) -> Dict[str, float]:
        """Calcula centralidad de intermediación para cada nodo.
        
        Alta betweenness = muchas rutas pasan por este nodo.
        
        Returns:
            Dict {nodo_id: centralidad_betweenness}
        """
        try:
            return nx.betweenness_centrality(self.graph)
        except:
            return {n: 0.0 for n in self.graph.nodes()}
    
    def _corridor_width(self, corridor: Dict) -> float:
        """Ancho mínimo del corredor (min de width y height).
        
        Args:
            corridor: Dict con keys 'w', 'h'
        
        Returns:
            Ancho mínimo en unidades
        """
        return min(corridor['w'], corridor['h'])
    
    def choke_pressure(self, safe_corridor_width: float = 2.0) -> Dict[str, float]:
        """Calcula presión de choke point por nodo.
        
        Fórmula: pressure = betweenness * (1 - redundancy) * (1 + narrowness + geo_factor)
        
        Donde:
        - betweenness: Proporción de rutas que pasan por este nodo
        - redundancy: Número de rutas alternativas (normalizado)
        - narrowness: 1 - (width / safe_width), mide qué tan estrecho es
        - geo_factor: Severidad del choke geométrico detectado vía Voronoi
        
        Args:
            safe_corridor_width: Ancho que se considera "seguro" para corredores
        
        Returns:
            Dict {nodo_id: presión_choke [0.0, inf)}
        """
        betweenness = self.betweenness_centrality()
        pressures = {}
        
        # Calcular severidad de chokes geométricos por nodo
        geo_chokes = self.geometric_choke_points(clearance_threshold=safe_corridor_width / 2.0)
        geo_severity_by_node = {}
        for gc in geo_chokes:
            for node_id in gc['corridor_ids']:
                geo_severity_by_node[node_id] = max(geo_severity_by_node.get(node_id, 0.0), gc['severity'])
        
        for node in self.graph.nodes():
            # Calcular narrowness (solo para corredores)
            if node.startswith("C:"):
                idx = int(node.split(":")[1])
                corridor = self.corridors[idx]
                width = self._corridor_width(corridor)
                narrowness = max(0.0, 1.0 - width / safe_corridor_width)
                geo_factor = geo_severity_by_node.get(node, 0.0)
            else:
                narrowness = 0.0
                geo_factor = 0.0
            
            # Calcular redundancia (grado / máximo posible)
            degree = self.graph.degree(node)
            redundancy = min(
                1.0,
                (degree - 1) / CHOKE_REDUNDANCY_REFERENCE,
            )
            
            # Presión final
            pressure = betweenness[node] * (1.0 - redundancy) * (1.0 + narrowness + geo_factor)
            pressures[node] = pressure
        
        return pressures

    def geometric_choke_points(self, clearance_threshold: float = None) -> List[Dict]:
        """Detecta constricciones geométricas en pasillos usando diagramas de Voronoi.
        
        Une los pasillos, obtiene su contorno, genera un diagrama de Voronoi y filtra
        los vértices interiores. Aquellos con clearance menor al umbral se consideran
        chokes geométricos.
        
        Args:
            clearance_threshold: Distancia mínima aceptable a paredes (clearance).
            
        Returns:
            Lista de dicts con información de los chokes geométricos.
        """
        if clearance_threshold is None:
            # Default: la mitad de un ancho estándar de pasillo (1.2m / 2 = 0.6m)
            clearance_threshold = 0.6
        clearance_threshold, = finite_floats(clearance_threshold)
        if clearance_threshold < 0:
            raise ValueError("Clearance threshold must be nonnegative")
        if not self.corridors:
            return []
            
        def _to_polygon(rect) -> Polygon:
            x, y, w, h = rectangle_values(rect)
            return Polygon([(x, y), (x+w, y), (x+w, y+h), (x, y+h)])
            
        polys = []
        corridor_map = {}
        for idx, corr in enumerate(self.corridors):
            poly = _to_polygon(corr)
            polys.append(poly)
            corridor_map[idx] = poly
            
        union_all = unary_union(polys)
        
        components = []
        if union_all.geom_type == 'Polygon':
            components.append(union_all)
        elif union_all.geom_type == 'MultiPolygon':
            components.extend(union_all.geoms)
        else:
            return []
            
        choke_points_detected = []
        
        for component_index, comp in enumerate(components):
            boundary = comp.boundary
            lines = []
            if boundary.geom_type == 'LineString':
                lines.append(boundary)
            elif boundary.geom_type == 'MultiLineString':
                lines.extend(boundary.geoms)
            else:
                continue
                
            points = []
            step = VORONOI_BOUNDARY_SAMPLE_STEP
            for line in lines:
                length = line.length
                num_samples = max(15, int(length / step))
                for i in range(num_samples + 1):
                    pt = line.interpolate(i * (length / num_samples) if num_samples > 0 else 0)
                    points.append((pt.x, pt.y))
                    
            unique_pts = []
            seen = set()
            for pt in points:
                rounded = (round(pt[0], 4), round(pt[1], 4))
                if rounded not in seen:
                    seen.add(rounded)
                    unique_pts.append(pt)
                    
            if len(unique_pts) < 4:
                continue
                
            try:
                vor = Voronoi(unique_pts)
            except Exception as exc:
                raise RuntimeError(
                    f"Voronoi calculation failed for corridor component {component_index}"
                ) from exc
                
            vertex_clearance = {}
            for i, v in enumerate(vor.vertices):
                pt = Point(v[0], v[1])
                if comp.contains(pt):
                    dist = comp.boundary.distance(pt)
                    vertex_clearance[i] = dist
                    
            from collections import defaultdict
            vor_graph = defaultdict(list)
            for r in vor.ridge_vertices:
                if r[0] >= 0 and r[1] >= 0:
                    vor_graph[r[0]].append(r[1])
                    vor_graph[r[1]].append(r[0])
                    
            local_minima = []
            for idx_v, clearance in vertex_clearance.items():
                if clearance >= clearance_threshold:
                    continue
                is_min = True
                pt = vor.vertices[idx_v]
                for other_idx, other_clearance in vertex_clearance.items():
                    if other_idx == idx_v:
                        continue
                    other_pt = vor.vertices[other_idx]
                    dist = math.dist(pt, other_pt)
                    if dist < LOCAL_MINIMUM_NEIGHBORHOOD:
                        if other_clearance < clearance - 1e-4:
                            is_min = False
                            break
                        elif abs(other_clearance - clearance) < 1e-4 and other_idx < idx_v:
                            is_min = False
                            break
                if is_min:
                    local_minima.append((pt, clearance))
                    
            grouped_minima = []
            for pt, clearance in local_minima:
                too_close = False
                for g_pt, g_clearance in grouped_minima:
                    dist = math.dist(pt, g_pt)
                    if dist < CHOKE_MERGE_DISTANCE:
                        too_close = True
                        break
                if not too_close:
                    grouped_minima.append((pt, clearance))
                    
            for pt, clearance in grouped_minima:
                geom_pt = Point(pt[0], pt[1])
                corr_ids = []
                for c_idx, c_poly in corridor_map.items():
                    if c_poly.buffer(0.05).contains(geom_pt):
                        corr_ids.append(f"C:{c_idx}")
                        
                if corr_ids:
                    severity = max(0.0, 1.0 - (clearance / clearance_threshold))
                    choke_points_detected.append({
                        'point': (pt[0], pt[1]),
                        'clearance': clearance,
                        'corridor_ids': corr_ids,
                        'severity': severity
                    })
                    
        return choke_points_detected
    
    def choke_pressure_report(self, top_n: int = 5) -> str:
        """Genera reporte de los choke points principales.
        
        Args:
            top_n: Número de top chokes a listar
        
        Returns:
            String con reporte formateado
        """
        pressures = self.choke_pressure()
        sorted_chokes = sorted(pressures.items(), key=lambda x: x[1], reverse=True)
        
        report = f"\nTOP {top_n} CHOKE POINTS\n"
        report += "─" * 40 + "\n"
        
        for i, (node, pressure) in enumerate(sorted_chokes[:top_n], 1):
            report += f"  {i}. {node:20s} Pressure: {pressure:8.4f}\n"
        
        return report

