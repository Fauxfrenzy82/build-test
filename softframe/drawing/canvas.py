"""CPU rasterizer with pressure-aware anti-aliased brush and eraser stamping."""
from __future__ import annotations
from functools import lru_cache
from math import ceil, hypot
from PIL import Image, ImageDraw, ImageChops
from .document import DrawingDocument
from .paths import Path
from .brush import Brush
from ..geometry import Vec2, clamp

@lru_cache(maxsize=256)
def _round_tip_mask(diameter:int,hardness_q:int)->Image.Image:
    diameter=max(1,diameter); hardness=hardness_q/100
    mask=Image.new("L",(diameter,diameter),0); px=mask.load()
    radius=max(.5,(diameter-1)/2); inner=radius*hardness
    for y in range(diameter):
        for x in range(diameter):
            distance=hypot(x-radius,y-radius)
            if distance<=inner: alpha=255
            elif distance>=radius: alpha=0
            elif hardness>=.999: alpha=255
            else: alpha=round(255*(radius-distance)/max(.001,radius-inner))
            px[x,y]=alpha
    return mask

class DrawingCanvas:
    def __init__(self,document:DrawingDocument,scale:int=1,raster_layers=()):
        if scale<1: raise ValueError("scale must be >= 1")
        self.document=document; self.scale=scale
        self.raster_layers={}
        known={layer.id for layer in document.layers}
        for raster in raster_layers:
            if not raster.drawing_layer_id or raster.drawing_layer_id not in known:
                raise ValueError("each raster layer must reference an existing drawing layer")
            if raster.drawing_layer_id in self.raster_layers: raise ValueError("only one raster tile layer may bind to each drawing layer")
            if (raster.width,raster.height)!=(document.width,document.height): raise ValueError("raster and vector document dimensions differ")
            self.raster_layers[raster.drawing_layer_id]=raster
    def _xy(self,p:Vec2)->tuple[float,float]: return (p.x*self.scale,p.y*self.scale)
    @staticmethod
    def _rgba(value): return tuple(value) if value is not None else None
    def _stamp(self,image:Image.Image,x:float,y:float,pressure:float,brush:Brush)->None:
        diameter=max(1,round(brush.size_at(pressure)*self.scale))
        left=round(x*self.scale-diameter/2); top=round(y*self.scale-diameter/2)
        alpha=round(255*brush.color[3]/255*brush.opacity_at(pressure))
        if alpha<=0: return
        if brush.tip=="square":
            patch=Image.new("RGBA",(diameter,diameter),(*brush.color[:3],alpha))
            image.alpha_composite(patch,(left,top)); return
        mask=_round_tip_mask(diameter,round(brush.hardness*100))
        if alpha<255: mask=mask.point(lambda v:round(v*alpha/255))
        patch=Image.new("RGBA",(diameter,diameter),(*brush.color[:3],0))
        patch.putalpha(mask); image.alpha_composite(patch,(left,top))
    def _stroke(self,image:Image.Image,item:dict)->None:
        points=item.get("points",[])
        if not points: return
        brush=Brush(**item.get("brush",{})); samples=[]
        for p in points:
            if len(p)<2: raise ValueError("stroke points require x and y")
            samples.append((float(p[0]),float(p[1]),clamp(float(p[2]) if len(p)>2 else 1.0,0.0,1.0)))
        if len(samples)==1:
            x,y,pressure=samples[0]; self._stamp(image,x,y,pressure,brush); return
        spacing=max(.25,brush.size*brush.spacing)
        for a,b in zip(samples,samples[1:]):
            x1,y1,p1=a; x2,y2,p2=b; distance=hypot(x2-x1,y2-y1)
            steps=max(1,ceil(distance/spacing))
            for i in range(steps+1):
                t=i/steps
                self._stamp(image,x1+(x2-x1)*t,y1+(y2-y1)*t,p1+(p2-p1)*t,brush)
    def _erase(self,image:Image.Image,item:dict)->None:
        """Erase with the same hardness, pressure, spacing and tip geometry as ink."""
        points=item.get("points",[])
        if not points: return
        brush=Brush(**item.get("brush",{}))
        mask=Image.new("L",image.size,0)
        # Draw the brush footprint into an alpha mask; use a dedicated mask image to
        # avoid the colour/alpha of the eraser brush affecting deletion strength.
        for p in points:
            if len(p)<2: raise ValueError("erase points require x and y")
        samples=[(float(p[0]),float(p[1]),clamp(float(p[2]) if len(p)>2 else 1.0,0,1)) for p in points]
        def dab(x,y,pressure):
            diameter=max(1,round(brush.size_at(pressure)*self.scale))
            left=round(x*self.scale-diameter/2); top=round(y*self.scale-diameter/2)
            alpha=round(255*brush.opacity_at(pressure))
            if brush.tip=="square":
                patch=Image.new("L",(diameter,diameter),alpha)
            else:
                patch=_round_tip_mask(diameter,round(brush.hardness*100))
                if alpha<255: patch=patch.point(lambda v:round(v*alpha/255))
            mask.paste(patch,(left,top))
        if len(samples)==1: dab(*samples[0])
        else:
            spacing=max(.25,brush.size*brush.spacing)
            for a,b in zip(samples,samples[1:]):
                x1,y1,p1=a; x2,y2,p2=b; distance=hypot(x2-x1,y2-y1)
                steps=max(1,ceil(distance/spacing))
                for i in range(steps+1):
                    t=i/steps; dab(x1+(x2-x1)*t,y1+(y2-y1)*t,p1+(p2-p1)*t)
        image.putalpha(ImageChops.subtract(image.getchannel("A"),mask))
    def render(self,background:tuple[int,int,int,int]=(0,0,0,0))->Image.Image:
        w,h=self.document.width*self.scale,self.document.height*self.scale
        composite=Image.new("RGBA",(w,h),background)
        clip_base_alpha=None
        for layer in self.document.layers:
            raster=self.raster_layers.get(layer.id)
            if not layer.visible or (not layer.elements and raster is None): continue
            image=Image.new("RGBA",(w,h),(0,0,0,0))
            if raster is not None: image=Image.alpha_composite(image,raster.render(self.scale))
            draw=ImageDraw.Draw(image)
            for item in layer.elements:
                kind=item.get("type")
                if kind=="path":
                    path=Path.from_dict(item); pts=[self._xy(p) for p in path.points()]
                    if len(pts)>=2:
                        if path.fill is not None and len(pts)>=3: draw.polygon(pts,fill=path.fill)
                        if path.stroke is not None: draw.line(pts,fill=path.stroke,width=max(1,round(path.stroke_width*self.scale)),joint="curve")
                elif kind=="stroke": self._stroke(image,item)
                elif kind=="erase": self._erase(image,item); draw=ImageDraw.Draw(image)
                elif kind=="ellipse":
                    x,y,ew,eh=map(float,item["bounds"])
                    draw.ellipse((x*self.scale,y*self.scale,(x+ew)*self.scale,(y+eh)*self.scale),
                                 fill=self._rgba(item.get("fill")),outline=self._rgba(item.get("stroke")),width=max(1,round(float(item.get("stroke_width",1))*self.scale)))
                elif kind=="rectangle":
                    x,y,rw,rh=map(float,item["bounds"])
                    draw.rectangle((x*self.scale,y*self.scale,(x+rw)*self.scale,(y+rh)*self.scale),
                                   fill=self._rgba(item.get("fill")),outline=self._rgba(item.get("stroke")),width=max(1,round(float(item.get("stroke_width",1))*self.scale)))
                elif kind=="fill":
                    x,y=map(float,item["point"]); color=self._rgba(item["color"])
                    tolerance=int(item.get("tolerance",0))
                    if not 0<=tolerance<=255: raise ValueError("fill tolerance must be between 0 and 255")
                    ix,iy=round(x*self.scale),round(y*self.scale)
                    if not (0<=ix<w and 0<=iy<h): raise ValueError("fill point lies outside canvas")
                    ImageDraw.floodfill(image,(ix,iy),color,thresh=tolerance)
                else: raise ValueError(f"unsupported drawing element type: {kind}")
            if layer.opacity<1: image.putalpha(image.getchannel("A").point(lambda a:round(a*layer.opacity)))
            if getattr(layer,"clip_to_below",False):
                if clip_base_alpha is None: image.putalpha(Image.new("L",image.size,0))
                else: image.putalpha(ImageChops.multiply(image.getchannel("A"),clip_base_alpha))
            if layer.blend_mode=="normal": composite=Image.alpha_composite(composite,image)
            else:
                # Blend RGB values, then composite with the source alpha so transparent
                # portions of multiply/screen/add layers never become opaque rectangles.
                base_rgb=composite.convert("RGB"); top_rgb=image.convert("RGB")
                if layer.blend_mode=="multiply": blended=ImageChops.multiply(base_rgb,top_rgb)
                elif layer.blend_mode=="screen": blended=ImageChops.screen(base_rgb,top_rgb)
                elif layer.blend_mode=="add": blended=ImageChops.add(base_rgb,top_rgb,scale=1,offset=0)
                else: raise ValueError(f"unsupported blend mode: {layer.blend_mode}")
                blended_rgba=blended.convert("RGBA"); blended_rgba.putalpha(image.getchannel("A"))
                composite=Image.alpha_composite(composite,blended_rgba)
            if not getattr(layer,"clip_to_below",False): clip_base_alpha=image.getchannel("A").copy()
        return composite
