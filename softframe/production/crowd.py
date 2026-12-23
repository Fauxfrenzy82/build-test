"""Deterministic CPU crowd steering with spatial-hash neighbourhood queries."""
from __future__ import annotations

from dataclasses import dataclass
from math import hypot, isfinite
from typing import Iterable

from ..geometry import Vec2


@dataclass
class CrowdAgent:
    id: str
    position: Vec2
    target: Vec2
    velocity: Vec2 = Vec2()
    radius: float = 8.0
    max_speed: float = 42.0
    max_force: float = 90.0
    active: bool = True

    def __post_init__(self):
        if not self.id:
            raise ValueError("crowd agent ID cannot be blank")
        values = (self.position.x, self.position.y, self.target.x, self.target.y,
                  self.velocity.x, self.velocity.y, self.radius, self.max_speed, self.max_force)
        if not all(isfinite(value) for value in values):
            raise ValueError("crowd agent values must be finite")
        if self.radius <= 0 or self.max_speed < 0 or self.max_force <= 0:
            raise ValueError("invalid crowd agent physical parameters")


@dataclass(frozen=True)
class CrowdStats:
    active_agents: int
    neighbour_checks: int
    average_speed: float
    maximum_speed: float


class CrowdSimulation:
    """Fixed-step steering with goal seeking and local collision avoidance.

    Spatial hashing limits neighbour checks to nearby cells. Agent iteration and
    pair ordering are stable, so identical input produces identical output.
    """
    def __init__(self, agents: Iterable[CrowdAgent] = (), cell_size: float = 48.0,
                 separation: float = 1.6, goal: float = 1.0):
        if not isfinite(cell_size) or cell_size <= 0:
            raise ValueError("cell_size must be positive and finite")
        if not isfinite(separation) or separation < 0 or not isfinite(goal) or goal < 0:
            raise ValueError("steering weights must be finite and non-negative")
        agent_list = list(agents)
        self.agents = {agent.id: agent for agent in agent_list}
        if len(self.agents) != len(agent_list):
            raise ValueError("duplicate crowd agent IDs")
        self.max_radius = max((agent.radius for agent in agent_list), default=0.0)
        self.cell_size = cell_size
        self.separation = separation
        self.goal = goal

    def _grid(self, agents: list[CrowdAgent]) -> dict[tuple[int, int], list[CrowdAgent]]:
        grid: dict[tuple[int, int], list[CrowdAgent]] = {}
        for agent in agents:
            cell = (int(agent.position.x // self.cell_size), int(agent.position.y // self.cell_size))
            grid.setdefault(cell, []).append(agent)
        return grid

    @staticmethod
    def _limit(vector: Vec2, maximum: float) -> Vec2:
        length = hypot(vector.x, vector.y)
        if length <= maximum or length <= 1e-12:
            return vector
        return vector * (maximum / length)

    def step(self, dt: float) -> CrowdStats:
        if not isfinite(dt) or dt <= 0 or dt > 0.25:
            raise ValueError("dt must be finite and in (0, 0.25]")
        active = sorted((agent for agent in self.agents.values() if agent.active), key=lambda a: a.id)
        grid = self._grid(active)
        updates: dict[str, tuple[Vec2, Vec2]] = {}
        checks = 0
        speeds = []
        for agent in active:
            cx, cy = int(agent.position.x // self.cell_size), int(agent.position.y // self.cell_size)
            neighbours = []
            reach = max(1, int((agent.radius + self.max_radius) * 2.5 // self.cell_size) + 1)
            for gx in range(cx - reach, cx + reach + 1):
                for gy in range(cy - reach, cy + reach + 1):
                    neighbours.extend(grid.get((gx, gy), ()))
            separation = Vec2()
            for other in sorted(neighbours, key=lambda a: a.id):
                if other.id == agent.id:
                    continue
                checks += 1
                dx, dy = agent.position.x - other.position.x, agent.position.y - other.position.y
                distance = hypot(dx, dy)
                desired = agent.radius + other.radius
                if 1e-9 < distance < desired * 2.5:
                    strength = (desired * 2.5 - distance) / (desired * 2.5 * distance)
                    separation = separation + Vec2(dx * strength, dy * strength)
            goal_dx = agent.target.x - agent.position.x
            goal_dy = agent.target.y - agent.position.y
            goal_distance = hypot(goal_dx, goal_dy)
            desired_velocity = (Vec2() if goal_distance <= 1e-9 else
                                Vec2(goal_dx / goal_distance, goal_dy / goal_distance) * agent.max_speed)
            steering = (desired_velocity - agent.velocity) * self.goal + separation * self.separation
            steering = self._limit(steering, agent.max_force)
            velocity = self._limit(agent.velocity + steering * dt, agent.max_speed)
            position = agent.position + velocity * dt
            updates[agent.id] = (position, velocity)
            speeds.append(hypot(velocity.x, velocity.y))
        for agent_id, (position, velocity) in updates.items():
            self.agents[agent_id].position = position
            self.agents[agent_id].velocity = velocity
        return CrowdStats(len(active), checks, sum(speeds) / len(speeds) if speeds else 0.0,
                          max(speeds, default=0.0))
