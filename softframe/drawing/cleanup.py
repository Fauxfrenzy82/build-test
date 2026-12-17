"""Line-art cleanup and vector simplification utilities."""
from __future__ import annotations
from math import hypot
from .document import DrawingDocument
from .paths import Path
from ..geometry import Vec2

def simplify_indices(points:list[Vec2],tolerance:float)->list[int]:
    """Ramer-Douglas-Peucker simplification, returning source indices."""
    if tolerance<0: raise ValueError("tolerance cannot be negative")
    if len(points)<=2 or tolerance==0: return list(range(len(points)))
    keep={0,len(points)-1}; stack=[(0,len(points)-1)]; tol2=tolerance*tolerance
    while stack:
        start,end=stack.pop(); a,b=points[start],points[end]
        dx=b.x-a.x; dy=b.y-a.y; denom=dx*dx+dy*dy
        best_index=None; best_distance=-1.0
        for i in range(start+1,end):
            p=points[i]
            if denom==0: dist=(p.x-a.x)**2+(p.y-a.y)**2
            else:
                t=max(0.0,min(1.0,((p.x-a.x)*dx+(p.y-a.y)*dy)/denom))
                qx=a.x+t*dx; qy=a.y+t*dy
                dist=(p.x-qx)**2+(p.y-qy)**2
            if dist>best_distance: best_distance=dist; best_index=i
        if best_index is not None and best_distance>tol2:
            keep.add(best_index); stack.extend([(start,best_index),(best_index,end)])
    return sorted(keep)

def cleanup_path(path:Path,tolerance:float=0.5,curve_steps:int=24)->Path:
    points=path.points(curve_steps)
    if len(points)<2: return Path(fill=path.fill,stroke=path.stroke,stroke_width=path.stroke_width)
    closed=any(c.op=="close" for c in path.commands)
    if closed and points[-1]==points[0]: points=points[:-1]
    if closed and len(points)>3:
        anchor=0
        farthest=max(range(1,len(points)),key=lambda i:(points[i].x-points[0].x)**2+(points[i].y-points[0].y)**2)
        first=points[:farthest+1]; second=points[farthest:]+[points[0]]
        a=[first[i] for i in simplify_indices(first,tolerance)]
        b=[second[i] for i in simplify_indices(second,tolerance)]
        reduced=a[:-1]+b
        if reduced and reduced[-1]==reduced[0]: reduced.pop()
        points=reduced
    else:
        points=[points[i] for i in simplify_indices(points,tolerance)]
    if not points: return Path(fill=path.fill,stroke=path.stroke,stroke_width=path.stroke_width)
    result=Path(fill=path.fill,stroke=path.stroke,stroke_width=path.stroke_width).move_to(points[0].x,points[0].y)
    for p in points[1:]: result.line_to(p.x,p.y)
    if closed: result.close()
    return result

def cleanup_document(document:DrawingDocument,tolerance:float=0.5,min_stroke_length:float=0.75)->dict:
    """Clean vector paths and discard accidental micro-strokes; returns an edit report."""
    if min_stroke_length<0: raise ValueError("min_stroke_length cannot be negative")
    report={"paths_processed":0,"path_points_removed":0,"micro_strokes_removed":0}
    for layer in document.layers:
        cleaned=[]
        for element in layer.elements:
            kind=element.get("type")
            if kind=="path":
                original=Path.from_dict(element); before=len(original.points())
                updated=cleanup_path(original,tolerance); after=len(updated.points())
                report["paths_processed"]+=1
                report["path_points_removed"]+=max(0,before-after)
                cleaned.append(updated.to_dict())
            elif kind=="stroke":
                samples=element.get("points",[])
                points=[Vec2(float(p[0]),float(p[1])) for p in samples]
                length=sum((b-a).length() for a,b in zip(points,points[1:]))
                if length<min_stroke_length:
                    report["micro_strokes_removed"]+=1; continue
                indices=simplify_indices(points,tolerance)
                clone=dict(element); clone["points"]=[samples[i] for i in indices]
                cleaned.append(clone)
            else: cleaned.append(element)
        layer.elements=cleaned
    return report
