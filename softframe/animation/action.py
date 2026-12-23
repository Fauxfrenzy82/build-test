"""Layered character acting: deterministic override/additive pose composition.

This adapts production-style action layering to Softframe's existing 2D rigs.
Layers are data, can be masked to selected bones, and never mutate source poses.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from typing import Literal

from ..geometry import clamp, lerp, lerp_angle
from .timeline import Pose

BlendMode = Literal["override", "additive"]


@dataclass(frozen=True)
class ActionLayer:
    name: str
    poses: dict[str, Pose]
    mode: BlendMode = "override"
    weight: float = 1.0
    priority: int = 0
    mask: frozenset[str] | None = None
    start_frame: int = 0
    end_frame: int | None = None
    fade_in: int = 0
    fade_out: int = 0
    id: str = ""

    def __post_init__(self):
        if not self.name.strip():
            raise ValueError("action layer name cannot be blank")
        if self.mode not in ("override", "additive"):
            raise ValueError("action layer mode must be override or additive")
        if not isfinite(self.weight) or not 0 <= self.weight <= 1:
            raise ValueError("action layer weight must be between 0 and 1")
        if self.start_frame < 0 or (self.end_frame is not None and self.end_frame < self.start_frame):
            raise ValueError("invalid action layer frame range")
        if self.fade_in < 0 or self.fade_out < 0:
            raise ValueError("fade lengths cannot be negative")
        if self.mask is not None and any(not item for item in self.mask):
            raise ValueError("bone masks cannot contain blank IDs")

    def weight_at(self, frame: int) -> float:
        if frame < self.start_frame or (self.end_frame is not None and frame > self.end_frame):
            return 0.0
        weight = self.weight
        elapsed = frame - self.start_frame
        if self.fade_in:
            weight *= clamp(elapsed / self.fade_in, 0.0, 1.0)
        if self.fade_out and self.end_frame is not None:
            remaining = self.end_frame - frame
            weight *= clamp(remaining / self.fade_out, 0.0, 1.0)
        return weight


def _override(base: Pose, target: Pose, weight: float) -> Pose:
    return Pose(
        lerp(base.x, target.x, weight),
        lerp(base.y, target.y, weight),
        lerp_angle(base.rotation, target.rotation, weight),
        lerp(base.scale_x, target.scale_x, weight),
        lerp(base.scale_y, target.scale_y, weight),
        clamp(lerp(base.opacity, target.opacity, weight), 0.0, 1.0),
    )


def _additive(base: Pose, delta: Pose, weight: float) -> Pose:
    return Pose(
        base.x + delta.x * weight,
        base.y + delta.y * weight,
        base.rotation + delta.rotation * weight,
        base.scale_x * lerp(1.0, delta.scale_x, weight),
        base.scale_y * lerp(1.0, delta.scale_y, weight),
        clamp(base.opacity * lerp(1.0, delta.opacity, weight), 0.0, 1.0),
    )


@dataclass
class ActionStack:
    """Compose base timeline poses with sorted, masked acting layers."""
    layers: list[ActionLayer] = field(default_factory=list)

    def add(self, layer: ActionLayer) -> None:
        if layer.id and any(existing.id == layer.id for existing in self.layers):
            raise ValueError(f"duplicate action layer ID: {layer.id}")
        self.layers.append(layer)
        self.layers.sort(key=lambda item: (item.priority, item.name, item.id))

    def evaluate(self, base: dict[str, Pose] | None, frame: int) -> dict[str, Pose]:
        if frame < 0:
            raise ValueError("frame cannot be negative")
        result = dict(base or {})
        for layer in sorted(self.layers, key=lambda item: (item.priority, item.name, item.id)):
            weight = layer.weight_at(frame)
            if weight <= 0:
                continue
            for bone_id, pose in sorted(layer.poses.items()):
                if layer.mask is not None and bone_id not in layer.mask:
                    continue
                current = result.get(bone_id, Pose())
                result[bone_id] = (_override(current, pose, weight) if layer.mode == "override"
                                   else _additive(current, pose, weight))
        return result
