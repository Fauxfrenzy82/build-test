"""Render separated character artwork through a hierarchical 2D bone rig."""
from __future__ import annotations
from math import cos,sin
from PIL import Image
from .character import CharacterModel
from .animation.timeline import Pose
from .drawing.document import DrawingDocument
from .drawing.canvas import DrawingCanvas

class CharacterRenderer:
    def __init__(self,document:DrawingDocument,character:CharacterModel,scale:int=1):
        if scale<1: raise ValueError("scale must be >= 1")
        character.validate({layer.id for layer in document.layers})
        if (document.width,document.height)!=(character.width,character.height):
            raise ValueError("character and drawing document dimensions differ")
        self.document=document; self.character=character; self.scale=scale
    def _transform(self,image:Image.Image,bone_id:str,pose,part_pivot)->Image.Image:
        bone=next(b for b in self.character.bones if b.id==bone_id)
        sx=pose.scale_x; sy=pose.scale_y
        if sx==0 or sy==0: return Image.new("RGBA",image.size,(0,0,0,0))
        c=cos(pose.rotation); s=sin(pose.rotation)
        px=part_pivot.x*self.scale; py=part_pivot.y*self.scale
        dx=(part_pivot.x-bone.pivot.x)*self.scale*sx
        dy=(part_pivot.y-bone.pivot.y)*self.scale*sy
        tx=(pose.position.x+c*dx-s*dy)*self.scale
        ty=(pose.position.y+s*dx+c*dy)*self.scale
        a=c/sx; b=s/sx; cc=-s/sy; d=c/sy
        e=px-a*tx-cc*ty; f=py-b*tx-d*ty
        return image.transform(image.size,Image.Transform.AFFINE,(a,b,cc,d,e,f),
                               resample=Image.Resampling.BICUBIC)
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
            if part.bone_id:
                image=self._transform(image,part.bone_id,transforms[part.bone_id],part.pivot)
                opacity=transforms[part.bone_id].opacity
                if opacity<1: image.putalpha(image.getchannel("A").point(lambda a:round(a*opacity)))
            result=Image.alpha_composite(result,image)
        return result
