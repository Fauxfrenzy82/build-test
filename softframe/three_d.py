"""Deterministic CPU 3D character renderer for Softframe.

The module provides a small software rasterizer, perspective camera, hierarchical
3D rig, procedural anime-styled humanoid and authored walk-cycle motion. It uses
only the Python standard library and Pillow; no GPU, ML model or inference API.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import cos, sin, pi, sqrt, tan, radians
from pathlib import Path
from typing import Iterable
import json

from PIL import Image, ImageDraw


@dataclass(frozen=True)
class Vec3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, o: "Vec3") -> "Vec3":
        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o: "Vec3") -> "Vec3":
        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, n: float) -> "Vec3":
        return Vec3(self.x*n, self.y*n, self.z*n)

    __rmul__ = __mul__

    def dot(self, o: "Vec3") -> float:
        return self.x*o.x + self.y*o.y + self.z*o.z

    def cross(self, o: "Vec3") -> "Vec3":
        return Vec3(self.y*o.z-self.z*o.y, self.z*o.x-self.x*o.z,
                    self.x*o.y-self.y*o.x)

    def length(self) -> float:
        return sqrt(self.dot(self))

    def normalized(self) -> "Vec3":
        n = self.length()
        if n < 1e-10:
            raise ValueError("cannot normalize a zero vector")
        return self * (1.0/n)


@dataclass(frozen=True)
class Material3D:
    name: str
    color: tuple[int, int, int]
    shade_steps: int = 4
    outline: tuple[int, int, int] | None = None

    def __post_init__(self):
        if len(self.color) != 3 or any(c < 0 or c > 255 for c in self.color):
            raise ValueError("material color must be RGB bytes")
        if self.shade_steps < 2:
            raise ValueError("shade_steps must be at least two")


@dataclass
class MeshPart3D:
    name: str
    bone: str
    vertices: list[Vec3]
    faces: list[tuple[int, int, int]]
    material: Material3D

    def validate(self):
        if not self.vertices or not self.faces:
            raise ValueError(f"mesh part {self.name} is empty")
        for face in self.faces:
            if len(face) != 3 or any(i < 0 or i >= len(self.vertices) for i in face):
                raise ValueError(f"mesh part {self.name} has an invalid triangle")


@dataclass
class Bone3D:
    name: str
    parent: str | None
    offset: Vec3
    rest_rotation: Vec3 = Vec3()


@dataclass(frozen=True)
class JointPose3D:
    rotation: Vec3 = Vec3()
    translation: Vec3 = Vec3()


@dataclass
class Rig3D:
    bones: list[Bone3D]
    def validate(self):
        by_name = {b.name: b for b in self.bones}
        if len(by_name) != len(self.bones):
            raise ValueError("3D rig bone names must be unique")
        for b in self.bones:
            if b.parent is not None and b.parent not in by_name:
                raise ValueError(f"unknown parent bone {b.parent}")
        visiting, done = set(), set()
        def visit(name):
            if name in visiting:
                raise ValueError("3D rig contains a parent cycle")
            if name in done:
                return
            visiting.add(name)
            parent = by_name[name].parent
            if parent:
                visit(parent)
            visiting.remove(name)
            done.add(name)
        for b in self.bones:
            visit(b.name)

    def world_transforms(self, poses: dict[str, JointPose3D] | None = None):
        self.validate()
        by_name = {b.name: b for b in self.bones}
        poses = poses or {}
        result = {}
        def resolve(name):
            if name in result:
                return result[name]
            bone = by_name[name]
            pose = poses.get(name, JointPose3D())
            local_rot = bone.rest_rotation + pose.rotation
            local_pos = bone.offset + pose.translation
            if bone.parent:
                parent_pos, parent_rot = resolve(bone.parent)
                world_pos = parent_pos + rotate3(local_pos, parent_rot)
                world_rot = parent_rot + local_rot
            else:
                world_pos, world_rot = local_pos, local_rot
            result[name] = (world_pos, world_rot)
            return result[name]
        for bone in self.bones:
            resolve(bone.name)
        unknown = set(poses) - set(by_name)
        if unknown:
            raise ValueError(f"poses reference unknown 3D bones: {sorted(unknown)}")
        return result


def rotate3(v: Vec3, r: Vec3) -> Vec3:
    """Apply intrinsic X, then Y, then Z Euler rotations."""
    cx, sx = cos(r.x), sin(r.x)
    cy, sy = cos(r.y), sin(r.y)
    cz, sz = cos(r.z), sin(r.z)
    x1, y1, z1 = v.x, v.y*cx-v.z*sx, v.y*sx+v.z*cx
    x2, y2, z2 = x1*cy+z1*sy, y1, -x1*sy+z1*cy
    return Vec3(x2*cz-y2*sz, x2*sz+y2*cz, z2)


def ellipsoid(name: str, bone: str, center: Vec3, radii: Vec3,
              material: Material3D, rings: int = 8, segments: int = 12) -> MeshPart3D:
    if min(radii.x, radii.y, radii.z) <= 0 or rings < 3 or segments < 5:
        raise ValueError("ellipsoid dimensions and tessellation must be positive")
    vertices = [Vec3(center.x, center.y+radii.y, center.z)]
    for ri in range(1, rings):
        phi = pi*ri/rings
        for si in range(segments):
            theta = 2*pi*si/segments
            vertices.append(Vec3(center.x+radii.x*sin(phi)*cos(theta),
                                 center.y+radii.y*cos(phi),
                                 center.z+radii.z*sin(phi)*sin(theta)))
    bottom = len(vertices)
    vertices.append(Vec3(center.x, center.y-radii.y, center.z))
    faces = []
    for si in range(segments):
        faces.append((0, 1+si, 1+(si+1)%segments))
    for ri in range(rings-2):
        start = 1+ri*segments
        nxt = start+segments
        for si in range(segments):
            a, b = start+si, start+(si+1)%segments
            c, d = nxt+si, nxt+(si+1)%segments
            faces.extend(((a,c,b),(b,c,d)))
    last = 1+(rings-2)*segments
    for si in range(segments):
        faces.append((last+si,bottom,last+(si+1)%segments))
    part = MeshPart3D(name,bone,vertices,faces,material)
    part.validate()
    return part


@dataclass
class Character3D:
    name: str
    rig: Rig3D
    parts: list[MeshPart3D]
    height: float = 7.5
    def validate(self):
        self.rig.validate()
        known = {b.name for b in self.rig.bones}
        if self.height <= 0 or not self.parts:
            raise ValueError("character height and mesh parts must be positive")
        for part in self.parts:
            part.validate()
            if part.bone not in known:
                raise ValueError(f"mesh part {part.name} references missing bone {part.bone}")


@dataclass(frozen=True)
class Camera3D:
    position: Vec3 = Vec3(0.0, 2.5, 10.0)
    target: Vec3 = Vec3(0.0, 1.5, 0.0)
    fov_degrees: float = 38.0
    near: float = 0.1
    far: float = 100.0
    def __post_init__(self):
        if not 1 < self.fov_degrees < 170 or self.near <= 0 or self.far <= self.near:
            raise ValueError("invalid perspective camera parameters")

    def basis(self):
        forward = (self.target-self.position).normalized()
        right = forward.cross(Vec3(0,1,0)).normalized()
        up = right.cross(forward).normalized()
        return right, up, forward

    def project(self, point: Vec3, width: int, height: int):
        right, up, forward = self.basis()
        rel = point-self.position
        x, y, z = rel.dot(right), rel.dot(up), rel.dot(forward)
        if z <= self.near or z >= self.far:
            return None
        focal = (height*0.5)/tan(radians(self.fov_degrees)*0.5)
        return (width*0.5+focal*x/z, height*0.5-focal*y/z, z)


class SoftwareRenderer3D:
    """Perspective triangle rasterizer with a per-pixel depth buffer and toon lighting."""
    def __init__(self, width: int = 640, height: int = 360,
                 camera: Camera3D | None = None, background=(22, 29, 48),
                 transparent_background: bool = False):
        if width < 16 or height < 16:
            raise ValueError("3D render dimensions must be at least 16px")
        self.width, self.height = width, height
        self.camera = camera or Camera3D()
        self.background = background
        self.transparent_background = bool(transparent_background)
        self.light = Vec3(-0.45, 0.8, 0.55).normalized()

    @staticmethod
    def _shade(material: Material3D, normal: Vec3, light: Vec3):
        intensity = max(0.12, abs(normal.normalized().dot(light))*0.82+0.22)
        band = round(intensity*(material.shade_steps-1))/(material.shade_steps-1)
        return tuple(max(0,min(255,round(c*band))) for c in material.color)

    def _triangle(self, image, depth, p, material):
        (x0,y0,z0),(x1,y1,z1),(x2,y2,z2) = p
        area = (x1-x0)*(y2-y0)-(y1-y0)*(x2-x0)
        if abs(area) < 1e-8:
            return
        min_x=max(0,int(min(x0,x1,x2))); max_x=min(self.width-1,int(max(x0,x1,x2))+1)
        min_y=max(0,int(min(y0,y1,y2))); max_y=min(self.height-1,int(max(y0,y1,y2))+1)
        if min_x > max_x or min_y > max_y:
            return
        c0,c1,c2 = material.color
        pixels=image.load()
        inv_area=1.0/area
        for py in range(min_y,max_y+1):
            sy=py+0.5
            for px in range(min_x,max_x+1):
                sx=px+0.5
                w0=((x1-sx)*(y2-sy)-(y1-sy)*(x2-sx))*inv_area
                w1=((x2-sx)*(y0-sy)-(y2-sy)*(x0-sx))*inv_area
                w2=1.0-w0-w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6:
                    continue
                inv_z=w0/z0+w1/z1+w2/z2
                if inv_z <= 0:
                    continue
                z=1.0/inv_z
                idx=py*self.width+px
                if z >= depth[idx]:
                    continue
                depth[idx]=z
                pixels[px,py]=(c0,c1,c2,255)

    def render(self, character: Character3D,
               poses: dict[str, JointPose3D] | None = None,
               root: Vec3 = Vec3()) -> Image.Image:
        character.validate()
        transforms=character.rig.world_transforms(poses)
        if self.transparent_background:
            image=Image.new("RGBA",(self.width,self.height),(0,0,0,0))
        else:
            image=Image.new("RGBA",(self.width,self.height),self.background+(255,))
            # A restrained sky gradient and perspective ground plane ground the character.
            draw=ImageDraw.Draw(image)
            for y in range(self.height):
                t=y/max(1,self.height-1)
                color=tuple(round(self.background[i]*(1-t)+(self.background[i]*0.58+18)*t) for i in range(3))
                draw.line((0,y,self.width,y),fill=color+(255,))
        depth=[float("inf")]*(self.width*self.height)
        if not self.transparent_background:
            floor=Material3D("ground",(66,76,91),3)
            floor_points=[Vec3(-30,-0.30,-18),Vec3(30,-0.30,-18),
                          Vec3(30,-0.30,5),Vec3(-30,-0.30,5)]
            floor_projected=[self.camera.project(v,self.width,self.height) for v in floor_points]
            if all(p is not None for p in floor_projected):
                self._triangle(image,depth,[floor_projected[0],floor_projected[1],floor_projected[2]],floor)
                self._triangle(image,depth,[floor_projected[0],floor_projected[2],floor_projected[3]],floor)
        for part in character.parts:
            bone_pos,bone_rot=transforms[part.bone]
            world=[root+bone_pos+rotate3(v,bone_rot) for v in part.vertices]
            projected=[self.camera.project(v,self.width,self.height) for v in world]
            for face in part.faces:
                a,b,c=(world[face[0]],world[face[1]],world[face[2]])
                normal=(b-a).cross(c-a)
                if normal.length() < 1e-9:
                    continue
                color=self._shade(part.material,normal,self.light)
                tri=[projected[i] for i in face]
                if any(p is None for p in tri):
                    continue
                mat=Material3D(part.material.name,color,part.material.shade_steps)
                self._triangle(image,depth,tri,mat)
        return image

    def render_sequence(self, character: Character3D, output: str | Path,
                        duration: float, motion_fps: int = 12, output_fps: int = 24,
                        camera: Camera3D | None = None) -> dict:
        if duration <= 0 or motion_fps < 1 or output_fps < motion_fps or output_fps % motion_fps:
            raise ValueError("duration and FPS must be positive; output FPS must be a multiple of motion FPS")
        root=Path(output); frames=root/"frames"; frames.mkdir(parents=True,exist_ok=True)
        for old in frames.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"):
            old.unlink()
        total_motion=max(1,round(duration*motion_fps))
        repeats=output_fps//motion_fps
        renderer=SoftwareRenderer3D(self.width,self.height,camera or self.camera,self.background,self.transparent_background)
        out_index=0
        for frame in range(total_motion):
            pose=walk_cycle_pose(frame,motion_fps)
            image=renderer.render(character,pose)
            for _ in range(repeats):
                image.save(frames/f"frame_{out_index:06d}.png",format="PNG")
                out_index+=1
        manifest={"engine":"softframe","kind":"3d-character-animation","character":character.name,
                  "duration_seconds":duration,"motion_fps":motion_fps,"fps":output_fps,
                  "frame_count":out_index,"width":self.width,"height":self.height,
                  "render_method":"deterministic CPU triangle rasterization with depth buffer and toon lighting",
                  "inbetween_generation":"none","motion":"authored procedural walk cycle",
                  "frames":"frames/frame_%06d.png"}
        root.mkdir(parents=True,exist_ok=True)
        (root/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        return {"frames":out_index,"motion_frames":total_motion,"manifest":str(root/"manifest.json")}

    def render_quality(self, character: Character3D,
                       poses: dict[str, JointPose3D] | None = None,
                       root: Vec3 = Vec3(), scale: int = 2) -> Image.Image:
        """Render at a higher internal resolution and downsample for cleaner edges."""
        if not isinstance(scale, int) or scale < 1 or scale > 4:
            raise ValueError("quality scale must be an integer between 1 and 4")
        if scale == 1:
            return self.render(character, poses, root)
        high = SoftwareRenderer3D(self.width*scale, self.height*scale,
                                  self.camera, self.background, self.transparent_background).render(character, poses, root)
        return high.resize((self.width, self.height), Image.Resampling.LANCZOS)


def walk_cycle_pose(frame: int, fps: int = 12, stride: float = 0.62) -> dict[str, JointPose3D]:
    """Deterministic 12 FPS gait with opposing legs/arms, body bob and foot lift."""
    if frame < 0 or fps < 1 or stride <= 0:
        raise ValueError("invalid walk-cycle parameters")
    phase=2*pi*(frame % fps)/fps
    swing=sin(phase)
    lift=max(0.0,cos(phase*2))*0.16
    bob=abs(cos(phase*2))*0.045
    return {
        "root":JointPose3D(translation=Vec3(0,bob,0)),
        "spine":JointPose3D(rotation=Vec3(0,0.025*swing,0.035*swing)),
        "head":JointPose3D(rotation=Vec3(0,0.012*sin(phase+0.4),0)),
        "left_thigh":JointPose3D(rotation=Vec3(0,0, stride*swing)),
        "right_thigh":JointPose3D(rotation=Vec3(0,0,-stride*swing)),
        "left_shin":JointPose3D(rotation=Vec3(0,0,-lift-0.12*max(0,swing))),
        "right_shin":JointPose3D(rotation=Vec3(0,0,-lift-0.12*max(0,-swing))),
        "left_foot":JointPose3D(rotation=Vec3(0,0,-0.10*max(0,swing))),
        "right_foot":JointPose3D(rotation=Vec3(0,0,-0.10*max(0,-swing))),
        "left_upper_arm":JointPose3D(rotation=Vec3(0,0,-0.48*swing)),
        "right_upper_arm":JointPose3D(rotation=Vec3(0,0,0.48*swing)),
        "left_forearm":JointPose3D(rotation=Vec3(0,0,-0.12*max(0,-swing))),
        "right_forearm":JointPose3D(rotation=Vec3(0,0,-0.12*max(0,swing))),
    }


def create_anime_warrior(name: str = "Kairo") -> Character3D:
    """Create an original stylized humanoid with layered hair, gi, boots and a 3D rig."""
    skin=Material3D("warm skin",(232,166,126),4)
    skin_light=Material3D("skin highlights",(247,194,151),4)
    hair=Material3D("midnight hair",(24,28,43),4)
    hair_light=Material3D("hair facets",(55,68,91),4)
    gi=Material3D("indigo gi",(39,79,168),4)
    gi_light=Material3D("gi folds",(76,133,220),4)
    belt=Material3D("sash",(239,192,75),3)
    trousers=Material3D("dark trousers",(38,48,77),4)
    boots=Material3D("boots",(30,35,51),4)
    eye=Material3D("eyes",(28,35,48),3)
    bones=[
        Bone3D("root",None,Vec3(0,0,0)),
        Bone3D("pelvis","root",Vec3(0,2.0,0)),
        Bone3D("spine","pelvis",Vec3(0,0.75,0)),
        Bone3D("neck","spine",Vec3(0,0.72,0)),
        Bone3D("head","neck",Vec3(0,0.25,0)),
        Bone3D("left_upper_arm","spine",Vec3(-0.72,0.48,0)),
        Bone3D("left_forearm","left_upper_arm",Vec3(-0.62,-0.18,0)),
        Bone3D("left_hand","left_forearm",Vec3(-0.52,-0.08,0)),
        Bone3D("right_upper_arm","spine",Vec3(0.72,0.48,0)),
        Bone3D("right_forearm","right_upper_arm",Vec3(0.62,-0.18,0)),
        Bone3D("right_hand","right_forearm",Vec3(0.52,-0.08,0)),
        Bone3D("left_thigh","pelvis",Vec3(-0.30,-0.20,0)),
        Bone3D("left_shin","left_thigh",Vec3(0,-0.92,0)),
        Bone3D("left_foot","left_shin",Vec3(0,-0.88,0.12)),
        Bone3D("right_thigh","pelvis",Vec3(0.30,-0.20,0)),
        Bone3D("right_shin","right_thigh",Vec3(0,-0.92,0)),
        Bone3D("right_foot","right_shin",Vec3(0,-0.88,0.12)),
    ]
    rig=Rig3D(bones)
    parts=[]
    def add(part):
        parts.append(part)
    add(ellipsoid("pelvis-volume","pelvis",Vec3(0,0,0),Vec3(.48,.40,.31),trousers))
    add(ellipsoid("torso-gi","spine",Vec3(0,.18,0),Vec3(.66,.78,.38),gi,10,16))
    add(ellipsoid("chest-panel","spine",Vec3(0,.20,.315),Vec3(.43,.55,.085),gi_light,8,14))
    add(ellipsoid("belt","spine",Vec3(0,-.43,0),Vec3(.51,.12,.36),belt,6,14))
    add(ellipsoid("neck","neck",Vec3(0,.02,0),Vec3(.19,.27,.19),skin))
    add(ellipsoid("head","head",Vec3(0,.20,0),Vec3(.43,.58,.37),skin_light,12,18))
    add(ellipsoid("hair-cap","head",Vec3(0,.52,-.015),Vec3(.46,.34,.39),hair,8,16))
    # Distinct swept spikes, built as tapered ellipsoids in local head space.
    for i,(x,y,z,rx,ry,rz) in enumerate([
        (-.34,.57,-.02,.19,.40,.16),(-.18,.77,-.01,.18,.43,.15),
        (0,.82,-.015,.17,.47,.15),(.19,.75,-.01,.19,.43,.15),
        (.35,.57,-.02,.18,.38,.15),(-.42,.35,.02,.16,.27,.14),
    ]):
        add(ellipsoid(f"hair-spike-{i}","head",Vec3(x,y,z),Vec3(rx,ry,rz),hair_light,6,9))
    # Facial details sit on the front (+Z) hemisphere.
    add(ellipsoid("left-eye","head",Vec3(-.17,.25,.337),Vec3(.075,.035,.025),eye,5,8))
    add(ellipsoid("right-eye","head",Vec3(.17,.25,.337),Vec3(.075,.035,.025),eye,5,8))
    add(ellipsoid("nose","head",Vec3(0,.12,.37),Vec3(.045,.065,.035),skin,5,7))
    # Arms and hands.
    for side,bone in (("left","left_upper_arm"),("right","right_upper_arm")):
        sign=-1 if side=="left" else 1
        add(ellipsoid(side+"-sleeve",bone,Vec3(sign*.27,-.06,0),Vec3(.31,.42,.32),gi,8,12))
        fore=side+"_forearm"
        add(ellipsoid(side+"-forearm",fore,Vec3(sign*.27,-.23,0),Vec3(.22,.40,.23),skin,8,12))
        add(ellipsoid(side+"-wrist",side+"_hand",Vec3(0,0,0),Vec3(.16,.18,.16),skin,7,10))
    # Legs, shin guards and feet.
    for side in ("left","right"):
        thigh=side+"_thigh"; shin=side+"_shin"; foot=side+"_foot"
        add(ellipsoid(side+"-thigh",thigh,Vec3(0,-.43,0),Vec3(.25,.55,.27),trousers,8,12))
        add(ellipsoid(side+"-shin",shin,Vec3(0,-.42,0),Vec3(.20,.51,.22),trousers,8,12))
        add(ellipsoid(side+"-boot",foot,Vec3(0,-.08,.20),Vec3(.24,.18,.38),boots,7,12))
    model=Character3D(name,rig,parts,7.5)
    model.validate()
    return model
