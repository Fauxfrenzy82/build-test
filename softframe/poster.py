"""Softframe's first illustrated poster study.

A CPU-only, deterministic painterly/vector hybrid: sampled cubic curves, layered
silhouettes, gradient masks, fine linework, atmospheric compositing and typography.
"""
from __future__ import annotations
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1536, 2048
S = 1
def P(x, y): return (int(x*S), int(y*S))
def curve(points, n=36):
    # Catmull-Rom interpolation through authored contour points.
    out=[]
    pts=[points[0],*points,points[-1]]
    for i in range(1,len(pts)-2):
        p0,p1,p2,p3=pts[i-1:i+3]
        for j in range(n):
            t=j/n; t2=t*t; t3=t2*t
            x=.5*((2*p1[0])+(-p0[0]+p2[0])*t+(2*p0[0]-5*p1[0]+4*p2[0]-p3[0])*t2+(-p0[0]+3*p1[0]-3*p2[0]+p3[0])*t3)
            y=.5*((2*p1[1])+(-p0[1]+p2[1])*t+(2*p0[1]-5*p1[1]+4*p2[1]-p3[1])*t2+(-p0[1]+3*p1[1]-3*p2[1]+p3[1])*t3)
            out.append(P(x,y))
    out.append(P(*points[-1])); return out

def poly(draw, pts, fill, outline=None, width=1):
    q=curve(pts,5) if len(pts)>3 else [P(*p) for p in pts]
    draw.polygon(q, fill=fill)
    if outline: draw.line(q+[q[0]], fill=outline, width=width, joint="curve")

def line(draw, pts, fill, width=2):
    draw.line(curve(pts,8), fill=fill, width=width, joint="curve")

def gradient(size, stops, vertical=True):
    w,h=size; im=Image.new("RGB",size)
    px=im.load()
    for y in range(h):
      for x in range(w):
        t=(y/(h-1)) if vertical else (x/(w-1))
        k=next((i for i in range(len(stops)-1) if stops[i][0]<=t<=stops[i+1][0]),len(stops)-2)
        a,ca=stops[k]; b,cb=stops[k+1]; u=max(0,min(1,(t-a)/(b-a)))
        c=tuple(round(ca[j]*(1-u)+cb[j]*u) for j in range(3))
        px[x,y]=c
    return im.convert("RGBA")

def soft_glow(im, xy, radius, color, blur):
    layer=Image.new("RGBA",im.size,(0,0,0,0)); d=ImageDraw.Draw(layer)
    x,y=xy; d.ellipse((x-radius,y-radius,x+radius,y+radius),fill=color)
    im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))

def font(size, bold=False):
    candidates=["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    for f in candidates:
      try:return ImageFont.truetype(f,size)
      except:pass
    return ImageFont.load_default()

def render(path: str|Path):
    im=gradient((W,H),[(0,(11,18,39)),(.38,(31,45,75)),(.72,(92,65,83)),(1,(18,22,39))])
    # atmospheric moon and distant city / mountain silhouettes
    soft_glow(im,(1110,420),280,(255,204,161,110),105)
    d=ImageDraw.Draw(im,"RGBA")
    d.ellipse((900,190,1300,590),fill=(255,226,194,235))
    d.ellipse((1000,155,1370,525),fill=(29,42,68,255))
    for i in range(18):
      x=i*100-30; y=900+(i*73)%330; r=45+(i*17)%85
      d.ellipse((x-r,y-r,x+r,y+r),fill=(14,26,49,80))
    poly(d,[(0,1050),(210,860),(390,1010),(620,790),(820,1030),(1050,850),(1300,1030),(1536,900),(1536,2048),(0,2048)],(15,25,45,245))
    # glowing falling particles
    for i in range(130):
      x=(i*197+37)%W; y=(i*313+91)%H
      r=1+(i%4)
      d.ellipse((x-r,y-r,x+r,y+r),fill=(255,207,159,45+(i%5)*20))
    # hair back mass
    poly(d,[(410,500),(500,330),(760,265),(1030,360),(1210,610),(1250,1000),(1120,1390),(1010,1580),(390,1540),(270,1250),(310,820)],(21,24,43,255),(8,12,26,255),8)
    # flowing hair locks behind shoulders
    for k in range(13):
      x=390+k*48
      pts=[(x,530+(k%3)*25),(x-120+(k%4)*30,820),(x-80+(k%5)*22,1190),(x-180+(k%3)*40,1580),(x-100,1770)]
      line(d,pts,(105,91,126,115),3+(k%3))
      line(d,[(a+8,b) for a,b in pts],(235,174,158,55),2)
    # torso silhouette and layered coat
    poly(d,[(510,1190),(310,1350),(170,2048),(1380,2048),(1250,1390),(1010,1190),(850,1320),(690,1310)],(25,35,58,255),(8,14,29,255),10)
    poly(d,[(520,1270),(690,1370),(800,2048),(310,2048),(390,1510)],(44,63,87,255),(130,111,125,170),5)
    poly(d,[(990,1260),(820,1380),(710,2048),(1230,2048),(1160,1510)],(32,43,69,255),(130,111,125,160),5)
    # collar
    poly(d,[(550,1170),(690,1330),(810,1430),(950,1300),(1040,1170),(900,1270),(800,1300),(680,1250)],(218,196,177,255),(42,34,46,255),6)
    # neck with shaded gradient
    neck=gradient((360,430),[(0,(126,76,76)),(.45,(232,169,143)),(1,(151,86,83))])
    im.alpha_composite(neck,(590,940))
    d=ImageDraw.Draw(im,"RGBA")
    # face contour, tilted slightly
    facepts=[(570,590),(650,455),(820,420),(985,510),(1030,710),(990,925),(870,1070),(730,1060),(610,940),(555,760)]
    poly(d,facepts,(236,183,157,255),(83,53,62,255),7)
    # face shadow plane and blush
    poly(d,[(570,660),(680,760),(700,1010),(620,920),(565,790)],(170,103,100,95))
    soft_glow(im,(670,865),90,(245,119,121,70),35)
    soft_glow(im,(930,855),90,(245,119,121,60),35)
    d=ImageDraw.Draw(im,"RGBA")
    # eye sockets and expressive anime eyes
    for cx,cy,flip in [(690,760,1),(900,745,-1)]:
      d.ellipse((cx-73,cy-45,cx+73,cy+47),fill=(250,225,208,255),outline=(72,46,58,255),width=7)
      d.ellipse((cx-30,cy-39,cx+30,cy+43),fill=(81,126,137,255))
      d.ellipse((cx-18,cy-30,cx+18,cy+34),fill=(25,43,65,255))
      d.ellipse((cx-10,cy-24,cx+1,cy-10),fill=(255,248,227,255))
      d.ellipse((cx+9,cy+15,cx+17,cy+23),fill=(255,232,209,220))
      line(d,[(cx-76,cy-26),(cx-38,cy-62),(cx+18,cy-66),(cx+75,cy-28)],(40,29,43,255),12)
      for j in range(4):
        line(d,[(cx-55+j*20,cy-40),(cx-68+j*20,cy-58)],(43,30,44,230),4)
      line(d,[(cx-54,cy+42),(cx,cy+55),(cx+54,cy+40)],(115,67,73,170),3)
    # brows, nose and mouth
    line(d,[(625,660),(680,642),(735,650)],(92,53,61,240),8)
    line(d,[(850,640),(910,630),(960,650)],(92,53,61,240),8)
    line(d,[(800,765),(785,825),(808,835)],(155,91,88,190),4)
    line(d,[(760,910),(805,930),(850,908)],(112,58,70,240),5)
    line(d,[(775,919),(808,922),(836,916)],(255,213,196,220),2)
    # face light planes
    line(d,[(625,700),(650,585),(750,520)],(255,220,194,160),5)
    line(d,[(970,700),(950,590),(885,530)],(255,219,192,120),4)
    # fringe sweeping across forehead; many tapered locks
    poly(d,[(520,680),(490,500),(570,360),(770,300),(980,390),(1080,570),(1010,650),(960,545),(900,660),(865,520),(810,645),(770,510),(710,630),(680,520),(610,700)],(27,28,48,255),(10,15,30,255),8)
    locks=[
      [(545,590),(570,440),(700,345),(830,340),(930,405)],
      [(610,625),(640,470),(770,390),(870,405),(930,470)],
      [(700,625),(735,485),(840,430),(960,480),(1000,555)],
      [(810,630),(850,500),(960,480),(1030,560)],
      [(900,625),(950,520),(1040,540),(1080,650)]
    ]
    for pts in locks:
      line(d,pts,(111,94,129,220),5)
      line(d,[(x-4,y+5) for x,y in pts],(237,170,156,100),2)
    # side locks frame face
    for pts in [[(565,570),(505,760),(520,1020),(440,1280)],[(1010,590),(1090,780),(1050,1040),(1130,1320)]]:
      line(d,pts,(22,25,43,255),42)
      line(d,[(x-5,y) for x,y in pts],(127,100,126,210),5)
      line(d,[(x+8,y) for x,y in pts],(241,180,159,90),2)
    # loose flyaways
    for pts in [[(600,400),(510,300),(570,210)],[(750,330),(760,215),(850,160)],[(970,400),(1110,320),(1140,220)]]:
      line(d,pts,(151,119,142,170),4)
    # ornate hair ornament
    d.ellipse((1025,490,1120,585),outline=(235,193,155,230),width=7)
    d.ellipse((1052,517,1093,558),fill=(212,150,132,255),outline=(255,223,190,255),width=4)
    for a in range(0,360,45):
      x=1072+52*math.cos(math.radians(a)); y=537+52*math.sin(math.radians(a))
      d.ellipse((x-7,y-12,x+7,y+12),fill=(235,193,155,210))
    # fabric seams, folds and embroidered motifs
    for pts in [[(430,1450),(520,1530),(570,1690),(520,1900)],[(1100,1440),(1000,1540),(960,1760),(1030,1980)],[(690,1430),(650,1640),(690,1850)],[(850,1430),(900,1650),(850,1880)]]:
      line(d,pts,(151,157,172,150),4)
      line(d,[(x+7,y) for x,y in pts],(7,15,31,110),3)
    # shoulder embroidery
    for i in range(9):
      x=360+i*22; y=1630+(i%3)*12
      d.arc((x,y,x+28,y+42),190,350,fill=(223,177,146,180),width=3)
    # cinematic foreground light streaks and bloom
    fx=Image.new("RGBA",(W,H),(0,0,0,0)); fd=ImageDraw.Draw(fx)
    fd.polygon([(1120,0),(1200,0),(480,2048),(400,2048)],fill=(255,202,158,22))
    for i in range(34):
      x=(i*137+70)%W; y=(i*211+50)%H; r=2+(i%4)
      fd.ellipse((x-r,y-r,x+r,y+r),fill=(255,221,185,100))
    im=Image.alpha_composite(im,fx.filter(ImageFilter.GaussianBlur(2)))
    # soft vignette
    vign=Image.new("L",(W,H),0); vd=ImageDraw.Draw(vign)
    vd.ellipse((-220,-180,W+220,H+240),fill=210)
    vign=vign.filter(ImageFilter.GaussianBlur(140))
    dark=Image.new("RGBA",(W,H),(5,9,22,0)); dark.putalpha(Image.eval(vign,lambda x:255-x))
    im=Image.alpha_composite(im,dark)
    # title typography
    d=ImageDraw.Draw(im,"RGBA")
    d.text((90,95),"SOFTFRAME  /  VISUAL DEVELOPMENT",font=font(24),fill=(240,211,188,205),stroke_width=0)
    d.line((90,145,1440,145),fill=(240,211,188,110),width=2)
    d.text((90,1770),"THE LAST",font=font(94,True),fill=(250,232,211,255),stroke_width=2,stroke_fill=(23,23,39,150))
    d.text((90,1870),"LIGHT",font=font(116,True),fill=(250,232,211,255),stroke_width=2,stroke_fill=(23,23,39,150))
    d.text((95,2010),"A STUDY IN CHARACTER, LINE & ATMOSPHERE",font=font(22),fill=(236,199,174,220))
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    im.convert("RGB").save(path,quality=95)
    return im

if __name__ == "__main__":
    import sys
    render(sys.argv[1] if len(sys.argv)>1 else "softframe-poster.png")
