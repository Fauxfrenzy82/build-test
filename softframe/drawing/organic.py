"""Organic tapered vector forms for anime hair, cloth folds and fine line art."""
from __future__ import annotations
from math import hypot, isfinite
from typing import Sequence
from ..geometry import Vec2
from .paths import Path
from .quality import smooth_stroke_points


def tapered_ribbon_path(points: Sequence[Vec2], width_start: float, width_end: float,
                        fill: tuple[int,int,int,int],
                        stroke: tuple[int,int,int,int] | None = None,
                        stroke_width: float = 0.6, tension: float = 0.65,
                        samples_per_segment: int = 8) -> Path:
    """Build a smooth tapered ribbon suitable for hair locks and cloth folds."""
    if len(points) < 2:
        raise ValueError("organic ribbons require at least two points")
    if any(not isfinite(v) or v <= 0 for v in (width_start,width_end)):
        raise ValueError("ribbon widths must be finite and positive")
    if stroke_width < 0 or not isfinite(stroke_width):
        raise ValueError("stroke width must be finite and non-negative")
    sampled=smooth_stroke_points([(p.x,p.y,1.0) for p in points],
                                 samples_per_segment=samples_per_segment,tension=tension)
    center=[Vec2(x,y) for x,y,_ in sampled]
    left=[]; right=[]
    for i,p in enumerate(center):
        before=center[max(0,i-1)]; after=center[min(len(center)-1,i+1)]
        dx,dy=after.x-before.x,after.y-before.y
        length=hypot(dx,dy)
        if length<1e-9:
            nx,ny=0.0,1.0
        else:
            nx,ny=-dy/length,dx/length
        t=i/max(1,len(center)-1)
        width=width_start+(width_end-width_start)*t
        left.append(Vec2(p.x+nx*width/2,p.y+ny*width/2))
        right.append(Vec2(p.x-nx*width/2,p.y-ny*width/2))
    path=Path(fill=fill,stroke=stroke,stroke_width=stroke_width)
    path.move_to(left[0].x,left[0].y)
    for p in left[1:]: path.line_to(p.x,p.y)
    for p in reversed(right): path.line_to(p.x,p.y)
    path.close()
    return path


def hair_lock_path(points: Sequence[Vec2], root_width: float, tip_width: float,
                   color: tuple[int,int,int,int],
                   highlight: tuple[int,int,int,int] | None = None) -> Path:
    """Create one layered anime hair lock with a tapered silhouette."""
    return tapered_ribbon_path(points,root_width,tip_width,color,
                               stroke=highlight,stroke_width=max(0.35,tip_width*0.12))


def cloth_fold_path(points: Sequence[Vec2], width: float,
                    shadow: tuple[int,int,int,int]) -> Path:
    """Create a soft tapered fold-shadow shape from an authored curve."""
    return tapered_ribbon_path(points,width,0.15,shadow,stroke=None)
