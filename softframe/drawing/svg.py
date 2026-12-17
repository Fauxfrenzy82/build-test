"""SVG export for vector-only documents; raster strokes are intentionally omitted."""
from __future__ import annotations
from html import escape
from pathlib import Path as FilePath
from .document import DrawingDocument
from .paths import Path

def _color(value):
    if value is None: return "none",1.0
    r,g,b=value[:3]; a=(value[3]/255) if len(value)>3 else 1.0
    return f"#{r:02x}{g:02x}{b:02x}",a

def _path_d(path:Path)->str:
    parts=[]
    for c in path.commands:
        if c.op=="move": parts.append(f"M {c.points[0].x:g} {c.points[0].y:g}")
        elif c.op=="line": parts.append(f"L {c.points[0].x:g} {c.points[0].y:g}")
        elif c.op=="cubic":
            a,b,d=c.points; parts.append(f"C {a.x:g} {a.y:g} {b.x:g} {b.y:g} {d.x:g} {d.y:g}")
        elif c.op=="close": parts.append("Z")
    return " ".join(parts)

def to_svg(document:DrawingDocument)->str:
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{document.width}" height="{document.height}" viewBox="0 0 {document.width} {document.height}">']
    for layer in document.layers:
        if not layer.visible: continue
        out.append(f'<g id="{escape(layer.id)}" opacity="{layer.opacity:g}" style="mix-blend-mode:{layer.blend_mode}">')
        for element in layer.elements:
            if element.get("type")!="path": continue
            path=Path.from_dict(element); fill,fa=_color(path.fill); stroke,sa=_color(path.stroke)
            out.append(f'<path d="{_path_d(path)}" fill="{fill}" fill-opacity="{fa:g}" stroke="{stroke}" stroke-opacity="{sa:g}" stroke-width="{path.stroke_width:g}" stroke-linejoin="round" stroke-linecap="round"/>')
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out)

def export_svg(document:DrawingDocument,path:str|FilePath)->None:
    target=FilePath(path); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(to_svg(document),encoding="utf-8")
