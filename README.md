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
- Pressure response curves, minimum nib size, pressure-controlled opacity, stable per-stroke alpha and optional stylus stabilization.
- Sparse 256px tiled RGBA raster layers; only touched tiles are allocated, and paint/erase operations can be constrained by a selection.
- Portable `.sfpkg` packages store editable vector documents and raster tiles as separate compressed PNG assets.
- Clipping layers and lock-aware layer editing operations.
- Linear and radial gradient fills; geometric selections with add/subtract/intersect/xor, inversion and feathering.
- SVG import for editable paths and common primitives (rectangles, circles, ellipses, lines, polygons and polylines), including common path commands and affine transforms.
- Deterministic Pillow rendering; no GPU or paid inference service is required.

## Honest limitations still open

The engine still needs a full user-facing drawing workspace and pointer interaction layer (zoom/pan, transform handles, colour picker and palette management), selection-aware vector editing, adjustment layers, text/glyph handling, autosave/recovery and performance profiling on large canvases. Undo/redo is snapshot-based and should become command/delta based for large canvases. Brush texture engines, tilt/rotation-aware nibs and large-canvas stress tests remain open.

## Existing animation and illustration

- softframe/scene.py: procedural anime-inspired scene with breathing, blinking, gaze drift and hair motion.
- softframe/poster.py: standalone high-detail poster illustration study.
- softframe/render.py: PNG sequence, manifest and FFmpeg export. It now clears stale numbered frames before rerender and verifies the exported MP4 dimensions and frame count with FFprobe.

The poster renderer and animated scene are not yet backed by a shared character model or common editable drawing document. Character construction, anatomy/pose assets, rigging, timeline, storyboards, scene management, audio/lip-sync and production integration remain subsequent stages.

## Five-second drawing quality gate\n\nRender a five-second, 24-FPS animated illustration using the drawing engine:\n\n    python -m softframe.demos.drawing_quality --output renders/drawing-quality --duration 5 --fps 24\n\nThe command writes 120 PNG frames, a manifest and an MP4 after FFmpeg/FFprobe validation. GitHub Actions runs this quality gate on every tested pull request and main-branch push, then uploads the video and source frames as a 14-day artifact.\n\n## Install and run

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
