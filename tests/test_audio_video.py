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
