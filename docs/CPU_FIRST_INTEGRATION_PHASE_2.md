# CPU-first production expansion — phase 2

## New engine systems

### Layered acting
`softframe/animation/action.py` adds a deterministic action stack over existing timeline poses. It supports:
- Override and additive blending.
- Per-bone masks.
- Stable priority ordering.
- Start/end frame windows and fades.
- Rotation interpolation that follows the shortest angular path.

This enables locomotion + breathing + facial acting + hand gestures to coexist without destructively rewriting a character's base animation.

### Crowd movement
`softframe/production/crowd.py` adds CPU crowd steering with:
- Fixed-step deterministic simulation.
- Spatial hashing for local neighbour queries.
- Goal seeking and separation.
- Per-agent speed/force/radius controls.
- Work statistics so scene density can be profiled.

The implementation deliberately avoids expensive global all-pairs collision checks.

### Resumable frame production
`softframe/production/scheduler.py` adds:
- Bounded worker concurrency (1–16).
- Atomic PNG writes.
- A persistent render manifest.
- Reuse of completed frames when the render key and frame count match.
- Automatic re-rendering of missing or corrupt frames.

The render key is supplied by the caller and must change when scene, assets, camera or render settings change. This avoids silently reusing stale output.

## Source inspirations

- Sunshower: pose blending, IK and action-oriented character staging.
- Highwater: crowd steering, spatial locality and adaptive workload.
- Astra Studio: shot production as independent, deterministic frame tasks.
- Astra 101 / Redraft: explicit task roles and constrained operations.
- Leviathan / Thousand Peaks: deterministic procedural motion and spatially sampled deformation.
- Astra 3D Studio: scene QA and reproducible capture.

## CPU strategy

- Keep geometry in compact Python data structures and rasterize with Pillow.
- Reuse static character layers and cached background planes.
- Use spatial hashing for crowd updates.
- Render frames independently with bounded concurrency.
- Write frames atomically and resume after interruption.
- Keep expensive GPU techniques optional and outside the required execution path.

## Verification added

Focused tests cover action composition and fades, deterministic crowd movement and speed limits, and frame scheduler resume/invalidation. Full repository CI remains the integration gate.
