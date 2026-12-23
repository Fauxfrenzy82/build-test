from softframe.animation.action import ActionLayer, ActionStack
from softframe.animation.timeline import Pose


def test_override_and_additive_layers_compose_in_priority_order():
    stack = ActionStack()
    stack.add(ActionLayer("walk", {"hip": Pose(rotation=0.5)}, "override", 1.0, 1))
    stack.add(ActionLayer("breathing", {"hip": Pose(y=2, rotation=0.1)}, "additive", 0.5, 2))
    pose = stack.evaluate({"hip": Pose()}, 4)["hip"]
    assert pose.rotation == 0.55
    assert pose.y == 1.0


def test_action_mask_and_fades():
    stack = ActionStack([ActionLayer("arm", {"arm": Pose(x=10), "leg": Pose(x=10)},
                                    mask=frozenset({"arm"}), start_frame=10,
                                    end_frame=20, fade_in=5, fade_out=5)])
    assert stack.evaluate({}, 10)["arm"].x == 0
    assert stack.evaluate({}, 15)["arm"].x == 10
    assert "leg" not in stack.evaluate({}, 15)
    assert stack.evaluate({}, 20)["arm"].x == 0


def test_action_layer_rejects_invalid_weight():
    import pytest
    with pytest.raises(ValueError):
        ActionLayer("bad", {}, weight=1.2)
