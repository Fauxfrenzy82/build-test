# Softframe

Softframe is a CPU-first 2D drawing and animation engine. This branch advances the reusable drawing core; it is not yet a finished end-user painting studio.

## Drawing engine foundation

- Editable layered .sfd JSON documents with stable IDs, visibility, opacity, ordering, blend modes and lock metadata.
- Editable vector paths: move, line, cubic Bézier, close, Catmull–Rom smoothing and JSON round-trip.
- Raster canvas: transparent RGBA output, supersampling, vector fills/strokes, ellipses and rectangles.
- Brush engine: configurable RGBA, size, opacity, hardness, spacing, round/square tips and pressure-aware stroke sampling.
- Symmetry: horizontal and vertical mirrored stroke generation.
- Eraser strokes that remove pixels from the active layer.
- Layer compositing: normal, multiply, screen and additive modes.
- Affine path transforms and SVG export for vector artwork.
- Bounded undo/redo history.
- Named RGBA palettes and a tolerance-based flood-fill tool.
- Line-art cleanup: Ramer–Douglas–Peucker path/stroke simplification, closed-contour preservation and configurable accidental micro-stroke removal.
- Deterministic Pillow rendering; no GPU or paid inference service is required.

## Honest limitations still open

The engine still needs a user-facing drawing workspace and pointer interaction layer (zoom/pan, selection/marquee, transform handles, colour picker and palette management), flood fill, raster tile storage, clipping masks, adjustment layers, text/glyph handling, SVG import, autosave/recovery and performance profiling on large canvases. Lock metadata exists but edit operations must enforce it. Undo/redo is snapshot-based and should become command/delta based for large canvases. Brush stamping is CPU-oriented and needs profiling and further anti-aliasing/texture work before high-resolution production use.

## Existing animation and illustration

- softframe/scene.py: procedural anime-inspired scene with breathing, blinking, gaze drift and hair motion.
- softframe/poster.py: standalone high-detail poster illustration study.
- softframe/render.py: PNG sequence, manifest and FFmpeg export. It now clears stale numbered frames before rerender and verifies the exported MP4 dimensions and frame count with FFprobe.

The poster renderer and animated scene are not yet backed by a shared character model or common editable drawing document. Character construction, anatomy/pose assets, rigging, timeline, storyboards, scene management, audio/lip-sync and production integration remain subsequent stages.

## Install and run

    python -m pip install -e '.[test]'
    pytest -q
    python -m softframe --output renders/first-scene --duration 5 --fps 24
    python -m softframe.poster renders/softframe-poster.png

FFmpeg and FFprobe are required only for MP4 export. Python 3.10+ and Pillow 10+ are required.


## Character, animation and production foundations (character-production-core branch)

- Character assets define a hierarchy of named bones, parent links, rest pivots, reusable drawing-layer parts and per-part pivots.
- Rig evaluation resolves local keyframe poses into hierarchical world-space bone transforms.
- CharacterRenderer binds the drawing document to the rig and renders independently layered parts through the computed transforms.
- Animation timelines support per-target keyframes, linear/smooth/hold interpolation, shortest-arc angle interpolation, frame sampling and JSON serialization.
- Exposure sheets map frame ranges to hand-authored drawing cels; gaps remain blank and held cels are reused without synthesizing drawings.
- Timeline-driven character rendering exports numbered PNG sequences and manifests.
- Production project data structures define output settings, scenes, shot ranges, character references, camera metadata and storyboard panels.

These are data/rendering foundations. They do not yet provide a graphical rig editor, inverse kinematics, mesh/warp deformation, automatic in-between drawing, exposure-sheet UI, audio playback or full scene compositor.
