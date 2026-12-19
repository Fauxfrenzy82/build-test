import pytest
from softframe.anatomy import build_humanoid_skeleton
from softframe.animation.facial import facial_expression_pose


def test_humanoid_rig_includes_facial_controls_and_expression_poses():
    character=build_humanoid_skeleton("Face",300,600)
    names={bone.name for bone in character.bones}
    assert {"jaw","left_eye","right_eye","left_brow","right_brow"} <= names
    neutral=facial_expression_pose(character)
    happy=facial_expression_pose(character,"happy",blink=0.5,gaze_x=0.2,brow_raise=0.3)
    by_name={bone.name:bone.id for bone in character.bones}
    assert neutral[by_name["left_eye"]].scale_y == 1.0
    assert happy[by_name["left_eye"]].scale_y < 1.0
    assert happy[by_name["left_eye"]].x == pytest.approx(0.4)
    assert happy[by_name["jaw"]].rotation != neutral[by_name["jaw"]].rotation


def test_facial_controls_validate_ranges():
    character=build_humanoid_skeleton("Face",300,600)
    with pytest.raises(ValueError): facial_expression_pose(character,"unknown")
    with pytest.raises(ValueError): facial_expression_pose(character,blink=1.1)
