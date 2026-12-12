# Softframe

A CPU-first, deterministic 2D animation production engine. The initial scene is an anime-inspired quiet window-side close-up, animated with authored timing curves and layered drawing primitives. It does **not** generate AI in-between frames and does not require a GPU.

## Current milestone
- 5-second scene, 120 frames at 24 FPS
- 960×540 output
- Breathing, blinking, gaze drift, subtle hair sway and changing warm light
- Supersampled Pillow drawing, PNG frame sequence and FFmpeg H.264 export
- Per-run manifest; frame files are individually addressable

## Requirements
- Python 3.10+
- Pillow 10+
- FFmpeg installed and available on PATH for MP4 export

## Run
```bash
python -m pip install -e .
python -m softframe --output renders/first-scene --duration 5 --fps 24
```

Frames only:
```bash
python -m softframe --frames-only --output renders/first-scene
```

Run tests:
```bash
python -m pip install -e '.[test]'
pytest
```

## Architecture
`softframe/scene.py` contains the authored scene and deterministic motion functions. `softframe/render.py` owns the frame sequence, manifest and FFmpeg export. The intended next steps are asset/character separation, reusable rigs, timeline data, scene manifests, resumable jobs, a review UI and ComfyUI workflow adapters for optional artwork preparation.

## Honest limitations
This is a first working renderer, not yet a full animation studio or a replacement for hand-drawn production. The character is procedurally illustrated; complex head turns, perspective changes, walk cycles and detailed hand animation require additional authored drawings/rigs. ComfyUI is not required for this CPU-only milestone.
