"""Deterministic crowd instancing with depth sorting and distance-aware LOD."""
from __future__ import annotations
from dataclasses import dataclass
from math import hypot
from typing import Mapping, Sequence
from PIL import Image, ImageDraw, ImageFilter


@dataclass(frozen=True)
class CrowdAgent:
    x: float
    y: float
    sprite_id: str
    scale: float = 1.0
    depth: float = 0.0
    opacity: float = 1.0
    velocity_x: float = 0.0
    velocity_y: float = 0.0
    facing: int = 1

    def validate(self) -> None:
        values = (self.x, self.y, self.scale, self.depth, self.opacity,
                  self.velocity_x, self.velocity_y)
        if not all(__import__("math").isfinite(v) for v in values):
            raise ValueError("crowd agent values must be finite")
        if self.scale <= 0 or not 0 <= self.opacity <= 1 or self.facing not in (-1, 1):
            raise ValueError("invalid crowd scale, opacity or facing")


class CrowdRenderer:
    """Composite reusable character sprites without rerendering each crowd member.

    LOD is selected from projected sprite height: full, half, quarter or silhouette.
    Sprite assets are caller-owned and can be authored 2D or rendered 3D frames.
    """
    def __init__(self, sprites: Mapping[str, Image.Image], lod_thresholds=(180, 80, 28)):
        if not sprites:
            raise ValueError("at least one crowd sprite is required")
        if len(lod_thresholds) != 3 or not (lod_thresholds[0] > lod_thresholds[1] > lod_thresholds[2] > 0):
            raise ValueError("LOD thresholds must be three descending positive values")
        self.sprites = {key: value.convert("RGBA") for key, value in sprites.items()}
        self.lod_thresholds = tuple(float(v) for v in lod_thresholds)
        self._lod_cache = {}

    def _sprite(self, key: str, target_height: int) -> Image.Image:
        if key not in self.sprites:
            raise ValueError(f"unknown crowd sprite: {key}")
        source = self.sprites[key]
        if target_height >= self.lod_thresholds[0]:
            divisor = 1
        elif target_height >= self.lod_thresholds[1]:
            divisor = 2
        elif target_height >= self.lod_thresholds[2]:
            divisor = 4
        else:
            divisor = 8
        cache_key = (key, divisor)
        if cache_key not in self._lod_cache:
            size = (max(1, source.width // divisor), max(1, source.height // divisor))
            self._lod_cache[cache_key] = source.resize(size, Image.Resampling.LANCZOS)
        return self._lod_cache[cache_key]

    def render(self, size: tuple[int, int], agents: Sequence[CrowdAgent],
               camera=(0.0, 0.0), time: float = 0.0,
               motion_blur: bool = False) -> Image.Image:
        if size[0] < 1 or size[1] < 1:
            raise ValueError("crowd canvas dimensions must be positive")
        result = Image.new("RGBA", size, (0, 0, 0, 0))
        ordered = sorted(agents, key=lambda a: (a.depth, a.y))
        for agent in ordered:
            agent.validate()
            if agent.sprite_id not in self.sprites:
                raise ValueError(f"unknown crowd sprite: {agent.sprite_id}")
            source = self.sprites[agent.sprite_id]
            height = max(1, round(source.height * agent.scale))
            sprite = self._sprite(agent.sprite_id, height)
            factor = height / sprite.height
            width = max(1, round(sprite.width * factor))
            if sprite.size != (width, height):
                sprite = sprite.resize((width, height), Image.Resampling.LANCZOS)
            if agent.facing < 0:
                sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if agent.opacity < 1:
                sprite.putalpha(sprite.getchannel("A").point(lambda a: round(a * agent.opacity)))
            x = round(agent.x + agent.velocity_x * time - camera[0] * agent.depth)
            y = round(agent.y + agent.velocity_y * time - camera[1] * agent.depth)
            if motion_blur and hypot(agent.velocity_x, agent.velocity_y) > 2:
                ghost = sprite.copy()
                ghost.putalpha(ghost.getchannel("A").point(lambda a: round(a * 0.22)))
                result.alpha_composite(ghost, (x-round(agent.velocity_x*0.08), y-round(agent.velocity_y*0.08)))
            result.alpha_composite(sprite, (x, y))
        return result
