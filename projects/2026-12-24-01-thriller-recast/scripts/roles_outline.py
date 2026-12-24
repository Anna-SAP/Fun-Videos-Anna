#!/usr/bin/env python3
"""roles_outline.py VIDEO ROLES.npz OUT.jpg [--cols N] [--w 640] FRAME...  outlines: woman green, man red, both yellow tint"""
import sys, os, argparse
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import read_yuv, yuv2bgr, unpack
ap = argparse.ArgumentParser()
ap.add_argument('video'); ap.add_argument('roles'); ap.add_argument('out')
ap.add_argument('--cols', type=int, default=3); ap.add_argument('--w', type=int, default=640)
ap.add_argument('frames', nargs='+', type=int)
a = ap.parse_args()
r = dict(np.load(a.roles))          # read once: indexing the archive decompresses the whole array
tiles = []
k3 = np.ones((3, 3), np.uint8)
for f in a.frames:
    Y, U, V = read_yuv(a.video, f, f)
    im = yuv2bgr(Y[0], U[0], V[0])
    w, m = unpack(r['woman'][f]), unpack(r['man'][f])
    both = w & m
    im[both] = im[both] * 0.6 + np.array([0, 255, 255]) * 0.4
    for msk, col in ((w, (0, 255, 0)), (m, (0, 0, 255))):
        edge = cv2.morphologyEx(msk.astype(np.uint8), cv2.MORPH_GRADIENT, k3) > 0
        im[edge] = col
    h = a.w * 720 // 1280
    t = cv2.resize(np.clip(im, 0, 255).astype(np.uint8), (a.w, h), interpolation=cv2.INTER_AREA)
    cv2.putText(t, str(f), (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    tiles.append(t)
while len(tiles) % a.cols:
    tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(a.out, np.vstack([np.hstack(tiles[i:i + a.cols]) for i in range(0, len(tiles), a.cols)]),
            [cv2.IMWRITE_JPEG_QUALITY, 88])
