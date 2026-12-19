"""Drawing-to-animation primitives and renderers."""
from .timeline import Pose, Keyframe, Track, Timeline
from .exposure import CelExposure, ExposureTrack, ExposureSheet
from .cel_render import render_exposure_sequence
from .ik import IKSolution, solve_two_bone_ik, ik_poses
from .gait import walk_cycle_2d
from .facial import facial_expression_pose
from .performance import performance_pose

__all__ = [
    "Pose", "Keyframe", "Track", "Timeline", "CelExposure", "ExposureTrack",
    "ExposureSheet", "render_exposure_sequence", "IKSolution",
    "solve_two_bone_ik", "ik_poses", "walk_cycle_2d",
    "facial_expression_pose", "performance_pose",
]
