"""Brush configuration; pressure is applied per stroke sample, not baked into assets."""
from dataclasses import dataclass
from typing import Literal

@dataclass(frozen=True)
class Brush:
    name: str="ink"
    color: tuple[int,int,int,int]=(24,22,30,255)
    size: float=3.0
    opacity: float=1.0
    hardness: float=1.0
    spacing: float=0.18
    tip: Literal["round","square"]="round"
    def __post_init__(self):
        if self.size<=0: raise ValueError("brush size must be positive")
        if not 0<=self.opacity<=1: raise ValueError("opacity must be between 0 and 1")
        if not 0<=self.hardness<=1: raise ValueError("hardness must be between 0 and 1")
        if self.spacing<=0: raise ValueError("spacing must be positive")
        if len(self.color)!=4 or any(not 0<=c<=255 for c in self.color): raise ValueError("color must be RGBA bytes")
