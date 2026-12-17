"""Five-second quality-gate animation rendered through the Softframe drawing engine."""
from __future__ import annotations
import argparse, json, math, shutil, subprocess
from pathlib import Path as FilePath
from ..drawing import DrawingDocument, DrawingCanvas, Path, Brush, StrokeBuilder

W,H=640,360

def _path(layer,path): layer.elements.append(path.to_dict())
def _shape(layer,kind,bounds,fill,stroke=None,width=1):
    layer.elements.append({"type":kind,"bounds":list(bounds),"fill":fill,"stroke":stroke,"stroke_width":width})

def build_demo_document(frame:int,fps:int=24)->DrawingDocument:
    t=frame/fps
    doc=DrawingDocument(W,H,"Softframe Drawing Engine Quality Gate")
    bg=doc.layers[0]; bg.name="Atmosphere"
    bg.elements.append({"type":"linear_gradient","bounds":[0,0,W,H],"start":[0,0],"end":[W,H],
        "color_start":[13,19,43,255],"color_end":[77,43,91,255]})
    # Soft, deliberately layered environmental light.
    bg.elements.extend([
      {"type":"ellipse","bounds":[430,20,170,170],"fill":[255,180,126,34]},
      {"type":"ellipse","bounds":[40,215,220,120],"fill":[54,160,184,28]},
      {"type":"linear_gradient","bounds":[0,260,W,100],"start":[0,260],"end":[0,360],
       "color_start":[9,14,30,0],"color_end":[5,9,22,210]}
    ])
    art=doc.add_layer("Character base")
    # Neck and clothing.
    _path(art,Path(fill=(43,52,82,255),stroke=(22,27,48,255),stroke_width=3)
        .move_to(250,286).cubic_to(__import__("softframe").geometry.Vec2(262,322),__import__("softframe").geometry.Vec2(378,322),__import__("softframe").geometry.Vec2(390,286))
        .line_to(440,360).line_to(200,360).close())
    _path(art,Path(fill=(217,151,120,255),stroke=(83,51,58,255),stroke_width=2)
        .move_to(270,240).line_to(370,240).line_to(365,310).cubic_to(__import__("softframe").geometry.Vec2(330,332),__import__("softframe").geometry.Vec2(290,320),__import__("softframe").geometry.Vec2(275,305)).close())
    # Face silhouette.
    _path(art,Path(fill=(244,190,157,255),stroke=(74,47,58,255),stroke_width=3)
        .move_to(230,112).cubic_to(__import__("softframe").geometry.Vec2(225,50),__import__("softframe").geometry.Vec2(410,50),__import__("softframe").geometry.Vec2(410,120))
        .cubic_to(__import__("softframe").geometry.Vec2(410,218),__import__("softframe").geometry.Vec2(370,275),__import__("softframe").geometry.Vec2(320,280))
        .cubic_to(__import__("softframe").geometry.Vec2(267,276),__import__("softframe").geometry.Vec2(230,218),__import__("softframe").geometry.Vec2(230,112)).close())
    # Ears and warm facial shading.
    _shape(art,"ellipse",(210,155,34,58),(225,155,135,255),(91,56,61,255),2)
    _shape(art,"ellipse",(396,155,34,58),(225,155,135,255),(91,56,61,255),2)
    _shape(art,"ellipse",(245,205,42,17),(226,123,119,55))
    _shape(art,"ellipse",(354,205,42,17),(226,123,119,55))
    # Hair mass, crown and fringe.
    hair=doc.add_layer("Hair silhouette")
    _path(hair,Path(fill=(31,35,62,255),stroke=(13,17,36,255),stroke_width=4)
      .move_to(220,150).cubic_to(__import__("softframe").geometry.Vec2(195,65),__import__("softframe").geometry.Vec2(248,28),__import__("softframe").geometry.Vec2(315,38))
      .cubic_to(__import__("softframe").geometry.Vec2(390,22),__import__("softframe").geometry.Vec2(442,83),__import__("softframe").geometry.Vec2(420,164))
      .cubic_to(__import__("softframe").geometry.Vec2(402,125),__import__("softframe").geometry.Vec2(385,110),__import__("softframe").geometry.Vec2(366,103))
      .cubic_to(__import__("softframe").geometry.Vec2(355,146),__import__("softframe").geometry.Vec2(333,160),__import__("softframe").geometry.Vec2(321,168))
      .cubic_to(__import__("softframe").geometry.Vec2(324,129),__import__("softframe").geometry.Vec2(314,112),__import__("softframe").geometry.Vec2(303,100))
      .cubic_to(__import__("softframe").geometry.Vec2(288,146),__import__("softframe").geometry.Vec2(261,163),__import__("softframe").geometry.Vec2(242,171))
      .cubic_to(__import__("softframe").geometry.Vec2(247,143),__import__("softframe").geometry.Vec2(238,129),__import__("softframe").geometry.Vec2(220,150)).close())
    # Eyes blink briefly, while line art remains intentional and stable.
    blink=any(abs(t-b)<.11 for b in (1.65,3.85))
    eyes=doc.add_layer("Eyes and expression")
    eye_h=3 if blink else 24
    for cx in (275,365):
        _path(eyes,Path(fill=(255,248,232,255),stroke=(44,34,48,255),stroke_width=3)
            .move_to(cx-24,168).cubic_to(__import__("softframe").geometry.Vec2(cx-8,168-eye_h),__import__("softframe").geometry.Vec2(cx+12,168-eye_h),__import__("softframe").geometry.Vec2(cx+25,168))
            .cubic_to(__import__("softframe").geometry.Vec2(cx+10,176+eye_h),__import__("softframe").geometry.Vec2(cx-10,176+eye_h),__import__("softframe").geometry.Vec2(cx-24,168)).close())
        if not blink:
            _shape(eyes,"ellipse",(cx-9,157,18,27),(74,129,153,255),(31,46,70,255),2)
            _shape(eyes,"ellipse",(cx-5,161,9,16),(23,35,59,255))
            _shape(eyes,"ellipse",(cx-5,159,6,6),(255,255,255,255))
        _path(eyes,Path(stroke=(31,27,43,255),stroke_width=4,fill=None)
            .move_to(cx-26,165).cubic_to(__import__("softframe").geometry.Vec2(cx-10,145),__import__("softframe").geometry.Vec2(cx+10,145),__import__("softframe").geometry.Vec2(cx+27,165)))
    # Nose and mouth.
    _path(eyes,Path(stroke=(153,91,91,180),stroke_width=2,fill=None)
        .move_to(319,177).cubic_to(__import__("softframe").geometry.Vec2(313,195),__import__("softframe").geometry.Vec2(315,198),__import__("softframe").geometry.Vec2(324,198)))
    _path(eyes,Path(stroke=(126,55,72,255),stroke_width=2.5,fill=None)
        .move_to(302,225).cubic_to(__import__("softframe").geometry.Vec2(315,233+math.sin(t*2)*1.2),__import__("softframe").geometry.Vec2(330,233+math.sin(t*2)*1.2),__import__("softframe").geometry.Vec2(342,224)))
    # Pressure-varied hair strands and highlights.
    ink=doc.add_layer("Ink and highlights")
    for j in range(7):
        x=245+j*20
        builder=StrokeBuilder(Brush(color=(111,145,181,185),size=2.3,hardness=.7,spacing=.16,min_size_ratio=.35),stabilization=.18)
        builder.add(x,65+j%3*5,.45); builder.add(x+18,91+j%2*7,.8); builder.add(x+42,118+j%4*3,.35)
        ink.elements.extend(builder.elements())
    # Small specular highlights and floating light motes.
    for x,y,r in [(258,151,3),(386,147,2),(293,205,2),(344,205,2)]:
        _shape(ink,"ellipse",(x-r,y-r,r*2,r*2),(255,240,216,230))
    return doc

def render_quality_gate(output:str|FilePath,fps:int=24,duration:float=5.0,make_video:bool=True)->dict:
    if fps<1 or duration<=0: raise ValueError("fps and duration must be positive")
    count=round(fps*duration)
    if count!=fps*duration: raise ValueError("duration must resolve to an integer frame count")
    output=FilePath(output); frames=output/"frames"
    if frames.exists(): shutil.rmtree(frames)
    frames.mkdir(parents=True)
    for i in range(count):
        image=DrawingCanvas(build_demo_document(i,fps),scale=1).render((8,11,25,255))
        image.save(frames/f"frame_{i:06d}.png",format="PNG",optimize=True)
    manifest={"engine":"Softframe","quality_gate":"drawing-engine","fps":fps,"duration_seconds":duration,
              "frame_count":count,"width":W,"height":H,"renderer":"DrawingCanvas","gpu_required":False}
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    video=None
    if make_video:
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg: raise RuntimeError("FFmpeg is required for MP4 export; PNG sequence was preserved")
        video=output/"softframe-drawing-quality.mp4"
        subprocess.run([ffmpeg,"-y","-loglevel","error","-framerate",str(fps),"-i",str(frames/"frame_%06d.png"),
            "-frames:v",str(count),"-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",str(video)],check=True)
        probe=shutil.which("ffprobe")
        if probe:
            result=subprocess.run([probe,"-v","error","-select_streams","v:0","-show_entries","stream=width,height,nb_frames,r_frame_rate",
                "-of","json",str(video)],capture_output=True,text=True,check=True)
            details=json.loads(result.stdout)["streams"][0]
            if int(details["width"])!=W or int(details["height"])!=H or int(details["nb_frames"])!=count:
                raise RuntimeError("exported video failed frame/dimension verification")
    return {"frames":count,"fps":fps,"duration":duration,"video":str(video) if video else None,"manifest":str(output/"manifest.json")}

def main():
    parser=argparse.ArgumentParser(description="Render the Softframe five-second drawing quality gate")
    parser.add_argument("--output",default="renders/drawing-quality")
    parser.add_argument("--fps",type=int,default=24)
    parser.add_argument("--duration",type=float,default=5.0)
    parser.add_argument("--frames-only",action="store_true")
    args=parser.parse_args()
    print(json.dumps(render_quality_gate(args.output,args.fps,args.duration,not args.frames_only),indent=2))

if __name__=="__main__": main()
