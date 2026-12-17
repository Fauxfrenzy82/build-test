"""Editable pixel selection masks with geometric creation and compositing operations."""
from __future__ import annotations
from dataclasses import dataclass
from math import ceil
from PIL import Image, ImageDraw, ImageFilter, ImageChops

@dataclass
class SelectionMask:
    width:int
    height:int
    mask:Image.Image
    def __post_init__(self):
        if self.width<1 or self.height<1: raise ValueError("selection dimensions must be positive")
        if self.mask.mode!="L" or self.mask.size!=(self.width,self.height):
            raise ValueError("selection mask must be an L image matching its dimensions")
    @classmethod
    def empty(cls,width:int,height:int)->"SelectionMask":
        return cls(width,height,Image.new("L",(width,height),0))
    @classmethod
    def full(cls,width:int,height:int)->"SelectionMask":
        return cls(width,height,Image.new("L",(width,height),255))
    @classmethod
    def rectangle(cls,width:int,height:int,bounds:tuple[float,float,float,float])->"SelectionMask":
        x,y,w,h=bounds; image=Image.new("L",(width,height),0)
        ImageDraw.Draw(image).rectangle((round(x),round(y),round(x+w),round(y+h)),fill=255)
        return cls(width,height,image)
    @classmethod
    def ellipse(cls,width:int,height:int,bounds:tuple[float,float,float,float])->"SelectionMask":
        x,y,w,h=bounds; image=Image.new("L",(width,height),0)
        ImageDraw.Draw(image).ellipse((round(x),round(y),round(x+w),round(y+h)),fill=255)
        return cls(width,height,image)
    @classmethod
    def polygon(cls,width:int,height:int,points:list[tuple[float,float]])->"SelectionMask":
        if len(points)<3: raise ValueError("polygon selection requires at least three points")
        image=Image.new("L",(width,height),0)
        ImageDraw.Draw(image).polygon(points,fill=255)
        return cls(width,height,image)
    @property
    def bounds(self): return self.mask.getbbox()
    @property
    def is_empty(self)->bool: return self.bounds is None
    def contains(self,x:int,y:int)->bool:
        return 0<=x<self.width and 0<=y<self.height and self.mask.getpixel((x,y))>0
    def _check(self,other:"SelectionMask")->None:
        if (self.width,self.height)!=(other.width,other.height):
            raise ValueError("selection dimensions must match")
    def combine(self,other:"SelectionMask",mode:str="replace")->"SelectionMask":
        self._check(other)
        if mode=="replace": result=other.mask.copy()
        elif mode=="add": result=ImageChops.lighter(self.mask,other.mask)
        elif mode=="subtract": result=ImageChops.subtract(self.mask,other.mask)
        elif mode=="intersect": result=ImageChops.multiply(self.mask,other.mask)
        elif mode=="xor": result=ImageChops.difference(self.mask,other.mask)
        else: raise ValueError("selection mode must be replace, add, subtract, intersect or xor")
        return SelectionMask(self.width,self.height,result)
    def invert(self)->"SelectionMask":
        return SelectionMask(self.width,self.height,ImageChops.invert(self.mask))
    def feather(self,radius:float)->"SelectionMask":
        if radius<0: raise ValueError("feather radius cannot be negative")
        if radius==0: return SelectionMask(self.width,self.height,self.mask.copy())
        return SelectionMask(self.width,self.height,self.mask.filter(ImageFilter.GaussianBlur(radius)))
    def apply_alpha(self,image:Image.Image)->Image.Image:
        if image.size!=(self.width,self.height): raise ValueError("selection and image dimensions must match")
        result=image.convert("RGBA").copy()
        result.putalpha(ImageChops.multiply(result.getchannel("A"),self.mask))
        return result
    def copy(self)->"SelectionMask": return SelectionMask(self.width,self.height,self.mask.copy())
