"""High-quality 2D rendering and stroke preparation utilities.

Render editable documents at higher internal resolution before Lanczos
downsampling. This improves vector edges, curves, brush tips and small details
without changing the document or requiring a GPU.
"""
from __future__ import annotations
from math import isfinite
from typing import Sequence
from PIL import Image
from .canvas import DrawingCanvas
from .document import DrawingDocument


def smooth_stroke_points(points: Sequence[Sequence[float]],
                         samples_per_segment: int = 8,
                         tension: float = 0.65) -> list[tuple[float, float, float]]:
    """Smooth (x, y[, pressure]) samples with a pressure-preserving Catmull-Rom curve."""
    if samples_per_segment < 1:
        raise ValueError("samples_per_segment must be positive")
    if not isfinite(tension) or not 0.0 <= tension <= 1.0:
        raise ValueError("tension must be between 0 and 1")
    source = []
    for point in points:
        if len(point) not in (2, 3):
            raise ValueError("stroke points require x, y and optional pressure")
        x, y = float(point[0]), float(point[1])
        pressure = float(point[2]) if len(point) == 3 else 1.0
        if not all(isfinite(v) for v in (x, y, pressure)):
            raise ValueError("stroke coordinates and pressure must be finite")
        source.append((x, y, max(0.0, min(1.0, pressure))))
    if not source:
        return []
    if len(source) == 1 or tension == 0.0:
        return list(source)
    result = [source[0]]
    for index in range(len(source) - 1):
        p0, p1 = source[max(0, index - 1)], source[index]
        p2, p3 = source[index + 1], source[min(len(source) - 1, index + 2)]
        for step in range(1, samples_per_segment + 1):
            t = step / samples_per_segment
            t2, t3 = t*t, t*t*t
            values = []
            for axis in range(2):
                linear = p1[axis] + (p2[axis] - p1[axis]) * t
                curve = 0.5 * (
                    2*p1[axis] + (-p0[axis] + p2[axis])*t
                    + (2*p0[axis] - 5*p1[axis] + 4*p2[axis] - p3[axis])*t2
                    + (-p0[axis] + 3*p1[axis] - 3*p2[axis] + p3[axis])*t3
                )
                values.append(linear*(1.0-tension) + curve*tension)
            pressure = p1[2] + (p2[2] - p1[2]) * t
            result.append((values[0], values[1], pressure))
    result[-1] = source[-1]
    return result


def render_document(document: DrawingDocument, raster_layers=(), scale: int = 3,
                    output_size: tuple[int, int] | None = None,
                    background: tuple[int, int, int, int] = (0, 0, 0, 0)) -> Image.Image:
    """Supersample a drawing, then downsample to output_size (native size by default)."""
    if not isinstance(scale, int) or scale < 1 or scale > 8:
        raise ValueError("render scale must be an integer between 1 and 8")
    size = output_size or (document.width, document.height)
    if len(size) != 2 or any(not isinstance(v, int) or v < 1 for v in size):
        raise ValueError("output_size must contain two positive integers")
    if len(background) != 4 or any(not isinstance(v, int) or not 0 <= v <= 255 for v in background):
        raise ValueError("background must be an RGBA byte tuple")
    document.validate()
    high = DrawingCanvas(document, scale=scale, raster_layers=raster_layers).render(background)
    target = (size[0] * scale, size[1] * scale)
    if high.size != target:
        high = high.resize(target, Image.Resampling.LANCZOS)
    if scale > 1:
        high = high.resize(size, Image.Resampling.LANCZOS)
    return high


def image_quality_metrics(image: Image.Image) -> dict:
    """Return deterministic, dependency-free diagnostics for a rendered frame."""
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    histogram = alpha.histogram()
    opaque, transparent = histogram[255], histogram[0]
    bbox = alpha.getbbox()
    total = rgba.width * rgba.height
    return {
        "width": rgba.width, "height": rgba.height, "mode": "RGBA",
        "alpha_bounds": list(bbox) if bbox else None,
        "opaque_pixels": opaque, "transparent_pixels": transparent,
        "partial_alpha_pixels": total - opaque - transparent,
        "alpha_coverage": round((total - transparent) / total, 6),
    }
