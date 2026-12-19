"""Deterministic 2D anime combat VFX: trails, impact rings, sparks and energy glow."""
from __future__ import annotations
from dataclasses import dataclass
from math import cos, sin, pi, hypot, isfinite
from typing import Sequence
from PIL import Image, ImageDraw, ImageFilter


@dataclass(frozen=True)
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: tuple[int, int, int, int]
    life: float = 1.0

    def validate(self):
        if not all(isfinite(v) for v in (self.x,self.y,self.vx,self.vy,self.radius,self.life)):
            raise ValueError("particle values must be finite")
        if self.radius <= 0 or not 0 <= self.life <= 1 or len(self.color) != 4:
            raise ValueError("invalid particle radius, life or RGBA color")


class EffectsRenderer:
    """Render effect passes to transparent RGBA layers for compositing over scenes."""
    def __init__(self, width: int, height: int, supersample: int = 2):
        if width < 1 or height < 1 or not 1 <= supersample <= 4:
            raise ValueError("invalid effects dimensions or supersample")
        self.width, self.height, self.supersample = width, height, supersample

    def _finish(self, image):
        if self.supersample > 1:
            return image.resize((self.width,self.height), Image.Resampling.LANCZOS)
        return image

    def _canvas(self):
        return Image.new("RGBA",(self.width*self.supersample,self.height*self.supersample),(0,0,0,0))

    def _p(self, value):
        return round(value*self.supersample)

    def glow(self, center, radius, color=(90,180,255,180), strength=1.0):
        if radius <= 0 or not 0 <= strength <= 1:
            raise ValueError("invalid glow radius or strength")
        image=self._canvas()
        d=ImageDraw.Draw(image,"RGBA")
        x,y=center; r=self._p(radius)
        d.ellipse((self._p(x)-r,self._p(y)-r,self._p(x)+r,self._p(y)+r),
                  fill=(*color[:3],round(color[3]*strength)))
        image=image.filter(ImageFilter.GaussianBlur(max(1,self._p(radius*.42))))
        return self._finish(image)

    def speed_lines(self, start, end, count=12, color=(235,245,255,190),
                    spread=28.0, seed=0):
        if count < 1 or spread < 0:
            raise ValueError("count must be positive and spread non-negative")
        image=self._canvas(); d=ImageDraw.Draw(image,"RGBA")
        dx,dy=end[0]-start[0],end[1]-start[1]
        length=hypot(dx,dy)
        if length < 1e-8:
            raise ValueError("speed line endpoints must differ")
        nx,ny=-dy/length,dx/length
        for i in range(count):
            q=(i+.5)/count
            jitter=(((i*37+seed*19)%101)/100-.5)*spread
            x=start[0]+dx*q+nx*jitter; y=start[1]+dy*q+ny*jitter
            tail=.35+.65*((i*17+seed)%13)/12
            d.line((self._p(x-dx/length*length*tail),self._p(y-dy/length*length*tail),
                    self._p(x),self._p(y)),fill=color,width=max(1,self._p(.7+(i%3)*.45)))
        return self._finish(image)

    def slash_trail(self, points: Sequence[tuple[float,float]], color=(150,220,255,220),
                    width=9.0, glow=True):
        if len(points)<2 or width<=0:
            raise ValueError("slash trail requires two points and positive width")
        image=self._canvas(); d=ImageDraw.Draw(image,"RGBA")
        pts=[(self._p(x),self._p(y)) for x,y in points]
        if glow:
            halo=Image.new("RGBA",image.size,(0,0,0,0))
            ImageDraw.Draw(halo).line(pts,fill=(*color[:3],round(color[3]*.45)),
                                      width=self._p(width*2),joint="curve")
            halo=halo.filter(ImageFilter.GaussianBlur(self._p(width)))
            image=Image.alpha_composite(image,halo)
        d=ImageDraw.Draw(image,"RGBA")
        d.line(pts,fill=color,width=max(1,self._p(width)),joint="curve")
        d.line(pts,fill=(255,255,255,min(255,color[3])),width=max(1,self._p(width*.22)),joint="curve")
        return self._finish(image)

    def impact_burst(self, center, radius, color=(255,190,80,230), rays=16, phase=0.0):
        if radius<=0 or rays<3:
            raise ValueError("impact burst needs positive radius and at least three rays")
        image=self._canvas(); d=ImageDraw.Draw(image,"RGBA")
        cx,cy=center
        for i in range(rays):
            angle=2*pi*i/rays+phase
            inner=radius*.22; outer=radius*(.72+.28*((i*11)%7)/6)
            d.line((self._p(cx+cos(angle)*inner),self._p(cy+sin(angle)*inner),
                    self._p(cx+cos(angle)*outer),self._p(cy+sin(angle)*outer)),
                   fill=color,width=max(1,self._p(1.1)))
        r=self._p(radius*.28)
        d.ellipse((self._p(cx)-r,self._p(cy)-r,self._p(cx)+r,self._p(cy)+r),fill=(255,250,225,230))
        halo=image.filter(ImageFilter.GaussianBlur(self._p(radius*.12)))
        image=Image.alpha_composite(halo,image)
        return self._finish(image)

    def particles(self, particles: Sequence[Particle], time: float=0.0, gravity: float=0.0):
        if not isfinite(time) or not isfinite(gravity) or time<0:
            raise ValueError("particle time and gravity must be finite and time non-negative")
        image=self._canvas(); d=ImageDraw.Draw(image,"RGBA")
        for particle in particles:
            particle.validate()
            x=particle.x+particle.vx*time
            y=particle.y+particle.vy*time+.5*gravity*time*time
            r=max(.4,particle.radius*(1-particle.life*.25))
            alpha=round(particle.color[3]*particle.life)
            radius=self._p(r)
            d.ellipse((self._p(x)-radius,self._p(y)-radius,self._p(x)+radius,self._p(y)+radius),
                      fill=(*particle.color[:3],alpha))
        return self._finish(image)
