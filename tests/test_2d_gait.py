import pytest
from softframe.anatomy import build_humanoid_skeleton
from softframe.animation.gait import walk_cycle_2d


def test_humanoid_skeleton_has_articulated_limbs_for_2d_animation():
    model = build_humanoid_skeleton("Mika", 300, 600)
    names = {bone.name for bone in model.bones}
    assert {"root", "spine", "neck", "head"} <= names
    assert {"left_thigh", "left_shin", "left_foot"} <= names
    assert {"right_thigh", "right_shin", "right_foot"} <= names
    assert {"left_upper_arm", "left_forearm", "left_hand"} <= names
    assert {"right_upper_arm", "right_forearm", "right_hand"} <= names
    assert len(model.bones) >= 16


def test_2d_gait_is_deterministic_and_opposes_arms_and_legs():
    model = build_humanoid_skeleton("Mika", 300, 600)
    a = walk_cycle_2d(model, 3, 12)
    b = walk_cycle_2d(model, 3, 12)
    assert a == b
    by_name = {bone.name: bone.id for bone in model.bones}
    assert a[by_name["left_thigh"]].rotation == pytest.approx(-a[by_name["right_thigh"]].rotation)
    assert a[by_name["left_upper_arm"]].rotation == pytest.approx(-a[by_name["right_upper_arm"]].rotation)


def test_2d_gait_wraps_and_validates_parameters():
    model = build_humanoid_skeleton("Mika", 300, 600)
    assert walk_cycle_2d(model, 0, 12) == walk_cycle_2d(model, 12, 12)
    with pytest.raises(ValueError):
        walk_cycle_2d(model, -1)
    with pytest.raises(ValueError):
        walk_cycle_2d(model, 0, stride=-1)
