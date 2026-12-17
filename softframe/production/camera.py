"""Camera-space transforms and keyframed camera motion for shot rendering."""
from __future__ import annotations
from dataclasses import dataclass, field
from math import cos, sin, isfinite
from PIL import Image
from ..geometry import lerp, lerp_angle, clamp


@dataclass(frozen=True)
class CameraTransform:
    x: float
    y: float
    zoom: float = 1.0
    rotation: float = 0.0
    def __post_init__(self):
        if any(not isfinite(v) for v in (self.x,self.y,self.zoom,self.rotation)) or self.zoom <= 0:
            raise ValueError("camera values must be finite and zoom must be positive")

    @classmethod
    def centered(cls, width: int, height: int) -> "CameraTransform":
        return cls(width/2, height/2)

    def apply(self, image: Image.Image, output_size: tuple[int,int] | None = None) -> Image.Image:
        ow, oh = output_size or image.size
        if ow < 1 or oh < 1: raise ValueError("camera output dimensions must be positive")
        c=cos(self.rotation)/self.zoom; s=sin(self.rotation)/self.zoom
        cx,cy=ow/2,oh/2
        # Pillow's affine coefficients map destination pixels back to source pixels.
        matrix=(c,s,self.x-c*cx-s*cy,-s,c,self.y+s*cx-c*cy)
        return image.transform((ow,oh),Image.Transform.AFFINE,matrix,
                               resample=Image.Resampling.BICUBIC,
                               fillcolor=(0,0,0,0))


@dataclass(frozen=True)
class CameraKeyframe:
    frame: int
    transform: CameraTransform
    interpolation: str = "smooth"
    def __post_init__(self):
        if self.frame < 0 or self.interpolation not in {"linear","smooth","hold"}:
            raise ValueError("invalid camera keyframe")


@dataclass
class CameraTrack:
    keyframes: list[CameraKeyframe] = field(default_factory=list)
    def __post_init__(self):
        self.keyframes.sort(key=lambda k:k.frame)
        frames=[k.frame for k in self.keyframes]
        if len(frames)!=len(set(frames)): raise ValueError("duplicate camera keyframe")
    def sample(self, frame: float, default: CameraTransform) -> CameraTransform:
        if not self.keyframes: return default
        if frame <= self.keyframes[0].frame: return self.keyframes[0].transform
        if frame >= self.keyframes[-1].frame: return self.keyframes[-1].transform
        for left,right in zip(self.keyframes,self.keyframes[1:]):
            if left.frame <= frame <= right.frame:
                if left.interpolation=="hold": return left.transform
                t=(frame-left.frame)/(right.frame-left.frame)
                if left.interpolation=="smooth": t=t*t*(3-2*t)
                a,b=left.transform,right.transform
                return CameraTransform(lerp(a.x,b.x,t),lerp(a.y,b.y,t),
                    lerp(a.zoom,b.zoom,t),lerp_angle(a.rotation,b.rotation,t))
        return self.keyframes[-1].transform
