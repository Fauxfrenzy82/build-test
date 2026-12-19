"""Pressure-aware brush configuration with deterministic response curves."""
from dataclasses import dataclass
from typing import Literal
from math import isfinite

@dataclass(frozen=True)
class Brush:
    name:str="ink"
    color:tuple[int,int,int,int]=(24,22,30,255)
    size:float=3.0
    opacity:float=1.0
    hardness:float=1.0
    spacing:float=0.18
    tip:Literal["round","square","calligraphy","airbrush"]="round"
    angle_degrees:float=45.0
    aspect_ratio:float=0.28
    min_size_ratio:float=0.08
    pressure_size:bool=True
    pressure_opacity:bool=False
    pressure_curve:Literal["linear","ease-in","ease-out","smooth"]="linear"
    def __post_init__(self):
        numeric=(self.size,self.opacity,self.hardness,self.spacing,self.min_size_ratio,self.angle_degrees,self.aspect_ratio)
        if any(not isfinite(v) for v in numeric): raise ValueError("brush parameters must be finite")
        if self.size<=0: raise ValueError("brush size must be positive")
        if not 0<=self.opacity<=1: raise ValueError("opacity must be between 0 and 1")
        if not 0<=self.hardness<=1: raise ValueError("hardness must be between 0 and 1")
        if self.spacing<=0: raise ValueError("spacing must be positive")
        if self.tip not in {"round","square","calligraphy","airbrush"}: raise ValueError("unsupported brush tip")
        if not isfinite(self.angle_degrees): raise ValueError("brush angle must be finite")
        if not 0.05<=self.aspect_ratio<=1.0: raise ValueError("brush aspect ratio must be between 0.05 and 1")
        if len(self.color)!=4 or any(not 0<=c<=255 for c in self.color): raise ValueError("color must be RGBA bytes")
        if not 0<=self.min_size_ratio<=1: raise ValueError("minimum size ratio must be between 0 and 1")
        if self.pressure_curve not in {"linear","ease-in","ease-out","smooth"}: raise ValueError("unsupported pressure curve")
    def pressure_value(self,pressure:float)->float:
        p=max(0.0,min(1.0,float(pressure)))
        if self.pressure_curve=="ease-in": return p*p
        if self.pressure_curve=="ease-out": return 1-(1-p)*(1-p)
        if self.pressure_curve=="smooth": return p*p*(3-2*p)
        return p
    def size_at(self,pressure:float)->float:
        p=self.pressure_value(pressure)
        return self.size*(self.min_size_ratio+(1-self.min_size_ratio)*p) if self.pressure_size else self.size
    def opacity_at(self,pressure:float)->float:
        p=self.pressure_value(pressure)
        return self.opacity*p if self.pressure_opacity else self.opacity
