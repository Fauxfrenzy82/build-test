import math
import pytest
from softframe.geometry import Vec2
from softframe.character import Bone, CharacterPart, CharacterModel
from softframe.drawing import DrawingDocument
from softframe.animation import Pose, Keyframe, Track, Timeline
from softframe.production import StoryboardPanel, Shot, Scene, ProductionProject

def test_character_bone_hierarchy_and_layer_binding():
    doc=DrawingDocument(100,160)
    root=Bone("torso",Vec2(50,40),30)
    arm=Bone("upper-arm",Vec2(65,55),24,parent_id=root.id)
    model=CharacterModel("Mika",100,160,[root,arm],[CharacterPart("arm",doc.layers[0].id,arm.id)])
    model.validate({layer.id for layer in doc.layers})
    assert CharacterModel.from_dict(model.to_dict()).bones[1].parent_id==root.id

def test_character_rejects_bone_cycles_and_missing_layers():
    a=Bone("a",Vec2(),10); b=Bone("b",Vec2(),10,parent_id=a.id); a.parent_id=b.id
    with pytest.raises(ValueError): CharacterModel("bad",10,10,[a,b]).validate()
    model=CharacterModel("bad",10,10,parts=[CharacterPart("hair","missing")])
    with pytest.raises(ValueError): model.validate(set())

def test_timeline_linear_smooth_and_angle_interpolation():
    track=Track("arm",[Keyframe(0,Pose(rotation=math.radians(350),x=0)),
                       Keyframe(10,Pose(rotation=math.radians(10),x=10))])
    mid=track.sample(5)
    assert mid.x==5
    assert abs(abs(mid.rotation)-2*math.pi)<1e-6
    hold=Track("eye",[Keyframe(0,Pose(opacity=1), "hold"),Keyframe(8,Pose(opacity=0))])
    assert hold.sample(7).opacity==1

def test_timeline_serialization_and_range_validation():
    timeline=Timeline(24,12,[Track("head",[Keyframe(0,Pose()),Keyframe(11,Pose(x=5))])])
    clone=Timeline.from_dict(timeline.to_dict())
    assert clone.sample(11)["head"].x==5
    with pytest.raises(ValueError): Timeline(24,10,[Track("x",[Keyframe(10,Pose())])])

def test_production_project_scene_shots_and_storyboard(tmp_path):
    shot=Shot("close-up",0,48,["hero"])
    scene=Scene("arrival",[shot],[StoryboardPanel(0,"Character enters the room")])
    project=ProductionProject("Pilot",24,1920,1080,[scene],["hero"])
    project.save(tmp_path/"pilot.sfp")
    clone=ProductionProject.load(tmp_path/"pilot.sfp")
    assert clone.scenes[0].shots[0].duration_frames==48
    clone.scenes[0].shots[0].character_ids=["unknown"]
    with pytest.raises(ValueError): clone.validate()


def test_parent_bone_rotation_moves_child_pivot():
    root=Bone("torso",Vec2(10,10),20)
    arm=Bone("arm",Vec2(20,10),15,parent_id=root.id)
    model=CharacterModel("rig",40,40,[root,arm])
    pose=model.evaluate_bones({root.id:Pose(rotation=math.pi/2)})
    child=pose[arm.id]
    assert abs(child.position.x-10)<1e-6
    assert abs(child.position.y-20)<1e-6
    assert abs(child.rotation-math.pi/2)<1e-6
from softframe.character_render import CharacterRenderer

def test_character_renderer_binds_drawing_layer_and_rig_pose():
    doc=DrawingDocument(40,40)
    layer=doc.layers[0]
    layer.elements.append({"type":"rectangle","bounds":[10,10,10,5],"fill":[255,0,0,255]})
    bone=Bone("root",Vec2(10,10),10)
    part=CharacterPart("torso",layer.id,bone.id,pivot=Vec2(10,10))
    model=CharacterModel("Hero",40,40,[bone],[part])
    renderer=CharacterRenderer(doc,model)
    still=renderer.render()
    moved=renderer.render({bone.id:Pose(x=5)})
    assert still.getpixel((12,12))[3]>0
    assert moved.getpixel((17,12))[3]>0
    assert moved.getpixel((12,12))[3]==0


def test_character_timeline_exports_frame_sequence(tmp_path):
    from softframe.animation.render import render_character_sequence
    doc=DrawingDocument(32,32)
    layer=doc.layers[0]
    layer.elements.append({"type":"rectangle","bounds":[8,8,8,8],"fill":[255,255,255,255]})
    bone=Bone("root",Vec2(8,8),8)
    model=CharacterModel("test",32,32,[bone],[CharacterPart("body",layer.id,bone.id,pivot=Vec2(8,8))])
    renderer=CharacterRenderer(doc,model)
    timeline=Timeline(12,3,[Track(bone.id,[Keyframe(0,Pose()),Keyframe(2,Pose(x=4))])])
    result=render_character_sequence(renderer,timeline,tmp_path/"clip")
    assert result["frames"]==3
    assert (tmp_path/"clip"/"frames"/"frame_000002.png").exists()
    manifest=__import__("json").loads((tmp_path/"clip"/"manifest.json").read_text())
    assert manifest["inbetween_generation"]=="none"

def test_character_renderer_quality_path_supersamples_and_returns_native_size():
    from softframe.character_render import CharacterRenderer
    from softframe.character import Bone, CharacterPart, CharacterModel
    from softframe.geometry import Vec2
    from softframe.drawing import DrawingDocument
    doc = DrawingDocument(48, 48)
    layer = doc.layers[0]
    layer.elements.append({"type":"path","commands":[
        {"op":"move","points":[[5.2,5.3]]},
        {"op":"line","points":[[40.7,36.4]]}],
        "stroke":[20,30,40,255],"stroke_width":2.0,"fill":None})
    bone = Bone("root", Vec2(0,0), 10)
    model = CharacterModel("Quality",48,48,[bone],[CharacterPart("body",layer.id,bone.id)])
    image = CharacterRenderer(doc,model).render_quality(scale=4)
    assert image.size == (48,48)
    assert image.mode == "RGBA"
    assert any(0 < a < 255 for a in image.getchannel("A").getdata())


def test_weighted_mesh_skinning_deforms_character_part_with_bone_pose():
    from softframe.character_render import CharacterRenderer, DeformableMesh
    doc = DrawingDocument(40,40)
    layer = doc.layers[0]
    layer.elements.append({"type":"rectangle","bounds":[10,10,10,10],"fill":[255,0,0,255]})
    root = Bone("root",Vec2(0,0),40)
    part = CharacterPart("body",layer.id,root.id)
    model = CharacterModel("skinned",40,40,[root],[part])
    mesh = DeformableMesh(
        [Vec2(0,0),Vec2(40,0),Vec2(40,40),Vec2(0,40)],
        [(0,1,2),(0,2,3)],
        [{root.id:1.0} for _ in range(4)])
    renderer = CharacterRenderer(doc,model,meshes={part.id:mesh})
    moved = renderer.render({root.id:Pose(x=6)})
    assert moved.getpixel((11,15))[3] == 0
    assert moved.getpixel((17,15))[3] > 0


def test_weighted_mesh_rejects_invalid_weights():
    from softframe.character_render import DeformableMesh
    root = Bone("root",Vec2(0,0),10)
    model = CharacterModel("bad mesh",20,20,[root],[])
    mesh = DeformableMesh([Vec2(0,0),Vec2(10,0),Vec2(0,10)],
                          [(0,1,2)],[{root.id:0.5},{root.id:1.0},{root.id:1.0}])
    with pytest.raises(ValueError,match="sum to one"):
        mesh.validate(model)


def test_character_sequence_quality_scale_preserves_native_frame_dimensions(tmp_path):
    from softframe.animation.render import render_character_sequence
    from PIL import Image
    doc = DrawingDocument(28, 20)
    layer = doc.layers[0]
    layer.elements.append({"type": "path", "commands": [
        {"op": "move", "points": [[2.3, 3.2]]},
        {"op": "cubic", "points": [[8.1, 1.2], [20.4, 18.2], [26.1, 4.3]]},
    ], "stroke": [25, 45, 80, 255], "stroke_width": 1.2, "fill": None})
    bone = Bone("root", Vec2(0, 0), 10)
    model = CharacterModel("quality", 28, 20, [bone], [CharacterPart("body", layer.id, bone.id)])
    renderer = CharacterRenderer(doc, model)
    timeline = Timeline(12, 2, [Track(bone.id, [Keyframe(0, Pose()), Keyframe(1, Pose(x=1))])])
    render_character_sequence(renderer, timeline, tmp_path / "hq-character", quality_scale=3)
    frame = Image.open(tmp_path / "hq-character" / "frames" / "frame_000000.png")
    assert frame.size == (28, 20)
    manifest = __import__("json").loads((tmp_path / "hq-character" / "manifest.json").read_text())
    assert manifest["quality_scale"] == 3
