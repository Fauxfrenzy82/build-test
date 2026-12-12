"""A small, deterministic anime-inspired window scene rendered with Pillow.

No diffusion models, generated in-betweens, GPU, or external image assets are used.
Motion is calculated from authored curves and layered drawing primitives.
"""
from __future__ import annotations
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter

W, H = 960, 540
SCALE = 2
SW, SH = W * SCALE, H * SCALE


def s(v: float) -> int:
    return int(round(v * SCALE))


def rgba(hex_colour: str, alpha: int = 255):
    h = hex_colour.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4)) + (alpha,)


def blink_amount(t: float) -> float:
    amount = 0.0
    for centre, width in ((1.72, 0.105), (4.18, 0.12)):
        d = abs(t-centre)
        amount = max(amount, max(0.0, 1.0-d/width))
    return amount


@lru_cache(maxsize=1)
def _background_base() -> Image.Image:
    strip = Image.new('RGBA', (1, SH))
    top, bottom = (239, 225, 214), (250, 237, 218)
    strip.putdata([tuple(int(top[i]*(1-y/max(1,SH-1))+bottom[i]*(y/max(1,SH-1))) for i in range(3))+(255,) for y in range(SH)])
    im = strip.resize((SW, SH))
    d = ImageDraw.Draw(im, 'RGBA')
    d.rounded_rectangle((s(505),s(35),s(925),s(435)), radius=s(9), fill=rgba('#d9e8e5'), outline=rgba('#fffaf0'), width=s(13))
    d.ellipse((s(480),s(245),s(790),s(490)), fill=rgba('#c8d9cb',185))
    d.ellipse((s(650),s(225),s(1010),s(490)), fill=rgba('#b7cdbf',170))
    haze = Image.new('RGBA', (SW,SH), (0,0,0,0))
    hd=ImageDraw.Draw(haze)
    hd.ellipse((s(650),s(70),s(830),s(250)), fill=(255,244,205,95))
    haze = haze.filter(ImageFilter.GaussianBlur(s(38)))
    im = Image.alpha_composite(im,haze)
    foliage=Image.new('RGBA',(SW,SH),(0,0,0,0))
    fd=ImageDraw.Draw(foliage)
    for i in range(22):
        x=530+(i*47)%420; y=300+(i*31)%125
        r=17+(i*7)%23
        fd.ellipse((s(x-r),s(y-r),s(x+r),s(y+r)),fill=(104,145,117,55+(i%4)*12))
    foliage=foliage.filter(ImageFilter.GaussianBlur(s(13)))
    im=Image.alpha_composite(im,foliage)
    d=ImageDraw.Draw(im,'RGBA')
    d.rectangle((s(700),s(40),s(710),s(430)), fill=rgba('#fff8ed',235))
    d.rectangle((s(510),s(230),s(920),s(240)), fill=rgba('#fff8ed',235))
    d.rectangle((s(495),s(430),s(940),s(449)), fill=rgba('#e9d7c5'))
    d.line((s(500),s(448),s(940),s(448)), fill=rgba('#cdb9a8'), width=s(2))
    d.rectangle((0,s(455),SW,SH), fill=rgba('#e9d9cc'))
    d.rectangle((0,s(455),SW,s(461)), fill=rgba('#d7c4b5'))
    d.polygon([(0,s(505)),(SW,s(488)),(SW,SH),(0,SH)], fill=rgba('#d7bda8'))
    return im


def background(t: float) -> Image.Image:
    return _background_base().copy()


def draw_character(im: Image.Image, t: float) -> None:
    d=ImageDraw.Draw(im,'RGBA')
    breath=math.sin(2*math.pi*t/3.6)
    hair_sway=math.sin(2*math.pi*t/2.8+0.7)
    head_y=222 + 1.8*breath
    shoulder_y=405 + 2.8*breath
    d.ellipse((s(190),s(head_y-100),s(440),s(head_y+175)), fill=rgba('#51404a'))
    d.polygon([(s(205),s(head_y+5)),(s(190+hair_sway*5),s(490)),(s(270),s(510)),(s(325),s(390)),(s(400),s(505)),(s(455),s(480)),(s(410),s(head_y+20))], fill=rgba('#59444d'))
    for i in range(7):
        x=220+i*25+hair_sway*(i+1)*1.3
        d.arc((s(x-45),s(125),s(x+75),s(475)), 70, 250, fill=rgba('#92727a',90), width=s(2))
    d.rounded_rectangle((s(300),s(315),s(365),s(405)), radius=s(20), fill=rgba('#e9bcae'))
    d.ellipse((s(190),s(shoulder_y-35),s(455),s(590)), fill=rgba('#a9b8b0'))
    d.polygon([(s(285),s(370)),(s(330),s(410)),(s(380),s(370)),(s(405),s(455)),(s(260),s(455))], fill=rgba('#f1e5d7'))
    d.line((s(330),s(408),s(330),s(540)), fill=rgba('#83988e',100), width=s(2))
    face=(s(235),s(head_y-77),s(390),s(head_y+105))
    d.ellipse(face, fill=rgba('#f1cbbb'), outline=rgba('#bd8e83'), width=s(2))
    d.ellipse((s(375),s(head_y+3),s(405),s(head_y+43)), fill=rgba('#e9b9aa'))
    d.pieslice((s(205),s(head_y-110),s(420),s(head_y+85)), 180, 355, fill=rgba('#51404a'))
    d.polygon([(s(220),s(head_y-20)),(s(270),s(head_y-65)),(s(284),s(head_y+4)),(s(270),s(head_y+19))], fill=rgba('#51404a'))
    d.polygon([(s(270),s(head_y-56)),(s(330),s(head_y-72)),(s(330),s(head_y+5)),(s(310),s(head_y+20))], fill=rgba('#51404a'))
    d.polygon([(s(325),s(head_y-63)),(s(385),s(head_y-35)),(s(355),s(head_y+8)),(s(342),s(head_y+15))], fill=rgba('#51404a'))
    blink=blink_amount(t)
    gaze=2.0+1.6*math.sin(t*0.8)
    eye_y=head_y+12
    eye_h=max(1.4, 8*(1-blink))
    for ex in (278,350):
        d.ellipse((s(ex-13),s(eye_y-eye_h),s(ex+13),s(eye_y+eye_h)), fill=rgba('#fff8ef'))
        if blink < .92:
            d.ellipse((s(ex-4+gaze),s(eye_y-5*(1-blink)),s(ex+5+gaze),s(eye_y+5*(1-blink))), fill=rgba('#667d78'))
            d.ellipse((s(ex-2+gaze),s(eye_y-3*(1-blink)),s(ex+2+gaze),s(eye_y+3*(1-blink))), fill=rgba('#3d4145'))
        d.arc((s(ex-15),s(eye_y-13),s(ex+15),s(eye_y+10)), 190, 345, fill=rgba('#6b4d50'), width=s(2))
    d.line((s(320),s(head_y+26),s(317),s(head_y+35)), fill=rgba('#c58f85',150), width=s(1))
    smile=1.8+0.8*math.sin(t*1.1+0.5)
    d.arc((s(300),s(head_y+48),s(329),s(head_y+48+smile*5)), 5, 160, fill=rgba('#a96f70'), width=s(2))
    d.arc((s(185),s(head_y-105),s(430),s(head_y+145)), 190, 345, fill=rgba('#8a6971'), width=s(3))
    d.line((s(215+hair_sway*3),s(head_y+35),s(205+hair_sway*5),s(360),s(220+hair_sway*8),s(470)), fill=rgba('#4d3c46'), width=s(13), joint='curve')
    d.line((s(400+hair_sway*4),s(head_y+45),s(435+hair_sway*5),s(330),s(420+hair_sway*8),s(465)), fill=rgba('#51404a'), width=s(12), joint='curve')
    d.arc((s(375),s(110+hair_sway*4),s(465),s(225+hair_sway*4)), 195, 300, fill=rgba('#725761'), width=s(3))
    d.arc((s(236),s(head_y-70),s(390),s(head_y+105)), 265, 330, fill=rgba('#fff0d7',100), width=s(3))


def render_frame(frame_index: int, fps: int = 24) -> Image.Image:
    t=frame_index/fps
    im=background(t)
    light=Image.new('RGBA',(SW,SH),(0,0,0,0))
    ld=ImageDraw.Draw(light)
    alpha=int(13+5*math.sin(t*0.7))
    ld.polygon([(s(490),s(0)),(s(960),s(0)),(s(960),s(500)),(s(650),s(450))], fill=(255,225,177,alpha))
    light=light.filter(ImageFilter.GaussianBlur(s(22)))
    im=Image.alpha_composite(im,light)
    draw_character(im,t)
    return im.convert('RGB').resize((W,H),Image.Resampling.LANCZOS)
