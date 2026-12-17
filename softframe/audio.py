"""Small deterministic original soundtrack generator for Softframe demos."""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path


def write_demo_score(path: str | Path, duration: float, sample_rate: int = 22050) -> Path:
    """Write an original, royalty-free ambient cue as 16-bit mono PCM WAV.

    The cue combines soft chord pads, a simple bell melody and a quiet pulse.
    It is intentionally generated with the Python standard library only.
    """
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be finite and positive")
    if not isinstance(sample_rate, int) or sample_rate < 8000:
        raise ValueError("sample_rate must be an integer of at least 8000 Hz")

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    total = round(duration * sample_rate)
    # A gentle C-major / A-minor progression, changing every four seconds.
    chords = (
        (130.81, 164.81, 196.00),
        (110.00, 130.81, 164.81),
        (87.31, 110.00, 130.81),
        (98.00, 123.47, 146.83),
    )
    melody = (523.25, 587.33, 659.25, 783.99, 659.25, 587.33, 493.88, 523.25)
    with wave.open(str(target), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        chunk = bytearray()
        for index in range(total):
            t = index / sample_rate
            chord = chords[int(t // 4) % len(chords)]
            pad = sum(math.sin(2 * math.pi * f * t) for f in chord) / 3
            pad += 0.22 * sum(math.sin(4 * math.pi * f * t + 0.3) for f in chord) / 3
            beat = t % 1.0
            pulse = math.sin(2 * math.pi * 65.41 * t) * math.exp(-beat * 7) * 0.10
            note_index = int(t * 1.5) % len(melody)
            note_phase = (t * 1.5) % 1.0
            bell_env = math.exp(-note_phase * 5.5)
            bell = (math.sin(2 * math.pi * melody[note_index] * t)
                    + 0.28 * math.sin(2 * math.pi * melody[note_index] * 2 * t)) * bell_env
            fade_in = min(1.0, t / 0.8)
            fade_out = min(1.0, max(0.0, (duration - t) / 1.2))
            sample = (0.19 * pad + 0.105 * bell + pulse) * fade_in * fade_out
            sample = max(-0.95, min(0.95, sample))
            chunk.extend(struct.pack("<h", int(sample * 32767)))
            if len(chunk) >= 65536:
                wav.writeframesraw(chunk)
                chunk.clear()
        if chunk:
            wav.writeframesraw(chunk)
    return target
