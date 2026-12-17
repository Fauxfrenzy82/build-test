"""Softframe: deterministic, CPU-first 2D animation renderer."""
from .audio import write_demo_score
from .video import export_video

__version__ = "0.2.0"
__all__ = ["write_demo_score", "export_video"]
