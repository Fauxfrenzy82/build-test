"""CPU rasterizer with pressure-aware anti-aliased brush and eraser stamping."""
from __future__ import annotations
from functools import lru_cache
from math import ceil, hypot, cos, sin, radians
from PIL import Image, ImageDraw, ImageChops, ImageOps
from .document import DrawingDocument
from .paths import Path
from .brush import Brush
from ..geometry import Vec2, clamp

def _smooth_samples(samples, smoothing):
    if smoothing <= 0 or len(samples) < 3:
        return samples
    # Local import avoids a module cycle: quality uses DrawingCanvas for rasterization.
    from .quality import smooth_stroke_points
    return smooth_stroke_points(samples, samples_per_segment=6, tension=min(1.0, smoothing))

@lru_cache(maxsize=512)
def _brush_tip_mask(diameter:int,hardness_q:int,tip:str,angle_q:int,aspect_q:int)->Image.Image:
    diameter=max(1,diameter); hardness=hardness_q/100
    aspect=max(.05,aspect_q/100); angle=radians(angle_q)
    ca,sa=cos(angle),sin(angle)
    mask=Image.new("L",(diameter,diameter),0); px=mask.load()
    radius=max(.5,(diameter-1)/2); inner=radius*hardness
    for y in range(diameter):
        for x in range(diameter):
            dx=x-radius; dy=y-radius
            if tip=="calligraphy":
                u=dx*ca+dy*sa; v=-dx*sa+dy*ca
                distance=(u*u+(v/aspect)**2)**.5
            else:
                distance=hypot(dx,dy)
            if tip=="airbrush":
                alpha=0 if distance>=radius else round(255*((1-distance/radius)**2))
            elif distance<=inner: alpha=255
            elif distance>=radius: alpha=0
            elif hardness>=.999: alpha=255
            else: alpha=round(255*(radius-distance)/max(.001,radius-inner))
            px[x,y]=alpha
    return mask


def _round_tip_mask(diameter:int,hardness_q:int)->Image.Image:
    """Compatibility wrapper for the original round brush mask."""
    return _brush_tip_mask(diameter,hardness_q,"round",0,28)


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
    def _dab_mask(self,mask:Image.Image,x:float,y:float,pressure:float,brush:Brush,erase:bool=False)->None:
        diameter=max(1,round(brush.size_at(pressure)*self.scale))
        left=round(x*self.scale-diameter/2); top=round(y*self.scale-diameter/2)
        alpha=round(255*(brush.opacity_at(pressure))*(1 if erase else brush.color[3]/255))
        if alpha<=0: return
        if brush.tip=="square": patch=Image.new("L",(diameter,diameter),alpha)
        else:
            patch=_brush_tip_mask(diameter,round(brush.hardness*100),brush.tip,
                                  round(brush.angle_degrees)%360,round(brush.aspect_ratio*100))
            if alpha<255: patch=patch.point(lambda v:round(v*alpha/255))
        x0=max(0,left); y0=max(0,top); x1=min(mask.width,left+diameter); y1=min(mask.height,top+diameter)
        if x1<=x0 or y1<=y0: return
        existing=mask.crop((x0,y0,x1,y1))
        dab=patch.crop((x0-left,y0-top,x1-left,y1-top))
        mask.paste(ImageChops.lighter(existing,dab),(x0,y0))
    def _stroke(self,image:Image.Image,item:dict)->None:
        points=item.get("points",[])
        if not points: return
        brush=Brush(**item.get("brush",{})); samples=[]
        for p in points:
            if len(p)<2: raise ValueError("stroke points require x and y")
            samples.append((float(p[0]),float(p[1]),clamp(float(p[2]) if len(p)>2 else 1.0,0.0,1.0)))
        samples=_smooth_samples(samples,float(item.get("smoothing",0.0)))
        mask=Image.new("L",image.size,0)
        if len(samples)==1: self._dab_mask(mask,*samples[0],brush)
        else:
            spacing=max(.25,brush.size*brush.spacing)
            for a,b in zip(samples,samples[1:]):
                x1,y1,p1=a; x2,y2,p2=b; distance=hypot(x2-x1,y2-y1)
                steps=max(1,ceil(distance/spacing))
                for i in range(steps+1):
                    t=i/steps
                    self._dab_mask(mask,x1+(x2-x1)*t,y1+(y2-y1)*t,p1+(p2-p1)*t,brush)
        ink=Image.new("RGBA",image.size,(*brush.color[:3],0)); ink.putalpha(mask)
        image.alpha_composite(ink)
    def _erase(self,image:Image.Image,item:dict)->None:
        """Erase using a max-combined pressure mask, independent of sample overlap."""
        points=item.get("points",[])
        if not points: return
        brush=Brush(**item.get("brush",{})); samples=[]
        for p in points:
            if len(p)<2: raise ValueError("erase points require x and y")
            samples.append((float(p[0]),float(p[1]),clamp(float(p[2]) if len(p)>2 else 1.0,0.0,1.0)))
        samples=_smooth_samples(samples,float(item.get("smoothing",0.0)))
        mask=Image.new("L",image.size,0)
        if len(samples)==1: self._dab_mask(mask,*samples[0],brush,True)
        else:
            spacing=max(.25,brush.size*brush.spacing)
            for a,b in zip(samples,samples[1:]):
                x1,y1,p1=a; x2,y2,p2=b; distance=hypot(x2-x1,y2-y1)
                steps=max(1,ceil(distance/spacing))
                for i in range(steps+1):
                    t=i/steps
                    self._dab_mask(mask,x1+(x2-x1)*t,y1+(y2-y1)*t,p1+(p2-p1)*t,brush,True)
        image.putalpha(ImageChops.subtract(image.getchannel("A"),mask))
    def _gradient(self,image:Image.Image,item:dict,radial:bool=False)->None:
        x,y,bw,bh=map(float,item["bounds"])
        if bw<=0 or bh<=0: raise ValueError("gradient bounds must be positive")
        left=max(0,round(x*self.scale)); top=max(0,round(y*self.scale))
        right=min(image.width,round((x+bw)*self.scale)); bottom=min(image.height,round((y+bh)*self.scale))
        if right<=left or bottom<=top: return
        width=right-left; height=bottom-top
        first=tuple(item["color_start"] if not radial else item["color_inner"])
        last=tuple(item["color_end"] if not radial else item["color_outer"])
        if len(first)!=4 or len(last)!=4: raise ValueError("gradient colors must be RGBA")
        if radial:
            ramp=Image.radial_gradient("L").resize((width,height),Image.Resampling.BILINEAR)
        else:
            start=item.get("start",[x,y]); end=item.get("end",[x+bw,y])
            # Use local coordinates relative to the clipped gradient rectangle.
            sx=(float(start[0])*self.scale-left); sy=(float(start[1])*self.scale-top)
            ex=float(end[0])*self.scale-left; ey=float(end[1])*self.scale-top
            dx=ex-sx; dy=ey-sy; denom=dx*dx+dy*dy
            if denom==0: raise ValueError("linear gradient start and end must differ")
            corners=[(0,0),(width-1,0),(0,height-1),(width-1,height-1)]
            projections=[((cx-sx)*dx+(cy-sy)*dy)/denom for cx,cy in corners]
            lo=min(projections); hi=max(projections)
            source_width=max(2,ceil((hi-lo)*255)+1)
            values=[round(clamp(lo+i/255,0,1)*255) for i in range(source_width)]
            source=Image.new("L",(source_width,1)); source.putdata(values)
            matrix=(dx/denom*255,dy/denom*255,(-sx*dx-sy*dy)/denom*255-lo*255,0,0,0)
            ramp=source.transform((width,height),Image.Transform.AFFINE,matrix,
                                  resample=Image.Resampling.BILINEAR)
        rgb=ImageOps.colorize(ramp,black=first[:3],white=last[:3]).convert("RGBA")
        alpha=ramp.point(lambda v:round(first[3]+(last[3]-first[3])*v/255))
        rgb.putalpha(alpha)
        image.alpha_composite(rgb,(left,top))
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
                elif kind=="linear_gradient": self._gradient(image,item,False)
                elif kind=="radial_gradient": self._gradient(image,item,True)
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
