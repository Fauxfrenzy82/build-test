"""Softframe: deterministic CPU-first 2D and 3D animation renderer."""
from .audio import write_demo_score
from .video import export_video
from .three_d import Camera3D, SoftwareRenderer3D, create_anime_warrior, walk_cycle_pose

__version__ = "0.2.0"
__all__ = ["write_demo_score", "export_video", "Camera3D", "SoftwareRenderer3D", "create_anime_warrior", "walk_cycle_pose"]
