#!/usr/bin/env python3
"""Measure what is burned into the source: the two static watermarks and the lyric subtitles.

  make_masks.py            writes work/wm_mask.png and work/sub/sub_masks.npz (and prints what it found)

Watermarks: both sit still for the whole film, so the picture detail that survives averaging over all frames
(a high-pass of every frame, averaged) is the watermark and nothing else.

Subtitles: two lines at the bottom, a white English line and a yellow-green Spanish line. The yellow one is
unlike anything else in this film, so it times the lines: a new line starts where the yellow pixels of two
consecutive frames stop overlapping. Per line, the glyph mask is what stays lit for the whole life of the line.

sub_masks.npz:  line_of [frames]  index of the lyric line on screen in that frame, or -1
                core    [lines, 720, 160]  glyph mask per line, bit-packed along the width
                lines   [lines, 2]  first and last frame of each line
"""
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import H, ROOT, SRC, W  # noqa: E402

os.makedirs(f'{ROOT}/work/sub', exist_ok=True)
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', SRC, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                     stdout=subprocess.PIPE)
tl, bc, band = [], [], []
while True:
    b = p.stdout.read(W * H * 3)
    if len(b) < W * H * 3:
        break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3)
    tl.append(f[10:60, 10:200].copy())           # top-left watermark area
    bc.append(f[600:636, 540:760].copy())         # bottom-centre watermark area
    band.append(f[600:720].copy())                # subtitle band
tl, bc, band = np.array(tl), np.array(bc), np.array(band)
N = len(band)
print('frames', N)


# ---- watermarks ------------------------------------------------------------------------------------------
def static_mask(arr, y0, x0, thr, name):
    g = arr.astype(np.float32).mean(axis=3)
    hp = np.stack([f - cv2.GaussianBlur(f, (0, 0), 3) for f in g[::2]]).mean(0)
    m = (np.abs(hp) > thr).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    keep = np.zeros_like(m)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] >= 6:
            keep[lab == i] = 1
    ys, xs = np.where(keep)
    print(f'watermark {name}: x {x0 + xs.min()}..{x0 + xs.max()}  y {y0 + ys.min()}..{y0 + ys.max()}  {keep.sum()} px')
    full = np.zeros((H, W), np.uint8)
    full[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] = keep
    return full


wm = np.maximum(static_mask(tl, 10, 10, 5.0, 'top-left'), static_mask(bc, 600, 540, 6.0, 'bottom-centre'))
wm = cv2.dilate(wm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
cv2.imwrite(f'{ROOT}/work/wm_mask.png', wm * 255)
print('watermark mask', int(wm.sum()), 'px')

# ---- subtitles -------------------------------------------------------------------------------------------
b_, g_, r_ = (band[..., i].astype(np.int16) for i in range(3))
yel = (g_ > 170) & (r_ > 130) & (b_ < 120) & (g_ - b_ > 90)
cy = yel.reshape(N, -1).sum(1)
pres = cy > 150
runs, s = [], None
for i, v in enumerate(pres):
    if v and s is None:
        s = i
    if not v and s is not None:
        runs.append((s, i - 1))
        s = None
if s is not None:
    runs.append((s, N - 1))
lines = []
for s, e in runs:
    st = s
    for n in range(s + 1, e + 1):
        A, B = yel[n - 1], yel[n]
        if (A & B).sum() / max((A | B).sum(), 1) < 0.6 and n - st > 8:
            lines.append((st, n - 1))
            st = n
    lines.append((st, e))
print(len(lines), 'lyric lines:', lines)

X0, X1 = 380, 920
core = np.zeros((len(lines), H, W), bool)
for i, (s, e) in enumerate(lines):
    blk = band[s:e + 1, :, X0:X1].astype(np.int16)
    b, g, r = blk[..., 0], blk[..., 1], blk[..., 2]
    y = ((g > 170) & (r > 130) & (b < 120) & (g - b > 90)).mean(0) >= 0.3
    w = (np.minimum(np.minimum(r, g), b) > 200).mean(0) >= 0.85
    w[:34] = False
    w[66:] = False                                  # the white (English) line lives in rows 634..665
    core[i, 600:720, X0:X1] = y | w
line_of = np.full(N, -1, np.int16)
for i, (s, e) in enumerate(lines):
    line_of[s:e + 1] = i
line_of[lines[0][0] - 4:lines[0][0]] = 0            # the first line builds in over a few frames
np.savez_compressed(f'{ROOT}/work/sub/sub_masks.npz', line_of=line_of, core=np.packbits(core, axis=2),
                    lines=np.array(lines))

# check: no subtitle-yellow pixel anywhere in the film outside the (grown) mask of the line on screen
k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
tot = 0
for n in range(N):
    m = np.zeros((120, W), np.uint8)
    for j in {int(line_of[n]), int(line_of[max(n - 1, 0)]), int(line_of[min(n + 1, N - 1)])}:
        if j >= 0:
            m |= core[j, 600:720].astype(np.uint8)
    tot += int((yel[n] & ~(cv2.dilate(m, k) > 0)).sum())
print('frames with subtitles', int((line_of >= 0).sum()), 'of', N, '| yellow pixels outside the masks:', tot)
