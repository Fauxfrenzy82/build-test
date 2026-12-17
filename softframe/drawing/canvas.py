"""CPU rasterizer for editable layered vector and pressure-sensitive raster strokes."""
from __future__ import annotations
from PIL import Image, ImageDraw, ImageChops
from .document import DrawingDocument
from .paths import Path
from .brush import Brush
from ..geometry import Vec2, clamp

class DrawingCanvas:
    def __init__(self,document:DrawingDocument,scale:int=1):
        if scale<1: raise ValueError("scale must be >= 1")
        self.document=document; self.scale=scale
    def _xy(self,p:Vec2)->tuple[float,float]: return (p.x*self.scale,p.y*self.scale)
    @staticmethod
    def _rgba(value): return tuple(value) if value is not None else None
    def _stroke(self,draw:ImageDraw.ImageDraw,item:dict,layer_opacity:float)->None:
        points=item.get("points",[])
        if len(points)<2: return
        brush=Brush(**item.get("brush",{}))
        samples=[]
        for p in points:
            if len(p)<2: raise ValueError("stroke points require x and y")
            pressure=clamp(float(p[2]) if len(p)>2 else 1.0,0.0,2.0)
            samples.append((float(p[0])*self.scale,float(p[1])*self.scale,pressure))
        rgba=(*brush.color[:3],round(brush.color[3]*brush.opacity*layer_opacity))
        for a,b in zip(samples,samples[1:]):
            x1,y1,p1=a; x2,y2,p2=b
            width=max(1,round(brush.size*self.scale*(p1+p2)/2))
            if brush.tip=="square": draw.line((x1,y1,x2,y2),fill=rgba,width=width)
            else:
                draw.line((x1,y1,x2,y2),fill=rgba,width=width)
                for x,y,pressure in (a,b):
                    radius=max(1,round(brush.size*self.scale*pressure/2))
                    draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=rgba)
    def _erase(self,image:Image.Image,item:dict)->None:
        points=item.get("points",[])
        if len(points)<2: return
        brush=Brush(**item.get("brush",{})); mask=Image.new("L",image.size,0); draw=ImageDraw.Draw(mask)
        coords=[(float(p[0])*self.scale,float(p[1])*self.scale) for p in points]
        width=max(1,round(brush.size*self.scale))
        draw.line(coords,fill=round(255*brush.opacity),width=width,joint="curve")
        radius=max(1,width//2)
        for x,y in (coords[0],coords[-1]): draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=round(255*brush.opacity))
        image.putalpha(ImageChops.subtract(image.getchannel("A"),mask))
    def render(self,background:tuple[int,int,int,int]=(0,0,0,0))->Image.Image:
        w,h=self.document.width*self.scale,self.document.height*self.scale
        composite=Image.new("RGBA",(w,h),background)
        for layer in self.document.layers:
            if not layer.visible or not layer.elements: continue
            image=Image.new("RGBA",(w,h),(0,0,0,0)); draw=ImageDraw.Draw(image)
            for item in layer.elements:
                kind=item.get("type")
                if kind=="path":
                    path=Path.from_dict(item); pts=[self._xy(p) for p in path.points()]
                    if len(pts)>=2:
                        if path.fill is not None and len(pts)>=3: draw.polygon(pts,fill=path.fill)
                        if path.stroke is not None: draw.line(pts,fill=path.stroke,width=max(1,round(path.stroke_width*self.scale)),joint="curve")
                elif kind=="stroke": self._stroke(draw,item,1.0)
                elif kind=="erase": self._erase(image,item); draw=ImageDraw.Draw(image)
                elif kind=="ellipse":
                    x,y,ew,eh=map(float,item["bounds"])
                    draw.ellipse((x*self.scale,y*self.scale,(x+ew)*self.scale,(y+eh)*self.scale),
                                 fill=self._rgba(item.get("fill")),outline=self._rgba(item.get("stroke")),width=max(1,round(float(item.get("stroke_width",1))*self.scale)))
                elif kind=="rectangle":
                    x,y,rw,rh=map(float,item["bounds"])
                    draw.rectangle((x*self.scale,y*self.scale,(x+rw)*self.scale,(y+rh)*self.scale),
                                   fill=self._rgba(item.get("fill")),outline=self._rgba(item.get("stroke")),width=max(1,round(float(item.get("stroke_width",1))*self.scale)))
                else: raise ValueError(f"unsupported drawing element type: {kind}")
            if layer.opacity<1: image.putalpha(image.getchannel("A").point(lambda a:round(a*layer.opacity)))
            if layer.blend_mode=="normal": composite=Image.alpha_composite(composite,image)
            else:
                base=composite.convert("RGB"); top=image.convert("RGB")
                if layer.blend_mode=="multiply": blended=ImageChops.multiply(base,top)
                elif layer.blend_mode=="screen": blended=ImageChops.screen(base,top)
                elif layer.blend_mode=="add": blended=ImageChops.add(base,top,scale=1,offset=0)
                else: raise ValueError(f"unsupported blend mode: {layer.blend_mode}")
                composite=Image.composite(blended.convert("RGBA"),composite,image.getchannel("A"))
        return composite
