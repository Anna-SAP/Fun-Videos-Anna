#!/usr/bin/env python3
"""Refine the two people's masks by tracking each of them through every shot (SAM 2 video predictor).

  seg_sam2.py VIDEO ROLES_IN.npz ROLES_OUT.npz [--first F] [--shots S5,S12 | --range A-B] [--model sam2.1_b.pt]
              [--cut S12=1581] [--start S12b=1650]

The per-frame detector (seg_persons.py) clips each person's mask at its bounding box, so where the two stand close
both masks claim the same pixels. Here every shot is tracked instead: at the frame where the detector separates
the two best, each person is given to the tracker as a box; the tracker then follows both through the shot,
forwards and backwards from that frame, and keeps the two masks from overlapping. Stray specks and pinholes
of the tracked masks are tidied away afterwards (vlib.clean_pair).

ROLES_IN holds woman/man[/band] per frame of VIDEO (frame 0 of the arrays = frame --first of the film numbering
used by segments.SHOTS).  Frames outside the processed shots are copied from ROLES_IN unchanged.
People are told apart by the roles ROLES_IN gives at the start frame, never by face.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from segments import SHOTS, TRACK_CUTS  # noqa: E402
from vlib import H, W, clean_pair, pack, read_yuv, unpack  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('video')
ap.add_argument('roles_in')
ap.add_argument('roles_out')
ap.add_argument('--first', type=int, default=0, help='film frame number of the first frame of VIDEO')
ap.add_argument('--lag', type=int, default=0, help='VIDEO frame k shows film frame first + k - lag')
ap.add_argument('--shots', default='')
ap.add_argument('--range', default='')
ap.add_argument('--model', default='sam2.1_b.pt')
ap.add_argument('--imgsz', type=int, default=1024)
ap.add_argument('--mem', type=int, default=3, help='earlier frames the tracker looks back over (stock: 6)')
ap.add_argument('--start', default='', help='force start frames, e.g. S12=1650,S5=1070 (film frame numbers)')
ap.add_argument('--no-clean', action='store_true', help='keep stray specks and pinholes of the tracked masks')
ap.add_argument('--cut', default='', help='(default: segments.TRACK_CUTS) track a shot in two parts, e.g. S12=1581: frames up to 1580 and frames '
                'from 1581 on are tracked separately, each from its own start frame. For a shot in which one '
                'person is hidden almost completely for a moment: the tracker follows somebody into such a '
                'moment much better than out of it, so each side is tracked towards it')
a = ap.parse_args()

from ultralytics.models.sam import SAM2VideoPredictor  # noqa: E402


class Tracker(SAM2VideoPredictor):
    """The stock tracker looks back over 6 earlier frames at every step; on a CPU that look-back is most of the
    cost. Keeping fewer of them (--mem) makes a frame about twice as fast; the start frame is always kept."""
    keep = 3

    def _prune_non_cond_memory(self, frame_idx, inference_state=None):
        st = inference_state or self.inference_state
        lo = frame_idx - self.keep + 1
        od = st['output_dict']
        for f in [k for k in od['non_cond_frame_outputs'] if k < lo]:
            od['non_cond_frame_outputs'].pop(f, None)
        for o in st.get('output_dict_per_obj', {}).values():
            for f in [k for k in o['non_cond_frame_outputs'] if k < lo]:
                o['non_cond_frame_outputs'].pop(f, None)

rin = np.load(a.roles_in)
Wm, Mm = rin['woman'].copy(), rin['man'].copy()
nfr = len(Wm)
band = rin['band'] if 'band' in rin else np.zeros_like(Wm)
forced = dict((k, int(v)) for k, v in (x.split('=') for x in a.start.split(',') if x))
cuts = dict(TRACK_CUTS)
cuts.update((k, int(v)) for k, v in (x.split('=') for x in a.cut.split(',') if x))


def area(p):
    return int(np.unpackbits(p).sum())


def box(m, grow=0):
    ys, xs = np.where(m)
    return [max(int(xs.min()) - grow, 0), max(int(ys.min()) - grow, 0),
            min(int(xs.max()) + grow, W - 1), min(int(ys.max()) + grow, H - 1)]


def write_clip(frames_idx, path):
    """Frames of VIDEO (indices into VIDEO) in the given order -> a near-lossless clip the tracker reads."""
    lo, hi = min(frames_idx), max(frames_idx)
    Y, U, V = read_yuv(a.video, lo, hi)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H}',
                          '-r', '25', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '8',
                          '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for f in frames_idx:
        p.stdin.write(Y[f - lo].tobytes() + U[f - lo].tobytes() + V[f - lo].tobytes())
    p.stdin.close()
    assert p.wait() == 0


def track(frames_idx, boxes):
    """Track the boxed objects (given on frames_idx[0]) through frames_idx. Returns [len, n_obj, H, W] bool."""
    out = np.zeros((len(frames_idx), len(boxes), H, W), bool)
    with tempfile.TemporaryDirectory() as td:
        clip = f'{td}/clip.mp4'
        write_clip(frames_idx, clip)
        Tracker.keep = a.mem
        pred = Tracker(overrides=dict(conf=0.25, task='segment', mode='predict', imgsz=a.imgsz,
                                                 model=a.model, verbose=False, save=False, device='cpu'))
        for i, r in enumerate(pred(source=clip, bboxes=np.array(boxes, np.float32), stream=True)):
            if r.masks is None:
                continue
            m = r.masks.data.cpu().numpy() > 0.5
            ids = list(range(len(m)))
            if r.boxes is not None and r.boxes.id is not None:
                ids = [int(x) for x in r.boxes.id.cpu().numpy()]
            for j, mm in zip(ids, m):
                if 0 <= j < len(boxes):
                    out[i, j] = mm if mm.shape == (H, W) else cv2.resize(mm.astype(np.uint8), (W, H)) > 0
    return out


todo = []
for name, s, e, _ in SHOTS:
    if a.shots and name not in a.shots.split(','):
        continue
    if a.range:
        lo, hi = (int(x) for x in a.range.split('-'))
        if e < lo or s > hi:
            continue
    # film frames s..e -> VIDEO frames
    k0, k1 = s - a.first + a.lag, e - a.first + a.lag
    k0, k1 = max(k0, 0), min(k1, nfr - 1)
    if k1 - k0 < 2:
        continue
    if name in cuts:
        kc = cuts[name] - a.first + a.lag
        if k0 + 2 < kc <= k1 - 2:
            todo.append((name + 'a', k0, kc - 1))
            todo.append((name + 'b', kc, k1))
            continue
    todo.append((name, k0, k1))

report = []
for name, k0, k1 in todo:
    t0 = time.time()
    idx = np.arange(k0, k1 + 1)
    aw = np.array([area(Wm[k]) for k in idx])
    am = np.array([area(Mm[k]) for k in idx])
    two = (aw > 0).mean() > 0.5 and (am > 0).mean() > 0.5
    who = ['woman', 'man'] if two else (['woman'] if aw.sum() >= am.sum() else ['man'])
    # start frame: both present, typical size, as little shared between the two masks as possible
    if name in forced:
        ks = forced[name] - a.first + a.lag
    elif two:
        ov = np.array([area(Wm[k] & Mm[k]) for k in idx])
        ok = (aw > 0.7 * np.median(aw[aw > 0])) & (am > 0.7 * np.median(am[am > 0]))
        # also keep the two boxes apart if possible
        score = ov / np.maximum(np.minimum(aw, am), 1) + np.where(ok, 0, 10)
        sm = np.convolve(score, np.ones(5) / 5, mode='same')       # a calm stretch, not one lucky frame
        ks = int(idx[int(np.argmin(sm + score))])
    else:
        arr = aw if who[0] == 'woman' else am
        ks = int(idx[int(np.argmax(arr > 0.8 * np.median(arr[arr > 0])))])
    masks0 = {'woman': unpack(Wm[ks]), 'man': unpack(Mm[ks])}
    boxes = [box(masks0[w]) for w in who]
    res = {w: np.zeros((len(idx), H, W), bool) for w in who}
    fwd = list(range(ks, k1 + 1))
    bwd = list(range(ks, k0 - 1, -1))
    for part in (fwd, bwd):
        if len(part) < 2:
            continue
        tr = track(part, boxes)
        for i, k in enumerate(part):
            for j, w in enumerate(who):
                res[w][k - k0] = tr[i, j]
    both = np.zeros(len(idx), int)
    tidied = 0
    for i, k in enumerate(idx):
        wmask = res['woman'][i] if 'woman' in res else np.zeros((H, W), bool)
        mmask = res['man'][i] if 'man' in res else np.zeros((H, W), bool)
        both[i] = int((wmask & mmask).sum())
        if not a.no_clean:                 # stray specks dropped, pinholes filled (vlib.clean_pair)
            w2, m2 = clean_pair(wmask, mmask)
            tidied += int((w2 != wmask).sum() + (m2 != mmask).sum())
            wmask, mmask = w2, m2
        if 'woman' in res:
            Wm[k] = pack(wmask[None])[0]
        if 'man' in res:
            Mm[k] = pack(mmask[None])[0]
    rep = {'shot': name, 'video_frames': [int(k0), int(k1)], 'start_frame': int(ks), 'who': who, 'boxes': boxes,
           'frames_without_woman': int(sum(area(Wm[k]) == 0 for k in idx)) if 'woman' in res else None,
           'frames_without_man': int(sum(area(Mm[k]) == 0 for k in idx)) if 'man' in res else None,
           'max_shared_px': int(both.max()), 'tidied_px': tidied, 'seconds': round(time.time() - t0, 1),
           's_per_frame': round((time.time() - t0) / len(idx), 2)}
    report.append(rep)
    print(json.dumps(rep), flush=True)
    np.savez_compressed(a.roles_out, woman=Wm, man=Mm, band=band)

np.savez_compressed(a.roles_out, woman=Wm, man=Mm, band=band)
json.dump(report, open(os.path.splitext(a.roles_out)[0] + '.sam2.json', 'w'), indent=1)
