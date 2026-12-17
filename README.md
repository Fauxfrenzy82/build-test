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

## Character construction and posing

- `AnatomyProfile` supplies adjustable head-unit proportion landmarks for stylized figure construction.
- `build_humanoid_skeleton` creates a proportion-driven editable starter hierarchy.
- `PoseConstraintSet` applies per-joint rotation, scale, translation and opacity limits without mutating authored keyframes.
- `solve_two_bone_ik` analytically solves elbow/knee chains, reports unreachable targets and supports either bend direction.
- `create_figure_guide_document` creates editable vector construction layers from the same proportion profile.
- Existing bone hierarchies bind separated drawing layers to character parts; keyframe tracks animate those rigs deterministically.

These are construction and posing controls, not automatic anatomy recognition or a substitute for authored character art.

## Integrated shot production

- `CameraTransform` supports pan, zoom and rotation; `CameraTrack` interpolates camera moves with linear, smooth or hold timing.
- `ShotRenderer` composes a shot in explicit order: multi-plane background → authored cel tracks → rigged characters → camera.
- Background planes support independent scale, position and opacity, then move together under the shot camera.
- It renders each shot to finished PNG frames and writes a provenance manifest. It never exports video.
- `ProductionProject` validates scene/shot/character references; shot rendering rejects missing character renderers, drawings, and incompatible FPS/canvas dimensions.

A minimal CPU-only shot can be assembled from `ProductionProject`, `CharacterRenderer`, `Timeline`, `ExposureSheet`, and `ShotRenderer`. The lower-level `render_exposure_sequence` remains available for cel-only output.

## Remaining studio work

Softframe now has a connected deterministic path from proportion guides and editable drawing layers through character rigs, authored cels, camera-aware shot composition and finished frame sequences. It is still not a full commercial animation studio: a polished interactive drawing/rigging workspace, mesh/puppet deformation, audio and lip-sync, scene transitions, render caching, autosave/recovery and large-canvas profiling remain separate development areas. No generated in-betweens are claimed; timing is interpolated only for authored rig/camera transforms, while cel artwork holds exactly as exposed.

## Install and test

```bash
python -m pip install -e ".[test]"
pytest -q
```

Python 3.10+ and Pillow 10+ are required. FFmpeg/FFprobe are needed only for the optional MP4 export path.
