"""Render layered 2D characters with rigid bones or weighted mesh deformation."""
from __future__ import annotations
from dataclasses import dataclass
from math import cos, sin
from PIL import Image, ImageDraw, ImageChops
from .character import CharacterModel
from .animation.timeline import Pose
from .drawing.document import DrawingDocument
from .drawing.canvas import DrawingCanvas
from .geometry import Vec2


@dataclass
class DeformableMesh:
    """A triangle mesh whose vertices are linearly blended from bone transforms."""
    vertices: list[Vec2]
    triangles: list[tuple[int, int, int]]
    weights: list[dict[str, float]]

    def validate(self, character: CharacterModel) -> None:
        if len(self.vertices) < 3 or len(self.weights) != len(self.vertices):
            raise ValueError("mesh needs at least three vertices and one weight map per vertex")
        known = {bone.id for bone in character.bones}
        for index, (vertex, weights) in enumerate(zip(self.vertices, self.weights)):
            if not all(__import__("math").isfinite(v) for v in (vertex.x, vertex.y)):
                raise ValueError("mesh vertices must be finite")
            if not weights or set(weights) - known:
                raise ValueError(f"mesh vertex {index} has missing or unknown bone weights")
            if any(not __import__("math").isfinite(w) or w < 0 for w in weights.values()):
                raise ValueError("mesh weights must be finite and non-negative")
            if abs(sum(weights.values()) - 1.0) > 1e-5:
                raise ValueError("mesh vertex weights must sum to one")
        if not self.triangles:
            raise ValueError("mesh requires at least one triangle")
        for tri in self.triangles:
            if len(tri) != 3 or len(set(tri)) != 3 or any(i < 0 or i >= len(self.vertices) for i in tri):
                raise ValueError("mesh triangle indices are invalid")


def _affine_destination_to_source(source, destination):
    """Return Pillow affine coefficients mapping destination pixels to source."""
    (x0,y0),(x1,y1),(x2,y2) = destination
    (u0,v0),(u1,v1),(u2,v2) = source
    det = x0*(y1-y2) + x1*(y2-y0) + x2*(y0-y1)
    if abs(det) < 1e-8:
        return None
    def solve(q0,q1,q2):
        a=(q0*(y1-y2)+q1*(y2-y0)+q2*(y0-y1))/det
        b=(q0*(x2-x1)+q1*(x0-x2)+q2*(x1-x0))/det
        c=(q0*(x1*y2-x2*y1)+q1*(x2*y0-x0*y2)+q2*(x0*y1-x1*y0))/det
        return a,b,c
    a,b,c=solve(u0,u1,u2); d,e,f=solve(v0,v1,v2)
    return a,b,c,d,e,f


class CharacterRenderer:
    def __init__(self, document:DrawingDocument, character:CharacterModel, scale:int=1,
                 meshes:dict[str,DeformableMesh]|None=None):
        if scale<1: raise ValueError("scale must be >= 1")
        character.validate({layer.id for layer in document.layers})
        if (document.width,document.height)!=(character.width,character.height):
            raise ValueError("character and drawing document dimensions differ")
        self.document=document; self.character=character; self.scale=scale
        self.meshes=meshes or {}
        part_ids={part.id for part in character.parts}
        if set(self.meshes)-part_ids:
            raise ValueError("mesh deformation references an unknown character part")
        for mesh in self.meshes.values():
            mesh.validate(character)

    def _transform(self,image:Image.Image,bone_id:str,pose,part_pivot)->Image.Image:
        bone=next(b for b in self.character.bones if b.id==bone_id)
        sx=pose.scale_x; sy=pose.scale_y
        if sx==0 or sy==0: return Image.new("RGBA",image.size,(0,0,0,0))
        c=cos(pose.rotation); s=sin(pose.rotation)
        px=part_pivot.x*self.scale; py=part_pivot.y*self.scale
        dx=(part_pivot.x-bone.pivot.x)*sx
        dy=(part_pivot.y-bone.pivot.y)*sy
        tx=(pose.position.x+c*dx-s*dy)*self.scale
        ty=(pose.position.y+s*dx+c*dy)*self.scale
        a=c/sx; b=s/sx; cc=-s/sy; d=c/sy
        e=px-a*tx-b*ty; f=py-cc*tx-d*ty
        return image.transform(image.size,Image.Transform.AFFINE,(a,b,e,cc,d,f),
                               resample=Image.Resampling.BICUBIC)

    def _mesh_targets(self,mesh:DeformableMesh,transforms)->list[Vec2]:
        bones={bone.id:bone for bone in self.character.bones}
        result=[]
        for vertex,weights in zip(mesh.vertices,mesh.weights):
            tx=ty=opacity=0.0
            for bone_id,weight in weights.items():
                bone=bones[bone_id]; transform=transforms[bone_id]
                dx=(vertex.x-bone.pivot.x)*transform.scale_x
                dy=(vertex.y-bone.pivot.y)*transform.scale_y
                c,s=cos(transform.rotation),sin(transform.rotation)
                tx+=(transform.position.x+c*dx-s*dy)*weight
                ty+=(transform.position.y+s*dx+c*dy)*weight
                opacity+=transform.opacity*weight
            result.append(Vec2(tx,ty))
        return result

    def _warp_mesh(self,image:Image.Image,mesh:DeformableMesh,transforms)->Image.Image:
        source=[(v.x*self.scale,v.y*self.scale) for v in mesh.vertices]
        target=[(v.x*self.scale,v.y*self.scale) for v in self._mesh_targets(mesh,transforms)]
        result=Image.new("RGBA",image.size,(0,0,0,0))
        for triangle in mesh.triangles:
            src=[source[i] for i in triangle]; dst=[target[i] for i in triangle]
            matrix=_affine_destination_to_source(src,dst)
            if matrix is None: continue
            warped=image.transform(image.size,Image.Transform.AFFINE,matrix,
                                   resample=Image.Resampling.BICUBIC)
            mask=Image.new("L",image.size,0)
            ImageDraw.Draw(mask).polygon([(round(x),round(y)) for x,y in dst],fill=255)
            warped.putalpha(ImageChops.multiply(warped.getchannel("A"),mask))
            result=Image.alpha_composite(result,warped)
        return result

    def render(self,poses:dict[str,Pose]|None=None,background=(0,0,0,0))->Image.Image:
        transforms=self.character.evaluate_bones(poses)
        size=(self.document.width*self.scale,self.document.height*self.scale)
        result=Image.new("RGBA",size,background)
        layer_by_id={layer.id:layer for layer in self.document.layers}
        for part in sorted(self.character.parts,key=lambda p:p.z_index):
            layer=layer_by_id[part.layer_id]
            if not layer.visible: continue
            isolated=DrawingDocument(self.document.width,self.document.height,
                                     name=f"{self.character.name}:{part.name}",layers=[layer])
            image=DrawingCanvas(isolated,self.scale).render()
            if part.id in self.meshes:
                image=self._warp_mesh(image,self.meshes[part.id],transforms)
                if part.bone_id and transforms[part.bone_id].opacity<1:
                    opacity=transforms[part.bone_id].opacity
                    image.putalpha(image.getchannel("A").point(lambda a:round(a*opacity)))
            elif part.bone_id:
                image=self._transform(image,part.bone_id,transforms[part.bone_id],part.pivot)
                opacity=transforms[part.bone_id].opacity
                if opacity<1: image.putalpha(image.getchannel("A").point(lambda a:round(a*opacity)))
            result=Image.alpha_composite(result,image)
        return result

    def render_quality(self,poses:dict[str,Pose]|None=None,background=(0,0,0,0),
                       scale:int=3)->Image.Image:
        """Render a character supersampled and downsampled for final 2D artwork."""
        if not isinstance(scale,int) or scale<1 or scale>8:
            raise ValueError("quality scale must be an integer between 1 and 8")
        high=CharacterRenderer(self.document,self.character,scale=scale,meshes=self.meshes).render(poses,background)
        target=(self.document.width,self.document.height)
        return high.resize(target,Image.Resampling.LANCZOS) if scale>1 else high
