from math import isclose

import pytest

from softframe.geometry import Vec2
from softframe.animation.deformation import sample_spine, deform_ribbon, ribbon_polygon
from softframe.production.quality import QualityGovernor
from softframe.production.director import ProductionPlan, ProductionTask, build_anime_pipeline


def test_spine_is_arc_length_sampled_and_ribbon_has_two_edges():
    points = [Vec2(0, 0), Vec2(30, 20), Vec2(60, -10), Vec2(100, 0)]
    sections = sample_spine(points, section_count=21, radii=[2, 5, 3, 0.5])
    assert len(sections) == 21
    assert sections[0].center == points[0]
    assert sections[-1].center == points[-1]
    distances = [b.distance - a.distance for a, b in zip(sections, sections[1:])]
    assert max(distances) - min(distances) < 1e-8
    edges = deform_ribbon(sections)
    assert len(edges) == 21
    assert len(ribbon_polygon(sections)) == 42
    assert all(isclose(section.tangent.length(), 1.0, abs_tol=1e-7) for section in sections)


def test_spine_rejects_degenerate_and_invalid_radius_data():
    with pytest.raises(ValueError):
        sample_spine([Vec2(1, 1), Vec2(1, 1)])
    with pytest.raises(ValueError):
        sample_spine([Vec2(0, 0), Vec2(1, 0)], radii=[1, -1])


def test_quality_governor_degrades_only_after_sustained_overload():
    governor = QualityGovernor(initial="production", window=3, overload_ms=40,
                               recovery_ms=20, overload_frames=3, recovery_frames=5)
    governor.observe(90)
    governor.observe(90)
    assert governor.profile.name == "production"
    governor.observe(90)
    assert governor.profile.name == "preview"
    assert governor.output_size(1920, 1080)[0] < 1920


def test_quality_governor_recovers_gradually():
    governor = QualityGovernor(initial="preview", window=2, overload_ms=40,
                               recovery_ms=20, overload_frames=2, recovery_frames=4)
    for _ in range(4):
        governor.observe(10)
    assert governor.profile.name == "production"


def test_director_pipeline_is_dependency_ordered_and_serializable(tmp_path):
    plan = build_anime_pipeline("Test scene")
    order = plan.execution_order()
    assert order.index("art") < order.index("animation")
    assert order.index("blocking") < order.index("animation")
    path = tmp_path / "plan.json"
    plan.save(path)
    restored = ProductionPlan.load(path)
    assert restored.to_dict() == plan.to_dict()


def test_director_rejects_cycles_and_capability_escalation():
    plan = ProductionPlan("cycle", [
        ProductionTask("a", "director", "brief", ("b",)),
        ProductionTask("b", "critic", "inspect_frames", ("a",)),
    ])
    with pytest.raises(ValueError, match="cycle"):
        plan.validate()
    with pytest.raises(ValueError, match="cannot perform"):
        ProductionTask("unsafe", "artist", "render_final")
