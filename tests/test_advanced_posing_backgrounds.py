import math
import pytest
from PIL import Image
from softframe.geometry import Vec2
from softframe.animation import solve_two_bone_ik, ik_poses, Pose
from softframe.anatomy import create_figure_guide_document
from softframe.drawing import DrawingCanvas
from softframe.production import ProductionProject, Scene, Shot, ShotRenderer


def test_two_bone_ik_reaches_target_and_selects_bend_side():
    root=Vec2(10,10); target=Vec2(20,10)
    left=solve_two_bone_ik(root,target,7,7,1)
    right=solve_two_bone_ik(root,target,7,7,-1)
    assert left.reachable and right.reachable
    assert math.isclose((left.end-target).length(),0,abs_tol=1e-6)
    assert math.isclose((right.end-target).length(),0,abs_tol=1e-6)
    assert left.joint.y != right.joint.y
    poses=ik_poses("upper","lower",left)
    assert poses["upper"].rotation==left.root_rotation
    assert poses["lower"].rotation==left.child_rotation


def test_two_bone_ik_clamps_unreachable_target_and_rejects_bad_lengths():
    solution=solve_two_bone_ik(Vec2(),Vec2(100,0),5,5)
    assert not solution.reachable
    assert math.isclose((solution.end-Vec2()).length(),10,abs_tol=1e-5)
    with pytest.raises(ValueError):
        solve_two_bone_ik(Vec2(),Vec2(1,1),0,5)


def test_figure_guide_is_editable_vector_art_and_renders():
    doc=create_figure_guide_document(240,400,head_height=48)
    assert doc.name=="Figure construction guide"
    assert len(doc.layers)==2
    assert any(e["type"]=="path" for e in doc.layers[0].elements)
    assert any(e["type"]=="ellipse" for e in doc.layers[1].elements)
    image=DrawingCanvas(doc,scale=2).render()
    assert image.size==(480,800)
    assert image.getbbox() is not None


def test_multiplane_background_composites_back_to_front(tmp_path):
    far=Image.new("RGBA",(24,24),(255,0,0,255))
    near=Image.new("RGBA",(8,8),(0,0,255,255))
    shot=Shot("layered-bg",0,1,[],background_path="planes")
    project=ProductionProject("BG",12,24,24,[Scene("S",[shot])],[])
    renderer=ShotRenderer(project,backgrounds={"planes":[
        {"image":far,"x":0,"y":0},
        {"image":near,"x":8,"y":8,"opacity":.5}
    ]})
    renderer.render_project(tmp_path/"bg")
    frame=Image.open(tmp_path/"bg/scene_000_shot_000/frames/frame_000000.png").convert("RGBA")
    assert frame.getpixel((2,2))==(255,0,0,255)
    assert frame.getpixel((10,10))==(127,0,128,255)
