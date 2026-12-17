"""Validated layered drawing documents with lock-aware editing operations."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import json, uuid

@dataclass
class DrawingLayer:
    name:str
    visible:bool=True
    opacity:float=1.0
    blend_mode:str="normal"
    locked:bool=False
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    elements:list[dict]=field(default_factory=list)
    clip_to_below:bool=False
    def __post_init__(self):
        if not 0<=self.opacity<=1: raise ValueError("layer opacity must be between 0 and 1")
        if self.blend_mode not in {"normal","multiply","screen","add"}: raise ValueError("unsupported blend mode")
        if not self.id: raise ValueError("layer ID cannot be empty")
        if not isinstance(self.elements,list): raise ValueError("layer elements must be a list")
    def _assert_editable(self)->None:
        if self.locked: raise PermissionError(f"layer is locked: {self.name}")
    def add_element(self,element:dict)->int:
        self._assert_editable()
        if not isinstance(element,dict) or not element.get("type"): raise ValueError("drawing element must have a type")
        self.elements.append(element); return len(self.elements)-1
    def replace_element(self,index:int,element:dict)->None:
        self._assert_editable()
        if not isinstance(element,dict) or not element.get("type"): raise ValueError("drawing element must have a type")
        self.elements[index]=element
    def remove_element(self,index:int)->dict:
        self._assert_editable(); return self.elements.pop(index)

@dataclass
class DrawingDocument:
    width:int
    height:int
    name:str="Untitled"
    color_space:str="sRGB"
    layers:list[DrawingLayer]=field(default_factory=list)
    version:int=1
    def __post_init__(self):
        if self.width<1 or self.height<1: raise ValueError("canvas dimensions must be positive")
        if not self.layers: self.layers.append(DrawingLayer("Sketch"))
        self.validate()
    def validate(self)->None:
        if self.width<1 or self.height<1: raise ValueError("canvas dimensions must be positive")
        if self.color_space not in {"sRGB","Display-P3","linear-sRGB"}: raise ValueError("unsupported color space")
        ids=[layer.id for layer in self.layers]
        if len(ids)!=len(set(ids)): raise ValueError("duplicate drawing layer IDs")
        for layer in self.layers:
            if not 0<=layer.opacity<=1: raise ValueError("layer opacity must be between 0 and 1")
            if layer.blend_mode not in {"normal","multiply","screen","add"}: raise ValueError("unsupported blend mode")
            if any(not isinstance(item,dict) or not item.get("type") for item in layer.elements):
                raise ValueError(f"invalid drawing element in layer: {layer.name}")
    def add_layer(self,name:str,index:int|None=None,**options)->DrawingLayer:
        layer=DrawingLayer(name,**options)
        if index is None: self.layers.append(layer)
        else:
            if not 0<=index<=len(self.layers): raise IndexError("layer insertion index out of range")
            self.layers.insert(index,layer)
        return layer
    def get_layer(self,layer_id:str)->DrawingLayer:
        for layer in self.layers:
            if layer.id==layer_id: return layer
        raise KeyError(f"unknown layer: {layer_id}")
    def move_layer(self,layer_id:str,index:int)->None:
        layer=self.get_layer(layer_id); self.layers.remove(layer)
        self.layers.insert(max(0,min(index,len(self.layers))),layer)
    def add_element(self,layer_id:str,element:dict)->int:
        return self.get_layer(layer_id).add_element(element)
    def remove_element(self,layer_id:str,index:int)->dict:
        return self.get_layer(layer_id).remove_element(index)
    def to_dict(self)->dict:
        self.validate()
        return {"format":"softframe-drawing","version":self.version,"name":self.name,
                "width":self.width,"height":self.height,"color_space":self.color_space,
                "layers":[{"id":x.id,"name":x.name,"visible":x.visible,"opacity":x.opacity,
                           "blend_mode":x.blend_mode,"locked":x.locked,"clip_to_below":x.clip_to_below,
                           "elements":x.elements} for x in self.layers]}
    @classmethod
    def from_dict(cls,data:dict)->"DrawingDocument":
        if data.get("format")!="softframe-drawing": raise ValueError("not a Softframe drawing document")
        layers=[DrawingLayer(name=x["name"],visible=x.get("visible",True),opacity=x.get("opacity",1.0),
                 blend_mode=x.get("blend_mode","normal"),locked=x.get("locked",False),
                 id=x.get("id") or uuid.uuid4().hex,elements=x.get("elements",[]),
                 clip_to_below=x.get("clip_to_below",False)) for x in data.get("layers",[])]
        return cls(int(data["width"]),int(data["height"]),data.get("name","Untitled"),
                   data.get("color_space","sRGB"),layers,int(data.get("version",1)))
    def save(self,path:str|Path)->None:
        target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(self.to_dict(),indent=2),encoding="utf-8")
    @classmethod
    def load(cls,path:str|Path)->"DrawingDocument":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
