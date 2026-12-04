from collections import defaultdict
import math
import statistics
from shapely.geometry import Polygon
from utils.layout_spec import LayoutSpec
from utils.tactical_visibility import VisibilityCalculator, LosRiskCalculator
from utils.tactical_chokepoints import ChokePointAnalyzer
from utils.tactical_graph import TopologicalAnalyzer
from utils.tactical_repairs import RepairBurden
from utils.geometry_validation import finite_floats, rectangle_values


# Calibrations retained for comparability. They are implementation decisions,
# not externally prescribed tactical values.
LOS_EFFECTIVE_LENGTH_MAP_FRACTION = 0.60
LOS_RAYCAST_SAMPLES = 6
LOS_LENGTH_WEIGHT = 0.50
TOPOLOGICAL_DEPTH_WEIGHT = 0.50
CYCLE_NORMALIZATION_REFERENCE = 8.0
CORRIDOR_TOUCH_TOLERANCE = 0.15


def corridor_length_proxy(length, minimum_length, reference_length):
    """Normalize effective corridor length to [0, 1]."""
    length = float(length)
    minimum_length = float(minimum_length)
    reference_length = float(reference_length)
    if length <= minimum_length:
        return 0.0
    return min(
        1.0,
        (length - minimum_length) / max(reference_length - minimum_length, 1e-9),
    )


def room_elongation_score(width, height):
    """Return zero for a square and approach one as elongation increases."""
    width, height = finite_floats(width, height)
    if width < 0 or height < 0:
        raise ValueError("Room side lengths must be nonnegative")
    long_side = max(width, height)
    short_side = min(width, height)
    return 1.0 - (short_side / long_side) if long_side > 0 else 0.0


def alignment_diversity(rooms, grid_snap):
    """Measure horizontal and vertical strip diversity in [0, 1]."""
    from collections import Counter

    if not rooms:
        return 0.0
    grid_snap = float(grid_snap)
    strip_h = Counter()
    strip_v = Counter()
    for room in rooms:
        rx = round(float(room["x"]) / grid_snap) * grid_snap
        ry = round(float(room["y"]) / grid_snap) * grid_snap
        rw = round(float(room["w"]) / grid_snap) * grid_snap
        rh = round(float(room["h"]) / grid_snap) * grid_snap
        strip_h[(ry, rh)] += 1
        strip_v[(rx, rw)] += 1
    count = len(rooms)
    return min(len(strip_h) / count, len(strip_v) / count)


def weighted_pair(first, second, first_weight=0.5):
    """Combine two normalized components using an explicit first weight."""
    weight = float(first_weight)
    if not 0.0 <= weight <= 1.0:
        raise ValueError("first_weight must be in [0, 1]")
    return weight * float(first) + (1.0 - weight) * float(second)


def _to_polygon(rect) -> Polygon:
    """Convierte un dict con x, y, w, h (o top, left) en un PolÃƒÂ­gono de Shapely."""
    x, y, w, h = rectangle_values(rect)
    return Polygon([(x, y), (x+w, y), (x+w, y+h), (x, y+h)])


def branch_trunk_connection_ratio(corridors, tolerance=CORRIDOR_TOUCH_TOLERANCE):
    """Return the share of branch corridors touching at least one trunk."""
    tolerance, = finite_floats(tolerance)
    if tolerance < 0:
        raise ValueError("Corridor contact tolerance must be nonnegative")
    trunks = [corridor for corridor in corridors if corridor.get("type") == "trunk"]
    branches = [corridor for corridor in corridors if corridor.get("type") == "branch"]
    # Validate even a lone trunk before returning the no-branch null result.
    for corridor in trunks + branches:
        rectangle_values(corridor)
    if not branches:
        return None
    coherent = 0
    for branch in branches:
        branch_polygon = _to_polygon(branch).buffer(float(tolerance))
        if any(branch_polygon.intersects(_to_polygon(trunk)) for trunk in trunks):
            coherent += 1
    return coherent / len(branches)


def build_connectivity_graph(rooms, corridors, doors, min_offset=1.5):
    """
    Construye el grafo de conectividad de la estructura BSP.
    Nodos:
      - 'R:<id>' : Habitaciones
      - 'C:<id>' : Pasillos
    Devuelve: (grafo_defaultdict, m_funnel_count)
    """
    graph = defaultdict(set)
    room_ids = {int(r["id"]) for r in rooms if "id" in r}

    # Nodos iniciales
    for r in rooms:
        graph[f"R:{r['id']}"]
    for i, _ in enumerate(corridors):
        graph[f"C:{i}"]

    # 1. Conectividad Espacial (Habitaciones y Pasillos a travÃƒÂ©s de Puertas)
    # Usamos room_ids enriquecido espacialmente (contiene int para R y str para C)
    for d in doors:
        rids = d.get("room_ids", [])
        # Normalizar prefijos
        nodes = []
        for rid in rids:
            if isinstance(rid, int): nodes.append(f"R:{rid}")
            else: nodes.append(rid if rid.startswith("C:") else f"C:{rid}")

        # Conectar todos los nodos que comparten esta puerta
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                graph[nodes[i]].add(nodes[j])
                graph[nodes[j]].add(nodes[i])

    # 2. Conectividad entre habitaciones directas (Puertas compartidas)
    # Nota: El dedupe ya junta los room_ids, pero procesamos pos_rooms por seguridad
    # para casos de JSONs manuales o no procesados por el exporter.
    pos_rooms = defaultdict(set)
    for d in doors:
        rids = d.get("room_ids", [d.get("room_id")] if d.get("room_id") is not None else [])
        for rid in rids:
            if rid is not None:
                # Solo habitaciones (int); omitir corredores ("C:X") aquÃƒÂ­
                if isinstance(rid, int):
                    pos_rooms[(round(d["x"], 2), round(d["y"], 2))].add(rid)
                elif isinstance(rid, str) and not rid.startswith("C:"):
                    try:
                        pos_rooms[(round(d["x"], 2), round(d["y"], 2))].add(int(rid))
                    except ValueError:
                        pass

    for group in pos_rooms.values():
        lst = list(group)
        for i in range(len(lst)):
            for j in range(i+1, len(lst)):
                graph[f"R:{lst[i]}"].add(f"R:{lst[j]}")
                graph[f"R:{lst[j]}"].add(f"R:{lst[i]}")

    # 3. Conectividad entre pasillos cruzados usando GeometrÃƒÂ­a Computacional (Shapely)
    # Permite soportar pasillos angulados o no-Manhattan (HouseDiffusion)
    for i, c1 in enumerate(corridors):
        # Aplicamos una ligera dilataciÃƒÂ³n (buffer) para absorber errores de floating point
        p1 = _to_polygon(c1).buffer(0.02)
        for j, c2 in enumerate(corridors):
            if i >= j: continue
            p2 = _to_polygon(c2)
            if p1.intersects(p2):
                graph[f"C:{i}"].add(f"C:{j}")
                graph[f"C:{j}"].add(f"C:{i}")

    # 4. Chequeo de Fatal Funnel (Pares no ordenados i < j)
    # Marco 2021-2026: NTOA TROS 2023 + College of Policing APP 2024.
    # La deteccion geometrica del proyecto considera puertas en MUROS OPUESTOS
    # cuyos puntos de entrada (pos) estÃƒÂ¡n alineados dentro de min_offset.
    # Si las puertas estÃƒÂ¡n en muros paralelos pero no opuestos (mismo muro),
    # no crean lÃƒÂ­nea de fuego directa Ã¢â€ â€™ no es funnel.
    _OPPOSITE_WALLS = {
        ('top', 'bottom'), ('bottom', 'top'),
        ('left', 'right'),  ('right', 'left'),
    }
    funnel = 0
    for i in range(len(doors)):
        d1 = doors[i]
        for j in range(i + 1, len(doors)):
            d2 = doors[j]
            w1, w2 = d1.get('wall'), d2.get('wall')
            # Solo puertas en muros opuestos generan Fatal Funnel
            if (w1, w2) not in _OPPOSITE_WALLS:
                continue
            # Comparar posiciÃƒÂ³n DENTRO del muro (campo 'pos'), no coordenada absoluta
            p1 = d1.get('pos', d1.get('x') if d1.get('axis') == 'x' else d1.get('y'))
            p2 = d2.get('pos', d2.get('x') if d2.get('axis') == 'x' else d2.get('y'))
            if p1 is not None and p2 is not None:
                if abs(p1 - p2) < min_offset:
                    funnel += 1

    return graph, funnel


def calculate_metrics(rooms, corridors, doors, spec: LayoutSpec, stats=None):
    """
    Calcula las metricas base del radar CQB y metricas civiles para un plano generado.

    Args:
        rooms: Lista de habitaciones con {id, x, y, w, h, ...}
        corridors: Lista de corredores con {x, y, w, h, ...}
        doors: Lista de puertas con {room_id, wall, x, y, ...}
        spec: LayoutSpec con parÃƒÂ¡metros tÃƒÂ¡cticos/geomÃƒÂ©tricos
        stats: Dict opcional con estadÃƒÂ­sticas de reparaciÃƒÂ³n de TacticalGenerator
               {doors_normal, doors_forced, doors_emergency, ...}

    Returns:
        Dict con metricas base, diagnosticos auxiliares y metricas civiles.
    """
    if spec is None:
        from utils.layout_spec import LayoutSpec
        spec = LayoutSpec.from_config()

    evaluation_errors = []
    calculation_routes = {}

    map_size = spec.geometric.map_size
    min_offset = spec.geometric.min_offset
    # Usamos las ÃƒÂ¡reas vectoriales para preparar la compatibilidad con recintos no rectangulares
    room_area = sum(_to_polygon(r).area for r in rooms)
    corridor_area = sum(_to_polygon(c).area for c in corridors)
    net_area = room_area + corridor_area
    map_area = float(map_size) ** 2

    graph, m_funnel = build_connectivity_graph(rooms, corridors, doors, min_offset)

    room_nodes = [n for n in graph if n.startswith("R:")]
    corridor_nodes = [n for n in graph if n.startswith("C:")]

    # --- NUEVAS MÃƒâ€°TRICAS: SPACE SYNTAX & GRAFOS (networkx) ---
    import networkx as nx
    nx_graph = nx.Graph(graph)

    # Betweenness Centrality (m_between_max)
    # Valor mÃƒÂ¡ximo de centralidad. Cuanto mayor, mÃƒÂ¡s forzado es el cuello de botella tÃƒÂ¡ctico.
    if len(nx_graph.nodes) > 2:
        betweenness = nx.betweenness_centrality(nx_graph)
        m_between_max = max(betweenness.values())
    else:
        m_between_max = 0.0

    # Profundidad Media - Mean Depth / Integration (Space Syntax)
    # Se normaliza con el diametro del propio grafo para evitar una constante
    # externa de escala en el eje topologico.
    if nx_graph.number_of_nodes() > 1:
        if nx.is_connected(nx_graph):
            depth_graph = nx_graph
        else:
            largest_cc = max(nx.connected_components(nx_graph), key=len)
            depth_graph = nx_graph.subgraph(largest_cc)

        if depth_graph.number_of_nodes() > 1:
            m_mean_depth = nx.average_shortest_path_length(depth_graph)
            m_graph_diameter = nx.diameter(depth_graph)
        else:
            m_mean_depth = 0.0
            m_graph_diameter = 0.0
    else:
        m_mean_depth = 0.0
        m_graph_diameter = 0.0

    if m_graph_diameter > 1.0:
        m_norm_depth = max(0.0, min(1.0, (m_mean_depth - 1.0) / (m_graph_diameter - 1.0)))
    else:
        m_norm_depth = 0.0

    # Arquitectura Civil (ÃƒÂ¡reas y compacidad)
    e_useful_net = room_area / net_area if net_area > 0 else 0.0
    e_circulation_ratio = corridor_area / net_area if net_area > 0 else 0.0

    compactness = []
    areas = []
    for r in rooms:
        poly = _to_polygon(r)
        a = poly.area
        p = poly.length  # PerÃƒÂ­metro geomÃƒÂ©trico preciso para cualquier polÃƒÂ­gono
        areas.append(a)
        if p > 0:
            compactness.append((4 * math.pi * a) / (p * p))

    e_compactness = statistics.fmean(compactness) if compactness else 0.0
    mean_area = statistics.fmean(areas) if areas else 0.0
    area_stdev = statistics.pstdev(areas) if len(areas) > 1 else 0.0
    e_area_cv = area_stdev / mean_area if mean_area > 0 else 0.0

    # Distancia de acceso (puertas)
    doors_by_room = defaultdict(list)

    for d in doors:
        rids = d.get("room_ids")
        if not rids:
            rids = [d.get("room_id")]

        for rid in rids:
            if isinstance(rid, int):
                doors_by_room[rid].append(d)
            elif isinstance(rid, str) and not rid.startswith("C:"):
                try:
                    doors_by_room[int(rid)].append(d)
                except ValueError:
                    pass

    access_dist = []
    for r in rooms:
        rid = int(r.get("id", -1))
        cx = float(r["x"]) + float(r["w"]) / 2
        cy = float(r["y"]) + float(r["h"]) / 2
        candidates = doors_by_room.get(rid, [])
        if not candidates:
            access_dist.append(math.sqrt(float(r["w"])**2 + float(r["h"])**2) / 2)
            continue
        best = min(math.dist((cx, cy), (float(d["x"]), float(d["y"]))) for d in candidates)
        access_dist.append(best)

    e_door_access = statistics.fmean(access_dist) if access_dist else 0.0

    # --- NUEVAS MÃƒâ€°TRICAS CQB AVANZADAS ---

    # 1. Proxy longitudinal de visibilidad en pasillos.
    # Combina longitud efectiva y alcance visible; no estima riesgo humano real.
    l_ref = spec.tactical.l_ref
    # Longitud minima real de pasillo: corridor_width_branch (1.2 m).
    # Por debajo de ese valor el segmento es un vano, no un pasillo, risk = 0.
    # Por encima, funcion lineal continua hasta l_ref 1.0.
    # Marco 2021-2026: ATP 3-06/MCTP 12-10B 2022 + NTOA TROS 2023.
    # l_ref es una calibracion del proyecto, no una distancia normativa literal.
    #
    # NOTA: La longitud geometrica del corredor (c["w"] o c["h"]) puede ser igual a
    # MAP_SIZE para corredores trunk que cruzan todo el plano. Sin embargo, tacticamente
    # estos corredores estan interrumpidos por puertas, intersecciones y T-junctions a
    # intervalos regulares. La longitud tactica efectiva de una seccion sin interrupcion
    # se estima en  60% x MAP_SIZE, equivalente a ~2-3 sub-zonas en un edificio real.
    # Marco 2021-2026: doctrina urbana ATP 3-06/MCTP 12-10B 2022;
    # segmentacion tactica modelada como heuristica del proyecto.
    min_corr_len = spec.functional.corridor_width_branch
    max_effective_len = map_size * LOS_EFFECTIVE_LENGTH_MAP_FRACTION

    try:
        # Intentar usar ray casting real si estan disponibles los modulos
        vis_calc = VisibilityCalculator(rooms, corridors, doors, door_width=spec.geometric.door_width)
        los_calc = LosRiskCalculator(corridors, doors, vis_calc)
        use_raycast = True
        calculation_routes["m_los_risk"] = "length_and_raycast"
        calculation_routes["m_funnel_exposure"] = "aligned_doors_with_raycast"
    except Exception as exc:
        use_raycast = False
        evaluation_errors.append({
            "stage": "metrics",
            "name": "visibility_setup",
            "error_type": type(exc).__name__,
            "message": str(exc),
            "calculation_path": "metrics_core.VisibilityCalculator/LosRiskCalculator",
            "affected_metrics": ["m_los_risk", "m_funnel_exposure", "m_combat_exposure"],
        })
        calculation_routes["m_los_risk"] = "not_calculable"
        calculation_routes["m_funnel_exposure"] = "not_calculable"

    corridor_risks = []
    los_calculation_failed = not use_raycast
    for c in corridors:
        raw_len = max(float(c["w"]), float(c["h"]))
        length = min(raw_len, max_effective_len)  # Limitar a longitud tactica efectiva
        if length <= min_corr_len:
            risk = 0.0
        else:
            # Base: riesgo por longitud
            risk_by_length = corridor_length_proxy(length, min_corr_len, l_ref)

            # Si ray casting disponible, mejorar con analisis de visibilidad real
            if use_raycast:
                try:
                    # Ray casting detecta: max distancia visible sin obstaculos
                    los_risk_real = los_calc.los_risk_corridor(
                        c,
                        num_samples=LOS_RAYCAST_SAMPLES,
                        max_visible_range=l_ref,
                    )
                    # Combinar longitud efectiva con visibilidad geomÃƒÂ©trica real.
                    risk = weighted_pair(
                        risk_by_length,
                        los_risk_real,
                        LOS_LENGTH_WEIGHT,
                    )
                except Exception as exc:
                    los_calculation_failed = True
                    evaluation_errors.append({
                        "stage": "metrics",
                        "name": "m_los_risk",
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                        "calculation_path": "metrics_core.LosRiskCalculator.los_risk_corridor",
                        "affected_metrics": ["m_los_risk", "m_combat_exposure"],
                    })
                    calculation_routes["m_los_risk"] = "not_calculable"
                    risk = None
            else:
                risk = None

        if risk is not None:
            corridor_risks.append(risk)
    m_los_risk = (
        None
        if los_calculation_failed
        else (statistics.fmean(corridor_risks) if corridor_risks else 0.0)
    )

    # 2. Indice geometrico de elongacion del recinto.
    # FÃ³rmula: 1 - (lado_corto / lado_largo)  â†’  0 para cuadrado, ~1 para muy alargado.
    elongation_scores = []
    for r in rooms:
        r_w = float(r["w"])
        r_h = float(r["h"])
        elongation_scores.append(room_elongation_score(r_w, r_h))

    m_room_elongation = statistics.fmean(elongation_scores) if elongation_scores else 0.0

    # 3. Proxy geometrico de alineacion visible entre umbrales.
    # Mejora: Filtrar "funnels" que no tengan lÃƒÂ­nea de visiÃƒÂ³n real (false positives)
    # Un funnel solo es tÃƒÂ¡cticamente significativo si hay LoS bidireccional entre las dos puertas
    # Verificamos cada par de puertas que forma geometricamente un funnel y contamos
    # solo aquellos donde hay visibilidad real (no hay obstÃƒÂ¡culos intermedios)
    #
    # Marco: NTOA TROS 2023 + verificacion geometrica LoS del proyecto.
    # Mejora: Agregamos verificaciÃƒÂ³n LoS para eliminar false positives

    m_funnel_with_los = 0 if use_raycast else None
    funnel_calculation_failed = not use_raycast
    if use_raycast:
        try:
            _OPPOSITE_WALLS = {
                ('top', 'bottom'), ('bottom', 'top'),
                ('left', 'right'), ('right', 'left'),
            }
            for i in range(len(doors)):
                d1 = doors[i]
                for j in range(i + 1, len(doors)):
                    d2 = doors[j]
                    w1, w2 = d1.get('wall'), d2.get('wall')
                    # Solo puertas en muros opuestos pueden formar funnel
                    if (w1, w2) not in _OPPOSITE_WALLS:
                        continue
                    # Verificar si estan alineadas
                    p1 = d1.get('pos', d1.get('x') if d1.get('axis') == 'x' else d1.get('y'))
                    p2 = d2.get('pos', d2.get('x') if d2.get('axis') == 'x' else d2.get('y'))
                    if p1 is not None and p2 is not None:
                        if abs(p1 - p2) < spec.geometric.min_offset:
                            # Funnel geometrico - verificar LoS real
                            d1_pos = (float(d1.get('x', 0)), float(d1.get('y', 0)))
                            d2_pos = (float(d2.get('x', 0)), float(d2.get('y', 0)))
                            if vis_calc.has_line_of_sight(d1_pos, d2_pos, clearance=0.1):
                                m_funnel_with_los += 1
        except Exception as exc:
            funnel_calculation_failed = True
            m_funnel_with_los = None
            calculation_routes["m_funnel_exposure"] = "not_calculable"
            evaluation_errors.append({
                "stage": "metrics",
                "name": "m_funnel_exposure",
                "error_type": type(exc).__name__,
                "message": str(exc),
                "calculation_path": "metrics_core.VisibilityCalculator.has_line_of_sight",
                "affected_metrics": ["m_funnel_exposure", "m_combat_exposure"],
            })

    m_funnel_exposure = (
        None
        if funnel_calculation_failed
        else min(1.0, m_funnel_with_los / max(1, len(rooms)))
    )
    m_funnel_exposure_geom = min(1.0, m_funnel / max(1, len(rooms)))

    m_nested_ratio = sum(1 for r in rooms if r.get("nested")) / len(rooms) if rooms else 0.0

    # --- COMPLEJIDAD ESPACIAL (Strip Alignment Diversity) ---
    # Mide quÃƒÂ© tan "grid-like" es el layout detectando strips alineados.
    # En PP puro, todas las habitaciones de un strip comparten (y, h) Ã¢â€ â€™ baja diversidad.
    # En BSP/Grammar, cada corte crea (y, h) distintos Ã¢â€ â€™ alta diversidad.
    # Se evalÃƒÂºa en ambos ejes para capturar orientaciones horiz. y vert.
    # Marco 2021-2026: revisiones/aplicaciones recientes de Space Syntax
    # (Sailer et al. 2023; Mohamed & Yamu 2024; Xu et al. 2023).
    m_spatial_complexity = alignment_diversity(rooms, spec.geometric.grid_snap)

    # --- COHERENCIA DE CORREDORES (Corridor Coherence Index) ---
    # Mide quÃƒÂ© fracciÃƒÂ³n de branch corridors se conectan geomÃƒÂ©tricamente
    # a al menos un trunk corridor (T-junction o L-junction real).
    # Un branch aislado (gap entre 2 rooms sin conectar a un trunk) es
    # arquitectÃƒÂ³nicamente incoherente: parece una grieta, no un pasillo.
    # Marco 2021-2026: jerarquia espacial/circulacion interior en analisis
    # plan-level y VGA (Hasan et al. 2026) + layouts por grafos.
    # Rango: 0.0 (ningÃƒÂºn branch conecta) Ã¢â‚¬â€œ 1.0 (todos conectan a trunks).
    # Sin ramales el cociente no tiene denominador y se reporta como no evaluable.
    trunks = [c for c in corridors if c.get('type') == 'trunk']
    branches = [c for c in corridors if c.get('type') == 'branch']
    _tol = CORRIDOR_TOUCH_TOLERANCE

    def _corridors_touch(c1, c2):
        """True si dos corredores se tocan o solapan geomÃƒÂ©tricamente usando Shapely."""
        p1 = _to_polygon(c1).buffer(_tol)
        p2 = _to_polygon(c2)
        return p1.intersects(p2)

    if branches:
        coherent_branches = 0
        for b in branches:
            touches_trunk = any(_corridors_touch(b, t) for t in trunks)
            if touches_trunk:
                coherent_branches += 1
        e_corridor_coherence = coherent_branches / len(branches)
    else:
        e_corridor_coherence = None
        evaluation_errors.append({
            "stage": "metrics",
            "name": "e_branch_trunk_connection",
            "error_type": "MetricNotApplicable",
            "message": "No branch corridors are available for the denominator.",
            "calculation_path": "metrics_core.calculate_metrics",
            "affected_metrics": [
                "e_branch_trunk_connection",
                "e_corridor_coherence",
            ],
        })
        calculation_routes["e_branch_trunk_connection"] = "not_applicable_no_branches"

    # --- ÃƒÂNDICES COMPUESTOS (SIMPLIFICACIÃƒâ€œN) ---
    # 1. Indice geometrico compuesto; no mide exposicion humana observada.
    m_combat_exposure = (
        None
        if m_funnel_exposure is None or m_los_risk is None
        else (m_funnel_exposure + m_los_risk + m_room_elongation) / 3.0
    )
    calculation_routes["m_combat_exposure"] = (
        "not_calculable" if m_combat_exposure is None else "equal_weight_components"
    )

    # 2. Indice topologico compuesto propuesto.
    m_topological_complexity = weighted_pair(
        m_norm_depth,
        m_between_max,
        TOPOLOGICAL_DEPTH_WEIGHT,
    )

    # 2b. Choke Pressure: clearance + betweenness + redundancia topolÃƒÂ³gica.
    try:
        choke_analyzer = ChokePointAnalyzer(rooms, corridors, doors)
        choke_pressures = choke_analyzer.choke_pressure(
            safe_corridor_width=spec.functional.corridor_width_trunk
        )
        m_choke_pressure = min(1.0, statistics.fmean(choke_pressures.values())) if choke_pressures else 0.0
        m_choke_pressure_max = min(1.0, max(choke_pressures.values())) if choke_pressures else 0.0
        
        # Calcular chokes geomÃ©tricos para diagnÃ³stico
        geo_chokes = choke_analyzer.geometric_choke_points(
            clearance_threshold=spec.functional.corridor_width_branch / 2.0
        )
        geo_chokes_count = len(geo_chokes)
    except Exception as exc:
        m_choke_pressure = None
        m_choke_pressure_max = None
        geo_chokes_count = None
        evaluation_errors.append({
            "stage": "metrics",
            "name": "m_choke_pressure",
            "error_type": type(exc).__name__,
            "message": str(exc),
            "calculation_path": "metrics_core.ChokePointAnalyzer.choke_pressure",
            "affected_metrics": ["m_choke_pressure"],
        })
        calculation_routes["m_choke_pressure"] = "not_calculable"
    else:
        calculation_routes["m_choke_pressure"] = "betweenness_redundancy_clearance"

    # Cycle complexity: diagnostico auxiliar de rutas alternativas.
    # Conteo de ciclos fundamentales normalizado para diagnostico.
    if nx_graph.number_of_nodes() > 0:
        try:
            cycles = nx.cycle_basis(nx_graph)
            m_cycle_count = len(cycles)
        except Exception as exc:
            m_cycle_count = None
            evaluation_errors.append({
                "stage": "metrics",
                "name": "m_cycle_complexity",
                "error_type": type(exc).__name__,
                "message": str(exc),
                "calculation_path": "metrics_core.networkx.cycle_basis",
                "affected_metrics": ["m_cycle_complexity"],
            })
        m_cycle_complexity = (
            None
            if m_cycle_count is None
            else min(1.0, m_cycle_count / CYCLE_NORMALIZATION_REFERENCE)
        )
    else:
        m_cycle_count = 0
        m_cycle_complexity = 0.0

    # Repair Burden: diagnostico auxiliar de dependencia del postproceso.
    # Cuantifica quÃƒÂ© proporciÃƒÂ³n de puertas tuvieron que ser reparadas/forzadas
    # por TacticalGenerator. Describe dependencia correctiva del postproceso.
    if stats is None:
        # Missing statistics are unknown, not observed zero counts.
        stats = {}

    try:
        m_repair_burden = RepairBurden.compute_repair_burden(stats)
        m_rejection_ratio = RepairBurden.rejection_ratio(stats)
        # Adiciones deliberadas (loop/nested): informativas, no penalizan baja intervenciÃ³n.
        m_structural_additions = RepairBurden.structural_additions(stats) if stats else 0
        if m_repair_burden is None:
            evaluation_errors.append({
                "stage": "metrics",
                "name": "m_repair_burden",
                "error_type": "MetricNotApplicable",
                "message": "No normal, forced, or emergency doors are available.",
                "calculation_path": "metrics_core.RepairBurden.compute_repair_burden",
                "affected_metrics": ["m_repair_burden"],
            })
            calculation_routes["m_repair_burden"] = "not_applicable_zero_denominator"
        else:
            calculation_routes["m_repair_burden"] = (
                "forced_plus_emergency_over_normal_plus_repairs"
            )
    except Exception as exc:
        m_repair_burden = None
        m_rejection_ratio = None
        m_structural_additions = None
        evaluation_errors.append({
            "stage": "metrics",
            "name": "m_repair_burden",
            "error_type": type(exc).__name__,
            "message": str(exc),
            "calculation_path": "metrics_core.RepairBurden.compute_repair_burden",
            "affected_metrics": ["m_repair_burden"],
        })
        calculation_routes["m_repair_burden"] = "not_calculable"

    return {
        "m_longitudinal_visibility_proxy": m_los_risk,
        "m_geometric_exposure_index": m_combat_exposure,
        "m_topological_composite_index": m_topological_complexity,
        "m_alignment_diversity": m_spatial_complexity,
        "e_useful_area_ratio": e_useful_net,
        "e_branch_trunk_connection": e_corridor_coherence,
        "m_combat_exposure": m_combat_exposure,
        "m_topological_complexity": m_topological_complexity,
        "m_spatial_complexity": m_spatial_complexity,
        "m_cycle_complexity": m_cycle_complexity,
        "m_choke_pressure": m_choke_pressure,
        "m_repair_burden": m_repair_burden,
        "m_structural_additions": m_structural_additions,
        "e_space_ratio": e_useful_net,
        "e_corridor_coherence": e_corridor_coherence,
        "rooms": len(rooms),
        "corridors": len(corridors),
        "doors": len(doors),
        "_raw_funnel_exp": m_funnel_exposure,
        "_raw_funnel_exp_geom": m_funnel_exposure_geom,
        "_raw_funnel_count_geom": m_funnel,
        "_raw_funnel_count_los": m_funnel_with_los,
        "_raw_los_risk": m_los_risk,
        "_raw_elongation": m_room_elongation,
        "_raw_mean_depth": m_mean_depth,
        "_raw_norm_depth": m_norm_depth,
        "_raw_graph_diameter": m_graph_diameter,
        "_raw_between_max": m_between_max,
        "_raw_choke_pressure_max": m_choke_pressure_max,
        "_raw_geo_choke_count": geo_chokes_count,
        "_raw_cycle_count": m_cycle_count,
        "_raw_repair_burden": m_repair_burden,
        "_raw_rejection_ratio": m_rejection_ratio,
        "_raw_trunk_count": len(trunks),
        "_raw_branch_count": len(branches),
        "_evaluation_errors": evaluation_errors,
        "_calculation_routes": calculation_routes,
    }


