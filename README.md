# Softframe

A CPU-first, deterministic 2D illustration and animation engine. It separates still-image illustration from animation so a character design can be developed as a poster, then reused in animated shots. It does not generate AI in-between frames and does not require a GPU.

## Current milestones

### Animation proof
- 5-second scene, 120 frames at 24 FPS
- 960×540 output
- Breathing, blinking, gaze drift, subtle hair sway and changing warm light
- Supersampled Pillow drawing, PNG frame sequence and FFmpeg H.264 export

### Illustration / poster study
- New softframe/poster.py creates a 1536×2048 cinematic character-poster study
- Authored organic contours using interpolated curves rather than only primitive ellipses and polygons
- Layered face, eyes, hair locks, clothing folds, atmospheric depth, glow, particles, vignette and typography
- Deterministic CPU rendering; no diffusion model or GPU required

## Requirements
- Python 3.10+
- Pillow 10+
- FFmpeg installed and available on PATH for MP4 export

## Run animation
```bash
python -m pip install -e .
python -m softframe --output renders/first-scene --duration 5 --fps 24
```

## Render poster study
```bash
python -m softframe.poster renders/softframe-poster.png
```

## Tests
```bash
python -m pip install -e '.[test]'
pytest
```

## Architecture
- softframe/poster.py: standalone still illustration / poster renderer.
- softframe/scene.py: current procedural animation scene and deterministic motion functions.
- softframe/render.py: frame sequence, manifest and FFmpeg export.

The poster renderer is an architectural step, not a claim of professional hand-drawn anime quality. It demonstrates richer contour construction, layered value and colour, facial detailing, line accents and compositing. The next engineering work is to replace hand-authored one-off paths with reusable drawing primitives, brush/texture support, anatomy and pose assets, and independent character layers that can be rigged.

ComfyUI remains an optional future artwork-preparation adapter, not a runtime dependency.
