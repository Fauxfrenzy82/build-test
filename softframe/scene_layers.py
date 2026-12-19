"""Depth-aware compositing for complex 2D/3D anime scene layers."""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite
from typing import Sequence
from PIL import Image, ImageFilter, ImageChops


@dataclass
class SceneLayer:
    name: str
    image: Image.Image
    depth: float = 0.0
    opacity: float = 1.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    parallax: float = 1.0
    blur: float = 0.0
    visible: bool = True

    def validate(self):
        if not self.name:
            raise ValueError("scene layer name cannot be empty")
        values = (self.depth, self.opacity, self.offset_x, self.offset_y, self.parallax, self.blur)
        if not all(isfinite(v) for v in values):
            raise ValueError("scene layer parameters must be finite")
        if not 0 <= self.opacity <= 1 or self.parallax < 0 or self.blur < 0:
            raise ValueError("invalid layer opacity, parallax or blur")


class SceneCompositor:
    """Back-to-front scene compositor with camera parallax, opacity and depth blur."""
    def __init__(self, width: int, height: int, background=(0, 0, 0, 0)):
        if width < 1 or height < 1:
            raise ValueError("scene dimensions must be positive")
        self.width, self.height, self.background = width, height, background

    def render(self, layers: Sequence[SceneLayer], camera=(0.0, 0.0),
               focus_depth: float | None = None, depth_blur: float = 0.0) -> Image.Image:
        if depth_blur < 0 or not isfinite(depth_blur):
            raise ValueError("depth_blur must be finite and non-negative")
        result = Image.new("RGBA", (self.width, self.height), self.background)
        names = [layer.name for layer in layers]
        if len(names) != len(set(names)):
            raise ValueError("scene layer names must be unique")
        for layer in sorted(layers, key=lambda item: item.depth):
            layer.validate()
            if not layer.visible or layer.opacity <= 0:
                continue
            image = layer.image.convert("RGBA")
            if layer.blur:
                image = image.filter(ImageFilter.GaussianBlur(layer.blur))
            if focus_depth is not None and depth_blur:
                image = image.filter(ImageFilter.GaussianBlur(abs(layer.depth-focus_depth)*depth_blur))
            if layer.opacity < 1:
                image.putalpha(image.getchannel("A").point(lambda a: round(a*layer.opacity)))
            x = round(layer.offset_x-camera[0]*layer.parallax)
            y = round(layer.offset_y-camera[1]*layer.parallax)
            result.alpha_composite(image, (x, y))
        return result
