"""Performance-driven motion synthesis for articulated 2D characters.

This module composes locomotion, anticipation, action, recovery and secondary
motion into one deterministic pose. It deliberately operates on named rig
semantics rather than assuming bone IDs or a fixed character asset.
"""
from __future__ import annotations

from math import cos, pi, sin
from typing import Mapping

from .timeline import Pose
from .gait import walk_cycle_2d


def _smooth01(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def _mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _merge_pose(base: Pose, additive: Pose, weight: float) -> Pose:
    return Pose(
        x=base.x + additive.x * weight,
        y=base.y + additive.y * weight,
        rotation=base.rotation + additive.rotation * weight,
        scale_x=_mix(base.scale_x, additive.scale_x, weight),
        scale_y=_mix(base.scale_y, additive.scale_y, weight),
        opacity=_mix(base.opacity, additive.opacity, weight),
    )


def performance_pose(character, frame: int, fps: int = 24,
                     cycle_frames: int = 24) -> dict[str, Pose]:
    """Produce a 6-second walk-to-sprint-to-leap-and-strike performance.

    Frame ranges are normalized to the requested FPS:
      0-1.5s approach; 1.5-2.5s accelerate; 2.5-3.5s leap/strike;
      3.5-4.5s airborne follow-through; 4.5-6s landing/recovery.
    """
    if frame < 0 or fps < 1 or cycle_frames < 4:
        raise ValueError("frame must be non-negative and rates positive")
    t = frame / fps
    names = {bone.name: bone.id for bone in character.bones}
    poses = walk_cycle_2d(character, frame, cycle_frames,
                          stride=0.38 if t < 1.5 else 0.58,
                          knee_bend=0.58, arm_swing=0.30, body_bob=1.25)

    # Build additive acting layers by semantic bone name.
    action: dict[str, Pose] = {}
    def put(name: str, pose: Pose) -> None:
        if name in names:
            action[names[name]] = pose

    # Anticipation: compress, counter-rotate, draw the striking arm back.
    anticipation = _smooth01((t - 2.05) / 0.32) * (1 - _smooth01((t - 2.55) / 0.22))
    # Strike extension and torso rotation peak, then ease into follow-through.
    strike = _smooth01((t - 2.48) / 0.18) * (1 - _smooth01((t - 3.15) / 0.38))
    follow = _smooth01((t - 3.05) / 0.28) * (1 - _smooth01((t - 4.05) / 0.5))
    landing = _smooth01((t - 4.15) / 0.22) * (1 - _smooth01((t - 5.15) / 0.55))

    put("root", Pose(y=-9 * anticipation - 17 * strike + 5 * landing,
                     x=9 * strike))
    put("spine", Pose(rotation=-0.22 * anticipation + 0.48 * strike
                      - 0.18 * follow + 0.12 * landing,
                      scale_y=1.0 - 0.035 * anticipation + 0.025 * follow))
    put("head", Pose(rotation=0.12 * anticipation - 0.20 * strike
                     + 0.10 * follow))
    put("right_upper_arm", Pose(rotation=-0.92 * anticipation + 1.18 * strike
                                + 0.32 * follow))
    put("right_forearm", Pose(rotation=-0.72 * anticipation - 0.48 * strike
                              + 0.26 * follow))
    put("right_hand", Pose(rotation=0.10 * strike))
    put("left_upper_arm", Pose(rotation=0.48 * anticipation - 0.62 * strike
                               - 0.18 * follow))
    put("left_forearm", Pose(rotation=-0.28 * anticipation + 0.52 * strike))
    put("left_thigh", Pose(rotation=-0.45 * strike + 0.22 * follow))
    put("right_thigh", Pose(rotation=0.68 * strike - 0.30 * follow))
    put("left_shin", Pose(rotation=-0.78 * strike + 0.20 * landing))
    put("right_shin", Pose(rotation=-0.22 * strike - 0.52 * follow
                           - 0.62 * landing))
    put("left_foot", Pose(rotation=0.30 * strike - 0.12 * landing))
    put("right_foot", Pose(rotation=-0.24 * follow + 0.18 * landing))

    # Secondary motion: head/hair/torso lag behind the primary action.
    secondary = sin(2 * pi * t * 2.2) * (0.035 + 0.07 * follow)
    put("head", _merge_pose(action.get(names.get("head", ""), Pose()),
                            Pose(rotation=secondary), 1.0)
        if "head" in names else Pose())

    for bone_id, extra in action.items():
        poses[bone_id] = _merge_pose(poses.get(bone_id, Pose()), extra, 1.0)

    # Blend out locomotion during the airborne attack and recovery.
    locomotion_weight = 1.0 - max(strike, follow) * 0.78
    for bone in character.bones:
        if bone.name in {"left_thigh", "right_thigh", "left_shin", "right_shin",
                         "left_upper_arm", "right_upper_arm"}:
            p = poses.get(bone.id, Pose())
            poses[bone.id] = Pose(p.x, p.y, p.rotation * locomotion_weight,
                                  p.scale_x, p.scale_y, p.opacity)
    return poses
