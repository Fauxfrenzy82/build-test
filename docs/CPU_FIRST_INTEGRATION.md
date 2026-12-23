# Softframe expansion: CPU-first integration map

This document records what was studied in the eight 0xCodez forks and how the useful *engineering ideas* are being re-expressed inside Softframe. It is not a wholesale merge. The forks remain independent and are not modified.

## Integration principles

1. Softframe remains the canonical engine and project format.
2. Every expensive subsystem has a CPU implementation and a bounded quality budget.
3. GPU implementations, if ever added, sit behind interfaces; they are optional accelerators, never required for correctness.
4. Animation is deterministic at an absolute frame/time. Re-rendering a frame must reproduce it.
5. A production plan is data, not executable instructions. Agents can propose typed operations but cannot inject shell commands or arbitrary imports.
6. No capability is called complete until it has tests, a rendered artifact, and measured resource use.

## Repository-by-repository extraction

| Source fork | Useful mechanism studied | Softframe adaptation |
|---|---|---|
| `astra-3d-studio` | Scene briefs, geometry validation, capture passes, reproducible scene QA | CPU scene contracts, finite/bounds checks, deterministic preview/final passes; later work |
| `astra-studio` | Director briefs, shot grammar, camera timelines, production departments | Existing Softframe shot/camera timeline plus typed director task graph |
| `leviathan` | Arc-length spine placement, tangent frames, continuous organic deformation | New CPU `animation/deformation.py`: Catmull-Rom curve, equal-distance sections, normals and ribbon geometry |
| `sunshower` | Hierarchical posing, IK targets, pose blending, flight acting | Existing Softframe skeleton, two-bone IK and gait foundations; extend with constraint-aware action layers |
| `thousand-peaks` | Config-driven creature anatomy, sampled spine data, instanced details | CPU profile/radius curves and reusable organic ribbon foundation; no shader texture dependency |
| `astra-101` | Specialist roles, scout/build/inspect/judge separation | New typed role/capability contract and auditable production task graph |
| `highwater` | Adaptive quality, pixel budgets, crowd locomotion, compact asset formats | New hysteretic CPU quality governor; later crowd/asset codec modules |
| `redraft` | Restricted operation protocol and director/worker command separation | New validated task graph; no arbitrary code or browser-specific extension bridge |

## CPU substitutions

- GPU vertex deformation -> sampled 2D spine sections and CPU-generated polygons; cache stable geometry by frame and rig state.
- Shader instancing -> batched Pillow drawing and shared immutable shape templates.
- Real-time shadow maps -> low-resolution cached shadow mattes, composited as alpha masks.
- WebGL post-processing -> separable CPU filters, region-of-interest processing and quality tiers.
- High-frequency crowd simulation -> deterministic fixed-step movement, spatial grid neighbourhoods and level-of-detail updates.
- GPU geometry textures -> compact quantized arrays or binary asset chunks with explicit versioning.
- Browser frame capture -> direct deterministic frame rendering; Chromium capture is an optional integration test, not a core dependency.

## Implemented in this first integration slice

- CPU organic spine sampling with approximately equal-distance sections.
- Variable-radius ribbon geometry for tails, hair strands, cloth strips and creature bodies.
- A quality governor with overload/recovery hysteresis and explicit pixel budgets.
- A typed production task graph with role/capability validation, dependency ordering and JSON persistence.
- An example anime production pipeline from brief through storyboard, blocking, art, animation, preview, review, final and sound.

## Next integration slices

1. Character acting: hierarchical action layers, foot contact, weight transfer, anticipation and follow-through.
2. Scene/asset QA: bounds, missing references, finite transforms, occlusion and continuity checks.
3. CPU effects: cached shadow mattes, 2D volumetrics, particles, smear frames and line-weight passes.
4. Crowd system: deterministic steering, spatial hashing, group motion and staged detail.
5. Render scheduler: shot-level caching, resumable frame jobs, memory-aware tiling and artifact manifests.
6. Director service: optional model adapter that emits only validated production tasks; human approval gates for destructive edits.

## Licensing and provenance

The work in this integration slice is a clean implementation of general techniques and does not copy source files from the forks. Each fork's license and bundled asset terms must be checked individually before any literal code or media reuse. The forks are:
- https://github.com/Fauxfrenzy82/astra-3d-studio
- https://github.com/Fauxfrenzy82/astra-studio
- https://github.com/Fauxfrenzy82/leviathan
- https://github.com/Fauxfrenzy82/sunshower
- https://github.com/Fauxfrenzy82/thousand-peaks
- https://github.com/Fauxfrenzy82/astra-101
- https://github.com/Fauxfrenzy82/highwater
- https://github.com/Fauxfrenzy82/redraft
