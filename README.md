# Softframe

Softframe is a CPU-first 2D drawing and animation engine. The current implementation is a programmable engine foundation, not yet a finished end-user drawing studio.

## Drawing foundation (engine-foundation branch)

- Editable layered documents (.sfd JSON): stable layer IDs, visibility, opacity, locking metadata, ordering and blend modes.
- Vector paths: move, line, cubic Bézier, close, Catmull–Rom smoothing and JSON round-trip.
- Raster canvas: transparent RGBA output, supersampling, vector fills/strokes, ellipses, rectangles and pressure-aware brush strokes.
- Brush configuration: RGBA, size, opacity, hardness, spacing and round/square tips.
- Stroke construction: distance-based sample spacing, pressure interpolation and horizontal/vertical symmetry.
- Editing history: bounded snapshot-based undo/redo.
- Blend modes: normal, multiply, screen and additive.
- Deterministic CPU rendering using Pillow; no GPU or paid inference service is required.

### Known drawing-engine gaps

This is the first reusable drawing core, not a complete paint application. It still needs a UI/tool interaction layer (pointer capture, zoom/pan, selection/marquee, transform handles, colour picker and palette management), true soft/hard brush-tip rasterization, eraser and flood-fill tools, raster tile storage, clipping masks, adjustment layers, text/glyph handling, SVG import/export, autosave/recovery and performance profiling on large canvases. Layer locking is currently document metadata; callers must enforce it when editing. The current snapshot history is simple and bounded, not yet memory-optimized command/delta history.

## Existing animation and illustration milestones

- softframe/scene.py: procedural anime-inspired scene with breathing, blinking, gaze drift and hair motion.
- softframe/poster.py: standalone high-detail poster illustration study.
- softframe/render.py: PNG sequence, manifest and FFmpeg export.

The poster renderer and animated scene are not yet backed by a shared character model or common editable drawing document. Character design/rigging integration is a later phase.

## Install and run

    python -m pip install -e '.[test]'
    pytest -q
    python -m softframe --output renders/first-scene --duration 5 --fps 24
    python -m softframe.poster renders/softframe-poster.png

FFmpeg is required only for MP4 export. Python 3.10+ and Pillow 10+ are required.
