from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
sample="微博热搜春风又绿江南岸明月何时照我还·墨时测试"
chars={bytes([a,b]).decode('gb2312','ignore') for a in range(176,248) for b in range(161,255)}
chars.discard('')
assert len(chars)==6763
chars.update(''.join(map(chr,range(32,127)))+'，。！？、…·：“”《》（）—')
with (Path(__file__).resolve().parents[1]/'include/p0_font.h').open('w',encoding='ascii') as f:
    for n in (13,14,16):
        font=ImageFont.truetype('msyh.ttc',n)
        table=sorted(chars if n==14 else set(sample))
        print(f'const uint16_t ids{n}[] PROGMEM={{'+','.join(str(ord(c)) for c in table)+'};',file=f)
        print(f'const uint8_t bits{n}[] PROGMEM={{',file=f)
        top=round((n-sum(font.getbbox("国")[1::2]))/2)
        for c in table:
            i=Image.new('L',(16,n))
            x,y,r,b=font.getbbox(c)
            ImageDraw.Draw(i).text((0,min(max(top,-y),n-b)),c,255,font)
            print(','.join(map(str,i.point(lambda p:255 if p>=96 else 0,'1').tobytes()))+',',file=f)
        print('};',file=f)
