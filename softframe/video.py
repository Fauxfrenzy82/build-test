"""FFmpeg video export with optional synchronized audio and a hard byte budget."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path


def _frame_sequence(frames_dir: str | Path) -> tuple[Path, int]:
    root = Path(frames_dir)
    frames = sorted(root.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"))
    if not frames:
        raise ValueError(f"no numbered PNG frames found in {root}")
    for index, frame in enumerate(frames):
        expected = root / f"frame_{index:06d}.png"
        if frame != expected:
            raise ValueError(f"frame sequence has a gap at {index}")
    return root / "frame_%06d.png", len(frames)


def _probe(ffprobe: str, output: Path) -> dict:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-count_frames", "-show_streams",
         "-show_format", "-of", "json", str(output)],
        capture_output=True, text=True,
    )
    if result.returncode:
        raise RuntimeError(f"FFprobe could not verify exported video: {result.stderr[-1000:]}")
    return json.loads(result.stdout)


def export_video(
    frames_dir: str | Path,
    output: str | Path,
    fps: int = 24,
    audio_path: str | Path | None = None,
    max_bytes: int | None = None,
    loop_audio: bool = False,
) -> dict:
    """Encode a numbered PNG sequence as MP4 and optionally mux an audio track.

    If max_bytes is supplied, retries with progressively lower video bitrates
    until the final MP4 is within the exact byte limit or a safe minimum is hit.
    Audio is padded with silence or trimmed to match the video duration.
    """
    if not isinstance(fps, int) or fps < 1:
        raise ValueError("fps must be a positive integer")
    if max_bytes is not None and (not isinstance(max_bytes, int) or max_bytes < 32768):
        raise ValueError("max_bytes must be an integer of at least 32768")
    pattern, frame_count = _frame_sequence(frames_dir)
    duration = frame_count / fps
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("invalid frame sequence duration")

    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("FFmpeg and FFprobe are required for verified MP4 export")
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    audio = Path(audio_path) if audio_path is not None else None
    if audio is not None and not audio.is_file():
        raise FileNotFoundError(f"audio file not found: {audio}")

    audio_kbps = 32 if audio else 0
    if max_bytes is None:
        video_kbps = 900
    else:
        # Reserve 12% for MP4/container overhead and bitrate-control variation.
        total_kbps = max_bytes * 0.88 * 8 / duration / 1000
        video_kbps = max(48, int(total_kbps - audio_kbps - 12))

    attempts = 1 if max_bytes is None else 8
    last_probe = None
    for attempt in range(attempts):
        command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                   "-framerate", str(fps), "-i", str(pattern)]
        if audio is not None:
            if loop_audio:
                command += ["-stream_loop", "-1"]
            command += ["-i", str(audio)]
        command += ["-map", "0:v:0"]
        if audio is not None:
            command += ["-map", "1:a:0", "-af", "apad", "-t", f"{duration:.6f}",
                        "-c:a", "aac", "-b:a", f"{audio_kbps}k", "-ac", "1"]
        command += ["-frames:v", str(frame_count), "-c:v", "libx264",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-b:v", f"{video_kbps}k", "-maxrate", f"{video_kbps}k",
                    "-bufsize", f"{max(video_kbps * 2, 96)}k",
                    "-movflags", "+faststart", str(target)]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"FFmpeg video export failed: {exc.stderr[-1500:]}") from exc

        size = target.stat().st_size
        last_probe = _probe(ffprobe, target)
        streams = last_probe.get("streams", [])
        video_streams = [s for s in streams if s.get("codec_type") == "video"]
        audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
        if not video_streams:
            raise RuntimeError("exported MP4 has no video stream")
        video_stream = video_streams[0]
        if int(video_stream.get("nb_read_frames", 0)) != frame_count:
            raise RuntimeError("exported MP4 frame count does not match source frames")
        if audio is not None and not audio_streams:
            raise RuntimeError("audio was requested but the MP4 has no audio stream")
        if max_bytes is None or size <= max_bytes:
            result = {
                "video": str(target), "bytes": size, "max_bytes": max_bytes,
                "duration_seconds": duration, "fps": fps, "frame_count": frame_count,
                "audio_included": bool(audio_streams), "video_bitrate_kbps": video_kbps,
                "audio_bitrate_kbps": audio_kbps if audio_streams else 0,
                "probe": last_probe,
            }
            target.with_suffix(".probe.json").write_text(
                json.dumps(last_probe, indent=2), encoding="utf-8"
            )
            return result
        if attempt + 1 < attempts:
            video_kbps = max(48, int(video_kbps * max_bytes / size * 0.88))
        else:
            break

    target.unlink(missing_ok=True)
    raise RuntimeError(
        f"could not satisfy MP4 size budget: target {max_bytes} bytes; "
        f"last output {size} bytes; minimum video bitrate reached"
    )
