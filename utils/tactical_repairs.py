"""EstadÃ­sticas de reparaciones aplicadas por TacticalGenerator.

Cuantifica cuÃ¡nto tuvo que reparar/ajustar TacticalGenerator el layout para 
hacerlo navegable y funcionalmente correcto.
"""

import math
from collections.abc import Mapping
from typing import Dict, Optional

REPAIR_DIAGNOSTIC_IMPLEMENTATION_REVISION = "2026-10-28-required-finite-counters-r1"


def _finite_counter(stats: Dict, name: str) -> float:
    """Return a finite counter value or reject an undefined count."""
    value = stats.get(name, 0)
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite numeric counter") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be a finite numeric counter")
    return numeric


def _required_finite_counter(stats: Dict, name: str) -> float:
    """Keep an absent observation distinct from an observed numeric zero."""
    if not isinstance(stats, Mapping) or name not in stats:
        raise ValueError(f"{name} must be present and contain a finite numeric counter")
    return _finite_counter(stats, name)


class RepairBurden:
    """MÃ©tricas de carga de reparaciÃ³n en generaciÃ³n tÃ¡ctica."""
    
    @staticmethod
    def compute_repair_burden(stats: Dict) -> Optional[float]:
        """Calcula m_repair_burden como diagnostico auxiliar.

        Solo cuentan las puertas que compensan una falla de la colocaciÃ³n normal:
        - doors_forced     : respaldo genÃ©rico cuando la colocaciÃ³n normal no conectÃ³.
        - doors_emergency  : rescate de una regiÃ³n que quedÃ³ sin ninguna puerta.

        NO cuentan las adiciones deliberadas, porque no son defectos de la
        geometrÃ­a cruda sino consecuencia de features de generaciÃ³n activas:
        - doors_loop_guarantee : ciclo tÃ¡ctico aÃ±adido a propÃ³sito (un Ã¡rbol BSP
          siempre lo dispararÃ­a; ver structural_additions).
        - doors_nested_forced  : puerta obligatoria de una habitaciÃ³n anidada que
          el propio generador decidiÃ³ crear.
        Esas se reportan aparte en :meth:`structural_additions`.

        Valores:
        - 0.0: todas las puertas contabilizables fueron normales.
        - 0.5: la mitad de las puertas contabilizables fueron reparaciones.
        - 1.0: todas las puertas contabilizables fueron reparaciones.
        - None: no existen puertas contabilizables en el denominador.

        Args:
            stats: Dict con contadores de puertas (doors_normal, doors_forced, etc)

        Returns:
            ProporciÃ³n de reparaciÃ³n [0.0, 1.0]
        """
        normal = _required_finite_counter(stats, 'doors_normal')
        forced = _required_finite_counter(stats, 'doors_forced')
        emergency = _required_finite_counter(stats, 'doors_emergency')
        total_repairs = forced + emergency

        # Denominador consistente con N_cont = N_normal + N_rep: las adiciones
        # deliberadas (loop/nested) quedan fuera del computo de repair burden.
        total_doors = normal + total_repairs
        if not math.isfinite(total_repairs) or not math.isfinite(total_doors):
            raise ValueError("repair counter totals must remain finite")

        if total_doors == 0:
            return None

        return total_repairs / total_doors

    @staticmethod
    def structural_additions(stats: Dict) -> int:
        """Puertas aÃ±adidas por features deliberadas, NO por reparaciÃ³n.

        Son consecuencia de decisiones de diseÃ±o/generaciÃ³n (no de geometrÃ­a
        cruda defectuosa), por lo que se reportan como informacion contextual:
        - doors_loop_guarantee : ciclo tÃ¡ctico aÃ±adido cuando el grafo era un Ã¡rbol.
        - doors_nested_forced  : conexiÃ³n obligatoria de una habitaciÃ³n anidada.
        """
        return (
            stats.get('doors_loop_guarantee', 0) +
            stats.get('doors_nested_forced', 0)
        )
    
    @staticmethod
    def rejection_ratio(stats: Dict) -> Optional[float]:
        """Calcula proporciÃ³n de intentos fallidos respecto a intentos totales.
        
        Valores:
        - 0.0: NingÃºn intento fallido (muy bueno)
        - 0.5: 50% de intentos fallaron (regular)
        - 1.0: Todos los intentos fallaron (imposible generar)
        
        Args:
            stats: Dict con contadores de rechazos y intentos
        
        Returns:
            ProporciÃ³n de rechazo [0.0, 1.0]
        """
        failed = sum(
            _finite_counter(stats, name)
            for name in (
                'failed_door_attempts',
                'rejected_fatal_funnel',
                'rejected_nested_obstruction',
                'rejected_wall_clearance',
            )
        )
        
        successful = sum(
            _finite_counter(stats, name)
            for name in (
                'doors_normal',
                'doors_forced',
                'doors_emergency',
                'doors_loop_guarantee',
                'doors_nested_forced',
            )
        )
        
        total = failed + successful
        
        if total == 0:
            return None
        
        return failed / total
    
    @staticmethod
    def repair_report(stats: Dict, algo_name: str = "Unknown") -> str:
        """Genera reporte legible de reparaciones.
        
        Args:
            stats: Dict con contadores de puertas y rechazos
            algo_name: Nombre del algoritmo para el reporte
        
        Returns:
            String con reporte formateado
        """
        burden = RepairBurden.compute_repair_burden(stats)
        rejection = RepairBurden.rejection_ratio(stats)
        
        total_normal = stats.get('doors_normal', 0)
        total_forced = stats.get('doors_forced', 0)
        total_emergency = stats.get('doors_emergency', 0)
        total_loop = stats.get('doors_loop_guarantee', 0)
        total_nested = stats.get('doors_nested_forced', 0)
        
        total_doors = total_normal + total_forced + total_emergency + total_loop + total_nested
        
        burden_text = "N/A" if burden is None else f"{burden:.4f}  ({100*burden:5.1f}%)"
        rejection_text = "N/A" if rejection is None else f"{rejection:.4f}  ({100*rejection:5.1f}%)"

        report = f"""
{'='*60}
REPAIR BURDEN REPORT â€” {algo_name}
{'='*60}

DOOR PLACEMENT STATISTICS
â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  Normal doors:               {total_normal:4d}  ({100*total_normal/total_doors if total_doors else 0:5.1f}%)
  -- Genuine repairs (repair burden diagnostic) --
  Forced doors:              {total_forced:4d}  ({100*total_forced/total_doors if total_doors else 0:5.1f}%)
  Emergency doors:           {total_emergency:4d}  ({100*total_emergency/total_doors if total_doors else 0:5.1f}%)
  -- Deliberate additions (informative, do NOT penalize) --
  Loop guarantee doors:      {total_loop:4d}  ({100*total_loop/total_doors if total_doors else 0:5.1f}%)
  Nested forced doors:       {total_nested:4d}  ({100*total_nested/total_doors if total_doors else 0:5.1f}%)
  â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  TOTAL DOORS:               {total_doors:4d}

REJECTION STATISTICS
â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  Failed attempts:           {stats.get('failed_door_attempts', 0):4d}
  Rejected (funnel cap):     {stats.get('rejected_fatal_funnel', 0):4d}
  Rejected (nested obstruct):{stats.get('rejected_nested_obstruction', 0):4d}
  Rejected (wall clearance): {stats.get('rejected_wall_clearance', 0):4d}

METRICS
â”€â”€â”€â”€â”€â”€â”€
  m_repair_burden:           {burden_text}
  Rejection Ratio:           {rejection_text}

INTERPRETATION
â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  Higher values indicate a larger share of corrective doors.
  No universal quality categories are assigned by this diagnostic.
{'='*60}
"""
        return report

