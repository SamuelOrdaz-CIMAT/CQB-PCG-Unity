"""Análisis topológico del grafo de conectividad táctica.

Calcula métricas de ciclos, conectividad y complejidad usando teoría de grafos.
Ciclomatic complexity β = E - V + K determina cuántos ciclos independientes existen.
"""

from typing import List, Dict, Tuple, Set
import networkx as nx


class TopologicalAnalyzer:
    """Analiza topología de conectividad del layout.
    
    Attributes:
        graph: Grafo networkx (rooms/corridors como nodos, doors como aristas)
        rooms: Lista de habitaciones
        corridors: Lista de corredores
    """
    
    def __init__(self, graph: nx.Graph, rooms: List[Dict], corridors: List[Dict]):
        self.graph = graph
        self.rooms = rooms
        self.corridors = corridors
    
    def cyclomatic_complexity(self) -> Tuple[int, int, int]:
        """Calcula complejidad ciclomática β = E - V + K.
        
        Donde:
        - E = número de aristas (doors)
        - V = número de nodos (rooms + corridors)
        - K = número de componentes conexas
        
        Un layout con β=0 es un árbol (sin ciclos).
        Un layout con β>0 tiene ciclos independientes.
        
        Returns:
            (beta, num_edges, num_vertices)
        """
        E = self.graph.number_of_edges()
        V = self.graph.number_of_nodes()
        K = nx.number_connected_components(self.graph)
        
        beta = E - V + K
        return beta, E, V
    
    def fundamental_cycles(self) -> List[List[str]]:
        """Encuentra todos los ciclos fundamentales en el grafo.
        
        Usa la base de ciclos fundamental (cada ciclo es combinación de ciclos básicos).
        
        Returns:
            Lista de ciclos, cada uno es lista de nodos
        """
        try:
            cycles = nx.basis.cycle_basis(self.graph)
            return cycles
        except:
            return []
    
    def is_connected(self) -> bool:
        """Verifica si el layout es fuertemente conexo (un componente).
        
        Returns:
            True si el layout es conexo, False si hay islas desconectadas
        """
        return nx.is_connected(self.graph)
    
    def connectivity_components(self) -> List[Set[str]]:
        """Retorna los componentes conexos del grafo.
        
        Si hay múltiples componentes, hay habitaciones que no se pueden alcanzar
        desde otras (layout inválido).
        
        Returns:
            Lista de conjuntos de nodos (cada conjunto es un componente)
        """
        return list(nx.connected_components(self.graph))
    
    def cycle_quality(self) -> Dict[str, float]:
        """Mide la calidad de los ciclos del layout.
        
        Ciclos "buenos" son aquellos que:
        - No incluyen nodos de alto grado (no son solo bypass trivial)
        - Tienen longitud moderada (no muy largos, no muy cortos)
        - Proporcionan alternativas reales de ruta
        
        Returns:
            Dict con métricas de calidad de ciclos
        """
        beta, E, V = self.cyclomatic_complexity()
        
        if beta <= 0:
            return {
                'num_cycles': 0,
                'avg_cycle_length': 0.0,
                'cycle_quality_score': 0.0,
                'redundancy': 0.0
            }
        
        cycles = self.fundamental_cycles()
        
        # Analizar cada ciclo
        cycle_lengths = []
        quality_sum = 0.0
        
        for cycle in cycles:
            cycle_len = len(cycle)
            cycle_lengths.append(cycle_len)
            
            # Penalizar ciclos muy cortos (< 3 nodos) y muy largos (> V/2)
            ideal_len = 4
            quality = 1.0 - abs(cycle_len - ideal_len) / V
            quality = max(0.0, quality)
            quality_sum += quality
        
        avg_cycle_len = sum(cycle_lengths) / len(cycles) if cycles else 0.0
        avg_quality = quality_sum / len(cycles) if cycles else 0.0
        redundancy = min(1.0, beta / V)  # normalizar
        
        return {
            'num_cycles': len(cycles),
            'avg_cycle_length': avg_cycle_len,
            'cycle_quality_score': avg_quality,
            'redundancy': redundancy
        }
    
    def shortest_path_lengths(self) -> Dict[Tuple[str, str], int]:
        """Calcula longitud de camino más corto entre todos los pares.
        
        Retorna un diccionario con distancias (en términos de aristas/puertas).
        
        Returns:
            Dict {(nodo_a, nodo_b): longitud_camino}
        """
        path_lengths = {}
        
        try:
            for source in self.graph.nodes():
                lengths = nx.single_source_shortest_path_length(self.graph, source)
                for target, length in lengths.items():
                    if source < target:  # evitar duplicados
                        path_lengths[(source, target)] = length
        except:
            pass
        
        return path_lengths
    
    def diameter(self) -> int:
        """Calcula el diámetro del grafo (máxima distancia mínima).
        
        Es la peor distancia que hay que recorrer para ir de un nodo a otro.
        
        Returns:
            Diámetro en aristas, o -1 si desconexo
        """
        if not nx.is_connected(self.graph):
            return -1
        
        try:
            return nx.diameter(self.graph)
        except:
            return -1
    
    def topology_report(self) -> str:
        """Genera reporte de topología del layout.
        
        Returns:
            String con reporte formateado
        """
        beta, E, V = self.cyclomatic_complexity()
        connected = self.is_connected()
        diameter = self.diameter()
        cycle_quality = self.cycle_quality()
        
        report = f"""
TOPOLOGICAL ANALYSIS
{'─'*50}
Graph Structure:
  Nodes (Rooms + Corridors): {V}
  Edges (Doors):             {E}
  Connected Components:      {nx.number_connected_components(self.graph)}
  
Complexity:
  Cyclomatic Complexity β:   {beta}
  Interpretation:            {'Tree (no cycles)' if beta == 0 else f'{beta} independent cycle(s)'}
  
Connectivity:
  Is Connected:              {connected}
  Graph Diameter:            {diameter if diameter >= 0 else 'Disconnected'}
  
Cycles:
  Number of Cycles:          {cycle_quality['num_cycles']}
  Average Cycle Length:      {cycle_quality['avg_cycle_length']:.2f} nodes
  Cycle Quality Score:       {cycle_quality['cycle_quality_score']:.4f}
  Redundancy Index:          {cycle_quality['redundancy']:.4f}
{'─'*50}
"""
        return report
