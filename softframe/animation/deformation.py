"""CPU organic-spine deformation for tails, hair, cloth strips and creatures.

The implementation uses arc-length resampling so control-point spacing does not
cause bunching. It is deterministic and emits ordinary 2D geometry for Pillow
or other CPU rasterizers; it does not require a shader or GPU.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import hypot, isfinite
from typing import Sequence

from ..geometry import Vec2, catmull_rom


@dataclass(frozen=True)
class SpineSection:
    center: Vec2
    tangent: Vec2
    normal: Vec2
    radius: float
    distance: float
    angle: float


def _validate_points(points: Sequence[Vec2]) -> None:
    if len(points) < 2:
        raise ValueError("an organic spine requires at least two control points")
    if any(not (isfinite(p.x) and isfinite(p.y)) for p in points):
        raise ValueError("spine points must be finite")


def sample_spine(
    control_points: Sequence[Vec2],
    section_count: int = 48,
    radii: Sequence[float] | None = None,
    samples_per_segment: int = 16,
) -> list[SpineSection]:
    """Sample a smooth spine at approximately equal distances.

    Radii are interpreted as values at the control points and interpolated
    across the curve. A single radius value is also accepted for a constant
    width. End sections use one-sided tangents to avoid zero-length normals.
    """
    _validate_points(control_points)
    if section_count < 2 or samples_per_segment < 2:
        raise ValueError("section_count and samples_per_segment must be >= 2")
    if radii is None:
        radius_values = [1.0] * len(control_points)
    elif len(radii) == 1:
        radius_values = [float(radii[0])] * len(control_points)
    elif len(radii) == len(control_points):
        radius_values = [float(v) for v in radii]
    else:
        raise ValueError("radii must contain one value or match control points")
    if any(not isfinite(v) or v < 0 for v in radius_values):
        raise ValueError("radii must be finite and non-negative")

    dense = catmull_rom(list(control_points), samples_per_segment)
    lengths = [0.0]
    for a, b in zip(dense, dense[1:]):
        lengths.append(lengths[-1] + hypot(b.x - a.x, b.y - a.y))
    total = lengths[-1]
    if total <= 1e-9:
        raise ValueError("spine control points must not all coincide")

    # Build a dense radius curve using control-point parameter positions.
    radius_curve = []
    for i in range(len(dense)):
        u = i / max(1, len(dense) - 1) * (len(radius_values) - 1)
        j = min(len(radius_values) - 2, int(u))
        f = u - j if len(radius_values) > 1 else 0.0
        radius_curve.append(radius_values[j] * (1.0 - f) + radius_values[min(j + 1, len(radius_values) - 1)] * f)

    sections: list[SpineSection] = []
    cursor = 0
    for index in range(section_count):
        distance = total * index / (section_count - 1)
        while cursor < len(lengths) - 2 and lengths[cursor + 1] < distance:
            cursor += 1
        span = lengths[cursor + 1] - lengths[cursor]
        fraction = 0.0 if span <= 1e-12 else (distance - lengths[cursor]) / span
        center = dense[cursor].lerp(dense[cursor + 1], fraction)
        if index == 0:
            center = control_points[0]
        elif index == section_count - 1:
            center = control_points[-1]
        radius = radius_curve[cursor] * (1.0 - fraction) + radius_curve[cursor + 1] * fraction
        before = dense[max(0, cursor - 1)]
        after = dense[min(len(dense) - 1, cursor + 2)]
        if index == 0:
            before, after = dense[0], dense[1]
        elif index == section_count - 1:
            before, after = dense[-2], dense[-1]
        tx, ty = after.x - before.x, after.y - before.y
        magnitude = hypot(tx, ty)
        if magnitude <= 1e-12:
            raise ValueError("spine contains a degenerate tangent")
        tx, ty = tx / magnitude, ty / magnitude
        normal = Vec2(-ty, tx)
        from math import atan2
        sections.append(SpineSection(center, Vec2(tx, ty), normal, radius, distance, atan2(ty, tx)))
    return sections


def deform_ribbon(sections: Sequence[SpineSection]) -> list[tuple[Vec2, Vec2]]:
    """Return left/right edge points for a variable-width organic ribbon."""
    if len(sections) < 2:
        raise ValueError("at least two spine sections are required")
    edges = []
    for section in sections:
        offset = section.normal * section.radius
        edges.append((section.center + offset, section.center - offset))
    return edges


def ribbon_polygon(sections: Sequence[SpineSection]) -> list[Vec2]:
    """Return a closed polygon outline suitable for a CPU drawing backend."""
    edges = deform_ribbon(sections)
    return [left for left, _ in edges] + [right for _, right in reversed(edges)]
