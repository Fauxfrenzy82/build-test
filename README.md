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

## High-quality 2D drawing and animation

Softframe keeps drawing documents editable while offering supersampled final rendering. For a still illustration, use the quality renderer:

```python
from softframe.drawing import DrawingDocument, render_document

document = DrawingDocument(1920, 1080, "Character key art")
image = render_document(document, scale=3)  # 3x internal render, native-size output
image.save("character.png")
```

Vector stroke elements may opt into deterministic pressure-aware curve smoothing with a `smoothing` value from 0 to 1. Sparse raster layers support round, square, calligraphy and airbrush tips, including angle and aspect ratio. For exposure-sheet animation, pass `quality_scale=2` or `3` to `render_exposure_sequence`; output dimensions remain the drawing's normal dimensions while the internal render is supersampled and downsampled with Lanczos.

Use higher quality scales for final frames and lower scales for interactive previews. Supersampling improves edge quality; it does not invent detail or replace careful character drawing and animation.


## Complex scene composition, crowds and combat effects

Softframe now exposes three reusable production systems:

- `SceneCompositor` composites uniquely named RGBA layers back-to-front with depth, opacity, visibility, blur, camera offsets and per-layer parallax. Optional depth-of-field blur is controlled by a focus depth.
- `CrowdRenderer` reuses authored sprite assets across many `CrowdAgent` instances, sorts them by depth, supports independent scale/facing/opacity/motion and caches four projected-height LOD tiers. Enable lightweight motion ghosts for fast-moving background fighters.
- `EffectsRenderer` creates transparent supersampled passes for energy glows, speed-line fields, tapered slash trails, impact bursts and deterministic particle positions. These passes can be composited with scene layers or supplied as the existing shot foreground overlays.

Example:

```python
from PIL import Image
from softframe import SceneLayer, SceneCompositor, CrowdAgent, CrowdRenderer, EffectsRenderer

background = Image.open("background.png").convert("RGBA")
hero = Image.open("fighter.png").convert("RGBA")
crowd = CrowdRenderer({"fighter": hero})
crowd_layer = crowd.render((1920, 1080), [
    CrowdAgent(120 + i * 80, 500, "fighter", scale=0.35, depth=i / 20)
], time=0.4, motion_blur=True)

fx = EffectsRenderer(1920, 1080, supersample=2)
slash = fx.slash_trail([(500, 500), (850, 260), (1250, 180)])
frame = SceneCompositor(1920, 1080).render([
    SceneLayer("background", background, depth=0),
    SceneLayer("crowd", crowd_layer, depth=2),
    SceneLayer("slash", slash, depth=3),
])
```

These are deterministic rendering and compositing systems, not generative art models: visual fidelity still depends on the supplied character sprites, layer artwork, rigging and authored motion. Crowd LOD reduces repeated raster work; it does not synthesize unique crowd identities.


## AI-operable workspace bridge

Softframe now includes a bounded tool interface so an AI client can inspect the engine, create and edit native drawing documents, render previews and run the articulated performance demo. The bridge exposes explicit operations; it does **not** expose arbitrary shell commands or Python execution.

Local HTTP tool bridge:

```bash
softframe-agent-bridge --workspace ./softframe-workspace
```

- `GET /health` reports service health.
- `GET /v1/tools` returns the tool catalog and JSON input schemas.
- `POST /v1/invoke` invokes one allowlisted tool with JSON arguments.
- Workspace paths are confined to the configured workspace; document creation refuses overwrite.
- Bind to localhost for local use. A bearer token is mandatory when binding to a non-local interface; use HTTPS and a trusted gateway before exposing it remotely.

Optional MCP server for clients that support Model Context Protocol:

```bash
python -m pip install -e ".[agent]"
SOFTFRAME_WORKSPACE=./softframe-workspace softframe-mcp
```

The MCP server exposes drawing-document creation, inspection, layer and ellipse editing, PNG rendering, engine inspection and the articulated performance demo. Configure a compatible MCP client to launch this server locally. Remote ChatGPT access is not automatically enabled by installing the bridge: it requires a reachable, authenticated MCP deployment and an explicit client connection.

This is the first control layer, not a claim that every Softframe feature is already AI-operable. Character rig authoring, detailed path editing, timeline manipulation, project assembly and interactive visual feedback remain to be exposed and tested as further tools.
