import math

from softframe.anatomy import build_humanoid_skeleton
from softframe.animation.performance import performance_pose
from softframe.geometry import Vec2


def test_performance_pose_is_deterministic_and_has_action_phases():
    character = build_humanoid_skeleton("test", 360, 360)
    first = performance_pose(character, 64, fps=24)
    again = performance_pose(character, 64, fps=24)
    assert first == again
    assert first
    # The action is not a static held cel: strike phase changes the torso/arm rig.
    before = performance_pose(character, 48, fps=24)
    strike = performance_pose(character, 66, fps=24)
    by_name = {bone.name: bone.id for bone in character.bones}
    assert before[by_name["spine"]].rotation != strike[by_name["spine"]].rotation
    assert before[by_name["right_upper_arm"]].rotation != strike[by_name["right_upper_arm"]].rotation


def test_performance_pose_rejects_invalid_timing():
    character = build_humanoid_skeleton("test", 360, 360)
    import pytest
    with pytest.raises(ValueError):
        performance_pose(character, -1, fps=24)
    with pytest.raises(ValueError):
        performance_pose(character, 0, fps=0)
