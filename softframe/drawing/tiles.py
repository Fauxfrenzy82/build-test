"""Sparse, tiled RGBA raster layers for large canvases.

Tiles are allocated only where paint exists. A drawing package stores each tile as
an independent PNG asset, so opening or saving a project never requires a giant
single-canvas bitmap.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from math import ceil, floor, hypot
from pathlib import Path
from PIL import Image, ImageChops
import io, json, uuid, zipfile
from .brush import Brush
from .canvas import _brush_tip_mask

@dataclass
class RasterTileLayer:
    width:int
    height:int
    name:str="Raster"
    tile_size:int=256
    opacity:float=1.0
    visible:bool=True
    drawing_layer_id:str|None=None
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    tiles:dict[tuple[int,int],Image.Image]=field(default_factory=dict)
    def __post_init__(self):
        if self.width<1 or self.height<1 or self.tile_size<16: raise ValueError("invalid raster tile dimensions")
        if not 0<=self.opacity<=1: raise ValueError("raster layer opacity must be between 0 and 1")
        for key,image in self.tiles.items():
            if image.mode!="RGBA" or image.size!=(self.tile_size,self.tile_size):
                raise ValueError(f"invalid raster tile: {key}")
    @property
    def allocated_tile_count(self)->int: return len(self.tiles)
    def _tile(self,tx:int,ty:int,create:bool)->Image.Image|None:
        if tx<0 or ty<0 or tx*self.tile_size>=self.width or ty*self.tile_size>=self.height: return None
        key=(tx,ty)
        if key not in self.tiles and create:
            self.tiles[key]=Image.new("RGBA",(self.tile_size,self.tile_size),(0,0,0,0))
        return self.tiles.get(key)
    def _dab(self,x:float,y:float,pressure:float,brush:Brush,masks:dict,erase:bool=False)->None:
        diameter=max(1,round(brush.size_at(pressure)))
        left=round(x-diameter/2); top=round(y-diameter/2)
        alpha=round(255*brush.opacity_at(pressure)*(1 if erase else brush.color[3]/255))
        if alpha<=0: return
        if brush.tip=="square": patch=Image.new("L",(diameter,diameter),alpha)
        else:
            patch=_brush_tip_mask(diameter,round(brush.hardness*100),brush.tip,\
                                  round(brush.angle_degrees)%360,round(brush.aspect_ratio*100))
            if alpha<255: patch=patch.point(lambda v:round(v*alpha/255))
        right=left+diameter; bottom=top+diameter
        tx0=max(0,left//self.tile_size); ty0=max(0,top//self.tile_size)
        tx1=min((self.width-1)//self.tile_size,(right-1)//self.tile_size)
        ty1=min((self.height-1)//self.tile_size,(bottom-1)//self.tile_size)
        for ty in range(ty0,ty1+1):
            for tx in range(tx0,tx1+1):
                ox=tx*self.tile_size; oy=ty*self.tile_size
                x0=max(left,ox); y0=max(top,oy)
                x1=min(right,ox+self.tile_size); y1=min(bottom,oy+self.tile_size)
                if x1<=x0 or y1<=y0: continue
                key=(tx,ty)
                if erase and key not in self.tiles: continue
                if key not in masks: masks[key]=Image.new("L",(self.tile_size,self.tile_size),0)
                current=masks[key]
                dab=patch.crop((x0-left,y0-top,x1-left,y1-top))
                existing=current.crop((x0-ox,y0-oy,x1-ox,y1-oy))
                current.paste(ImageChops.lighter(existing,dab),(x0-ox,y0-oy))
    def stroke(self,points:list[tuple[float,float,float]],brush:Brush,erase:bool=False,selection=None,smoothing:float=0.0)->None:
        if selection is not None and (selection.width,selection.height)!=(self.width,self.height):
            raise ValueError("selection and raster layer dimensions must match")
        if not points: return
        samples=[(float(x),float(y),max(0,min(1,float(p)))) for x,y,p in points]
        if not 0.0 <= smoothing <= 1.0: raise ValueError("smoothing must be between 0 and 1")
        if smoothing and len(samples)>2:
            from .quality import smooth_stroke_points
            samples=smooth_stroke_points(samples,samples_per_segment=6,tension=smoothing)
        masks={}
        if len(samples)==1: self._dab(*samples[0],brush,masks,erase)
        else:
            spacing=max(.25,brush.size*brush.spacing)
            for a,b in zip(samples,samples[1:]):
                x1,y1,p1=a; x2,y2,p2=b; distance=hypot(x2-x1,y2-y1)
                steps=max(1,ceil(distance/spacing))
                for i in range(steps+1):
                    t=i/steps
                    self._dab(x1+(x2-x1)*t,y1+(y2-y1)*t,p1+(p2-p1)*t,brush,masks,erase)
        for key,mask in masks.items():
            if selection is not None:
                ox=key[0]*self.tile_size; oy=key[1]*self.tile_size
                selected=selection.mask.crop((ox,oy,ox+self.tile_size,oy+self.tile_size))
                mask=ImageChops.multiply(mask,selected)
            tile=self._tile(*key,create=not erase)
            if tile is None: continue
            if erase:
                alpha=ImageChops.subtract(tile.getchannel("A"),mask)
                tile.putalpha(alpha)
                if alpha.getbbox() is None: self.tiles.pop(key,None)
            else:
                ink=Image.new("RGBA",tile.size,(*brush.color[:3],0)); ink.putalpha(mask)
                tile.alpha_composite(ink)
    def render(self,scale:int=1)->Image.Image:
        if scale<1: raise ValueError("scale must be >= 1")
        image=Image.new("RGBA",(self.width*scale,self.height*scale),(0,0,0,0))
        if not self.visible: return image
        for (tx,ty),tile in self.tiles.items():
            x=tx*self.tile_size; y=ty*self.tile_size
            w=min(self.tile_size,self.width-x); h=min(self.tile_size,self.height-y)
            part=tile.crop((0,0,w,h))
            if scale!=1: part=part.resize((w*scale,h*scale),Image.Resampling.LANCZOS)
            image.alpha_composite(part,(x*scale,y*scale))
        if self.opacity<1: image.putalpha(image.getchannel("A").point(lambda a:round(a*self.opacity)))
        return image
    def to_manifest(self)->dict:
        return {"id":self.id,"name":self.name,"width":self.width,"height":self.height,
                "tile_size":self.tile_size,"opacity":self.opacity,"visible":self.visible,
                "drawing_layer_id":self.drawing_layer_id,
                "tiles":[{"x":x,"y":y,"path":f"tiles/{self.id}/{x}_{y}.png"} for x,y in sorted(self.tiles)]}

class DrawingPackage:
    """Portable .sfpkg ZIP containing a .sfd document and sparse PNG tile assets."""
    @staticmethod
    def save(document,raster_layers:list[RasterTileLayer],path:str|Path)->None:
        target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
        known={layer.id for layer in document.layers}
        for raster in raster_layers:
            if raster.width!=document.width or raster.height!=document.height:
                raise ValueError("raster layer dimensions must match drawing document")
            if raster.drawing_layer_id and raster.drawing_layer_id not in known:
                raise ValueError("raster layer references an unknown drawing layer")
        manifest={"format":"softframe-package","version":1,"document":document.to_dict(),
                  "raster_layers":[r.to_manifest() for r in raster_layers]}
        with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            archive.writestr("manifest.json",json.dumps(manifest,separators=(",",":")))
            for raster in raster_layers:
                for (x,y),tile in raster.tiles.items():
                    buffer=io.BytesIO(); tile.save(buffer,format="PNG",optimize=True)
                    archive.writestr(f"tiles/{raster.id}/{x}_{y}.png",buffer.getvalue())
    @staticmethod
    def load(path:str|Path):
        from .document import DrawingDocument
        with zipfile.ZipFile(path,"r") as archive:
            manifest=json.loads(archive.read("manifest.json"))
            if manifest.get("format")!="softframe-package" or manifest.get("version")!=1:
                raise ValueError("unsupported Softframe drawing package")
            document=DrawingDocument.from_dict(manifest["document"]); rasters=[]
            for info in manifest.get("raster_layers",[]):
                raster=RasterTileLayer(info["width"],info["height"],info["name"],info["tile_size"],
                    info["opacity"],info["visible"],info.get("drawing_layer_id"),info["id"])
                for tile_info in info.get("tiles",[]):
                    data=archive.read(tile_info["path"])
                    tile=Image.open(io.BytesIO(data)).convert("RGBA")
                    if tile.size!=(raster.tile_size,raster.tile_size): raise ValueError("corrupt raster tile dimensions")
                    raster.tiles[(int(tile_info["x"]),int(tile_info["y"]))]=tile
                rasters.append(raster)
        return document,rasters
