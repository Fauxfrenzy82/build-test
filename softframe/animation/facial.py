"""Procedural facial-expression controls for layered 2D character artwork."""
from __future__ import annotations
from math import isfinite
from ..character import CharacterModel
from .timeline import Pose

_PRESETS = {
    "neutral": (0.0, 0.0, 0.0),
    "happy": (-0.12, -0.10, 0.08),
    "sad": (0.10, 0.16, -0.08),
    "angry": (0.18, -0.20, -0.12),
    "surprised": (-0.28, 0.22, 0.02),
}


def facial_expression_pose(character: CharacterModel, expression: str = "neutral",
                           blink: float = 0.0, gaze_x: float = 0.0,
                           gaze_y: float = 0.0, brow_raise: float = 0.0) -> dict[str, Pose]:
    """Return bone-ID poses for eyes, brows and jaw.

    Facial artwork stays artist-authored on separate drawing layers; this
    function supplies consistent pose controls that can be keyed on a timeline.
    """
    if expression not in _PRESETS:
        raise ValueError(f"unsupported facial expression: {expression}")
    values=(blink,gaze_x,gaze_y,brow_raise)
    if any(not isfinite(v) for v in values):
        raise ValueError("facial controls must be finite")
    if not 0.0 <= blink <= 1.0 or abs(gaze_x)>1.0 or abs(gaze_y)>1.0 or abs(brow_raise)>1.0:
        raise ValueError("facial controls are outside their supported range")
    jaw_rotation,left_brow_rotation,right_brow_rotation=_PRESETS[expression]
    by_name={bone.name:bone.id for bone in character.bones}
    result={}
    for name in ("left_eye","right_eye"):
        if name in by_name:
            result[by_name[name]]=Pose(x=gaze_x*2.0,y=gaze_y*2.0,scale_y=max(0.08,1.0-0.92*blink))
    if "jaw" in by_name:
        result[by_name["jaw"]]=Pose(rotation=jaw_rotation)
    if "left_brow" in by_name:
        result[by_name["left_brow"]]=Pose(y=-brow_raise*2.0,rotation=left_brow_rotation-brow_raise*0.15)
    if "right_brow" in by_name:
        result[by_name["right_brow"]]=Pose(y=-brow_raise*2.0,rotation=right_brow_rotation+brow_raise*0.15)
    return result
