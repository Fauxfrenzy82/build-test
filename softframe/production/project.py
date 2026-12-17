"""Serializable production plan: scenes, shots and storyboard panels."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import json, uuid

@dataclass
class StoryboardPanel:
    frame:int
    description:str
    image_path:str|None=None
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def __post_init__(self):
        if self.frame<0: raise ValueError("storyboard frame cannot be negative")

@dataclass
class Shot:
    name:str
    start_frame:int
    duration_frames:int
    character_ids:list[str]=field(default_factory=list)
    background_path:str|None=None
    camera:dict=field(default_factory=lambda:{"x":0.0,"y":0.0,"zoom":1.0})
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def __post_init__(self):
        if self.start_frame<0 or self.duration_frames<1: raise ValueError("invalid shot frame range")
        if float(self.camera.get("zoom",1))<=0: raise ValueError("camera zoom must be positive")

@dataclass
class Scene:
    name:str
    shots:list[Shot]=field(default_factory=list)
    storyboard:list[StoryboardPanel]=field(default_factory=list)
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def validate(self):
        ids=[s.id for s in self.shots]
        if len(ids)!=len(set(ids)): raise ValueError("duplicate shot IDs")
        panels=[p.id for p in self.storyboard]
        if len(panels)!=len(set(panels)): raise ValueError("duplicate storyboard panel IDs")

@dataclass
class ProductionProject:
    name:str
    fps:int=24
    width:int=1920
    height:int=1080
    scenes:list[Scene]=field(default_factory=list)
    character_ids:list[str]=field(default_factory=list)
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def validate(self):
        if self.fps<1 or self.width<1 or self.height<1: raise ValueError("invalid project output settings")
        if len(self.character_ids)!=len(set(self.character_ids)): raise ValueError("duplicate character IDs")
        scene_ids=[s.id for s in self.scenes]
        if len(scene_ids)!=len(set(scene_ids)): raise ValueError("duplicate scene IDs")
        known=set(self.character_ids)
        for scene in self.scenes:
            scene.validate()
            for shot in scene.shots:
                unknown=set(shot.character_ids)-known
                if unknown: raise ValueError(f"shot references unknown characters: {sorted(unknown)}")
    def to_dict(self)->dict:
        return {"format":"softframe-production","version":1,"id":self.id,"name":self.name,
                "fps":self.fps,"width":self.width,"height":self.height,"character_ids":self.character_ids,
                "scenes":[{"id":s.id,"name":s.name,
                  "shots":[{"id":x.id,"name":x.name,"start_frame":x.start_frame,"duration_frames":x.duration_frames,
                            "character_ids":x.character_ids,"background_path":x.background_path,"camera":x.camera} for x in s.shots],
                  "storyboard":[{"id":p.id,"frame":p.frame,"description":p.description,"image_path":p.image_path} for p in s.storyboard]} for s in self.scenes]}
    @classmethod
    def from_dict(cls,data:dict)->"ProductionProject":
        if data.get("format")!="softframe-production": raise ValueError("not a Softframe production project")
        scenes=[]
        for s in data.get("scenes",[]):
            shots=[Shot(x["name"],int(x["start_frame"]),int(x["duration_frames"]),list(x.get("character_ids",[])),
                        x.get("background_path"),dict(x.get("camera",{})),x["id"]) for x in s.get("shots",[])]
            panels=[StoryboardPanel(int(p["frame"]),p["description"],p.get("image_path"),p["id"]) for p in s.get("storyboard",[])]
            scenes.append(Scene(s["name"],shots,panels,s["id"]))
        project=cls(data["name"],int(data["fps"]),int(data["width"]),int(data["height"]),
                    scenes,list(data.get("character_ids",[])),data["id"])
        project.validate(); return project
    def save(self,path:str|Path)->None:
        self.validate(); target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(self.to_dict(),indent=2),encoding="utf-8")
    @classmethod
    def load(cls,path:str|Path)->"ProductionProject":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
