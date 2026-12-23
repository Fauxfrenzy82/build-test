"""CPU render-quality governor with hysteresis and explicit pixel budgets."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class QualityProfile:
    name: str
    resolution_scale: float
    curve_subdivisions: int
    shadow_blur_radius: float
    effect_samples: int
    max_pixels: int


PROFILES = (
    QualityProfile("draft", 0.50, 6, 1.0, 2, 960 * 540),
    QualityProfile("preview", 0.70, 10, 2.0, 4, 1600 * 900),
    QualityProfile("production", 1.00, 18, 4.0, 8, 1920 * 1080),
    QualityProfile("master", 1.00, 28, 7.0, 12, 2560 * 1440),
)


class QualityGovernor:
    """Adjust quality only after sustained pressure, never on a single spike.

    The governor does not alter scene semantics or animation timing. It changes
    optional sampling and raster budgets, and exposes its decisions for logs.
    """
    def __init__(self, initial: str = "preview", window: int = 12,
                 overload_ms: float = 45.0, recovery_ms: float = 25.0,
                 overload_frames: int = 3, recovery_frames: int = 18):
        if window < 1 or overload_frames < 1 or recovery_frames < 1:
            raise ValueError("quality governor counters must be positive")
        if not (isfinite(overload_ms) and isfinite(recovery_ms) and 0 < recovery_ms < overload_ms):
            raise ValueError("quality thresholds must be finite and recovery < overload")
        names = [profile.name for profile in PROFILES]
        if initial not in names:
            raise ValueError(f"unknown quality profile: {initial}")
        self.index = names.index(initial)
        self.timings: deque[float] = deque(maxlen=window)
        self.overload_ms = overload_ms
        self.recovery_ms = recovery_ms
        self.overload_frames = overload_frames
        self.recovery_frames = recovery_frames
        self._over = 0
        self._under = 0
        self.events: list[dict] = []

    @property
    def profile(self) -> QualityProfile:
        return PROFILES[self.index]

    @property
    def average_frame_ms(self) -> float | None:
        return sum(self.timings) / len(self.timings) if self.timings else None

    def observe(self, frame_ms: float) -> QualityProfile:
        if not isfinite(frame_ms) or frame_ms < 0:
            raise ValueError("frame time must be finite and non-negative")
        self.timings.append(float(frame_ms))
        average = self.average_frame_ms or 0.0
        if average > self.overload_ms:
            self._over += 1
            self._under = 0
        elif average < self.recovery_ms:
            self._under += 1
            self._over = 0
        else:
            self._over = self._under = 0

        old = self.profile.name
        if self._over >= self.overload_frames and self.index > 0:
            self.index -= 1
            self._over = self._under = 0
        elif self._under >= self.recovery_frames and self.index < len(PROFILES) - 1:
            self.index += 1
            self._over = self._under = 0
        if old != self.profile.name:
            self.events.append({"from": old, "to": self.profile.name,
                                "average_frame_ms": round(average, 3)})
        return self.profile

    def output_size(self, width: int, height: int) -> tuple[int, int]:
        if width < 1 or height < 1:
            raise ValueError("output dimensions must be positive")
        profile = self.profile
        scale = min(profile.resolution_scale,
                    (profile.max_pixels / (width * height)) ** 0.5)
        return max(1, round(width * scale)), max(1, round(height * scale))
