"""Reusable character structure binding editable drawing layers to a skeletal hierarchy."""
from __future__ import annotations
from dataclasses import dataclass, field
import json, uuid
from pathlib import Path
from math import cos, sin
from .geometry import Vec2
from .animation.timeline import Pose

@dataclass
class Bone:
    name:str
    pivot:Vec2
    length:float
    parent_id:str|None=None
    rest_rotation:float=0.0
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def __post_init__(self):
        if self.length<0: raise ValueError("bone length cannot be negative")

@dataclass
class CharacterPart:
    name:str
    layer_id:str
    bone_id:str|None=None
    z_index:int=0
    pivot:Vec2=Vec2()
    id:str=field(default_factory=lambda:uuid.uuid4().hex)

@dataclass(frozen=True)
class BoneTransform:
    position:Vec2
    rotation:float=0.0
    scale_x:float=1.0
    scale_y:float=1.0
    opacity:float=1.0

@dataclass
class CharacterModel:
    name:str
    width:int
    height:int
    bones:list[Bone]=field(default_factory=list)
    parts:list[CharacterPart]=field(default_factory=list)
    drawing_document_id:str|None=None
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def validate(self,layer_ids:set[str]|None=None)->None:
        if self.width<1 or self.height<1: raise ValueError("character canvas dimensions must be positive")
        bone_ids={b.id for b in self.bones}
        if len(bone_ids)!=len(self.bones): raise ValueError("duplicate bone IDs")
        for bone in self.bones:
            if bone.parent_id and bone.parent_id not in bone_ids: raise ValueError(f"missing parent bone: {bone.parent_id}")
        visiting=set(); visited=set(); by_id={b.id:b for b in self.bones}
        def visit(bid):
            if bid in visiting: raise ValueError("bone hierarchy contains a cycle")
            if bid in visited: return
            visiting.add(bid); parent=by_id[bid].parent_id
            if parent: visit(parent)
            visiting.remove(bid); visited.add(bid)
        for bid in bone_ids: visit(bid)
        part_ids={p.id for p in self.parts}
        if len(part_ids)!=len(self.parts): raise ValueError("duplicate character part IDs")
        for part in self.parts:
            if part.bone_id and part.bone_id not in bone_ids: raise ValueError(f"unknown bone on part {part.name}")
            if layer_ids is not None and part.layer_id not in layer_ids: raise ValueError(f"unknown drawing layer on part {part.name}")
    def evaluate_bones(self,poses:dict[str,Pose]|None=None)->dict[str,BoneTransform]:
        """Resolve local bone poses into world-space transforms in parent-first order."""
        self.validate(); poses=poses or {}; by_id={b.id:b for b in self.bones}; resolved={}
        def resolve(bone_id):
            if bone_id in resolved: return resolved[bone_id]
            bone=by_id[bone_id]; pose=poses.get(bone_id,Pose())
            if bone.parent_id:
                parent=by_id[bone.parent_id]; world_parent=resolve(parent.id)
                dx=(bone.pivot.x-parent.pivot.x)*world_parent.scale_x
                dy=(bone.pivot.y-parent.pivot.y)*world_parent.scale_y
                c=cos(world_parent.rotation); s=sin(world_parent.rotation)
                position=Vec2(world_parent.position.x+c*dx-s*dy+pose.x,
                              world_parent.position.y+s*dx+c*dy+pose.y)
                rotation=world_parent.rotation+bone.rest_rotation+pose.rotation
                sx=world_parent.scale_x*pose.scale_x; sy=world_parent.scale_y*pose.scale_y
                opacity=world_parent.opacity*pose.opacity
            else:
                position=Vec2(bone.pivot.x+pose.x,bone.pivot.y+pose.y)
                rotation=bone.rest_rotation+pose.rotation
                sx=pose.scale_x; sy=pose.scale_y; opacity=pose.opacity
            result=BoneTransform(position,rotation,sx,sy,max(0.0,min(1.0,opacity)))
            resolved[bone_id]=result; return result
        for bone in self.bones: resolve(bone.id)
        return resolved
    def to_dict(self)->dict:
        return {"format":"softframe-character","version":1,"id":self.id,"name":self.name,
                "width":self.width,"height":self.height,"drawing_document_id":self.drawing_document_id,
                "bones":[{"id":b.id,"name":b.name,"pivot":[b.pivot.x,b.pivot.y],"length":b.length,
                          "parent_id":b.parent_id,"rest_rotation":b.rest_rotation} for b in self.bones],
                "parts":[{"id":p.id,"name":p.name,"layer_id":p.layer_id,"bone_id":p.bone_id,
                          "z_index":p.z_index,"pivot":[p.pivot.x,p.pivot.y]} for p in self.parts]}
    @classmethod
    def from_dict(cls,data:dict)->"CharacterModel":
        if data.get("format")!="softframe-character": raise ValueError("not a Softframe character asset")
        bones=[Bone(x["name"],Vec2(*x["pivot"]),float(x["length"]),x.get("parent_id"),
                    float(x.get("rest_rotation",0)),x["id"]) for x in data.get("bones",[])]
        parts=[CharacterPart(x["name"],x["layer_id"],x.get("bone_id"),int(x.get("z_index",0)),
                    Vec2(*x.get("pivot",[0,0])),x["id"]) for x in data.get("parts",[])]
        model=cls(data["name"],int(data["width"]),int(data["height"]),bones,parts,
                  data.get("drawing_document_id"),data["id"])
        model.validate(); return model
    def save(self,path:str|Path)->None:
        self.validate(); target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(self.to_dict(),indent=2),encoding="utf-8")
    @classmethod
    def load(cls,path:str|Path)->"CharacterModel":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
