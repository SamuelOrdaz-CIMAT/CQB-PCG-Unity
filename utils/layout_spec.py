from dataclasses import dataclass, field
from typing import List, Optional, Tuple

@dataclass
class GeometricLimits:
    map_size: float = 25.0
    grid_snap: float = 0.10
    wall_thickness: float = 0.15
    door_width: float = 0.90
    min_offset: float = 1.5
    min_room_size: float = 4.0
    max_room_size: float = 10.0  # Optimized for CQB training: partition_pack robustness at scale 80m
    max_aspect_ratio: float = 1.5
    min_nested_size: float = 1.6

@dataclass
class FunctionalRequirements:
    dominant_rooms_target: int = 1
    normal_rooms_target: int = 12
    nested_rooms_target: int = 2
    min_room_area_small: float = 7.5
    min_room_area_dominant: float = 20.0
    corridor_width_trunk: float = 2.2  # Optimized for CQB training: partition_pack robustness at scale 80m
    corridor_width_branch: float = 1.2
    nested_room_prob: float = 0.12
    corridor_second_door_prob: float = 0.92

@dataclass
class TacticalConstraints:
    min_choke_ratio: float = 0.05
    max_choke_ratio: float = 0.30
    loop_guarantee: bool = True
    l_ref: float = 15.0          # Calibrado para MAP_SIZE=25m (era 15.0 para MAP=50m)
    max_funnel_exp: float = 0.60
    max_los_risk: float = 0.85   # Calibrado para MAP_SIZE=25m (era 0.70 para MAP=50m)
    max_room_elongation: float = 0.65
    min_spatial_complexity: float = 0.10
    min_corridor_coherence: float = 0.50
    max_circulation: float = 0.35  # Calibrado para MAP_SIZE=25m (era 0.30 para MAP=50m)

@dataclass
class LayoutSpec:
    """
    Objeto central que define los requerimientos y restricciones para la generación de un mapa.
    Sustituye la dependencia de configuraciones estáticas globales.
    """
    geometric: GeometricLimits = field(default_factory=GeometricLimits)
    functional: FunctionalRequirements = field(default_factory=FunctionalRequirements)
    tactical: TacticalConstraints = field(default_factory=TacticalConstraints)
    seed: Optional[int] = None

    @classmethod
    def from_config(cls):
        """Crea un LayoutSpec a partir de los valores actuales en config.py (Legacy)"""
        import config
        return cls(
            geometric=GeometricLimits(
                map_size=getattr(config, 'MAP_SIZE', 25.0),
                grid_snap=getattr(config, 'GRID_SNAP', 0.10),
                wall_thickness=getattr(config, 'WALL_THICKNESS', 0.15),
                door_width=getattr(config, 'DOOR_WIDTH', 0.90),
                min_offset=getattr(config, 'MIN_OFFSET', 1.5),
                min_room_size=getattr(config, 'MIN_ROOM_SIZE', 4.0),
                max_room_size=getattr(config, 'MAX_ROOM_SIZE', 8.0),
                max_aspect_ratio=getattr(config, 'MAX_ASPECT_RATIO', 1.5),
                min_nested_size=getattr(config, 'MIN_NESTED_SIZE', 1.6)
            ),
            functional=FunctionalRequirements(
                dominant_rooms_target=getattr(config, 'DOMINANT_ROOMS_TARGET', 1),
                normal_rooms_target=getattr(config, 'NORMAL_ROOMS_TARGET', 12),
                nested_rooms_target=getattr(config, 'NESTED_ROOMS_TARGET', 2),
                min_room_area_small=getattr(config, 'MIN_ROOM_AREA_SMALL', 7.5),
                min_room_area_dominant=getattr(config, 'MIN_ROOM_AREA_DOMINANT', 20.0),
                corridor_width_trunk=getattr(config, 'CORRIDOR_WIDTH_TRUNK', 1.8),
                corridor_width_branch=getattr(config, 'CORRIDOR_WIDTH_BRANCH', 1.2),
                nested_room_prob=getattr(config, 'NESTED_ROOM_PROB', 0.12),
                corridor_second_door_prob=getattr(config, 'CORRIDOR_SECOND_DOOR_PROB', 0.92)
            ),
            tactical=TacticalConstraints(
                min_choke_ratio=getattr(config, 'MIN_CHOKE_RATIO', 0.05),
                max_choke_ratio=getattr(config, 'MAX_CHOKE_RATIO', 0.30),
                loop_guarantee=getattr(config, 'LOOP_GUARANTEE', True),
                l_ref=getattr(config, 'L_REF', 15.0),
                max_funnel_exp=getattr(config, 'MAX_FUNNEL_EXP', 0.60),
                max_los_risk=getattr(config, 'MAX_LOS_RISK', 0.70),
                max_room_elongation=getattr(config, 'MAX_ROOM_ELONGATION', 0.65),
                min_spatial_complexity=getattr(config, 'MIN_SPATIAL_COMPLEXITY', 0.10),
                min_corridor_coherence=getattr(config, 'MIN_CORRIDOR_COHERENCE', 0.50),
                max_circulation=getattr(config, 'MAX_CIRCULATION', 0.30)
            ),
            seed=getattr(config, 'SEED', None)
        )

    def to_dict(self):
        return {
            "seed": self.seed,
            "geometric": {
                "map_size": self.geometric.map_size,
                "grid_snap": self.geometric.grid_snap,
                "wall_thickness": self.geometric.wall_thickness,
                "door_width": self.geometric.door_width,
                "min_offset": self.geometric.min_offset,
                "min_room_size": self.geometric.min_room_size,
                "max_room_size": self.geometric.max_room_size,
                "max_aspect_ratio": self.geometric.max_aspect_ratio,
                "min_nested_size": self.geometric.min_nested_size,
            },
            "functional": {
                "dominant_rooms_target": self.functional.dominant_rooms_target,
                "normal_rooms_target": self.functional.normal_rooms_target,
                "nested_rooms_target": self.functional.nested_rooms_target,
                "min_room_area_small": self.functional.min_room_area_small,
                "min_room_area_dominant": self.functional.min_room_area_dominant,
                "corridor_width_trunk": self.functional.corridor_width_trunk,
                "corridor_width_branch": self.functional.corridor_width_branch,
                "nested_room_prob": self.functional.nested_room_prob,
                "corridor_second_door_prob": self.functional.corridor_second_door_prob,
            },
            "tactical": {
                "min_choke_ratio": self.tactical.min_choke_ratio,
                "max_choke_ratio": self.tactical.max_choke_ratio,
                "loop_guarantee": self.tactical.loop_guarantee,
                "l_ref": self.tactical.l_ref,
                "max_funnel_exp": self.tactical.max_funnel_exp,
                "max_los_risk": self.tactical.max_los_risk,
                "max_room_elongation": self.tactical.max_room_elongation,
                "min_spatial_complexity": self.tactical.min_spatial_complexity,
                "min_corridor_coherence": self.tactical.min_corridor_coherence,
                "max_circulation": self.tactical.max_circulation,
            },
        }
