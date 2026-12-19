import json
from PIL import Image
import pytest

from softframe.three_d import (
    Bone3D, Camera3D, Character3D, JointPose3D, Rig3D, SoftwareRenderer3D,
    Vec3, create_anime_warrior, walk_cycle_pose,
)


def test_procedural_anime_character_is_a_valid_3d_mesh_and_rig():
    hero = create_anime_warrior()
    hero.validate()
    assert len(hero.rig.bones) >= 15
    assert len(hero.parts) >= 25
    assert sum(len(p.faces) for p in hero.parts) > 1000
    assert {b.name for b in hero.rig.bones} >= {
        "head", "spine", "left_thigh", "right_thigh",
        "left_upper_arm", "right_upper_arm",
    }


def test_rig_resolves_hierarchical_3d_transforms():
    rig = Rig3D([
        Bone3D("root", None, Vec3(1, 0, 0)),
        Bone3D("child", "root", Vec3(0, 2, 0)),
    ])
    world = rig.world_transforms({"root": JointPose3D(rotation=Vec3(0, 0, 1.5707963267948966))})
    child, _ = world["child"]
    assert abs(child.x - (-1)) < 1e-6
    assert abs(child.y - 0) < 1e-6


def test_rig_rejects_cycles_and_unknown_pose_targets():
    rig = Rig3D([Bone3D("a", "b", Vec3()), Bone3D("b", "a", Vec3())])
    with pytest.raises(ValueError, match="cycle"):
        rig.world_transforms()
    valid = Rig3D([Bone3D("root", None, Vec3())])
    with pytest.raises(ValueError, match="unknown 3D bones"):
        valid.world_transforms({"ghost": JointPose3D()})


def test_walk_cycle_is_deterministic_and_opposes_limbs():
    a = walk_cycle_pose(3, 12)
    b = walk_cycle_pose(3, 12)
    assert a == b
    assert a["left_thigh"].rotation.z == -a["right_thigh"].rotation.z
    assert a["left_upper_arm"].rotation.z == -a["right_upper_arm"].rotation.z


def test_camera_rejects_invalid_projection_and_projects_front_point():
    camera = Camera3D()
    assert camera.project(Vec3(0, 1.5, 0), 320, 180) is not None
    assert camera.project(Vec3(0, 1, 20), 320, 180) is None
    with pytest.raises(ValueError):
        Camera3D(fov_degrees=180)


def test_software_renderer_produces_nonempty_frame_and_depth_composites():
    hero = create_anime_warrior()
    renderer = SoftwareRenderer3D(240, 160)
    frame = renderer.render(hero)
    assert frame.size == (240, 160)
    assert frame.mode == "RGBA"
    assert frame.getbbox() == (0, 0, 240, 160)
    assert len(set(frame.getdata())) > 8
    moved = renderer.render(hero, walk_cycle_pose(3, 12))
    assert ImageChopsDifference(frame, moved) > 0


def ImageChopsDifference(a, b):
    from PIL import ImageChops
    # RGBA difference.getbbox() can ignore RGB changes when alpha is unchanged.
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is not None


def test_render_sequence_emits_12fps_motion_as_24fps_output(tmp_path):
    hero = create_anime_warrior()
    renderer = SoftwareRenderer3D(160, 120)
    result = renderer.render_sequence(hero, tmp_path / "walk", 0.5, 12, 24)
    assert result["frames"] == 12
    assert result["motion_frames"] == 6
    manifest = json.loads((tmp_path / "walk" / "manifest.json").read_text())
    assert manifest["motion_fps"] == 12
    assert manifest["fps"] == 24
    assert manifest["inbetween_generation"] == "none"
    assert (tmp_path / "walk" / "frames" / "frame_000011.png").exists()


def test_render_sequence_rejects_non_integer_fps_conversion(tmp_path):
    with pytest.raises(ValueError):
        SoftwareRenderer3D(64, 64).render_sequence(create_anime_warrior(), tmp_path, 1, 12, 25)

def test_3d_quality_renderer_supersamples_and_returns_native_dimensions():
    hero = create_anime_warrior()
    renderer = SoftwareRenderer3D(160, 120)
    image = renderer.render_quality(hero, walk_cycle_pose(2, 12), scale=2)
    assert image.size == (160, 120)
    assert image.mode == "RGBA"
    assert len(set(image.getdata())) > 8


def test_transparent_3d_render_keeps_background_clear_for_2d_compositing():
    hero = create_anime_warrior()
    renderer = SoftwareRenderer3D(240, 160, transparent_background=True)
    frame = renderer.render_quality(hero, scale=2)
    assert frame.getpixel((0, 0))[3] == 0
    assert any(pixel[3] > 0 for pixel in frame.getdata())
