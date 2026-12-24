#!/usr/bin/env python3
"""roles_view.py VIDEO ROLES.npz OUT.jpg FRAME [FRAME ...]  - contact sheet of role masks (woman green, man red, band cyan)"""
import sys, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import read_yuv, yuv2bgr, unpack
video, roles, out = sys.argv[1:4]
frames = [int(x) for x in sys.argv[4:]]
r = dict(np.load(roles))            # read once: indexing the archive decompresses the whole array
tiles = []
a, b = min(frames), max(frames)
Y, U, V = read_yuv(video, a, b)
for f in frames:
    im = yuv2bgr(Y[f - a], U[f - a], V[f - a])
    w, m = unpack(r['woman'][f]), unpack(r['man'][f])
    bd = unpack(r['band'][f]) if 'band' in r else np.zeros_like(w)
    im[bd] = im[bd] * 0.6 + np.array([255, 255, 0]) * 0.4
    im[w] = im[w] * 0.55 + np.array([0, 255, 0]) * 0.45
    im[m] = im[m] * 0.55 + np.array([0, 0, 255]) * 0.45
    t = cv2.resize(np.clip(im, 0, 255).astype(np.uint8), (426, 240), interpolation=cv2.INTER_AREA)
    cv2.putText(t, str(f), (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    tiles.append(t)
while len(tiles) % 6:
    tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
