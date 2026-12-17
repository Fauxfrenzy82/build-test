import math
import wave

import pytest

from softframe.audio import write_demo_score
from softframe.video import _frame_sequence


def test_demo_score_writes_valid_audio(tmp_path):
    target = write_demo_score(tmp_path / "score.wav", 1.25)
    with wave.open(str(target), "rb") as wav:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 22050
        assert wav.getnframes() == round(1.25 * 22050)


def test_demo_score_rejects_invalid_duration(tmp_path):
    with pytest.raises(ValueError):
        write_demo_score(tmp_path / "bad.wav", math.inf)


def test_frame_sequence_requires_contiguous_frames(tmp_path):
    (tmp_path / "frame_000000.png").write_bytes(b"x")
    (tmp_path / "frame_000001.png").write_bytes(b"x")
    pattern, count = _frame_sequence(tmp_path)
    assert pattern.name == "frame_%06d.png"
    assert count == 2


def test_frame_sequence_rejects_gaps(tmp_path):
    (tmp_path / "frame_000000.png").write_bytes(b"x")
    (tmp_path / "frame_000002.png").write_bytes(b"x")
    with pytest.raises(ValueError, match="gap"):
        _frame_sequence(tmp_path)


def test_shot_video_keeps_export_manifest_after_temporary_frames_are_removed(tmp_path, monkeypatch):
    import json
    from pathlib import Path
    import softframe.production.shot_render as shot_render_module
    from softframe.production import ProductionProject, Scene, Shot, ShotRenderer

    def fake_export(frames_dir, output, fps, audio_path=None, max_bytes=None, loop_audio=False):
        assert len(list(Path(frames_dir).glob("frame_*.png"))) == 2
        return {"video": str(output), "bytes": 321, "audio_included": True}

    monkeypatch.setattr(shot_render_module, "export_video", fake_export)
    shot = Shot("test-shot", 0, 2, [])
    project = ProductionProject("Test", 24, 16, 16, [Scene("Scene", [shot])], [])
    renderer = ShotRenderer(project)
    result = renderer.render_shot_video(
        shot, tmp_path / "shot.mp4", audio_path="score.wav", max_bytes=1_000_000
    )
    manifest_path = Path(result["manifest"])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["video_exported"] is True
    assert manifest["audio_included"] is True
    assert manifest["video_bytes"] == 321
