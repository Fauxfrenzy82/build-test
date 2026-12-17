"""Stroke construction, pressure sampling and optional bilateral symmetry."""
from __future__ import annotations
from dataclasses import dataclass
from math import hypot
from .brush import Brush

@dataclass(frozen=True)
class StrokePoint:
    x:float
    y:float
    pressure:float=1.0
    def as_list(self)->list[float]: return [self.x,self.y,max(0.0,min(2.0,self.pressure))]

class StrokeBuilder:
    def __init__(self,brush:Brush,spacing:float|None=None,mirror_x:float|None=None,mirror_y:float|None=None):
        self.brush=brush; self.spacing=spacing if spacing is not None else max(0.5,brush.size*brush.spacing)
        if self.spacing<=0: raise ValueError("spacing must be positive")
        self.mirror_x=mirror_x; self.mirror_y=mirror_y; self.points:list[StrokePoint]=[]
    def add(self,x:float,y:float,pressure:float=1.0)->None:
        p=StrokePoint(float(x),float(y),max(0.0,min(2.0,float(pressure))))
        if not self.points: self.points.append(p); return
        last=self.points[-1]; distance=hypot(p.x-last.x,p.y-last.y)
        if distance==0: self.points[-1]=p; return
        count=max(1,int(distance/self.spacing))
        for i in range(1,count+1):
            t=min(1.0,i*self.spacing/distance)
            if i==count and t<1: continue
            self.points.append(StrokePoint(last.x+(p.x-last.x)*t,last.y+(p.y-last.y)*t,
                                           last.pressure+(p.pressure-last.pressure)*t))
        if self.points[-1]!=p: self.points.append(p)
    def elements(self)->list[dict]:
        if len(self.points)<2: return []
        brush={"name":self.brush.name,"color":list(self.brush.color),"size":self.brush.size,
               "opacity":self.brush.opacity,"hardness":self.brush.hardness,"spacing":self.brush.spacing,"tip":self.brush.tip,
               "min_size_ratio":self.brush.min_size_ratio,"pressure_size":self.brush.pressure_size,
               "pressure_opacity":self.brush.pressure_opacity,"pressure_curve":self.brush.pressure_curve}
        base={"type":"stroke","brush":brush,"points":[p.as_list() for p in self.points]}
        result=[base]
        if self.mirror_x is not None:
            result.append({**base,"points":[[2*self.mirror_x-p.x,p.y,p.pressure] for p in self.points]})
        if self.mirror_y is not None:
            result.append({**base,"points":[[p.x,2*self.mirror_y-p.y,p.pressure] for p in self.points]})
        if self.mirror_x is not None and self.mirror_y is not None:
            result.append({**base,"points":[[2*self.mirror_x-p.x,2*self.mirror_y-p.y,p.pressure] for p in self.points]})
        return result
