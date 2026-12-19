"""Softframe: deterministic, CPU-first 2D animation renderer."""
from .audio import write_demo_score
from .video import export_video
from .crowd import CrowdAgent, CrowdRenderer
from .scene_layers import SceneLayer, SceneCompositor
from .effects import Particle, EffectsRenderer

__version__ = "0.3.0"
__all__ = ["write_demo_score", "export_video", "CrowdAgent", "CrowdRenderer",
           "SceneLayer", "SceneCompositor", "Particle", "EffectsRenderer"]
