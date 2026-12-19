"""Render a complete articulated anime-style performance through Softframe itself.

The demo is intentionally built from editable drawing layers, a semantic humanoid
rig, procedural locomotion/action poses, the production character renderer and
the project's FFmpeg exporter. It is not a separately drawn frame sequence.
"""
from __future__ import annotations

import argparse
import json
from math import pi
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from softframe.anatomy import AnatomyProfile, build_humanoid_skeleton
from softframe.animation.performance import performance_pose
from softframe.character import CharacterPart
from softframe.character_render import CharacterRenderer
from softframe.drawing import DrawingDocument, DrawingLayer
from softframe.drawing.paths import Path as VectorPath
from softframe.geometry import Vec2
from softframe.video import export_video


W, H = 720, 720
SKIN = (246, 190, 158, 255)
INK = (38, 34, 54, 255)
JACKET = (42, 67, 112, 255)
JACKET_LIGHT = (82, 126, 181, 255)
PANTS = (39, 45, 66, 255)
GOLD = (245, 184, 91, 255)


def capsule(layer, a, b, width, color, outline=INK):
    path = VectorPath(stroke=outline, stroke_width=width + 5)
    path.move_to(a.x, a.y).line_to(b.x, b.y)
    layer.elements.append(path.to_dict())
    inner = VectorPath(stroke=color, stroke_width=width)
    inner.move_to(a.x, a.y).line_to(b.x, b.y)
    layer.elements.append(inner.to_dict())
    r = width / 2
    for p in (a, b):
        layer.elements.append({"type": "ellipse",
            "bounds": [p.x-r, p.y-r, width, width],
            "fill": list(color), "stroke": list(outline), "stroke_width": 2.5})


def ellipse(layer, center, rx, ry, fill, stroke=INK, sw=3):
    layer.elements.append({"type": "ellipse",
        "bounds": [center.x-rx, center.y-ry, rx*2, ry*2],
        "fill": list(fill), "stroke": list(stroke), "stroke_width": sw})


def make_character():
    profile = AnatomyProfile(total_height_heads=7.2, shoulder_width_heads=2.15,
                             pelvis_width_heads=1.45, torso_heads=1.75,
                             leg_heads=3.45, arm_span_heads=7.1)
    rig = build_humanoid_skeleton("Aki", W, H, profile)
    by_name = {b.name: b for b in rig.bones}
    children = {b.id: [] for b in rig.bones}
    for bone in rig.bones:
        if bone.parent_id:
            children[bone.parent_id].append(bone)

    doc = DrawingDocument(W, H, "Aki — performance model", layers=[])
    parts = []
    for bone in rig.bones:
        layer = DrawingLayer(bone.name)
        doc.layers.append(layer)
        parts.append(CharacterPart(bone.name, layer.id, bone.id,
                                   z_index=len(parts), pivot=bone.pivot))

    def layer(name):
        return next(p for p in doc.layers if p.name == name)

    # Draw back-to-front by rig order: legs, torso, arms, neck, head and face.
    for name, width, color in [
        ("left_thigh", 48, PANTS), ("right_thigh", 48, PANTS),
        ("left_shin", 34, PANTS), ("right_shin", 34, PANTS),
        ("left_foot", 30, INK), ("right_foot", 30, INK),
        ("left_upper_arm", 34, JACKET), ("right_upper_arm", 34, JACKET),
        ("left_forearm", 28, JACKET_LIGHT), ("right_forearm", 28, JACKET_LIGHT),
        ("left_hand", 19, SKIN), ("right_hand", 19, SKIN),
        ("left_leg", 1, PANTS), ("right_leg", 1, PANTS),
    ]:
        b = by_name[name]
        target = children[b.id][0].pivot if children[b.id] else Vec2(
            b.pivot.x, b.pivot.y + max(20, b.length))
        capsule(layer(name), b.pivot, target, width, color)

    # Foot silhouettes point forward and stay attached to ankle pivots.
    for name, direction in [("left_foot", -1), ("right_foot", 1)]:
        b = by_name[name]
        ellipse(layer(name), Vec2(b.pivot.x + direction*9, b.pivot.y+5),
                22, 10, INK, INK, 1)

    root = by_name["root"]
    ellipse(layer("root"), root.pivot, 43, 25, PANTS)
    spine = by_name["spine"]
    ellipse(layer("spine"), spine.pivot, 57, 83, JACKET)
    ellipse(layer("spine"), Vec2(spine.pivot.x, spine.pivot.y-7),
            44, 58, JACKET_LIGHT, JACKET, 2)
    # Jacket lapels and seams.
    for sign in (-1, 1):
        p = VectorPath(fill=(220, 229, 244, 255), stroke=INK, stroke_width=2)
        p.move_to(spine.pivot.x, spine.pivot.y-55)
        p.line_to(spine.pivot.x+sign*19, spine.pivot.y-15)
        p.line_to(spine.pivot.x+sign*7, spine.pivot.y+5).close()
        layer("spine").elements.append(p.to_dict())

    neck = by_name["neck"]
    ellipse(layer("neck"), neck.pivot, 18, 22, SKIN)
    head = by_name["head"]
    ellipse(layer("head"), head.pivot, 43, 53, SKIN)
    # Hair cap and swept fringe.
    hair = layer("head")
    ellipse(hair, Vec2(head.pivot.x, head.pivot.y-25), 46, 34,
            (35, 37, 58, 255), INK, 3)
    fringe = VectorPath(fill=(35, 37, 58, 255), stroke=INK, stroke_width=2)
    fringe.move_to(head.pivot.x-39, head.pivot.y-25)
    fringe.cubic_to(Vec2(head.pivot.x-14, head.pivot.y-65),
                    Vec2(head.pivot.x+4, head.pivot.y-25),
                    Vec2(head.pivot.x+30, head.pivot.y-42))
    fringe.cubic_to(Vec2(head.pivot.x+23, head.pivot.y-8),
                    Vec2(head.pivot.x+1, head.pivot.y-2),
                    Vec2(head.pivot.x-39, head.pivot.y-25)).close()
    hair.elements.append(fringe.to_dict())

    # Facial features are separate articulated layers.
    for name, dx in [("left_eye", -16), ("right_eye", 16)]:
        b = by_name[name]
        ellipse(layer(name), b.pivot, 5.5, 9, (35, 38, 58, 255), (255,255,255,255), 1)
        ellipse(layer(name), Vec2(b.pivot.x+1.5,b.pivot.y-2), 1.8, 3,
                (255,255,255,255), (255,255,255,255), 0)
    for name, direction in [("left_brow",-1),("right_brow",1)]:
        b = by_name[name]
        capsule(layer(name), Vec2(b.pivot.x-7,b.pivot.y),
                Vec2(b.pivot.x+7,b.pivot.y-2), 3.5, INK, INK)
    jaw = by_name["jaw"]
    capsule(layer("jaw"), Vec2(jaw.pivot.x-8,jaw.pivot.y+5),
            Vec2(jaw.pivot.x+8,jaw.pivot.y+5), 2, (145,75,82,255), (145,75,82,255))

    rig.parts = parts
    rig.validate({x.id for x in doc.layers})
    return doc, rig


def background():
    image = Image.new("RGB", (W, H))
    px = image.load()
    for y in range(H):
        t = y / H
        color = (int(17+18*t), int(24+20*t), int(48+28*t))
        for x in range(W):
            px[x,y] = color
    draw = ImageDraw.Draw(image, "RGBA")
    # Atmospheric moon, distant skyline and ground plane.
    draw.ellipse((520,70,630,180), fill=(220,230,255,190))
    for i in range(11):
        x = i*76-10
        height = 95+(i*43)%125
        draw.rectangle((x,H-145-height,x+58,H-145), fill=(14,20,39,255))
        for wy in range(H-130-height,H-155,20):
            for wx in range(x+9,x+52,15):
                draw.rectangle((wx,wy,wx+4,wy+6),fill=(235,177,105,110))
    draw.rectangle((0,H-145,W,H),fill=(23,27,44,255))
    draw.line((0,H-145,W,H-145),fill=(118,143,182,150),width=2)
    return image.convert("RGBA").filter(ImageFilter.GaussianBlur(.25))


def render(output: Path, seconds: float, fps: int, quality: int):
    doc, rig = make_character()
    renderer = CharacterRenderer(doc, rig)
    frames = output / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    plate = background()
    count = round(seconds * fps)
    for frame in range(count):
        pose = performance_pose(rig, frame, fps=fps, cycle_frames=fps)
        sprite = renderer.render_quality(pose, scale=quality)
        canvas = plate.copy()
        # Small screen-space run-in and landing travel, without moving the rig origin.
        t = frame / fps
        x = round((W-sprite.width)/2 + (max(0,t-1.0)*8 if t < 3.5 else 20))
        y = round((H-sprite.height)/2 + 38)
        canvas.alpha_composite(sprite, (x,y))
        # Ground shadow gives the feet a visible contact reference.
        shadow = Image.new("RGBA",(W,H),(0,0,0,0))
        sd = ImageDraw.Draw(shadow)
        sd.ellipse((x+210,H-158,x+500,H-126),fill=(0,0,0,95))
        canvas = Image.alpha_composite(canvas, shadow)
        canvas.save(frames / f"frame_{frame:06d}.png")
    result = export_video(frames, output / "softframe_performance.mp4", fps)
    manifest = {
        "engine":"softframe", "kind":"articulated-character-performance",
        "character":"Aki", "frames":count, "fps":fps, "seconds":seconds,
        "quality_scale":quality, "motion":"walk-sprint-leap-strike-recovery",
        "renderer":"CharacterRenderer", "pose_source":"performance_pose",
        "inbetween_generation":"procedural rig motion; no learned image synthesis",
        "video":result,
    }
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2))
    return manifest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",default="renders/performance")
    parser.add_argument("--seconds",type=float,default=6.0)
    parser.add_argument("--fps",type=int,default=24)
    parser.add_argument("--quality",type=int,default=2)
    args=parser.parse_args()
    if args.seconds<=0 or args.fps<1 or not 1<=args.quality<=4:
        parser.error("seconds, FPS or quality is outside supported range")
    print(json.dumps(render(Path(args.output),args.seconds,args.fps,args.quality),indent=2))


if __name__=="__main__":
    main()
