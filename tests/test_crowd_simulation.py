from softframe.geometry import Vec2
from softframe.production.crowd import CrowdAgent, CrowdSimulation


def test_crowd_agents_move_towards_targets_deterministically():
    def build():
        return CrowdSimulation([
            CrowdAgent("a", Vec2(0, 0), Vec2(100, 0)),
            CrowdAgent("b", Vec2(0, 30), Vec2(100, 30)),
        ])
    first, second = build(), build()
    a = first.step(1 / 24)
    b = second.step(1 / 24)
    assert a == b
    assert first.agents["a"].position == second.agents["a"].position
    assert first.agents["a"].position.x > 0


def test_crowd_uses_local_neighbourhood_and_respects_speed():
    simulation = CrowdSimulation([
        CrowdAgent("a", Vec2(0, 0), Vec2(100, 0), max_speed=10),
        CrowdAgent("b", Vec2(5, 0), Vec2(-100, 0), max_speed=10),
        CrowdAgent("far", Vec2(1000, 1000), Vec2(1000, 1000)),
    ], cell_size=32)
    stats = simulation.step(0.1)
    assert stats.active_agents == 3
    assert stats.neighbour_checks == 2
    assert stats.maximum_speed <= 10


def test_crowd_rejects_unsafe_timestep():
    import pytest
    with pytest.raises(ValueError):
        CrowdSimulation().step(1.0)
