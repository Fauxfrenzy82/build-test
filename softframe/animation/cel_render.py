"""Render authored drawing cels from an exposure sheet into finished anime frames.

This is the drawing-to-animation bridge: each exposure references a complete editable
DrawingDocument, held cels reuse that artwork, and tracks composite in declared order.
No drawing-operation capture or video encoding occurs here.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

from PIL import Image

from ..drawing.canvas import DrawingCanvas
from ..drawing.document import DrawingDocument
from .exposure import ExposureSheet


def render_exposure_sequence(
    sheet: ExposureSheet,
    drawings: Mapping[str, DrawingDocument],
    output: str | Path,
    *,
    width: int | None = None,
    height: int | None = None,
    scale: int = 1,
    background: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> dict:
    """Render a deterministic PNG sequence from hand-authored drawing cels.

    Tracks are composited in their declared order (first is backmost). Missing
    exposures remain transparent. Repeated exposures hold the exact same cel;
    no synthetic in-betweens are generated.
    """
    if scale < 1:
        raise ValueError("scale must be >= 1")
    if len(background) != 4 or any(not 0 <= int(c) <= 255 for c in background):
        raise ValueError("background must be an RGBA tuple")
    referenced = {
        cel.drawing_document_id
        for track in sheet.tracks
        for cel in track.cels
    }
    missing = referenced - set(drawings)
    if missing:
        raise ValueError(f"exposure sheet references missing drawings: {sorted(missing)}")

    documents = {key: drawings[key] for key in referenced}
    if documents:
        first = next(iter(documents.values()))
        source_width = first.width
        source_height = first.height
        if any((doc.width, doc.height) != (source_width, source_height)
               for doc in documents.values()):
            raise ValueError("all cel drawings must share the same canvas dimensions")
    else:
        if width is None or height is None:
            raise ValueError("width and height are required for an empty exposure sheet")
        source_width, source_height = width, height

    if width is not None and width != source_width:
        raise ValueError("requested width does not match cel document width")
    if height is not None and height != source_height:
        raise ValueError("requested height does not match cel document height")

    output = Path(output)
    frames_dir = output / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for stale in frames_dir.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"):
        stale.unlink()

    renderers = {
        key: DrawingCanvas(doc, scale=scale)
        for key, doc in documents.items()
    }
    frame_size = (source_width * scale, source_height * scale)

    for frame_index in range(sheet.duration_frames):
        frame = Image.new("RGBA", frame_size, background)
        exposures = sheet.sample(frame_index)
        for track in sheet.tracks:
            cel = exposures[track.name]
            if cel is None:
                continue
            cel_image = renderers[cel.drawing_document_id].render()
            frame = Image.alpha_composite(frame, cel_image)
        frame.save(frames_dir / f"frame_{frame_index:06d}.png", format="PNG")

    manifest = {
        "engine": "softframe",
        "kind": "hand-drawn-anime-frame-sequence",
        "fps": sheet.fps,
        "frame_count": sheet.duration_frames,
        "width": frame_size[0],
        "height": frame_size[1],
        "track_order": [track.name for track in sheet.tracks],
        "drawing_documents": sorted(referenced),
        "inbetween_generation": "none",
        "video_exported": False,
        "frames": "frames/frame_%06d.png",
    }
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "frames": sheet.duration_frames,
        "width": frame_size[0],
        "height": frame_size[1],
        "manifest": str(manifest_path),
        "video": None,
    }
