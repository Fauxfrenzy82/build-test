"""Non-destructive affine transforms for editable vector paths."""
from __future__ import annotations
from dataclasses import dataclass
from math import cos,sin
from .paths import Path, PathCommand
from ..geometry import Vec2

@dataclass(frozen=True)
class Affine2D:
    a:float=1; b:float=0; c:float=0; d:float=1; tx:float=0; ty:float=0
    def apply(self,p:Vec2)->Vec2: return Vec2(self.a*p.x+self.c*p.y+self.tx,self.b*p.x+self.d*p.y+self.ty)
    @classmethod
    def translation(cls,x:float,y:float)->"Affine2D": return cls(tx=x,ty=y)
    @classmethod
    def scale(cls,x:float,y:float|None=None,origin:Vec2=Vec2())->"Affine2D":
        y=x if y is None else y
        return cls(x,0,0,y,origin.x*(1-x),origin.y*(1-y))
    @classmethod
    def rotation(cls,radians:float,origin:Vec2=Vec2())->"Affine2D":
        c=cos(radians); s=sin(radians)
        return cls(c,s,-s,c,origin.x-c*origin.x+s*origin.y,origin.y-s*origin.x-c*origin.y)
    def then(self,other:"Affine2D")->"Affine2D":
        return Affine2D(other.a*self.a+other.c*self.b,other.b*self.a+other.d*self.b,
                        other.a*self.c+other.c*self.d,other.b*self.c+other.d*self.d,
                        other.a*self.tx+other.c*self.ty+other.tx,other.b*self.tx+other.d*self.ty+other.ty)

def transform_path(path:Path,matrix:Affine2D)->Path:
    return Path([PathCommand(c.op,tuple(matrix.apply(p) for p in c.points)) for c in path.commands],
                path.fill,path.stroke,path.stroke_width)
