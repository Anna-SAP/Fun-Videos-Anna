#!/usr/bin/env python3
"""Tile preview frames with their time as a label.  preview_sheet.py OUT.jpg COLS THUMB_W T1,T2,..."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
out, cols, tw = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ts = [float(x) for x in sys.argv[4].split(',')]
th = tw * 16 // 9
rows = -(-len(ts) // cols)
pad = 34
sheet = Image.new('RGB', (cols * (tw + 6) + 6, rows * (th + pad + 6) + 6), (14, 14, 18))
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') else ImageFont.load_default()
d = ImageDraw.Draw(sheet)
for i, t in enumerate(ts):
    im = Image.open('work/preview/p_%07.2f.jpg' % t).convert('RGB').resize((tw, th), Image.LANCZOS)
    x, y = 6 + (i % cols) * (tw + 6), 6 + (i // cols) * (th + pad + 6)
    sheet.paste(im, (x, y + pad))
    d.text((x + 4, y + 4), '%.2f s' % t, font=font, fill=(255, 214, 120))
sheet.save(out, quality=90)
print(out, sheet.size)
