"""Stroke construction, pressure sampling, stabilization and bilateral symmetry."""
from __future__ import annotations
from dataclasses import dataclass
from math import hypot
from .brush import Brush

@dataclass(frozen=True)
class StrokePoint:
    x:float
    y:float
    pressure:float=1.0
    def as_list(self)->list[float]: return [self.x,self.y,max(0.0,min(1.0,self.pressure))]

class StrokeBuilder:
    def __init__(self,brush:Brush,spacing:float|None=None,mirror_x:float|None=None,
                 mirror_y:float|None=None,stabilization:float=0.0):
        self.brush=brush; self.spacing=spacing if spacing is not None else max(.5,brush.size*brush.spacing)
        if self.spacing<=0: raise ValueError("spacing must be positive")
        if not 0<=stabilization<1: raise ValueError("stabilization must be in [0, 1)")
        self.stabilization=stabilization
        self.mirror_x=mirror_x; self.mirror_y=mirror_y
        self.points:list[StrokePoint]=[]; self._filtered:StrokePoint|None=None
    def add(self,x:float,y:float,pressure:float=1.0)->None:
        raw=StrokePoint(float(x),float(y),max(0.0,min(1.0,float(pressure))))
        if self._filtered is None:
            self._filtered=raw; self.points.append(raw); return
        previous=self._filtered; k=1.0-self.stabilization
        p=StrokePoint(previous.x+(raw.x-previous.x)*k,
                      previous.y+(raw.y-previous.y)*k,
                      previous.pressure+(raw.pressure-previous.pressure)*k)
        self._filtered=p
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
        if len(self.points)<1: return []
        brush={"name":self.brush.name,"color":list(self.brush.color),"size":self.brush.size,
               "opacity":self.brush.opacity,"hardness":self.brush.hardness,"spacing":self.brush.spacing,"tip":self.brush.tip,
               "min_size_ratio":self.brush.min_size_ratio,"pressure_size":self.brush.pressure_size,
               "pressure_opacity":self.brush.pressure_opacity,"pressure_curve":self.brush.pressure_curve,
               "angle_degrees":self.brush.angle_degrees,"aspect_ratio":self.brush.aspect_ratio}
        base={"type":"stroke","brush":brush,"points":[p.as_list() for p in self.points]}
        result=[base]
        if self.mirror_x is not None:
            result.append({**base,"points":[[2*self.mirror_x-p.x,p.y,p.pressure] for p in self.points]})
        if self.mirror_y is not None:
            result.append({**base,"points":[[p.x,2*self.mirror_y-p.y,p.pressure] for p in self.points]})
        if self.mirror_x is not None and self.mirror_y is not None:
            result.append({**base,"points":[[2*self.mirror_x-p.x,2*self.mirror_y-p.y,p.pressure] for p in self.points]})
        return result
