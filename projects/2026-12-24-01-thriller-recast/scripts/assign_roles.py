#!/usr/bin/env python3
"""Decide, per frame, which person instance is the woman (blue outfit) and which is the man (red outfit).

  assign_roles.py PREFIX --source [--video V --sheet OUT.jpg --every N]
  assign_roles.py PREFIX --like SRC.roles.npz --first F [--lag L]   (a generated clip of source frames F..)

Reads PREFIX.npz / PREFIX.json (seg_persons.py) and writes PREFIX.roles.npz with bit-packed masks
  woman [frames, H, W/8]   the woman, where she was detected
  man   [frames, H, W/8]   the man
  band  [frames, H, W/8]   where the woman may be partly visible although she was not detected as a person
                           (she is passing behind the man): region between her last and next detection

People are told apart by clothing colour and position only, never by face.

--source (the original film), frame by frame inside each measured shot:
  * "redness" of an instance = mean R - mean G inside its mask: the red outfit is well above zero, the blue
    outfit under blue light is below zero
  * two or more large instances: split at the midpoint of their redness (redder = man)
  * one large instance: man if redness > 8, else the woman (alone, in front of the man, or merged with him)
  * frames 1532..1572 (start of the last shot: both under deep blue light, motion blur): colour is not
    reliable, the man is the instance on the left (checked by eye on a contact sheet)
  * small or far-away extra detections only count if they touch the main mask of their role
  * a single merged blob between two frames that have the man separately is split with those frames' man mask

--like (a generated clip): each instance takes the role of the source mask it overlaps most at the same
  moment; a blob that covers both people is cut with the source's man mask.
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from segments import SHOTS  # noqa: E402
from vlib import H, W, ellipse, pack, unpack  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('prefix')
ap.add_argument('--source', action='store_true')
ap.add_argument('--like', default='')
ap.add_argument('--first', type=int, default=0)
ap.add_argument('--lag', type=int, default=1)
ap.add_argument('--last', type=int, default=-1, help='last source frame of the generated clip (its tail may be padding)')
ap.add_argument('--video', default='')
ap.add_argument('--sheet', default='')
ap.add_argument('--every', type=int, default=0)
a = ap.parse_args()

d = np.load(a.prefix + '.npz')
meta = json.load(open(a.prefix + '.json'))
packed, nfr, first = d['masks'], int(d['n_frames']), int(d['first'])
by_frame = {}
for j, m in enumerate(meta):
    by_frame.setdefault(m['frame'] - first, []).append(j)
BIG = 0.004 * H * W
LEFT_IS_MAN = [(1532, 1572)]


def mask(j):
    return unpack(packed[j])


def redness(j):
    r, g, b = meta[j]['rgb']
    return r - g


def cx(j):
    return 0.5 * (meta[j]['box'][0] + meta[j]['box'][2])


woman = np.zeros((nfr, H, W), bool)
man = np.zeros((nfr, H, W), bool)
band = np.zeros((nfr, H, W), bool)
report = []

if a.source:
    for name, s, e, _ in SHOTS:
        notes = {'one_as_woman': [], 'one_as_man': [], 'extras_ignored': 0, 'split': [], 'band': []}
        for f in range(s, e + 1):
            inst = by_frame.get(f, [])
            big = [j for j in inst if meta[j]['area'] >= BIG]
            roles = {}
            if len(big) >= 2:
                if any(lo <= f + first <= hi for lo, hi in LEFT_IS_MAN) and len(big) == 2:
                    l, r = sorted(big, key=cx)
                    roles[l], roles[r] = 'man', 'woman'
                else:
                    reds = [redness(j) for j in big]
                    mid = 0.5 * (max(reds) + min(reds))
                    for j, rd in zip(big, reds):
                        roles[j] = 'man' if rd > mid else 'woman'
            elif len(big) == 1:
                roles[big[0]] = 'man' if redness(big[0]) > 8 else 'woman'
                notes['one_as_' + roles[big[0]]].append(f + first)
            # the main mask of each role is its largest instance; anything else has to touch it
            for role, tgt in (('woman', woman), ('man', man)):
                mine = sorted([j for j in roles if roles[j] == role], key=lambda j: -meta[j]['area'])
                if not mine:
                    continue
                tgt[f] = mask(mine[0])
                near = cv2.dilate(tgt[f].astype(np.uint8), ellipse(31)) > 0
                for j in mine[1:]:
                    m = mask(j)
                    if np.logical_and(m, near).any():
                        tgt[f] |= m
                    else:
                        notes['extras_ignored'] += 1
            for j in inst:
                if j in roles:
                    continue
                m = mask(j)
                for tgt in (woman, man):
                    if np.logical_and(m, tgt[f]).sum() > 0.5 * m.sum():
                        tgt[f] |= m
                        break
                else:
                    notes['extras_ignored'] += 1
        n = e - s + 1
        hw = woman[s:e + 1].reshape(n, -1).any(1)
        hm = man[s:e + 1].reshape(n, -1).any(1)
        # a lone blob labelled woman, between frames that show the man separately: cut the man out of it
        if hm.any() and hw.any():
            for f in range(s + 1, e):
                if hw[f - s] and not hm[f - s] and hm[f - 1 - s] and hm[f + 1 - s]:
                    cand = cv2.erode((man[f - 1] | man[f + 1]).astype(np.uint8), ellipse(5)) > 0
                    if np.logical_and(cand, woman[f]).sum() > 0.3 * min(man[f - 1].sum(), man[f + 1].sum()):
                        man[f] = cand & woman[f]
                        woman[f] &= ~cand
                        notes['split'].append(f + first)
            # she is behind the man and not detected: mark where she may still show
            idx = np.where(hw)[0]
            for f in np.where(~hw)[0]:
                prev, nxt = idx[idx < f], idx[idx > f]
                if len(prev) and len(nxt) and nxt[0] - prev[-1] <= 24:
                    k = 2 * int(min(f - prev[-1], nxt[0] - f)) * 3 + 1
                    band[s + f] = cv2.dilate((woman[s + prev[-1]] | woman[s + nxt[0]]).astype(np.uint8), ellipse(k)) > 0
                    notes['band'].append(int(f + s + first))
        rep = {'shot': name, 'frames': [s + first, e + first],
               'woman_in': int(woman[s:e + 1].reshape(n, -1).any(1).sum()),
               'man_in': int(man[s:e + 1].reshape(n, -1).any(1).sum()), 'of': n, **notes}
        report.append(rep)
        print(json.dumps(rep))
        # continuity check: a role that jumps onto the other person from one frame to the next
        for f in range(s + 1, e + 1):
            if woman[f].any() and woman[f - 1].any() and man[f - 1].any():
                iw = np.logical_and(woman[f], woman[f - 1]).sum() / float(woman[f].sum())
                im = np.logical_and(woman[f], man[f - 1]).sum() / float(woman[f].sum())
                if im > 0.6 and iw < 0.3:
                    print(f'  WARNING frame {f + first}: woman mask sits where the man was ({im:.2f} vs {iw:.2f})')
else:
    like = np.load(a.like)
    Ws, Ms = like['woman'], like['man']
    nsrc = len(Ws) if a.last < 0 else a.last + 1
    used = {'woman': 0, 'man': 0, 'cut': 0, 'ignored': 0}
    for f in range(nfr):
        inst = by_frame.get(f, [])
        cands = [int(np.clip(a.first + f - a.lag + dl, a.first, nsrc - 1)) for dl in (0, -1, 1)]
        for j in inst:
            m = mask(j)
            best = (0.0, None, None)
            for n in cands:
                w, mm = unpack(Ws[n]), unpack(Ms[n])
                for role, ref in (('woman', w), ('man', mm)):
                    if ref.any():
                        iou = np.logical_and(m, ref).sum() / float(np.logical_or(m, ref).sum())
                        if iou > best[0]:
                            best = (iou, role, n)
            if best[1] is None or best[0] < 0.05:
                used['ignored'] += 1
                continue
            n = best[2]
            mm = unpack(Ms[n])
            if best[1] == 'woman':
                # one blob over both people: keep the source's man out of the woman
                if mm.any() and np.logical_and(m, mm).sum() > 0.5 * mm.sum() and not np.logical_and(mm, unpack(Ws[n])).sum() > 0.5 * mm.sum():
                    core = cv2.erode(mm.astype(np.uint8), ellipse(5)) > 0
                    man[f] |= m & core
                    m = m & ~core
                    used['cut'] += 1
                woman[f] |= m
                used['woman'] += 1
            else:
                man[f] |= m
                used['man'] += 1
    hw = woman.reshape(nfr, -1).any(1)
    rep = {'frames': nfr, 'woman_in': int(hw.sum()), 'man_in': int(man.reshape(nfr, -1).any(1).sum()), **used,
           'frames_without_woman': [int(i) for i in np.where(~hw)[0]]}
    report.append(rep)
    print(json.dumps(rep))

np.savez_compressed(a.prefix + '.roles.npz', woman=pack(woman), man=pack(man), band=pack(band))
json.dump(report, open(a.prefix + '.roles.json', 'w'), indent=1)

if a.sheet and a.video:
    import subprocess
    step = a.every or max(1, nfr // 40)
    fr = list(range(0, nfr, step))
    sel = '+'.join(f'eq(n\\,{f + first})' for f in fr)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.video, '-vf', f"select='{sel}',scale=1280:720",
                          '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         capture_output=True, check=True).stdout
    ims = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    tiles = []
    for im, f in zip(ims, fr):
        im = im.astype(np.float32)
        im[band[f]] = im[band[f]] * 0.6 + np.array([255, 255, 0]) * 0.4
        im[woman[f]] = im[woman[f]] * 0.5 + np.array([0, 255, 0]) * 0.5
        im[man[f]] = im[man[f]] * 0.5 + np.array([0, 0, 255]) * 0.5
        t = cv2.resize(im.astype(np.uint8), (320, 180), interpolation=cv2.INTER_AREA)
        cv2.putText(t, str(f + first), (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        tiles.append(t)
    while len(tiles) % 8:
        tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(a.sheet, np.vstack([np.hstack(tiles[i:i + 8]) for i in range(0, len(tiles), 8)]),
                [cv2.IMWRITE_JPEG_QUALITY, 85])
    print('sheet', a.sheet, len(fr), 'frames (woman green, man red, band cyan)')
