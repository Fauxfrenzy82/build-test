"""Hand-drawn cel exposure sheets; repeated exposures hold art without inventing in-betweens."""
from __future__ import annotations
from dataclasses import dataclass, field
import uuid

@dataclass(frozen=True)
class CelExposure:
    frame_start:int
    duration:int
    drawing_document_id:str
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    def __post_init__(self):
        if self.frame_start<0 or self.duration<1: raise ValueError("invalid cel exposure range")
        if not self.drawing_document_id: raise ValueError("cel must reference a drawing document")
    @property
    def frame_end(self)->int: return self.frame_start+self.duration

@dataclass
class ExposureTrack:
    name:str
    cels:list[CelExposure]=field(default_factory=list)
    def __post_init__(self): self.cels.sort(key=lambda c:c.frame_start); self.validate()
    def validate(self):
        previous_end=0
        ids=set()
        for cel in self.cels:
            if cel.id in ids: raise ValueError("duplicate cel exposure ID")
            if cel.frame_start<previous_end: raise ValueError("cel exposures overlap")
            ids.add(cel.id); previous_end=cel.frame_end
    def cel_at(self,frame:int)->CelExposure|None:
        if frame<0: raise ValueError("frame cannot be negative")
        for cel in self.cels:
            if cel.frame_start<=frame<cel.frame_end: return cel
            if cel.frame_start>frame: break
        return None

@dataclass
class ExposureSheet:
    fps:int=24
    duration_frames:int=1
    tracks:list[ExposureTrack]=field(default_factory=list)
    def __post_init__(self):
        if self.fps<1 or self.duration_frames<1: raise ValueError("invalid exposure sheet timing")
        names=[t.name for t in self.tracks]
        if len(names)!=len(set(names)): raise ValueError("duplicate exposure track names")
        for track in self.tracks:
            track.validate()
            if any(c.frame_end>self.duration_frames for c in track.cels):
                raise ValueError("cel exposure exceeds sheet duration")
    def sample(self,frame:int)->dict[str,CelExposure|None]:
        if not 0<=frame<self.duration_frames: raise ValueError("frame outside exposure sheet")
        return {track.name:track.cel_at(frame) for track in self.tracks}
    def to_dict(self)->dict:
        return {"format":"softframe-exposure-sheet","version":1,"fps":self.fps,
                "duration_frames":self.duration_frames,
                "tracks":[{"name":t.name,"cels":[{"id":c.id,"frame_start":c.frame_start,
                "duration":c.duration,"drawing_document_id":c.drawing_document_id} for c in t.cels]} for t in self.tracks]}
    @classmethod
    def from_dict(cls,data:dict)->"ExposureSheet":
        if data.get("format")!="softframe-exposure-sheet": raise ValueError("not a Softframe exposure sheet")
        tracks=[]
        for t in data.get("tracks",[]):
            cels=[CelExposure(int(c["frame_start"]),int(c["duration"]),c["drawing_document_id"],c["id"]) for c in t.get("cels",[])]
            tracks.append(ExposureTrack(t["name"],cels))
        return cls(int(data["fps"]),int(data["duration_frames"]),tracks)
