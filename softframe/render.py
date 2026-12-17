from __future__ import annotations
import argparse, json, math, shutil, subprocess
from pathlib import Path
from .scene import render_frame, W, H


def render(output: Path, duration: float = 5.0, fps: int = 24, make_video: bool = False) -> dict:
    """Render numbered PNG frames; encode MP4 only when explicitly requested."""
    if not math.isfinite(duration) or duration <= 0 or not isinstance(fps, int) or fps <= 0:
        raise ValueError("duration and fps must be finite positive values")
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
        "engine": "softframe", "version": "0.1.0", "status": "complete",
        "duration_seconds": duration, "fps": fps, "frame_count": total,
        "width": W, "height": H, "inbetween_generation": "none",
        "render_method": "deterministic authored curves and layered 2D drawing",
        "frames": "frames/frame_%06d.png", "video_exported": False,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    video = output / "softframe_scene.mp4"
    if make_video:
        ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
        if not ffmpeg:
            raise RuntimeError("FFmpeg is required for MP4 export; PNG frames were preserved.")
        if not ffprobe:
            raise RuntimeError("FFprobe is required to verify MP4 export; PNG frames were preserved.")
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps),
               "-i", str(frames / "frame_%06d.png"), "-frames:v", str(total),
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
               "-movflags", "+faststart", str(video)]
        subprocess.run(cmd, check=True)
        probe = subprocess.run([ffprobe, "-v", "error", "-count_frames", "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_frames",
            "-show_entries", "format=duration", "-of", "json", str(video)],
            capture_output=True, text=True)
        if probe.returncode != 0:
            raise RuntimeError("FFprobe could not verify the exported video")
        data = json.loads(probe.stdout)
        streams = data.get("streams", [])
        if not streams:
            raise RuntimeError("FFprobe returned no video stream")
        stream = streams[0]
        if (stream.get("width"), stream.get("height")) != (W, H):
            raise RuntimeError("Exported video dimensions do not match the render")
        if int(stream.get("nb_read_frames", 0)) != total:
            raise RuntimeError("Exported video frame count does not match the render")
        (output / "video-probe.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        manifest["video_exported"] = True
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"frames": total, "video": str(video) if make_video else None,
            "manifest": str(output / "manifest.json")}


def main():
    parser = argparse.ArgumentParser(description="Render Softframe 2D frames (MP4 is opt-in).")
    parser.add_argument("--output", default="renders/first-scene")
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--video", action="store_true", help="Explicitly encode an MP4 after rendering frames.")
    args = parser.parse_args()
    print(json.dumps(render(Path(args.output), args.duration, args.fps, args.video), indent=2))


if __name__ == "__main__":
    main()
