from PIL import Image
from softframe.drawing import DrawingDocument
from softframe.animation import CelExposure, ExposureTrack, ExposureSheet
from softframe.production import ProductionProject, Scene, Shot, ShotRenderer


def test_shot_renderer_includes_exposure_sheet_cels(tmp_path):
    cel=DrawingDocument(16,16)
    cel.layers[0].elements.append({"type":"rectangle","bounds":[4,4,8,8],"fill":[0,0,255,255]})
    shot=Shot("cel-shot",0,2,[])
    project=ProductionProject("Cel pilot",12,16,16,[Scene("Scene",[shot])],[])
    sheet=ExposureSheet(12,2,[ExposureTrack("foreground",[CelExposure(0,2,"blue")])])
    renderer=ShotRenderer(project,drawings={"blue":cel},exposure_sheets={shot.id:sheet})
    renderer.render_project(tmp_path/"cel")
    frame=Image.open(tmp_path/"cel/scene_000_shot_000/frames/frame_000001.png").convert("RGBA")
    assert frame.getpixel((8,8))==(0,0,255,255)
    assert frame.getpixel((1,1))[3]==0
