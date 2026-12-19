"""Proportion guides and non-destructive joint limits for 2D character posing.

These tools provide measurable construction guides; they do not claim to infer
anatomy from pixels or replace an artist's authored silhouette.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from math import isfinite
from .geometry import Vec2, clamp
from .character import Bone, CharacterModel
from .drawing.document import DrawingDocument, DrawingLayer
from .drawing.paths import Path as DrawingPath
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
        ("jaw", Vec2(points["head_center"].x, points["chin"].y-head_h*.12), head_h*.2, "head"),
        ("left_eye", Vec2(points["head_center"].x-head_h*.18, points["head_center"].y+head_h*.05), head_h*.1, "head"),
        ("right_eye", Vec2(points["head_center"].x+head_h*.18, points["head_center"].y+head_h*.05), head_h*.1, "head"),
        ("left_brow", Vec2(points["head_center"].x-head_h*.18, points["head_center"].y-head_h*.12), head_h*.12, "head"),
        ("right_brow", Vec2(points["head_center"].x+head_h*.18, points["head_center"].y-head_h*.12), head_h*.12, "head"),
        ("left_upper_arm", points["left_shoulder"], head_h*.75, "spine"),
        ("left_forearm", Vec2(points["left_shoulder"].x-.95*head_h, points["left_shoulder"].y+1.0*head_h), head_h*.8, "left_upper_arm"),
        ("left_hand", Vec2(points["left_shoulder"].x-1.8*head_h, points["left_shoulder"].y+1.75*head_h), head_h*.35, "left_forearm"),
        ("right_upper_arm", points["right_shoulder"], head_h*.75, "spine"),
        ("right_forearm", Vec2(points["right_shoulder"].x+.95*head_h, points["right_shoulder"].y+1.0*head_h), head_h*.8, "right_upper_arm"),
        ("right_hand", Vec2(points["right_shoulder"].x+1.8*head_h, points["right_shoulder"].y+1.75*head_h), head_h*.35, "right_forearm"),
        ("left_leg", points["left_hip"], profile.leg_heads*head_h*.52, "root"),
        ("left_thigh", points["left_hip"], head_h*.95, "left_leg"),
        ("left_shin", Vec2(points["left_hip"].x-.08*head_h, points["left_hip"].y+1.75*head_h), head_h*1.75, "left_thigh"),
        ("left_foot", Vec2(points["left_ankle"].x, points["left_ankle"].y), head_h*.5, "left_shin"),
        ("right_leg", points["right_hip"], profile.leg_heads*head_h*.52, "root"),
        ("right_thigh", points["right_hip"], head_h*.95, "right_leg"),
        ("right_shin", Vec2(points["right_hip"].x+.08*head_h, points["right_hip"].y+1.75*head_h), head_h*1.75, "right_thigh"),
        ("right_foot", Vec2(points["right_ankle"].x, points["right_ankle"].y), head_h*.5, "right_shin"),
    ]
    bones=[]; ids={}
    for bone_name, pivot, length, parent in specs:
        bone=Bone(bone_name, pivot, length, ids.get(parent))
        bones.append(bone); ids[bone_name]=bone.id
    return CharacterModel(name, width, height, bones=bones)


def create_figure_guide_document(width: int, height: int,
                                 profile: AnatomyProfile | None = None,
                                 head_height: float | None = None,
                                 origin: Vec2 | None = None) -> DrawingDocument:
    """Create an editable vector construction sheet from an anatomy profile."""
    if width < 1 or height < 1:
        raise ValueError("canvas dimensions must be positive")
    profile=profile or AnatomyProfile()
    head_height=float(head_height if head_height is not None else height/profile.total_height_heads)
    origin=origin or Vec2(width/2,max(0.0,(height-profile.total_height_heads*head_height)/2))
    points=profile.landmarks(origin,head_height)
    unit=head_height/profile.head_units
    guide=DrawingLayer("Proportion construction",elements=[])
    accent=DrawingLayer("Joint landmarks",opacity=.9,elements=[])
    def line(start: Vec2,end: Vec2,color=(80,125,160,210),stroke=1.25):
        path=DrawingPath(stroke=color,stroke_width=stroke).move_to(start.x,start.y).line_to(end.x,end.y)
        guide.elements.append(path.to_dict())
    def ellipse(cx,cy,ew,eh,color=(100,145,175,70),outline=(70,110,145,210)):
        guide.elements.append({"type":"ellipse","bounds":[cx-ew/2,cy-eh/2,ew,eh],
                               "fill":list(color),"stroke":list(outline),"stroke_width":1.2})
    head=points["head_center"]
    ellipse(head.x,head.y,unit*.78,head_height*.96,(220,185,150,65))
    rib_y=points["sternum"].y
    ellipse(width/2,rib_y,profile.shoulder_width_heads*unit*.82,
            profile.torso_heads*unit*.68,(135,175,195,65))
    pelvis=points["pelvis_center"]
    ellipse(pelvis.x,pelvis.y,profile.pelvis_width_heads*unit,
            unit*.58,(170,155,195,65))
    for start,end in [
        (points["head_center"],points["neck"]),
        (points["neck"],points["sternum"]),
        (points["sternum"],points["pelvis_center"]),
        (points["left_shoulder"],points["right_shoulder"]),
        (points["left_shoulder"],points["left_shoulder"]+Vec2(-.95*unit,1.65*unit)),
        (points["right_shoulder"],points["right_shoulder"]+Vec2(.95*unit,1.65*unit)),
        (points["left_hip"],points["left_ankle"]),
        (points["right_hip"],points["right_ankle"]),
    ]: line(start,end)
    for key in ("head_center","neck","sternum","pelvis_center","left_shoulder",
                "right_shoulder","left_hip","right_hip","left_ankle","right_ankle"):
        point=points[key]; radius=max(2.0,unit*.055)
        accent.elements.append({"type":"ellipse","bounds":[point.x-radius,point.y-radius,
            radius*2,radius*2],"fill":[230,115,95,210],"stroke":[255,245,230,230],"stroke_width":.8})
    return DrawingDocument(width,height,name="Figure construction guide",
                           layers=[guide,accent])
