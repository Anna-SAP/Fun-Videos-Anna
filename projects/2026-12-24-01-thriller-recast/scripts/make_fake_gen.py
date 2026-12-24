#!/usr/bin/env python3
"""Dry-run stand-in for a generated segment, with a known answer.

  make_fake_gen.py NAME OUT.mp4 [--lag 2]

Takes the frames that were uploaded for NAME and imitates what an edit model does to them:
  * the woman is visibly changed (hue-rotated, so the swap is obvious) and the lyric text is wiped,
  * the whole picture is zoomed/shifted a little (drifting over time), tinted, softened, given new grain,
  * the clip comes back 24 fps and LAG frames late.
Also writes OUT.truth.mkv: the same edit applied in place (no zoom, tint, blur, grain or lag) for every
source frame of the segment. composite.py should get close to it inside the edited regions and return the
source untouched elsewhere.
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from composite import text_hull  # noqa: E402
from segments import seg  # noqa: E402
from vlib import H, LOSSLESS, ROOT, SRC, W, YuvWriter, bgr2yuv, ellipse, read_yuv, soft_edge, unpack, yuv2bgr  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('out')
ap.add_argument('--lag', type=int, default=2)
a = ap.parse_args()
name, first, last, pad = seg(a.name)
n = last - first + 1
Yo, Uo, Vo = read_yuv(SRC, first, last)
Wo = unpack(np.load(f'{ROOT}/work/seg/src.roles.npz')['woman'][first:last + 1])
rng = np.random.default_rng(7)


def edit(i):
    o = yuv2bgr(Yo[i], Uo[i], Vo[i])
    m = cv2.dilate(Wo[i].astype(np.uint8), ellipse(7)) > 0
    hsv = cv2.cvtColor(o / 255.0, cv2.COLOR_BGR2HSV)
    hsv[..., 0] = (hsv[..., 0] + 150.0) % 360.0
    hsv[..., 2] = np.clip(hsv[..., 2] * 1.15 + 0.03, 0, 1)
    sw = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR) * 255.0
    al = soft_edge(m, 0.0, 3.0)[..., None]
    e = o + al * (sw - o)
    hull = text_hull(first + i)
    if hull is not None:
        u8 = np.clip(np.rint(e), 0, 255).astype(np.uint8)
        fix = cv2.inpaint(u8, hull.astype(np.uint8), 5, cv2.INPAINT_TELEA).astype(np.float32)
        hl = soft_edge(hull, 0.0, 2.0)[..., None]
        e = e + hl * (fix - e)
    return e


truth = YuvWriter(os.path.splitext(a.out)[0] + '.truth.mkv', 30, LOSSLESS)
gen = YuvWriter(a.out, 24, ['-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p',
                            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709'])
edited = []
for i in range(n):
    e = edit(i)
    truth.write(*bgr2yuv(e))
    edited.append(np.clip(np.rint(e), 0, 255).astype(np.uint8))
truth.close()
total = n + pad
gain = np.array([0.98, 1.02, 1.03], np.float32)     # B, G, R
off = np.array([-1.0, 0.0, 2.0], np.float32)
for k in range(total):
    j = min(max(k - a.lag, 0), n - 1)
    e = edited[j].astype(np.float32)
    z = 1.012 + 0.00002 * k
    tx, ty = 2.5 + 0.01 * k, -1.5 - 0.005 * k
    M = np.array([[z, 0, (1 - z) * W / 2 + tx], [0, z, (1 - z) * H / 2 + ty]], np.float32)
    g = cv2.warpAffine(e, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    g = cv2.GaussianBlur(g, (0, 0), 0.6) * gain + off + rng.normal(0, 1.2, g.shape).astype(np.float32)
    gen.write(*bgr2yuv(np.clip(g, 0, 255)))
print('wrote', gen.close(), 'frames to', a.out, 'lag', a.lag)
