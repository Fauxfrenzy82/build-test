"""Deterministic procedural 2D gait for editable Softframe character rigs."""
from __future__ import annotations
from math import isfinite, pi, sin, cos
from ..character import CharacterModel
from .timeline import Pose


def walk_cycle_2d(character: CharacterModel, frame: int, fps: int = 12,
                  stride: float = 0.42, knee_bend: float = 0.48,
                  arm_swing: float = 0.34, body_bob: float = 1.5) -> dict[str, Pose]:
    """Create a looping 2D walk pose mapped to the character's actual bone IDs.

    The rig should contain root, spine, left/right thigh, shin, foot,
    upper_arm and forearm bones. Missing optional bones are safely ignored.
    """
    values = (stride, knee_bend, arm_swing, body_bob)
    if frame < 0 or fps < 1 or any(not isfinite(v) for v in values):
        raise ValueError("invalid 2D gait parameters")
    if stride < 0 or knee_bend < 0 or arm_swing < 0 or body_bob < 0:
        raise ValueError("gait amplitudes cannot be negative")
    phase = 2*pi*(frame % fps)/fps
    swing = sin(phase)
    opposite = sin(phase + pi)
    lift_left = max(0.0, cos(phase))
    lift_right = max(0.0, cos(phase + pi))
    bob = body_bob * abs(cos(2*phase))
    by_name = {bone.name: bone.id for bone in character.bones}
    named = {
        "root": Pose(y=bob),
        "spine": Pose(rotation=0.025*swing),
        "left_thigh": Pose(rotation=stride*swing),
        "right_thigh": Pose(rotation=stride*opposite),
        "left_shin": Pose(rotation=-knee_bend*lift_left),
        "right_shin": Pose(rotation=-knee_bend*lift_right),
        "left_foot": Pose(rotation=0.12*lift_left),
        "right_foot": Pose(rotation=0.12*lift_right),
        "left_upper_arm": Pose(rotation=-arm_swing*swing),
        "right_upper_arm": Pose(rotation=-arm_swing*opposite),
        "left_forearm": Pose(rotation=-0.10*max(0.0, -swing)),
        "right_forearm": Pose(rotation=-0.10*max(0.0, -opposite)),
        "head": Pose(rotation=-0.012*swing),
    }
    return {by_name[name]: pose for name, pose in named.items() if name in by_name}
