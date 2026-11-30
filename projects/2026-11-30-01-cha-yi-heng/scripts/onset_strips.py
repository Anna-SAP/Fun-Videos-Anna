#!/usr/bin/env python3
"""Stack vocal-stem spectrogram strips around line starts: table time (white line), CTC first char (cyan).
  onset_strips.py OUT.png KEY [KEY ...]"""
import json, os, sys, subprocess
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines
out, keys = sys.argv[1], sys.argv[2:]
ctc = json.load(open('work/audio/ctc_chars.json'))
T = {r[0]: r for r in lines.TABLE}
ims = []
for k in keys:
    t0 = T[k][4]
    a, b = t0 - 0.8, t0 + 0.8
    p = f'work/qc/spec/_s_{k}.png'
    subprocess.run([sys.executable, 'scripts/vocal_spectrogram.py', 'work/audio/vocals22k.wav', p, f'{a}', f'{b}', '300'], capture_output=True)
    im = Image.open(p).convert('RGB'); d = ImageDraw.Draw(im)
    x = int((t0 - a) * 300); d.line([(x, 0), (x, 360)], fill=(255, 255, 255), width=1)
    c = ctc[k]['voc']
    if c:
        x = int((c[0][0] - a) * 300); d.line([(x, 0), (x, 360)], fill=(0, 255, 255), width=1)
    d.text((4, 4), f'{k} table {t0:.2f} ctc {c[0][0] if c else 0:.2f}', fill=(255, 255, 255))
    ims.append(im)
W = max(i.width for i in ims); H = sum(i.height for i in ims)
sheet = Image.new('RGB', (W, H)); y = 0
for i in ims:
    sheet.paste(i, (0, y)); y += i.height
sheet.save(out)
