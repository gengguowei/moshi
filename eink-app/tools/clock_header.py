"""Pixel-hinted lettering for the 400 x 300 monochrome clock header."""
from PIL import Image, ImageDraw

from PIL import ImageFont

def title():
    im = Image.new("L",(106,26),255)
    ImageDraw.Draw(im).text((53,13),"墨 时",font=ImageFont.truetype("msyhbd.ttc",21),anchor="mm",fill=0)
    return im

def weekday(index):
    # 16 px grid. Use separate em squares to keep 一, 二 and 三 on their proper baselines.
    im=Image.new("L",(72,30),255)
    d=ImageDraw.Draw(im)
    def line(*pts):d.line([(o+x,7+y) for x,y in pts],0)
    def h(x,y,r):line((x,y),(r,y))
    def v(x,y,b):line((x,y),(x,b))
    o=5
    # 星
    for y in (0,3,6):h(2,y,13)
    v(2,0,6);v(13,0,6);line((3,7),(2,9),(0,11))
    v(8,7,15);h(2,9,14);h(3,12,13);h(0,15,15)
    # 期
    o=28
    v(2,0,11);v(7,0,11)
    for y in (2,11):h(0,y,8)
    for y in (5,8):h(2,y,7)
    line((3,12),(0,15));line((6,12),(8,14))
    line((9,15),(10,12),(10,1),(15,1),(15,15),(13,15))
    h(10,5,15);h(10,10,15)
    o=51
    if index==0:
        v(2,1,15);v(13,1,15)
        for y in (1,7,14):h(2,y,13)
    elif index==1:h(0,8,15)
    elif index==2:h(2,3,13);h(0,13,15)
    elif index==3:h(1,2,14);h(2,8,13);h(0,14,15)
    elif index==4:
        v(0,2,14);v(15,2,14);h(0,2,15);h(0,13,15)
        line((5,2),(5,7),(4,9),(2,11));line((9,2),(9,9),(10,10),(13,10),(13,8))
    elif index==5:
        h(1,1,14);line((7,1),(4,14));h(2,7,12);v(12,7,14);h(0,14,15)
    elif index==6:
        line((7,0),(9,3));h(0,5,15);line((5,8),(3,12),(0,15));line((10,8),(15,15))
    return im
