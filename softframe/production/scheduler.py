"""Resumable, bounded CPU frame scheduler with atomic PNG and manifest writes."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile
from threading import Lock
from typing import Callable

from PIL import Image


@dataclass(frozen=True)
class RenderProgress:
    total_frames: int
    completed_frames: int
    reused_frames: int
    rendered_frames: int
    output_dir: str


class FrameScheduler:
    """Render independent frames with bounded concurrency and crash-safe resume.

    A caller-supplied render_key identifies scene/asset/settings state. If that
    key or the frame count changes, old completion records are not reused.
    """
    def __init__(self, workers: int = 1):
        if workers < 1 or workers > 16:
            raise ValueError("workers must be between 1 and 16")
        self.workers = workers

    def render(self, frame_count: int, render_frame: Callable[[int], Image.Image],
               output_dir: str | Path, render_key: str, resume: bool = True) -> RenderProgress:
        if frame_count < 1 or not render_key.strip():
            raise ValueError("frame_count and render_key are required")
        root = Path(output_dir)
        root.mkdir(parents=True, exist_ok=True)
        manifest_path = root / "render-manifest.json"
        lock = Lock()
        completed: set[int] = set()
        if resume and manifest_path.is_file():
            try:
                previous = json.loads(manifest_path.read_text(encoding="utf-8"))
                if previous.get("render_key") == render_key and previous.get("frame_count") == frame_count:
                    for index in previous.get("completed", []):
                        target = root / f"frame_{int(index):06d}.png"
                        if 0 <= int(index) < frame_count and target.is_file() and target.stat().st_size > 0:
                            try:
                                with Image.open(target) as image:
                                    image.verify()
                                completed.add(int(index))
                            except Exception:
                                pass
            except (OSError, ValueError, TypeError):
                completed.clear()

        def write_manifest():
            payload = {"format": "softframe-render-manifest", "version": 1,
                       "render_key": render_key, "frame_count": frame_count,
                       "completed": sorted(completed)}
            fd, temporary = tempfile.mkstemp(prefix=".manifest-", suffix=".tmp", dir=root)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as stream:
                    json.dump(payload, stream, indent=2)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, manifest_path)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)

        pending = [index for index in range(frame_count) if index not in completed]
        reused = len(completed)

        def render_one(index: int):
            image = render_frame(index)
            if not isinstance(image, Image.Image):
                raise TypeError(f"frame {index} renderer did not return a Pillow image")
            target = root / f"frame_{index:06d}.png"
            fd, temporary = tempfile.mkstemp(prefix=f".frame-{index:06d}-", suffix=".png", dir=root)
            os.close(fd)
            try:
                image.save(temporary, format="PNG", optimize=False)
                os.replace(temporary, target)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
            with lock:
                completed.add(index)
                write_manifest()
            return index

        write_manifest()
        if self.workers == 1:
            for index in pending:
                render_one(index)
        else:
            with ThreadPoolExecutor(max_workers=self.workers, thread_name_prefix="softframe-frame") as pool:
                futures = [pool.submit(render_one, index) for index in pending]
                for future in as_completed(futures):
                    future.result()
        return RenderProgress(frame_count, len(completed), reused, len(pending), str(root))
