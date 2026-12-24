#!/usr/bin/env python3
"""check_fake.py NAME FAKE_DIR  - compare a composite of a simulated clip with the known answer and with the source."""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import *
from segments import BLENDS, SHOTS, seg
name, d = sys.argv[1], sys.argv[2]
_, first, last, pad = seg(name)
C = read_yuv(f'{d}/comp/{name}.mkv'); A = read_yuv(f'{d}/comp/{name}.alpha.mkv')[0]
T = read_yuv(f'{d}/{name}.truth.mkv'); O = read_yuv(SRC, first, last)
WM = cv2.imread(f'{ROOT}/work/wm_mask.png', 0) > 0
wmd = cv2.dilate(WM.astype(np.uint8), ellipse(9)).astype(bool)
n = len(C[0])
tot = mism = mism_c = 0
ps, ps0, miss = {}, {}, []
for i in range(n):
    f = first + i
    if f in BLENDS:
        continue
    ch = (A[i] > 0) | WM
    out = ~ch
    tot += out.sum()
    mism += ((C[0][i] != O[0][i]) & out).sum()
    out_c = ~(cv2.dilate(ch.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)[::2, ::2]
    mism_c += ((C[1][i] != O[1][i]) & out_c).sum() + ((C[2][i] != O[2][i]) & out_c).sum()
    m = (A[i] > 0) & ~wmd
    if m.sum() > 100:
        e = (C[0][i].astype(np.float32) - T[0][i].astype(np.float32))[m]
        ps[f] = 10 * np.log10(255 ** 2 / max(np.mean(e ** 2), 1e-6))
        e0 = (O[0][i].astype(np.float32) - T[0][i].astype(np.float32))[m]
        ps0[f] = 10 * np.log10(255 ** 2 / max(np.mean(e0 ** 2), 1e-6))
    chg = np.abs(T[0][i].astype(np.int16) - O[0][i].astype(np.int16)) > 12
    miss.append(int((chg & (A[i] == 0)).sum()))
print(f'outside the changed mask: {tot} luma samples, {mism} differ from the source; chroma samples differing: {mism_c}')
for nm, s, e, _ in SHOTS:
    v = [ps[f] for f in range(s, e + 1) if f in ps]
    if v:
        v0 = [ps0[f] for f in range(s, e + 1) if f in ps0]
        print(f'  {nm} {s}-{e}: replaced area vs known answer PSNR-Y median {np.median(v):.2f} min {np.min(v):.2f} dB'
              f'   (source vs answer there: {np.median(v0):.2f} dB)')
print('edited pixels left outside the mask: max per frame', max(miss), 'mean', round(float(np.mean(miss)), 3))
st = json.load(open(f'{d}/comp/{name}.json'))
W_, H_ = 1280, 720
pts = np.array([[0, 0], [W_, 0], [0, H_], [W_, H_], [W_ / 2, H_ / 2]], float)
def ap(p, m):
    return np.stack([p[:, 0] * m[0] + p[:, 1] * m[1] + m[2], p[:, 0] * m[3] + p[:, 1] * m[4] + m[5]], 1)
rows = []
for s in st['frames']:
    if 'warp' not in s:
        continue
    k = s['gen']
    z = 1.012 + 0.00002 * k; tx = 2.5 + 0.01 * k; ty = -1.5 - 0.005 * k
    exp = np.array([z, 0, (1 - z) * W_ / 2 + tx, 0, z, (1 - z) * H_ / 2 + ty])
    rows.append((s['frame'], np.abs(ap(pts, np.array(s['warp'])) - ap(pts, exp)).max()))
rows = np.array(rows)
for nm, s, e, _ in SHOTS:
    m = (rows[:, 0] >= s) & (rows[:, 0] <= e)
    if m.any():
        r = rows[m, 1]
        print(f'  {nm}: placement error at the frame corners  median {np.median(r):.2f} px  max {r.max():.2f} px'
              f'  frame-to-frame jitter max {np.abs(np.diff(r)).max() if len(r) > 1 else 0:.2f} px')
