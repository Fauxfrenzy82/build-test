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


# SVG import deliberately supports the common editable vector subset. Unsupported
# filters, masks, text shaping and arc commands fail explicitly rather than vanish.
import re
import xml.etree.ElementTree as ET
from .transforms import Affine2D, transform_path

_NUMBER=r"[-+]?(?:\\d*\\.)?\\d+(?:[eE][-+]?\\d+)?"
_TOKEN=re.compile(r"[A-Za-z]|"+_NUMBER)
_LENGTH=re.compile(r"^\\s*("+_NUMBER+r")")

def _svg_length(value,default):
    if value is None: return default
    match=_LENGTH.match(str(value))
    return float(match.group(1)) if match else default

def _svg_color(value,opacity=1.0):
    if value is None or value=="none": return None
    named={"black":"#000000","white":"#ffffff","red":"#ff0000","green":"#008000",
           "blue":"#0000ff","yellow":"#ffff00","magenta":"#ff00ff","cyan":"#00ffff"}
    value=named.get(value.lower(),value)
    if value.startswith("#"):
        raw=value[1:]
        if len(raw)==3: raw="".join(c*2 for c in raw)
        if len(raw)==8: rgb=tuple(int(raw[i:i+2],16) for i in (0,2,4)); opacity*=int(raw[6:8],16)/255
        elif len(raw)==6: rgb=tuple(int(raw[i:i+2],16) for i in (0,2,4))
        else: raise ValueError(f"unsupported SVG color: {value}")
    else:
        match=re.match(r"rgb\\(\\s*(\\d+)\\s*,\\s*(\\d+)\\s*,\\s*(\\d+)\\s*\\)",value)
        if not match: raise ValueError(f"unsupported SVG color: {value}")
        rgb=tuple(max(0,min(255,int(match.group(i)))) for i in (1,2,3))
    return (*rgb,max(0,min(255,round(255*opacity))))

def _svg_style(element,parent):
    style=dict(parent)
    style.update({k:v for k,v in element.attrib.items() if k in {
        "fill","stroke","stroke-width","opacity","fill-opacity","stroke-opacity"}})
    if "style" in element.attrib:
        for item in element.attrib["style"].split(";"):
            if ":" in item:
                k,v=item.split(":",1); style[k.strip()]=v.strip()
    opacity=float(style.get("opacity",1))
    fill=_svg_color(style.get("fill","#000000"),opacity*float(style.get("fill-opacity",1)))
    stroke=_svg_color(style.get("stroke","none"),opacity*float(style.get("stroke-opacity",1)))
    width=float(style.get("stroke-width",1))
    if width<0: raise ValueError("SVG stroke width cannot be negative")
    return fill,stroke,width,style

def _svg_transform(value):
    if not value: return Affine2D()
    result=Affine2D()
    for name,args in re.findall(r"([A-Za-z]+)\\s*\\(([^)]*)\\)",value):
        nums=[float(x) for x in re.findall(_NUMBER,args)]
        if name=="matrix" and len(nums)==6: matrix=Affine2D(*nums)
        elif name=="translate" and len(nums) in (1,2): matrix=Affine2D.translation(nums[0],nums[1] if len(nums)>1 else 0)
        elif name=="scale" and len(nums) in (1,2): matrix=Affine2D.scale(nums[0],nums[1] if len(nums)>1 else None)
        elif name=="rotate" and len(nums) in (1,3):
            from math import radians
            origin=__import__("softframe.geometry",fromlist=["Vec2"]).Vec2(nums[1],nums[2]) if len(nums)==3 else __import__("softframe.geometry",fromlist=["Vec2"]).Vec2()
            matrix=Affine2D.rotation(radians(nums[0]),origin)
        else: raise ValueError(f"unsupported SVG transform: {name}")
        result=matrix.then(result)
    return result

def _svg_path_data(data):
    from ..geometry import Vec2
    tokens=_TOKEN.findall(data); path=Path(); i=0; command=None; current=Vec2(); start=Vec2()
    last_cubic=None; last_quad=None; previous=""
    counts={"M":2,"L":2,"H":1,"V":1,"C":6,"S":4,"Q":4,"T":2,"Z":0}
    while i<len(tokens):
        if tokens[i].isalpha(): command=tokens[i]; i+=1
        if command is None: raise ValueError("SVG path data must begin with a command")
        upper=command.upper(); relative=command.islower()
        if upper not in counts: raise ValueError(f"unsupported SVG path command: {command}")
        if upper=="Z":
            path.close(); current=start; previous="Z"; last_cubic=last_quad=None; command=None; continue
        n=counts[upper]
        if i+n>len(tokens) or any(t.isalpha() for t in tokens[i:i+n]):
            raise ValueError(f"incomplete SVG path command: {command}")
        v=[float(x) for x in tokens[i:i+n]]; i+=n
        def point(x,y): return Vec2(current.x+x,current.y+y) if relative else Vec2(x,y)
        if upper=="M":
            current=point(v[0],v[1]); path.move_to(current.x,current.y); start=current
            command="l" if relative else "L"; previous="M"; last_cubic=last_quad=None; continue
        if upper=="L": current=point(v[0],v[1]); path.line_to(current.x,current.y)
        elif upper=="H": current=Vec2(current.x+v[0] if relative else v[0],current.y); path.line_to(current.x,current.y)
        elif upper=="V": current=Vec2(current.x,current.y+v[0] if relative else v[0]); path.line_to(current.x,current.y)
        elif upper in {"C","S"}:
            if upper=="C": c1=point(v[0],v[1]); c2=point(v[2],v[3]); end=point(v[4],v[5])
            else:
                c1=Vec2(2*current.x-last_cubic.x,2*current.y-last_cubic.y) if previous in {"C","S"} and last_cubic else current
                c2=point(v[0],v[1]); end=point(v[2],v[3])
            path.cubic_to(c1,c2,end); current=end; last_cubic=c2; last_quad=None
        elif upper in {"Q","T"}:
            if upper=="Q": control=point(v[0],v[1]); end=point(v[2],v[3])
            else:
                control=Vec2(2*current.x-last_quad.x,2*current.y-last_quad.y) if previous in {"Q","T"} and last_quad else current
                end=point(v[0],v[1])
            c1=Vec2(current.x+2*(control.x-current.x)/3,current.y+2*(control.y-current.y)/3)
            c2=Vec2(end.x+2*(control.x-end.x)/3,end.y+2*(control.y-end.y)/3)
            path.cubic_to(c1,c2,end); current=end; last_quad=control; last_cubic=None
        if upper not in {"C","S"}: last_cubic=None
        if upper not in {"Q","T"}: last_quad=None
        previous=upper
    return path

def import_svg(source, name="Imported SVG", target_size=None)->DrawingDocument:
    """Import common SVG paths and primitive shapes as editable vector paths."""
    from pathlib import Path as FilePath
    from ..geometry import Vec2
    if hasattr(source,"read"): root=ET.parse(source).getroot()
    elif isinstance(source,str) and source.lstrip().startswith("<"): root=ET.fromstring(source)
    else: root=ET.parse(FilePath(source)).getroot()
    if root.tag.split("}")[-1]!="svg": raise ValueError("document root is not SVG")
    view=root.attrib.get("viewBox")
    if view:
        vx,vy,vw,vh=[float(v) for v in re.split(r"[ ,]+",view.strip())]
    else:
        vx=vy=0; vw=_svg_length(root.attrib.get("width"),512); vh=_svg_length(root.attrib.get("height"),512)
    width,height=target_size or (max(1,round(_svg_length(root.attrib.get("width"),vw))),
                                 max(1,round(_svg_length(root.attrib.get("height"),vh))))
    if width<1 or height<1 or vw<=0 or vh<=0: raise ValueError("invalid SVG canvas dimensions")
    view_matrix=Affine2D.scale(width/vw,height/vh).then(Affine2D.translation(-vx*width/vw,-vy*height/vh))
    doc=DrawingDocument(int(width),int(height),name)
    layer=doc.layers[0]; layer.name="Imported SVG"
    def make_ellipse(cx,cy,rx,ry,fill,stroke,sw):
        k=.5522847498; p=Path(fill=fill,stroke=stroke,stroke_width=sw).move_to(cx+rx,cy)
        p.cubic_to(Vec2(cx+rx,cy+k*ry),Vec2(cx+k*rx,cy+ry),Vec2(cx,cy+ry))
        p.cubic_to(Vec2(cx-k*rx,cy+ry),Vec2(cx-rx,cy+k*ry),Vec2(cx-rx,cy))
        p.cubic_to(Vec2(cx-rx,cy-k*ry),Vec2(cx-k*rx,cy-ry),Vec2(cx,cy-ry))
        p.cubic_to(Vec2(cx+k*rx,cy-ry),Vec2(cx+rx,cy-k*ry),Vec2(cx+rx,cy)).close()
        return p
    def walk(element,parent_matrix,parent_style):
        fill,stroke,sw,style=_svg_style(element,parent_style)
        matrix=_svg_transform(element.attrib.get("transform")).then(parent_matrix)
        tag=element.tag.split("}")[-1]; p=None
        if tag=="path": p=_svg_path_data(element.attrib.get("d",""))
        elif tag=="rect":
            x=_svg_length(element.attrib.get("x"),0); y=_svg_length(element.attrib.get("y"),0)
            w=_svg_length(element.attrib.get("width"),0); h=_svg_length(element.attrib.get("height"),0)
            if w>0 and h>0: p=Path(fill=fill,stroke=stroke,stroke_width=sw).move_to(x,y).line_to(x+w,y).line_to(x+w,y+h).line_to(x,y+h).close()
        elif tag=="circle":
            p=make_ellipse(_svg_length(element.attrib.get("cx"),0),_svg_length(element.attrib.get("cy"),0),
                           _svg_length(element.attrib.get("r"),0),_svg_length(element.attrib.get("r"),0),fill,stroke,sw)
        elif tag=="ellipse":
            p=make_ellipse(_svg_length(element.attrib.get("cx"),0),_svg_length(element.attrib.get("cy"),0),
                           _svg_length(element.attrib.get("rx"),0),_svg_length(element.attrib.get("ry"),0),fill,stroke,sw)
        elif tag in {"polygon","polyline"}:
            values=[float(v) for v in re.findall(_NUMBER,element.attrib.get("points",""))]
            if len(values)>=4 and len(values)%2==0:
                p=Path(fill=fill if tag=="polygon" else None,stroke=stroke,stroke_width=sw).move_to(values[0],values[1])
                for j in range(2,len(values),2): p.line_to(values[j],values[j+1])
                if tag=="polygon": p.close()
        elif tag=="line":
            x1=_svg_length(element.attrib.get("x1"),0); y1=_svg_length(element.attrib.get("y1"),0)
            x2=_svg_length(element.attrib.get("x2"),0); y2=_svg_length(element.attrib.get("y2"),0)
            p=Path(fill=None,stroke=stroke,stroke_width=sw).move_to(x1,y1).line_to(x2,y2)
        if p is not None and p.commands:
            layer.elements.append(transform_path(p,matrix.then(view_matrix)).to_dict())
        for child in element:
            walk(child,matrix,style)
    walk(root,Affine2D(),{})
    doc.validate(); return doc
