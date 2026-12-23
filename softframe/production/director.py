"""Safe, deterministic production-task graph for an AI or human director.

This is the execution contract, not an AI model. Agents may propose tasks, but
the plan only accepts named capabilities and explicit dependencies. It never
executes arbitrary shell commands or imports code from a brief.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable
import json
from pathlib import Path


ROLE_CAPABILITIES = {
    "director": {"brief", "storyboard", "shot_plan", "continuity_review"},
    "artist": {"create_artwork", "revise_artwork", "layer_cleanup"},
    "animator": {"pose", "keyframe", "deform", "gait", "facial_acting"},
    "cinematographer": {"camera", "blocking", "lens_plan", "transition_plan"},
    "renderer": {"render_preview", "render_final", "composite", "encode"},
    "critic": {"inspect_frames", "measure_motion", "quality_review", "continuity_review"},
    "sound": {"sound_design", "sync_audio", "mix"},
}

@dataclass(frozen=True)
class ProductionTask:
    id: str
    role: str
    capability: str
    depends_on: tuple[str, ...] = ()
    settings: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.id or not self.id.strip():
            raise ValueError("task ID cannot be blank")
        if self.role not in ROLE_CAPABILITIES:
            raise ValueError(f"unknown production role: {self.role}")
        if self.capability not in ROLE_CAPABILITIES[self.role]:
            raise ValueError(f"{self.role} cannot perform {self.capability}")
        if self.id in self.depends_on:
            raise ValueError("a task cannot depend on itself")
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError("duplicate task dependency")
        if not isinstance(self.settings, dict):
            raise ValueError("task settings must be an object")


@dataclass
class ProductionPlan:
    name: str
    tasks: list[ProductionTask] = field(default_factory=list)

    def validate(self) -> None:
        by_id = {task.id: task for task in self.tasks}
        if len(by_id) != len(self.tasks):
            raise ValueError("duplicate production task IDs")
        for task in self.tasks:
            missing = set(task.depends_on) - set(by_id)
            if missing:
                raise ValueError(f"task {task.id} has missing dependencies: {sorted(missing)}")
        self.execution_order()

    def execution_order(self) -> list[str]:
        by_id = {task.id: task for task in self.tasks}
        indegree = {task.id: len(task.depends_on) for task in self.tasks}
        children = {task.id: [] for task in self.tasks}
        for task in self.tasks:
            for dependency in task.depends_on:
                if dependency in children:
                    children[dependency].append(task.id)
        ready = sorted(task_id for task_id, degree in indegree.items() if degree == 0)
        order = []
        while ready:
            current = ready.pop(0)
            order.append(current)
            for child in sorted(children[current]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
                    ready.sort()
        if len(order) != len(by_id):
            raise ValueError("production task graph contains a dependency cycle")
        return order

    def to_dict(self) -> dict:
        self.validate()
        return {"format": "softframe-production-plan", "version": 1, "name": self.name,
                "tasks": [{"id": t.id, "role": t.role, "capability": t.capability,
                           "depends_on": list(t.depends_on), "settings": t.settings}
                          for t in self.tasks]}

    @classmethod
    def from_dict(cls, data: dict) -> "ProductionPlan":
        if data.get("format") != "softframe-production-plan" or data.get("version") != 1:
            raise ValueError("unsupported Softframe production plan")
        tasks = [ProductionTask(item["id"], item["role"], item["capability"],
                                tuple(item.get("depends_on", ())), dict(item.get("settings", {})))
                 for item in data.get("tasks", [])]
        plan = cls(data["name"], tasks)
        plan.validate()
        return plan

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "ProductionPlan":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def build_anime_pipeline(name: str = "Untitled sequence") -> ProductionPlan:
    """Create a small, auditable director-to-renderer-to-critic pipeline."""
    return ProductionPlan(name, [
        ProductionTask("brief", "director", "brief"),
        ProductionTask("storyboard", "director", "storyboard", ("brief",)),
        ProductionTask("blocking", "cinematographer", "blocking", ("storyboard",)),
        ProductionTask("art", "artist", "create_artwork", ("storyboard",)),
        ProductionTask("animation", "animator", "keyframe", ("art", "blocking")),
        ProductionTask("preview", "renderer", "render_preview", ("animation",)),
        ProductionTask("review", "critic", "inspect_frames", ("preview",)),
        ProductionTask("final", "renderer", "render_final", ("review",)),
        ProductionTask("sound", "sound", "sync_audio", ("final",)),
    ])
