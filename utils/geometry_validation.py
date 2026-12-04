"""Finite-input policy for the later geometry development revision."""
import math

GEOMETRY_IMPLEMENTATION_REVISION = "2026-11-08-finite-collinear-voronoi-r2"


def finite_floats(*values):
    """Convert numeric inputs, rejecting undefined geometry before calculation."""
    try:
        numbers = tuple(float(value) for value in values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Geometry inputs must contain finite numbers") from exc
    if not all(math.isfinite(value) for value in numbers):
        raise ValueError("Geometry inputs must contain finite numbers")
    return numbers


def rectangle_values(rect):
    """Preserve coordinate aliases and reject non-finite/negative side lengths."""
    x, y, width, height = finite_floats(
        rect.get("x", rect.get("left", 0)),
        rect.get("y", rect.get("top", 0)),
        rect["w"], rect["h"],
    )
    if width < 0 or height < 0:
        raise ValueError("Rectangle side lengths must be nonnegative")
    # Finite coordinates can still overflow when adding a side length.
    finite_floats(x + width, y + height)
    return x, y, width, height
