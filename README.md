# Softframe

Softframe is a CPU-first 2D illustration and anime-frame production engine. Its production flow is **editable drawing artwork → authored cels → exposure-sheet timing → composited frames → synchronized MP4 with optional audio**. It does not capture or present the act of drawing as the animation.

## Drawing engine

- Editable layered vector documents with stable IDs, visibility, opacity, ordering, blend modes and lock metadata.
- Editable paths, Bézier curves, SVG import/export and common vector primitives.
- Pressure-aware brush strokes, opacity/hardness response, stabilization, erasing and symmetry.
- Sparse 256px tiled RGBA raster layers, selection-constrained paint/erase and transparent tile reclamation.
- Linear/radial gradients, flood fill, geometric selection operations, clipping and layer compositing.
- Portable \`.sfpkg\` packages containing editable vector documents and compressed raster tiles.
- Deterministic Pillow rasterization; CPU-only, with no GPU or paid inference dependency.

## Drawing-to-anime-frame production

- \`ExposureSheet\` maps hand-authored drawing documents (cels) to frame ranges.
- \`render_exposure_sequence\` turns those cels into finished, full-canvas PNG frames.
- Tracks composite in declared back-to-front order; transparent gaps remain transparent.
- Held cels reuse the exact same artwork. No fake in-betweens are invented.
- A manifest records frame count, dimensions, FPS, track order and source drawing IDs.

## CPU 3D character animation

Softframe now includes a deterministic 3D software-rendering layer alongside its
existing 2D drawing pipeline. It provides a perspective camera, hierarchical 3D
rig, procedural triangle meshes, per-pixel depth testing, directional toon
shading, an original anime-styled humanoid character and an authored walk cycle.
It uses the Python standard library and Pillow only: no GPU, PyTorch, diffusion
model, paid inference service or AI-generated in-betweens.

The character motion is authored at 12 FPS and each motion frame is exposed for
two output frames at 24 FPS. This preserves the project's deterministic exposure
approach while providing standard 24 FPS MP4 output.

Render a 5-second 3D walking character with a generated soundtrack:

```bash
python examples/render_3d_walk.py --output renders/3d-warrior-walk --duration 5
```

Python API:

```python
from softframe.three_d import SoftwareRenderer3D, create_anime_warrior

hero = create_anime_warrior("Kairo")
renderer = SoftwareRenderer3D(640, 360)
still = renderer.render(hero)
sequence = renderer.render_sequence(
    hero, "renders/walk", duration=5, motion_fps=12, output_fps=24
)
```

The initial 3D section is a deterministic low-poly/toon foundation: mesh
construction, hierarchical transforms, perspective projection, depth-buffered
rasterization and procedural gait. It is not a claim of production-grade
sculpted anatomy, cloth simulation, facial acting, hand-authored hair dynamics
or a complete 3D modelling workstation.

## Audio-capable video export

FFmpeg and FFprobe are required for MP4 output. PNG rendering remains available without them.

\`\`\`bash
# Frames only
python -m softframe --output renders/shot --duration 5 --fps 24

# MP4 with a supplied soundtrack, with a hard 1 MB ceiling
python -m softframe --output renders/shot --duration 24 --fps 24 \\
  --video --audio music.wav --max-bytes 1000000
\`\`\`

The exporter:
- Muxes an audio track into MP4 and pads/limits it to the exact video duration.
- Supports optional soundtrack looping.
- Checks frame continuity and verifies the final video with FFprobe.
- Confirms the exported frame count and presence of requested audio.
- Automatically reduces video bitrate and retries until the MP4 is within the requested byte budget; it fails clearly rather than silently exceeding the cap.

Python API:

\`\`\`python
from pathlib import Path
from softframe.audio import write_demo_score
from softframe.render import render

score = write_demo_score("renders/score.wav", duration=24)
result = render(
    Path("renders/episode"),
    duration=24,
    fps=24,
    make_video=True,
    audio_path=score,
    max_bytes=1_000_000,
)
\`\`\`

For integrated character/cel/camera projects, \`ShotRenderer.render_shot_video(...)\` exports one shot and \`ShotRenderer.render_project_video(...)\` concatenates all project shots in scene order before adding the soundtrack.

## Original demo soundtrack

\`softframe.audio.write_demo_score\` creates an original ambient score using the Python standard library only. It is intended as a demo soundtrack; production projects can supply their own WAV/audio file.

## 1 MB demonstration

Run:

\`\`\`bash
python examples/create_1mb_demo.py --output renders/softframe-1mb-demo --duration 24 --fps 24 --max-bytes 1000000
\`\`\`

The GitHub Actions workflow runs tests, renders this audio-backed demonstration, verifies the MP4 is at most 1,000,000 bytes and contains an AAC audio stream, then uploads the MP4 and its manifests as the artifact \`softframe-audio-anime-demo-under-1mb\`.

## Character construction and posing

- \`AnatomyProfile\` supplies adjustable head-unit proportion landmarks for stylized figure construction.
- \`build_humanoid_skeleton\` creates a proportion-driven editable starter hierarchy.
- \`PoseConstraintSet\` applies per-joint rotation, scale, translation and opacity limits without mutating authored keyframes.
- \`solve_two_bone_ik\` analytically solves elbow/knee chains, reports unreachable targets and supports either bend direction.
- Existing bone hierarchies bind separated drawing layers to character parts; keyframe tracks animate those rigs deterministically.

These are construction and posing controls, not automatic anatomy recognition or a substitute for authored character art.

## Integrated shot production

- \`CameraTransform\` supports pan, zoom and rotation; \`CameraTrack\` interpolates camera moves with linear, smooth or hold timing.
- \`ShotRenderer\` composes multi-plane backgrounds, authored cel tracks, rigged characters and camera movement.
- Background planes support independent scale, position and opacity.
- Project video export renders shots in scene order and combines them into one continuous video timeline with one synchronized soundtrack.

## Current limitations

Softframe is not yet a full commercial animation studio. Mesh/puppet deformation, automatic in-between artwork, lip-sync, polished interactive authoring tools, transitions, render caching and large-canvas profiling remain development areas. No generated in-betweens are claimed; cel artwork holds as exposed while authored rig and camera transforms can interpolate.

## Install and test

\`\`\`bash
python -m pip install -e ".[test]"
pytest -q
\`\`\`

Python 3.10+ and Pillow 10+ are required. FFmpeg/FFprobe are needed only for MP4 export.
