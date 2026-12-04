"""Adaptador obsoleto para el contrato compartido de evaluación 2.0."""

from __future__ import annotations

import warnings

from utils.evaluation_contract import evaluate_contract
from utils.layout_spec import LayoutSpec


def validate_structure(leaves, corridors, doors, rooms_data, spec: LayoutSpec = None):
    warnings.warn(
        "validate_structure/is_valid is deprecated; use evaluate_contract/valid_technical",
        DeprecationWarning,
        stacklevel=2,
    )
    spec = spec or LayoutSpec.from_config()
    report = evaluate_contract(
        rooms_data,
        corridors,
        doors,
        spec,
        generated=True,
    )
    structure_flags = report["structure"]["flags"]
    quality_flags = report["quality"]["flags"]
    return {
        "evaluation_contract_version": report["evaluation_contract_version"],
        "is_valid": report["valid_technical"],
        "valid_technical": report["valid_technical"],
        "valid_computational": report["valid_computational"],
        "meets_layout_profile": report["meets_layout_profile"],
        "metrics_evaluable": report["metrics_evaluable"],
        "quality_evaluable": report["quality_evaluable"],
        "meets_exploratory_quality_profile": report[
            "meets_exploratory_quality_profile"
        ],
        "meets_quality_profile": report["meets_quality_profile"],
        "evaluation_errors": report["evaluation_errors"],
        "beta": report["structure"]["diagnostics"]["beta"],
        "rules": {
            "C1_ClearOpening": report["meets_door_reference_0813"],
            "C2_Hierarchy": structure_flags["structure_trunk_requirement"]["value"],
            "C3_Program": bool(
                structure_flags["structure_dominant_requirement"]["value"]
                and structure_flags["structure_nested_requirement"]["value"]
            ),
            "C4_Modulation": structure_flags["structure_grid_aligned"]["value"],
            "C5_Egress": bool(
                structure_flags["structure_connected"]["value"]
                and structure_flags["structure_cycle_requirement"]["value"]
            ),
            "C7_Clearance": structure_flags["structure_door_clearance"]["value"],
            "C8_Playability": report["meets_quality_profile"],
        },
        "stats": {
            **report["structure"]["diagnostics"],
            "quality_flags": quality_flags,
        },
        "deprecated_aliases": report["deprecated_aliases"],
    }
