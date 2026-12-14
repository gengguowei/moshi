"""Text-only alternatives to personal illustrations."""
from PIL import Image, ImageDraw, ImageFont

def cards(height):
    for label in ("午餐预告", "午餐时间", "收尾时间", "下班时间"):
        frame = Image.new("1", (240, height), 1)
        draw = ImageDraw.Draw(frame)
        draw.text((120, height // 2), label, font=ImageFont.truetype("msyhbd.ttc", 44), anchor="mm", fill=0)
        yield frame
