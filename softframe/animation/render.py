"""Render a character rig from its keyframe timeline into numbered PNG frames."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image
from ..character_render import CharacterRenderer
from .timeline import Timeline


def render_character_sequence(renderer: CharacterRenderer, timeline: Timeline,
                              output: str | Path, quality_scale: int = 1) -> dict:
    """Render rigged animation; quality_scale supersamples then downsamples each frame."""
    if not isinstance(quality_scale, int) or not 1 <= quality_scale <= 6:
        raise ValueError("quality_scale must be an integer between 1 and 6")
    output = Path(output)
    frames = output / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for stale in frames.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"):
        stale.unlink()
    high_renderer = CharacterRenderer(
        renderer.document, renderer.character,
        scale=renderer.scale * quality_scale, meshes=renderer.meshes,
    )
    width = renderer.document.width * renderer.scale
    height = renderer.document.height * renderer.scale
    for frame_index in range(timeline.duration_frames):
        poses = timeline.sample(frame_index)
        image = high_renderer.render(poses)
        if quality_scale > 1:
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        image.save(frames / f"frame_{frame_index:06d}.png", format="PNG")
    manifest = {
        "engine": "softframe", "kind": "character-animation", "fps": timeline.fps,
        "frame_count": timeline.duration_frames, "width": width, "height": height,
        "quality_scale": quality_scale, "inbetween_generation": "none",
        "frames": "frames/frame_%06d.png",
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"frames": timeline.duration_frames, "manifest": str(output / "manifest.json")}
