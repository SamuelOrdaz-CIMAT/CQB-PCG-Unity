"""
Paquete generators — Tres paradigmas de generación de planos CQB.

  generators.bsp            Binary Space Partitioning (top-down recursivo)
  generators.partition_pack Partition-Pack (bottom-up por strips)
  generators.shape_grammar  Shape Grammar (reglas de producción iterativas)

Los tres exponen la misma interfaz de salida:
    (leaves, corridors, adjacent_pairs)
que alimenta a TacticalGenerator → exporter → utils.validator.validate_structure.
"""
