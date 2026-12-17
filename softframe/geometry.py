"""Deterministic 2D geometry shared by drawing and animation."""
from __future__ import annotations
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Vec2:
    x: float = 0.0
    y: float = 0.0
    def __add__(self, o: "Vec2") -> "Vec2": return Vec2(self.x+o.x, self.y+o.y)
    def __sub__(self, o: "Vec2") -> "Vec2": return Vec2(self.x-o.x, self.y-o.y)
    def __mul__(self, k: float) -> "Vec2": return Vec2(self.x*k, self.y*k)
    __rmul__ = __mul__
    def length(self) -> float: return math.hypot(self.x, self.y)
    def lerp(self, o: "Vec2", t: float) -> "Vec2": return self+(o-self)*t

def clamp(v: float, lo: float, hi: float) -> float: return max(lo, min(hi, float(v)))
def lerp(a: float, b: float, t: float) -> float: return a+(b-a)*t
def lerp_angle(a: float, b: float, t: float) -> float:
    return a+((b-a+math.pi)%(2*math.pi)-math.pi)*t

def cubic_bezier(p0: Vec2,p1: Vec2,p2: Vec2,p3: Vec2,t: float)->Vec2:
    t=clamp(t,0,1); u=1-t
    return p0*(u*u*u)+p1*(3*u*u*t)+p2*(3*u*t*t)+p3*(t*t*t)

def sample_bezier(points: tuple[Vec2,Vec2,Vec2,Vec2], steps: int=24)->list[Vec2]:
    if steps<1: raise ValueError("steps must be >= 1")
    return [cubic_bezier(*points,i/steps) for i in range(steps+1)]

def catmull_rom(points: list[Vec2], samples_per_segment: int=12)->list[Vec2]:
    if samples_per_segment<1: raise ValueError("samples_per_segment must be >= 1")
    if len(points)<2: return list(points)
    p=[points[0],*points,points[-1]]; out=[]
    for i in range(1,len(p)-2):
        a,b,c,d=p[i-1:i+3]
        for j in range(samples_per_segment):
            t=j/samples_per_segment; t2=t*t; t3=t2*t
            out.append(Vec2(.5*((2*b.x)+(-a.x+c.x)*t+(2*a.x-5*b.x+4*c.x-d.x)*t2+(-a.x+3*b.x-3*c.x+d.x)*t3),
                            .5*((2*b.y)+(-a.y+c.y)*t+(2*a.y-5*b.y+4*c.y-d.y)*t2+(-a.y+3*b.y-3*c.y+d.y)*t3)))
    out.append(points[-1]); return out
