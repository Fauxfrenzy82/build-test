from __future__ import annotations
import argparse, json, math, shutil, subprocess
from pathlib import Path
from .scene import render_frame, W, H
from .video import export_video


def render(
    output: Path,
    duration: float = 5.0,
    fps: int = 24,
    make_video: bool = False,
    audio_path: str | Path | None = None,
    max_bytes: int | None = None,
) -> dict:
    """Render numbered PNG frames and optionally export a verified MP4 with audio."""
    if not math.isfinite(duration) or duration <= 0 or not isinstance(fps, int) or fps <= 0:
        raise ValueError("duration and fps must be finite positive values")
    if max_bytes is not None and not make_video:
        raise ValueError("max_bytes requires video export")
    total = max(1, round(duration * fps))
    frames = output / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for stale in frames.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"):
        stale.unlink()
    for i in range(total):
        frame = render_frame(i, fps)
        if frame.size != (W, H) or frame.mode != "RGB":
            raise RuntimeError(f"renderer produced invalid frame {i}: {frame.mode} {frame.size}")
        frame.save(frames / f"frame_{i:06d}.png", format="PNG")
    manifest = {
        "engine": "softframe", "version": "0.2.0", "status": "complete",
        "duration_seconds": duration, "fps": fps, "frame_count": total,
        "width": W, "height": H, "inbetween_generation": "none",
        "render_method": "deterministic authored curves and layered 2D drawing",
        "frames": "frames/frame_%06d.png", "video_exported": False,
        "audio_included": False, "max_video_bytes": max_bytes,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    video = output / "softframe_scene.mp4"
    export_result = None
    if make_video:
        export_result = export_video(
            frames, video, fps=fps, audio_path=audio_path, max_bytes=max_bytes,
            loop_audio=audio_path is not None,
        )
        manifest["video_exported"] = True
        manifest["audio_included"] = export_result["audio_included"]
        manifest["video_bytes"] = export_result["bytes"]
        manifest["video_bitrate_kbps"] = export_result["video_bitrate_kbps"]
        manifest["audio_bitrate_kbps"] = export_result["audio_bitrate_kbps"]
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "frames": total, "video": str(video) if make_video else None,
        "manifest": str(output / "manifest.json"), "export": export_result,
    }


def main():
    parser = argparse.ArgumentParser(description="Render Softframe frames and optional audio-capable MP4.")
    parser.add_argument("--output", default="renders/first-scene")
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--video", action="store_true", help="Encode an MP4 after rendering frames.")
    parser.add_argument("--audio", help="Optional audio file to synchronize and mux into the MP4.")
    parser.add_argument("--max-bytes", type=int, help="Hard MP4 file-size ceiling; e.g. 1000000 for 1 MB.")
    args = parser.parse_args()
    print(json.dumps(render(
        Path(args.output), args.duration, args.fps, args.video,
        audio_path=args.audio, max_bytes=args.max_bytes,
    ), indent=2))


if __name__ == "__main__":
    main()
