"""Layered drawing document with stable IDs, ordering and JSON round-tripping."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import json, uuid

@dataclass
class DrawingLayer:
    name: str
    visible: bool=True
    opacity: float=1.0
    blend_mode: str="normal"
    locked: bool=False
    id: str=field(default_factory=lambda:uuid.uuid4().hex)
    elements: list[dict]=field(default_factory=list)
    def __post_init__(self):
        if not 0<=self.opacity<=1: raise ValueError("layer opacity must be between 0 and 1")
        if self.blend_mode not in {"normal","multiply","screen","add"}: raise ValueError("unsupported blend mode")

@dataclass
class DrawingDocument:
    width: int
    height: int
    name: str="Untitled"
    color_space: str="sRGB"
    layers: list[DrawingLayer]=field(default_factory=list)
    version: int=1
    def __post_init__(self):
        if self.width<1 or self.height<1: raise ValueError("canvas dimensions must be positive")
        if not self.layers: self.layers.append(DrawingLayer("Sketch"))
    def add_layer(self,name:str, index:int|None=None)->DrawingLayer:
        layer=DrawingLayer(name)
        if index is None: self.layers.append(layer)
        else: self.layers.insert(index,layer)
        return layer
    def get_layer(self,layer_id:str)->DrawingLayer:
        for layer in self.layers:
            if layer.id==layer_id: return layer
        raise KeyError(f"unknown layer: {layer_id}")
    def move_layer(self,layer_id:str,index:int)->None:
        layer=self.get_layer(layer_id); self.layers.remove(layer)
        self.layers.insert(max(0,min(index,len(self.layers))),layer)
    def to_dict(self)->dict:
        return {"format":"softframe-drawing","version":self.version,"name":self.name,
                "width":self.width,"height":self.height,"color_space":self.color_space,
                "layers":[{"id":x.id,"name":x.name,"visible":x.visible,"opacity":x.opacity,
                           "blend_mode":x.blend_mode,"locked":x.locked,"elements":x.elements} for x in self.layers]}
    @classmethod
    def from_dict(cls,data:dict)->"DrawingDocument":
        if data.get("format")!="softframe-drawing": raise ValueError("not a Softframe drawing document")
        layers=[DrawingLayer(name=x["name"],visible=x.get("visible",True),opacity=x.get("opacity",1.0),
                 blend_mode=x.get("blend_mode","normal"),locked=x.get("locked",False),
                 id=x.get("id") or uuid.uuid4().hex,elements=x.get("elements",[])) for x in data.get("layers",[])]
        return cls(int(data["width"]),int(data["height"]),data.get("name","Untitled"),
                   data.get("color_space","sRGB"),layers,int(data.get("version",1)))
    def save(self,path:str|Path)->None:
        target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(self.to_dict(),indent=2),encoding="utf-8")
    @classmethod
    def load(cls,path:str|Path)->"DrawingDocument":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
