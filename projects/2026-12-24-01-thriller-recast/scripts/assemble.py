#!/usr/bin/env python3
"""Join the composited segments into the final film.

  assemble.py OUT.mp4 [--comp DIR] [--crf 16] [--allow-missing] [--range A-B]

  opening shot (no woman): source frames, watermarks inpainted
  then G01..G10 from DIR/NAME.mkv (written by composite.py, one frame per source frame)
  where two segments overlap inside one continuous shot: a short dissolve at the moment the two
    renderings differ least (never in the first/last 3 frames of either segment)
  the four mixed transition frames (see segments.BLENDS): rebuilt from their two finished neighbours in
    the proportion measured on the source, inside everything either neighbour changed; source elsewhere
  audio: the source's own AAC stream, copied
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from composite import WM, wm_inpaint  # noqa: E402
from segments import BLENDS, SEGMENTS, SRC_FRAMES  # noqa: E402
from vlib import ROOT, SRC, YuvWriter, ellipse, read_yuv, soft_edge, splice, yuv2bgr  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('out')
ap.add_argument('--comp', default=f'{ROOT}/work/comp')
ap.add_argument('--crf', default='16')
ap.add_argument('--allow-missing', action='store_true')
ap.add_argument('--range', default='')
ap.add_argument('--fade', type=int, default=6)
a = ap.parse_args()
lo, hi = (0, SRC_FRAMES - 1) if not a.range else map(int, a.range.split('-'))

have = [s for s in SEGMENTS if os.path.exists(f'{a.comp}/{s[0]}.mkv')]
missing = [s[0] for s in SEGMENTS if s not in have]
if missing and not a.allow_missing:
    sys.exit(f'missing composites: {missing}')
first_of = {s[0]: s[1] for s in SEGMENTS}
# the frames each composite really covers (a clip that runs late does not reach its last source frames)
valid = {}
for name, first, last, pad in have:
    try:
        valid[name] = tuple(json.load(open(f'{a.comp}/{name}.json')).get('valid', [first, last]))
    except FileNotFoundError:
        valid[name] = (first, last)

# which segment supplies each source frame, and the dissolves ---------------------------------------------
owner = [None] * SRC_FRAMES
for name, first, last, pad in have:
    for n in range(valid[name][0], valid[name][1] + 1):
        if owner[n] is None and n not in BLENDS:
            owner[n] = name
fades = {}
log = {'missing': missing, 'fades': [], 'mixed_frames': []}
L = a.fade
for (na, fa, la_, _), (nb, fb_, lb, _) in zip(have, have[1:]):
    la, fb = min(la_, valid[na][1]), max(fb_, valid[nb][0])
    if fb_ > la_:
        continue
    if la - fb < L + 6:
        sys.exit(f'{na}/{nb}: only frames {fb}..{la} are covered by both, too few for a dissolve')
    A = read_yuv(f'{a.comp}/{na}.mkv')[0]
    B = read_yuv(f'{a.comp}/{nb}.mkv')[0]
    Aa = read_yuv(f'{a.comp}/{na}.alpha.mkv')[0]
    Ba = read_yuv(f'{a.comp}/{nb}.alpha.mkv')[0]
    cost = {}
    for n in range(fb + 3, la - 3 + 1):
        m = (Aa[n - fa] > 0) | (Ba[n - fb] > 0)
        d = np.abs(A[n - fa].astype(np.int16) - B[n - fb].astype(np.int16))
        cost[n] = float(d[m].mean()) if m.any() else 0.0
    best, bc = None, 1e9
    for t in range(fb + 3, la - 3 - L + 2):
        c = float(np.mean([cost[t + j] for j in range(L)]))
        if c < bc:
            best, bc = t, c
    assert best is not None, (na, nb)
    for n in range(fb, la + 1):
        if n < best:
            owner[n] = na
        elif n >= best + L:
            owner[n] = nb
        else:
            owner[n] = na
            fades[n] = (nb, (n - best + 1) / (L + 1))
    log['fades'].append({'from': na, 'to': nb, 'overlap': [fb, la], 'dissolve': [best, best + L - 1],
                         'mean_abs_diff_in_mask': round(bc, 2),
                         'overlap_diff_range': [round(min(cost.values()), 2), round(max(cost.values()), 2)]})
    del A, B, Aa, Ba

# frame access ---------------------------------------------------------------------------------------------
cache = {}
src_cache = {'base': None, 'planes': None}
plain = 0


def planes_of(name, kind=''):
    key = name + kind
    if key not in cache:
        if len(cache) >= 4:
            cache.pop(next(iter(cache)))
        cache[key] = read_yuv(f'{a.comp}/{name}{kind}.mkv')
    return cache[key]


def source(n):
    b = src_cache['base']
    if b is None or not (b <= n < b + len(src_cache['planes'][0])):
        src_cache['base'] = max(n - 2, 0)
        src_cache['planes'] = read_yuv(SRC, max(n - 2, 0), min(n + 197, SRC_FRAMES - 1))
    return tuple(p[n - src_cache['base']] for p in src_cache['planes'])


def final(n):
    """Finished frame n (not for mixed transition frames). Returns planes and the mask of changed pixels."""
    if owner[n] is None:
        Y, U, V = source(n)
        img = wm_inpaint(yuv2bgr(Y, U, V))
        return splice(Y, U, V, img, WM), WM
    Y, U, V = (p[n - first_of[owner[n]]] for p in planes_of(owner[n]))
    ch = (planes_of(owner[n], '.alpha')[0][n - first_of[owner[n]]] > 0) | WM
    if n in fades:
        nb, w = fades[n]
        Yb, Ub, Vb = (p[n - first_of[nb]] for p in planes_of(nb))
        ch = ch | (planes_of(nb, '.alpha')[0][n - first_of[nb]] > 0)
        Y, U, V = (np.clip(np.rint((1 - w) * x.astype(np.float32) + w * y.astype(np.float32)), 0, 255).astype(np.uint8)
                   for x, y in ((Y, Yb), (U, Ub), (V, Vb)))
    return (Y, U, V), ch


def mixed(n):
    """A transition frame that is a mix of frame n-1 and frame n+1: mix the two finished frames the same way."""
    (Yo, Uo, Vo), (Ya, _, _), (Yb, _, _) = source(n), source(n - 1), source(n + 1)
    d = (Ya.astype(np.float32) - Yb.astype(np.float32)).ravel()
    t = (Yo.astype(np.float32) - Yb.astype(np.float32)).ravel()
    w = float(np.clip(d @ t / (d @ d + 1e-9), 0, 1))
    (pa, ca), (pb, cb) = final(n - 1), final(n + 1)
    m = soft_edge(cv2.dilate((ca | cb).astype(np.uint8), ellipse(25)) > 0, 2.0, 8.0)
    mc = cv2.resize(m, (m.shape[1] // 2, m.shape[0] // 2), interpolation=cv2.INTER_AREA)
    out = []
    for o, x, y, al in ((Yo, pa[0], pb[0], m), (Uo, pa[1], pb[1], mc), (Vo, pa[2], pb[2], mc)):
        mix = w * x.astype(np.float32) + (1 - w) * y.astype(np.float32)
        out.append(np.clip(np.rint(o + al * (mix - o)), 0, 255).astype(np.uint8))
    log['mixed_frames'].append({'frame': n, 'share_of_previous': round(w, 3),
                                'rebuilt_area': round(float((m > 0).mean()), 4)})
    return tuple(out)


enc = ['-c:v', 'libx264', '-preset', 'slow', '-crf', a.crf, '-profile:v', 'high', '-pix_fmt', 'yuv420p',
       '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
       '-movflags', '+faststart']
if a.range:
    out = YuvWriter(a.out, 30, ['-map', '0:v', '-an'] + enc)
else:
    out = YuvWriter(a.out, 30, ['-map', '0:v', '-map', '1:a', '-c:a', 'copy'] + enc, extra_inputs=('-i', SRC))
for n in range(lo, hi + 1):
    if n in BLENDS:
        out.write(*mixed(n))
        continue
    planes, _ = final(n)
    if owner[n] is None:
        plain += 1
    out.write(*planes)
total = out.close()
uncovered = [n for name, first, last, pad in have for n in range(first, last + 1)
             if owner[n] is None and n not in BLENDS and lo <= n <= hi]
log.update({'frames': total, 'source_frames_with_only_watermarks_removed': plain,
            'frames_inside_a_segment_without_generated_picture': uncovered})
json.dump(log, open(os.path.splitext(a.out)[0] + '.assemble.json', 'w'), indent=1)
print(json.dumps(log))
