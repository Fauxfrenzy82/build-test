"""Render authored drawing cels through exposure sheets into finished PNG frames."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image
from ..drawing.canvas import DrawingCanvas
from ..drawing.document import DrawingDocument
from .exposure import ExposureSheet


def render_exposure_sequence(sheet: ExposureSheet, drawings: dict[str, DrawingDocument],
                             output: str | Path, width: int | None = None,
                             height: int | None = None, scale: int = 1,
                             background: tuple[int,int,int,int] = (0,0,0,0), quality_scale: int = 1) -> dict:
    if scale < 1: raise ValueError("scale must be >= 1")
    if not isinstance(quality_scale,int) or not 1 <= quality_scale <= 8:
        raise ValueError("quality_scale must be an integer between 1 and 8")
    if len(background) != 4 or any(not isinstance(v,int) or not 0 <= v <= 255 for v in background):
        raise ValueError("background must be an RGBA tuple")
    referenced={cel.drawing_document_id for track in sheet.tracks for cel in track.cels}
    missing=referenced-set(drawings)
    if missing: raise ValueError(f"missing drawings: {sorted(missing)}")
    docs=[drawings[key] for key in sorted(referenced)]
    if docs:
        dimensions={(doc.width,doc.height) for doc in docs}
        if len(dimensions)!=1: raise ValueError("all drawings must use the same canvas dimensions")
        source_width,source_height=next(iter(dimensions))
    else:
        if width is None or height is None: raise ValueError("width and height are required for an empty exposure sheet")
        source_width,source_height=width,height
    if width is not None and width != source_width: raise ValueError("requested width differs from drawing canvas")
    if height is not None and height != source_height: raise ValueError("requested height differs from drawing canvas")
    out_width,out_height=source_width*scale,source_height*scale
    root=Path(output); frames=root/"frames"; frames.mkdir(parents=True,exist_ok=True)
    for stale in frames.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"): stale.unlink()
    rendered={}
    for key,doc in drawings.items():
        if key not in referenced: continue
        high=DrawingCanvas(doc,scale=scale*quality_scale).render()
        if quality_scale>1:
            high=high.resize((out_width,out_height),Image.Resampling.LANCZOS)
        rendered[key]=high
    for frame_index in range(sheet.duration_frames):
        composite=Image.new("RGBA",(out_width,out_height),background)
        sample=sheet.sample(frame_index)
        for track in sheet.tracks:
            exposure=sample[track.name]
            if exposure is not None:
                composite=Image.alpha_composite(composite,rendered[exposure.drawing_document_id])
        composite.save(frames/f"frame_{frame_index:06d}.png",format="PNG")
    manifest={"engine":"softframe","kind":"hand-drawn-anime-frame-sequence",
        "fps":sheet.fps,"frame_count":sheet.duration_frames,"width":out_width,"height":out_height,
        "track_order":[track.name for track in sheet.tracks],
        "drawing_document_ids":sorted(referenced),"inbetween_generation":"none","quality_scale":quality_scale,
        "video_exported":False,"frames":"frames/frame_%06d.png"}
    root.mkdir(parents=True,exist_ok=True)
    manifest_path=root/"manifest.json"
    manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return {"frames":sheet.duration_frames,"width":out_width,"height":out_height,
            "manifest":str(manifest_path),"video":None}
