"""CPU raster canvas for layered documents; vector paths remain editable in the document."""
from __future__ import annotations
from PIL import Image, ImageDraw
from .document import DrawingDocument
from .paths import Path
from .brush import Brush
from ..geometry import Vec2

class DrawingCanvas:
    def __init__(self,document:DrawingDocument,scale:int=1):
        if scale<1: raise ValueError("scale must be >= 1")
        self.document=document; self.scale=scale
    def _xy(self,p:Vec2)->tuple[float,float]: return (p.x*self.scale,p.y*self.scale)
    def render(self,background:tuple[int,int,int,int]=(0,0,0,0))->Image.Image:
        w,h=self.document.width*self.scale,self.document.height*self.scale
        composite=Image.new("RGBA",(w,h),background)
        for layer in self.document.layers:
            if not layer.visible or not layer.elements: continue
            image=Image.new("RGBA",(w,h),(0,0,0,0)); draw=ImageDraw.Draw(image)
            for item in layer.elements:
                kind=item.get("type")
                if kind=="path":
                    path=Path.from_dict(item)
                    pts=[self._xy(p) for p in path.points()]
                    if len(pts)>=2:
                        if path.fill is not None and len(pts)>=3: draw.polygon(pts,fill=path.fill)
                        if path.stroke is not None: draw.line(pts,fill=path.stroke,width=max(1,round(path.stroke_width*self.scale)),joint="curve")
                elif kind=="stroke":
                    pts=[self._xy(Vec2(float(p[0]),float(p[1]))) for p in item.get("points",[])]
                    if len(pts)>=2:
                        brush=Brush(**item.get("brush",{}))
                        color=(*brush.color[:3],round(brush.color[3]*brush.opacity*layer.opacity))
                        draw.line(pts,fill=color,width=max(1,round(brush.size*self.scale)),joint="curve")
                        r=max(1,round(brush.size*self.scale/2))
                        for x,y in (pts[0],pts[-1]): draw.ellipse((x-r,y-r,x+r,y+r),fill=color)
                else: raise ValueError(f"unsupported drawing element type: {kind}")
            if layer.opacity<1:
                alpha=image.getchannel("A").point(lambda a:round(a*layer.opacity)); image.putalpha(alpha)
            if layer.blend_mode=="normal": composite=Image.alpha_composite(composite,image)
            else:
                base=composite.convert("RGB"); top=image.convert("RGB")
                blended=Image.blend(base,top,layer.opacity)
                mask=image.getchannel("A"); composite=Image.composite(blended.convert("RGBA"),composite,mask)
        return composite
