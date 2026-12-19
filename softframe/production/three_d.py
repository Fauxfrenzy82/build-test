"""Bridge 3D character renders into the existing 2D shot compositor."""
from __future__ import annotations
from ..three_d import Character3D, SoftwareRenderer3D, walk_cycle_pose


def render_3d_overlay_frames(character: Character3D, renderer: SoftwareRenderer3D,
                             frame_count: int, motion_fps: int = 12,
                             quality_scale: int = 2):
    """Render transparent 3D character frames for ShotRenderer(overlays=...).

    Configure the 3D renderer with a transparent background when the character
    should sit over authored 2D cels/backgrounds.
    """
    if frame_count < 1 or motion_fps < 1:
        raise ValueError("frame_count and motion_fps must be positive")
    if not 1 <= quality_scale <= 4:
        raise ValueError("quality_scale must be between 1 and 4")
    transparent = SoftwareRenderer3D(renderer.width, renderer.height, renderer.camera,
                                    renderer.background, transparent_background=True)
    return [transparent.render_quality(character, walk_cycle_pose(frame, motion_fps),
                                       scale=quality_scale)
            for frame in range(frame_count)]
