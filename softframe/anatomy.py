"""Proportion guides and non-destructive joint limits for 2D character posing.

These tools provide measurable construction guides; they do not claim to infer
anatomy from pixels or replace an artist's authored silhouette.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from math import isfinite
from .geometry import Vec2, clamp
from .character import Bone, CharacterModel
from .animation.timeline import Pose


@dataclass(frozen=True)
class AnatomyProfile:
    """Stylized full-body proportions expressed in head-height units."""
    head_units: float = 1.0
    total_height_heads: float = 7.5
    shoulder_width_heads: float = 2.0
    pelvis_width_heads: float = 1.35
    torso_heads: float = 2.0
    arm_span_heads: float = 7.0
    leg_heads: float = 3.5

    def __post_init__(self):
        values = (self.head_units, self.total_height_heads, self.shoulder_width_heads,
                  self.pelvis_width_heads, self.torso_heads, self.arm_span_heads, self.leg_heads)
        if any(not isfinite(v) or v <= 0 for v in values):
            raise ValueError("anatomy proportions must be finite and positive")
        if self.torso_heads + self.leg_heads + self.head_units > self.total_height_heads * 1.35:
            raise ValueError("proportions exceed plausible construction bounds")

    def landmarks(self, origin: Vec2, head_height: float) -> dict[str, Vec2]:
        if not isfinite(head_height) or head_height <= 0:
            raise ValueError("head_height must be finite and positive")
        u = head_height / self.head_units
        shoulder_y = origin.y + head_height * 1.15
        hip_y = shoulder_y + self.torso_heads * u
        ankle_y = origin.y + self.total_height_heads * u
        cx = origin.x
        return {
            "head_top": origin,
            "head_center": Vec2(cx, origin.y + head_height / 2),
            "chin": Vec2(cx, origin.y + head_height),
            "neck": Vec2(cx, shoulder_y - .08 * u),
            "left_shoulder": Vec2(cx - self.shoulder_width_heads*u/2, shoulder_y),
            "right_shoulder": Vec2(cx + self.shoulder_width_heads*u/2, shoulder_y),
            "sternum": Vec2(cx, shoulder_y + .55*self.torso_heads*u),
            "pelvis_center": Vec2(cx, hip_y),
            "left_hip": Vec2(cx - self.pelvis_width_heads*u/2, hip_y),
            "right_hip": Vec2(cx + self.pelvis_width_heads*u/2, hip_y),
            "left_ankle": Vec2(cx - .22*u, ankle_y),
            "right_ankle": Vec2(cx + .22*u, ankle_y),
            "wrist_span": Vec2(cx + self.arm_span_heads*u/2, shoulder_y + .45*u),
        }


@dataclass(frozen=True)
class JointLimit:
    min_rotation: float = -2.8
    max_rotation: float = 2.8
    min_scale: float = .25
    max_scale: float = 2.5
    max_translation: float = 1000.0
    def __post_init__(self):
        if self.min_rotation > self.max_rotation or self.min_scale <= 0 or self.min_scale > self.max_scale or self.max_translation < 0:
            raise ValueError("invalid joint limit range")


@dataclass
class PoseConstraintSet:
    limits: dict[str, JointLimit] = field(default_factory=dict)

    def validate(self, character: CharacterModel) -> None:
        known = {bone.id for bone in character.bones}
        unknown = set(self.limits) - known
        if unknown:
            raise ValueError(f"joint limits reference unknown bones: {sorted(unknown)}")

    def apply(self, character: CharacterModel, poses: dict[str, Pose] | None = None) -> dict[str, Pose]:
        self.validate(character)
        source = poses or {}
        result = {}
        for bone in character.bones:
            pose = source.get(bone.id, Pose())
            limit = self.limits.get(bone.id, JointLimit())
            values = (pose.x, pose.y, pose.rotation, pose.scale_x, pose.scale_y, pose.opacity)
            if any(not isfinite(v) for v in values):
                raise ValueError(f"non-finite pose value for bone {bone.name}")
            result[bone.id] = Pose(
                x=clamp(pose.x, -limit.max_translation, limit.max_translation),
                y=clamp(pose.y, -limit.max_translation, limit.max_translation),
                rotation=clamp(pose.rotation, limit.min_rotation, limit.max_rotation),
                scale_x=clamp(pose.scale_x, limit.min_scale, limit.max_scale),
                scale_y=clamp(pose.scale_y, limit.min_scale, limit.max_scale),
                opacity=clamp(pose.opacity, 0.0, 1.0),
            )
        unknown_poses = set(source) - {bone.id for bone in character.bones}
        if unknown_poses:
            raise ValueError(f"poses reference unknown bones: {sorted(unknown_poses)}")
        return result


def build_humanoid_skeleton(name: str, width: int, height: int,
                            profile: AnatomyProfile | None = None) -> CharacterModel:
    """Create a proportion-driven editable skeleton guide with no artwork attached."""
    if width < 1 or height < 1:
        raise ValueError("canvas dimensions must be positive")
    profile = profile or AnatomyProfile()
    head_h = height / profile.total_height_heads
    points = profile.landmarks(Vec2(width/2, max(0.0, (height-profile.total_height_heads*head_h)/2)), head_h)
    specs = [
        ("root", points["pelvis_center"], 0.0, None),
        ("spine", points["sternum"], (points["sternum"]-points["pelvis_center"]).length(), "root"),
        ("neck", points["neck"], head_h*.35, "spine"),
        ("head", points["head_center"], head_h*.5, "neck"),
        ("left_upper_arm", points["left_shoulder"], head_h*.75, "spine"),
        ("right_upper_arm", points["right_shoulder"], head_h*.75, "spine"),
        ("left_leg", points["left_hip"], profile.leg_heads*head_h*.52, "root"),
        ("right_leg", points["right_hip"], profile.leg_heads*head_h*.52, "root"),
    ]
    bones=[]; ids={}
    for bone_name, pivot, length, parent in specs:
        bone=Bone(bone_name, pivot, length, ids.get(parent))
        bones.append(bone); ids[bone_name]=bone.id
    return CharacterModel(name, width, height, bones=bones)
