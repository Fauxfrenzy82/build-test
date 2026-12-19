import math
import json
import pytest
from PIL import Image
from softframe.geometry import Vec2
from softframe.anatomy import AnatomyProfile, JointLimit, PoseConstraintSet, build_humanoid_skeleton
from softframe.animation import Pose, Timeline, Track, Keyframe
from softframe.character import Bone, CharacterModel, CharacterPart
from softframe.character_render import CharacterRenderer
from softframe.drawing import DrawingDocument
from softframe.production import ProductionProject, Scene, Shot, CameraTransform, CameraTrack, CameraKeyframe, ShotRenderer


def test_anatomy_profile_landmarks_are_proportional_and_scaled():
    profile=AnatomyProfile(total_height_heads=8.0, shoulder_width_heads=2.2)
    a=profile.landmarks(Vec2(100,10),20)
    b=profile.landmarks(Vec2(200,20),40)
    assert math.isclose(a["left_shoulder"].x-100, (b["left_shoulder"].x-200)/2)
    assert a["head_top"] == Vec2(100,10)
    assert a["left_ankle"].y > a["pelvis_center"].y


def test_skeleton_builder_and_joint_limits_are_validated():
    rig=build_humanoid_skeleton("Guide",300,600)
    assert {"root","spine","neck","head","left_upper_arm","right_upper_arm","left_leg","right_leg"} <= {b.name for b in rig.bones}
    arm=next(b for b in rig.bones if b.name=="left_upper_arm")
    limits=PoseConstraintSet({arm.id:JointLimit(-.5,.5,.8,1.2,12)})
    adjusted=limits.apply(rig,{arm.id:Pose(x=50,rotation=2,scale_x=2,opacity=2)})
    assert adjusted[arm.id].x==12
    assert adjusted[arm.id].rotation==.5
    assert adjusted[arm.id].scale_x==1.2
    assert adjusted[arm.id].opacity==1
    with pytest.raises(ValueError):
        PoseConstraintSet({"not-a-bone":JointLimit()}).apply(rig,{})


def test_camera_zoom_and_pan_are_deterministic():
    image=Image.new("RGBA",(20,20),(0,0,0,0))
    image.putpixel((10,10),(255,0,0,255))
    centered=CameraTransform(10,10).apply(image)
    zoomed=CameraTransform(10,10,2).apply(image)
    assert centered.getpixel((10,10))[3] > 0
    assert zoomed.getpixel((10,10))[3] > 0
    assert zoomed.getbbox() is not None
    track=CameraTrack([CameraKeyframe(0,CameraTransform(10,10,1)),
                       CameraKeyframe(10,CameraTransform(20,10,2))])
    mid=track.sample(5,CameraTransform.centered(20,20))
    assert math.isclose(mid.x,15)
    assert math.isclose(mid.zoom,1.5)


def test_shot_renderer_composes_background_camera_and_character(tmp_path):
    width=32; height=32
    doc=DrawingDocument(width,height)
    layer=doc.layers[0]
    layer.elements.append({"type":"rectangle","bounds":[12,12,8,8],"fill":[255,0,0,255]})
    bone=Bone("root",Vec2(16,16),10)
    character=CharacterModel("Hero",width,height,[bone],[CharacterPart("body",layer.id,bone.id,pivot=Vec2(16,16))])
    renderer=CharacterRenderer(doc,character)
    background=Image.new("RGBA",(width,height),(10,20,30,255))
    shot=Shot("closeup",0,3,["hero"],background_path="bg",
              camera={"x":0,"y":0,"zoom":1.0,"keyframes":[
                  {"frame":0,"x":0,"y":0,"zoom":1.0},
                  {"frame":2,"x":0,"y":0,"zoom":1.25}]})
    project=ProductionProject("Pilot",12,width,height,[Scene("Scene 1",[shot])],["hero"])
    pipeline=ShotRenderer(project,{"hero":renderer},backgrounds={"bg":background})
    result=pipeline.render_project(tmp_path/"render")
    assert len(result)==1 and result[0]["frames"]==3
    frame=Image.open(tmp_path/"render/scene_000_shot_000/frames/frame_000000.png").convert("RGBA")
    assert frame.size==(width,height)
    assert frame.getpixel((0,0))==(10,20,30,255)
    manifest=json.loads((tmp_path/"render/scene_000_shot_000/manifest.json").read_text())
    assert manifest["tracks"]==["background","authored-cels","characters","camera"]
    assert manifest["video_exported"] is False


def test_shot_renderer_rejects_missing_character_renderer(tmp_path):
    shot=Shot("missing",0,1,["hero"])
    project=ProductionProject("Pilot",24,16,16,[Scene("S",[shot])],["hero"])
    with pytest.raises(ValueError,match="missing character renderer"):
        ShotRenderer(project).render_project(tmp_path/"out")


def test_3d_overlay_frames_composite_into_2d_production_shot(tmp_path):
    width=48; height=48
    shot=Shot("hybrid",0,2,[],background_path="bg")
    project=ProductionProject("Hybrid",12,width,height,[Scene("Scene",[shot])],[])
    background=Image.new("RGBA",(width,height),(245,240,230,255))
    overlay=Image.new("RGBA",(width,height),(0,0,0,0))
    from PIL import ImageDraw
    ImageDraw.Draw(overlay).ellipse((16,10,32,30),fill=(220,30,40,255))
    frames=[overlay,overlay.copy()]
    pipeline=ShotRenderer(project,backgrounds={"bg":background},overlays={shot.id:frames})
    pipeline.render_project(tmp_path/"hybrid")
    frame=Image.open(tmp_path/"hybrid/scene_000_shot_000/frames/frame_000000.png").convert("RGBA")
    assert frame.getpixel((24,20))==(220,30,40,255)
    manifest=json.loads((tmp_path/"hybrid/scene_000_shot_000/manifest.json").read_text())
    assert "foreground-overlays" in manifest["tracks"]


def test_supersampled_shot_render_keeps_project_dimensions(tmp_path):
    width = 40
    height = 32
    doc = DrawingDocument(width, height)
    doc.layers[0].elements.append({
        "type": "path",
        "commands": [
            {"op": "move", "points": [[3.2, 4.1]]},
            {"op": "cubic", "points": [[12.7, 1.4], [27.3, 29.1], [36.2, 5.8]]},
        ],
        "stroke": [30, 50, 90, 255],
        "stroke_width": 1.1,
        "fill": None,
    })
    shot = Shot("final-quality", 0, 2, [], background_path=None)
    project = ProductionProject("HQ", 12, width, height, [Scene("Scene", [shot])], [])
    pipeline = ShotRenderer(project)
    pipeline.exposure_sheets[shot.id] = __import__("softframe.animation", fromlist=["ExposureSheet"]).ExposureSheet(
        12, 2, [__import__("softframe.animation", fromlist=["ExposureTrack"]).ExposureTrack(
            "ink", [__import__("softframe.animation", fromlist=["CelExposure"]).CelExposure(0, 2, "drawing")]
        )]
    )
    pipeline.drawings["drawing"] = doc
    result = pipeline.render_shot(shot, tmp_path / "hq-shot", quality_scale=3)
    frame = Image.open(tmp_path / "hq-shot" / "frames" / "frame_000000.png")
    assert frame.size == (width, height)
    manifest = json.loads((tmp_path / "hq-shot" / "manifest.json").read_text())
    assert manifest["quality_scale"] == 3
    assert result["frames"] == 2
