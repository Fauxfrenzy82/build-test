"""Production project, camera and deterministic shot rendering."""
from .project import StoryboardPanel, Shot, Scene, ProductionProject
from .camera import CameraTransform, CameraKeyframe, CameraTrack
from .shot_render import ShotRenderer
from .crowd import CrowdAgent, CrowdStats, CrowdSimulation
from .scheduler import FrameScheduler, RenderProgress
from .qa import QAIssue, QAReport, inspect_project
__all__=["StoryboardPanel","Shot","Scene","ProductionProject",
         "CameraTransform","CameraKeyframe","CameraTrack","ShotRenderer","render_3d_overlay_frames","CrowdAgent","CrowdStats","CrowdSimulation","FrameScheduler","RenderProgress","QAIssue","QAReport","inspect_project"]

from .three_d import render_3d_overlay_frames
