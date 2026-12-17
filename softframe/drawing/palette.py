"""Named, serializable RGBA swatches for consistent character and scene colouring."""
from __future__ import annotations
from dataclasses import dataclass, field
import uuid

@dataclass
class Swatch:
    name:str
    color:tuple[int,int,int,int]
    group:str="Default"
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def __post_init__(self):
        if len(self.color)!=4 or any(int(v)<0 or int(v)>255 for v in self.color):
            raise ValueError("swatch color must contain four RGBA byte values")

@dataclass
class Palette:
    name:str="Untitled Palette"
    swatches:list[Swatch]=field(default_factory=list)
    def add(self,name:str,color:tuple[int,int,int,int],group:str="Default")->Swatch:
        if any(s.name==name and s.group==group for s in self.swatches):
            raise ValueError("swatch name already exists in group")
        swatch=Swatch(name,tuple(color),group); self.swatches.append(swatch); return swatch
    def get(self,swatch_id:str)->Swatch:
        for swatch in self.swatches:
            if swatch.id==swatch_id: return swatch
        raise KeyError(swatch_id)
    def remove(self,swatch_id:str)->None: self.swatches.remove(self.get(swatch_id))
    def to_dict(self)->dict:
        return {"format":"softframe-palette","version":1,"name":self.name,
                "swatches":[{"id":s.id,"name":s.name,"color":list(s.color),"group":s.group} for s in self.swatches]}
    @classmethod
    def from_dict(cls,data:dict)->"Palette":
        if data.get("format")!="softframe-palette": raise ValueError("not a Softframe palette")
        return cls(data.get("name","Untitled Palette"),[Swatch(x["name"],tuple(x["color"]),x.get("group","Default"),x["id"]) for x in data.get("swatches",[])])
