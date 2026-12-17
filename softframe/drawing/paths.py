"""Serializable vector paths with cubic curves and explicit closure."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal
from ..geometry import Vec2, sample_bezier, catmull_rom

@dataclass
class PathCommand:
    op: Literal["move","line","cubic","close"]
    points: tuple[Vec2,...]=()

@dataclass
class Path:
    commands: list[PathCommand]=field(default_factory=list)
    fill: tuple[int,int,int,int] | None=None
    stroke: tuple[int,int,int,int] | None=(20,20,28,255)
    stroke_width: float=2.0
    def move_to(self,x:float,y:float)->"Path": self.commands.append(PathCommand("move",(Vec2(x,y),))); return self
    def line_to(self,x:float,y:float)->"Path": self.commands.append(PathCommand("line",(Vec2(x,y),))); return self
    def cubic_to(self,c1:Vec2,c2:Vec2,end:Vec2)->"Path": self.commands.append(PathCommand("cubic",(c1,c2,end))); return self
    def close(self)->"Path": self.commands.append(PathCommand("close")); return self
    def points(self,curve_steps:int=16)->list[Vec2]:
        if curve_steps<1: raise ValueError("curve_steps must be >= 1")
        result=[]; current=None; start=None
        for cmd in self.commands:
            if cmd.op=="move":
                current=cmd.points[0]; start=current; result.append(current)
            elif cmd.op=="line":
                if current is None: raise ValueError("Path must begin with move_to")
                current=cmd.points[0]; result.append(current)
            elif cmd.op=="cubic":
                if current is None: raise ValueError("Path must begin with move_to")
                c1,c2,end=cmd.points
                result.extend(sample_bezier((current,c1,c2,end),curve_steps)[1:]); current=end
            elif cmd.op=="close" and start is not None:
                if result and result[-1]!=start: result.append(start)
                current=start
        return result
    def smooth_from(self,points:list[Vec2],samples_per_segment:int=12)->"Path":
        sampled=catmull_rom(points,samples_per_segment)
        if sampled:
            self.move_to(sampled[0].x,sampled[0].y)
            for p in sampled[1:]: self.line_to(p.x,p.y)
        return self
    def to_dict(self)->dict:
        return {"type":"path","fill":self.fill,"stroke":self.stroke,"stroke_width":self.stroke_width,
                "commands":[{"op":c.op,"points":[[p.x,p.y] for p in c.points]} for c in self.commands]}
    @classmethod
    def from_dict(cls,data:dict)->"Path":
        commands=[]
        for item in data.get("commands",[]):
            op=item["op"]; pts=tuple(Vec2(float(p[0]),float(p[1])) for p in item.get("points",[]))
            if op not in {"move","line","cubic","close"}: raise ValueError(f"unsupported path command: {op}")
            expected={"move":1,"line":1,"cubic":3,"close":0}[op]
            if len(pts)!=expected: raise ValueError(f"{op} command expects {expected} points")
            commands.append(PathCommand(op,pts))
        def rgba(value):
            return tuple(int(c) for c in value) if value is not None else None
        return cls(commands,rgba(data.get("fill")),rgba(data.get("stroke")),float(data.get("stroke_width",2)))
