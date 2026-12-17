# Softframe

Softframe is a CPU-first 2D illustration and anime-frame production engine. The intended production flow is **editable drawing artwork → authored cels → exposure-sheet timing → finished composited PNG frames → optional video export**. It does not capture or present the act of drawing as the animation.

## Drawing engine

- Editable layered vector documents with stable IDs, visibility, opacity, ordering, blend modes and lock metadata.
- Editable paths, Bézier curves, SVG import/export and common vector primitives.
- Pressure-aware brush strokes, opacity/hardness response, stabilization, erasing and symmetry.
- Sparse 256px tiled RGBA raster layers, selection-constrained paint/erase and transparent tile reclamation.
- Linear/radial gradients, flood fill, geometric selection operations, clipping and layer compositing.
- Portable `.sfpkg` packages containing editable vector documents and compressed raster tiles.
- Deterministic Pillow rasterization; CPU-only, with no GPU or paid inference dependency.

## Drawing-to-anime-frame production

- `ExposureSheet` maps hand-authored drawing documents (cels) to frame ranges.
- `render_exposure_sequence` turns those cels into finished, full-canvas PNG frames.
- Tracks composite in declared back-to-front order; transparent gaps remain transparent.
- Held cels reuse the exact same artwork. No fake in-betweens are invented.
- A manifest records frame count, dimensions, FPS, track order and source drawing IDs.
- Stale numbered frames are removed before a sequence is regenerated.

Example:

```python
from softframe.drawing import DrawingDocument
from softframe.animation import CelExposure, ExposureTrack, ExposureSheet, render_exposure_sequence

# Each cel is a complete editable illustration document.
cel_a = DrawingDocument.load("art/character-neutral.sfd")
cel_b = DrawingDocument.load("art/character-turn.sfd")

sheet = ExposureSheet(fps=24, duration_frames=48, tracks=[
    ExposureTrack("character", [
        CelExposure(0, 12, "neutral"),
        CelExposure(12, 12, "turn"),
        CelExposure(24, 24, "neutral"),
    ])
])

render_exposure_sequence(
    sheet,
    {"neutral": cel_a, "turn": cel_b},
    "renders/shot-01",
    scale=2,
)
```

This produces a sequence of finished PNG images in `renders/shot-01/frames/` plus `manifest.json`. It does not create an MP4.

## Optional video export

The general scene renderer also defaults to PNG frames only. MP4 encoding is an explicit opt-in:

```bash
# Frames only (default)
python -m softframe --output renders/shot --duration 5 --fps 24

# Only when a video is explicitly wanted
python -m softframe --output renders/shot --duration 5 --fps 24 --video
```

GitHub Actions runs unit tests only. It does not install FFmpeg, render a video, or upload video artifacts.

## Character and production foundations

Softframe also contains character bone hierarchies, drawing-layer part bindings, keyframe timelines, exposure-sheet data, storyboard panels and scene/shot project data. The next integration stage is a complete shot compositor that combines character rigs, hand-drawn cel tracks, backgrounds and camera transforms in a single production timeline.

## Honest remaining limitations

This is an engine foundation, not yet a complete studio. The user-facing drawing workspace, advanced anatomy/pose construction tools, rig editor, inverse kinematics, mesh deformation, audio/lip-sync, camera-aware scene compositor, autosave/recovery and large-canvas profiling still need development. The cel-to-frame path is implemented independently of video export so drawing quality can improve without changing the export stage.

## Install and test

```bash
python -m pip install -e ".[test]"
pytest -q
```

Python 3.10+ and Pillow 10+ are required. FFmpeg/FFprobe are needed only for the optional MP4 export path.
