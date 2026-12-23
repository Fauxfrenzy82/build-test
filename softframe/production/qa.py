"""Structural and continuity checks for Softframe production projects."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from .project import ProductionProject


@dataclass(frozen=True)
class QAIssue:
    severity: str
    code: str
    location: str
    message: str


@dataclass(frozen=True)
class QAReport:
    issues: tuple[QAIssue, ...]

    @property
    def errors(self) -> tuple[QAIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == "error")

    @property
    def warnings(self) -> tuple[QAIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == "warning")

    @property
    def passed(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict:
        return {"passed": self.passed, "error_count": len(self.errors),
                "warning_count": len(self.warnings),
                "issues": [{"severity": item.severity, "code": item.code,
                            "location": item.location, "message": item.message}
                           for item in self.issues]}


def inspect_project(project: ProductionProject, verify_assets: bool = False) -> QAReport:
    """Check project structure, shot camera contracts and basic continuity.

    Warnings are non-blocking editorial observations. Errors indicate inputs
    likely to break deterministic rendering and should be fixed before a render.
    """
    issues: list[QAIssue] = []
    try:
        project.validate()
    except (TypeError, ValueError) as exc:
        issues.append(QAIssue("error", "project-invalid", project.name, str(exc)))
        return QAReport(tuple(issues))

    if not project.scenes:
        issues.append(QAIssue("warning", "empty-project", project.name,
                              "Project has no scenes yet."))

    for scene in project.scenes:
        scene_location = f"scene:{scene.name}"
        if not scene.shots:
            issues.append(QAIssue("warning", "empty-scene", scene_location,
                                  "Scene has no shots."))
        scene_end = max((shot.start_frame + shot.duration_frames for shot in scene.shots), default=0)
        previous_end = None
        ordered = sorted(scene.shots, key=lambda item: (item.start_frame, item.id))
        for shot in ordered:
            location = f"{scene_location}/shot:{shot.name}"
            if previous_end is not None and shot.start_frame > previous_end:
                issues.append(QAIssue("warning", "shot-gap", location,
                                      f"Shot begins {shot.start_frame - previous_end} frames after the previous shot ends."))
            previous_end = max(previous_end or 0, shot.start_frame + shot.duration_frames)
            camera = shot.camera if isinstance(shot.camera, dict) else {}
            try:
                zoom = float(camera.get("zoom", 1.0))
                values = (float(camera.get("x", 0.0)), float(camera.get("y", 0.0)),
                          zoom, float(camera.get("rotation", 0.0)))
                if not all(isfinite(value) for value in values) or zoom <= 0:
                    raise ValueError("camera transform must be finite with positive zoom")
            except (TypeError, ValueError) as exc:
                issues.append(QAIssue("error", "camera-invalid", location, str(exc)))
                values = (0.0, 0.0, 1.0, 0.0)
                zoom = 1.0
            if not isinstance(shot.camera, dict):
                issues.append(QAIssue("error", "camera-invalid", location,
                                      "Camera settings must be an object."))
            keyframes = camera.get("keyframes", [])
            if not isinstance(keyframes, list):
                issues.append(QAIssue("error", "camera-keyframes-invalid", location,
                                      "Camera keyframes must be a list."))
                keyframes = []
            seen = set()
            for key_index, key in enumerate(keyframes):
                key_location = f"{location}/camera-key:{key_index}"
                try:
                    frame = int(key["frame"])
                    interpolation = key.get("interpolation", "smooth")
                    key_zoom = float(key.get("zoom", zoom))
                    key_values = (float(key.get("x", values[0])), float(key.get("y", values[1])),
                                  key_zoom, float(key.get("rotation", values[3])))
                    if frame < 0 or frame >= shot.duration_frames:
                        raise ValueError("camera keyframe lies outside the shot")
                    if frame in seen:
                        raise ValueError("duplicate camera keyframe frame")
                    if interpolation not in {"linear", "smooth", "hold"}:
                        raise ValueError("unsupported camera interpolation")
                    if not all(isfinite(value) for value in key_values) or key_zoom <= 0:
                        raise ValueError("camera keyframe values must be finite with positive zoom")
                    seen.add(frame)
                except (KeyError, TypeError, ValueError) as exc:
                    issues.append(QAIssue("error", "camera-keyframe-invalid", key_location, str(exc)))
            if verify_assets and shot.background_path and not Path(shot.background_path).is_file():
                issues.append(QAIssue("error", "background-missing", location,
                                      f"Background file not found: {shot.background_path}"))
        for panel in scene.storyboard:
            if panel.frame >= scene_end and scene_end:
                issues.append(QAIssue("warning", "storyboard-outside-scene",
                                      f"{scene_location}/panel:{panel.id}",
                                      "Storyboard panel lies beyond the scene's final shot."))
    return QAReport(tuple(issues))
