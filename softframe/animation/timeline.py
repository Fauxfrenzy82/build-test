"""Deterministic keyframe timeline with linear, smooth and hold interpolation."""
from __future__ import annotations
from dataclasses import dataclass, field
from math import isfinite
from ..geometry import Vec2, lerp, lerp_angle, clamp

@dataclass(frozen=True)
class Pose:
    x:float=0.0
    y:float=0.0
    rotation:float=0.0
    scale_x:float=1.0
    scale_y:float=1.0
    opacity:float=1.0

@dataclass(frozen=True)
class Keyframe:
    frame:int
    pose:Pose
    interpolation:str="linear"
    def __post_init__(self):
        if self.frame<0: raise ValueError("keyframe frame cannot be negative")
        if self.interpolation not in {"linear","smooth","hold"}: raise ValueError("unsupported interpolation")

@dataclass
class Track:
    target_id:str
    keyframes:list[Keyframe]=field(default_factory=list)
    def __post_init__(self): self.keyframes.sort(key=lambda k:k.frame); self._validate()
    def _validate(self):
        frames=[k.frame for k in self.keyframes]
        if len(frames)!=len(set(frames)): raise ValueError("duplicate keyframe frame on track")
    def add(self,keyframe:Keyframe)->None:
        if any(k.frame==keyframe.frame for k in self.keyframes): raise ValueError("duplicate keyframe frame on track")
        self.keyframes.append(keyframe); self.keyframes.sort(key=lambda k:k.frame)
    def sample(self,frame:float)->Pose:
        if not self.keyframes: return Pose()
        if frame<=self.keyframes[0].frame: return self.keyframes[0].pose
        if frame>=self.keyframes[-1].frame: return self.keyframes[-1].pose
        for left,right in zip(self.keyframes,self.keyframes[1:]):
            if left.frame<=frame<=right.frame:
                if left.interpolation=="hold": return left.pose
                t=(frame-left.frame)/(right.frame-left.frame)
                if left.interpolation=="smooth": t=t*t*(3-2*t)
                a,b=left.pose,right.pose
                return Pose(lerp(a.x,b.x,t),lerp(a.y,b.y,t),lerp_angle(a.rotation,b.rotation,t),
                            lerp(a.scale_x,b.scale_x,t),lerp(a.scale_y,b.scale_y,t),
                            clamp(lerp(a.opacity,b.opacity,t),0,1))
        return self.keyframes[-1].pose

@dataclass
class Timeline:
    fps:int=24
    duration_frames:int=1
    tracks:list[Track]=field(default_factory=list)
    def __post_init__(self):
        if self.fps<1 or self.duration_frames<1: raise ValueError("fps and duration_frames must be positive")
        ids=[t.target_id for t in self.tracks]
        if len(ids)!=len(set(ids)): raise ValueError("only one track per target is allowed")
        if any(k.frame>=self.duration_frames for t in self.tracks for k in t.keyframes):
            raise ValueError("keyframe lies outside timeline duration")
    def sample(self,frame:float)->dict[str,Pose]:
        if not isfinite(frame): raise ValueError("frame must be finite")
        frame=clamp(frame,0,self.duration_frames-1)
        return {track.target_id:track.sample(frame) for track in self.tracks}
    def to_dict(self)->dict:
        return {"format":"softframe-timeline","version":1,"fps":self.fps,"duration_frames":self.duration_frames,
                "tracks":[{"target_id":t.target_id,"keyframes":[{"frame":k.frame,"interpolation":k.interpolation,
                "pose":vars(k.pose)} for k in t.keyframes]} for t in self.tracks]}
    @classmethod
    def from_dict(cls,data:dict)->"Timeline":
        if data.get("format")!="softframe-timeline": raise ValueError("not a Softframe timeline")
        tracks=[]
        for t in data.get("tracks",[]):
            keys=[Keyframe(int(k["frame"]),Pose(**k["pose"]),k.get("interpolation","linear")) for k in t.get("keyframes",[])]
            tracks.append(Track(t["target_id"],keys))
        return cls(int(data["fps"]),int(data["duration_frames"]),tracks)
