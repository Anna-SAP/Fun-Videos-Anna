#!/usr/bin/env python3
"""Lay one generated segment back onto the source frames.

  composite.py NAME GEN.mp4 [--lag N] [--out DIR]

The generated clip is only used where it has to be: the woman (the original one and the new one, plus a
soft margin) and the burned-in lyric subtitles. Everywhere else the output is the source frame itself,
carried through as the decoder's own YUV samples. Steps:

  1. time    find the constant frame lag of the generated clip (it is 24 fps with one source frame per frame)
  2. place   per frame, an affine fit of the generated frame onto the source frame (ECC on everything that
             is not the woman / text), smoothed inside each shot; a shot with nothing to fit on (a close-up
             in front of fog) takes the fixed placement of the neighbouring shot
  3. colour  per frame gain+offset per channel onto the source, smoothed inside each shot, then a clamped
             low-frequency residual so the pasted region meets its surroundings
  4. mask    woman in the source OR woman in the generated frame, with a margin (3..16 px, wider in
             close-ups), grown over neighbouring pixels the model changed, soft edge; the man's own pixels
             (what the source shows of him and the new woman does not cover) are excluded: the replacement
             fades out within 3 px of his outline, except where the picture changed right at that outline
             (strands of the original woman's hair lying over him; at most --man-band px); plus the
             subtitle boxes
  5. mark    the two static watermarks are inpainted from their surroundings
  6. write   lossless YUV 4:2:0 frames, one per source frame, plus the alpha used

Needs: work/seg/src.roles.npz (source person masks), GEN.roles.npz next to GEN.mp4 (person masks of the
generated clip, from seg_persons.py + assign_roles.py), work/sub/sub_masks.npz, work/wm_mask.png.
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from segments import BLENDS, SHOTS, seg  # noqa: E402
from vlib import (H, LOSSLESS, ROOT, SRC, W, YuvWriter, ellipse, probe, read_yuv, soft_edge, splice,  # noqa: E402
                  unpack, yuv2bgr)

SUB = np.load(f'{ROOT}/work/sub/sub_masks.npz')
LINE_OF = SUB['line_of']
WM = cv2.imread(f'{ROOT}/work/wm_mask.png', 0) > 0
_hull_cache = {}


def text_hull(n):
    """Boxes around the lyric lines burned into source frame n (None when there is no text)."""
    ids = tuple(sorted({int(LINE_OF[max(n - 1, 0)]), int(LINE_OF[n]), int(LINE_OF[min(n + 1, len(LINE_OF) - 1)])}
                       - {-1}))
    if not ids:
        return None
    if ids not in _hull_cache:
        m = np.zeros((H, W), np.uint8)
        for i in ids:
            m |= unpack(SUB['core'][i]).astype(np.uint8)
        m = cv2.dilate(m, ellipse(15))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (41, 13)))
        _hull_cache[ids] = m > 0
    return _hull_cache[ids]


def wm_inpaint(img):
    """Remove the two static watermarks from a float BGR frame (in place)."""
    for (y0, y1, x0, x1) in ((8, 56, 14, 190), (598, 648, 554, 738)):
        m = WM[y0:y1, x0:x1].astype(np.uint8)
        if not m.any():
            continue
        roi = np.clip(np.rint(img[y0:y1, x0:x1]), 0, 255).astype(np.uint8)
        fix = cv2.inpaint(roi, m, 3, cv2.INPAINT_TELEA)
        img[y0:y1, x0:x1][m > 0] = fix[m > 0]
    return img


def shots_in(first, last):
    return [(max(s, first), min(e, last)) for _, s, e, _ in SHOTS if e >= first and s <= last]


def small(Y, size=(320, 180)):
    return cv2.resize(Y, size, interpolation=cv2.INTER_AREA).astype(np.float32)


def find_lag(Yo, Yg, trust, pad, skip, lo=-3, hi=7):
    """Generated frame k shows uploaded frame k - lag. Returns (lag, scores per lag, per-window lags)."""
    n = len(Yo)
    og = [small(y) for y in Yo]
    og += [og[-1]] * pad
    gg = [small(y) for y in Yg]
    tm = [cv2.resize(t.astype(np.uint8), (320, 180), interpolation=cv2.INTER_AREA) > 0 for t in trust]
    lags = list(range(lo, hi + 1))
    err = np.full((len(lags), len(gg)), np.nan, np.float32)
    for li, d in enumerate(lags):
        for k in range(len(gg)):
            i = k - d
            if i < 0 or i >= len(og) or skip[min(i, n - 1)]:
                continue
            m = tm[min(i, n - 1)]
            a, b = gg[k][m], og[i][m]
            err[li, k] = np.abs((a - a.mean()) - (b - b.mean())).mean()
    valid = ~np.isnan(err).any(0)
    assert valid.sum() > 24
    score = err[:, valid].mean(1)
    win = []
    for k0 in range(0, len(gg) - 23, 24):
        e = err[:, k0:k0 + 24]
        e = e[:, ~np.isnan(e).any(0)]
        if e.shape[1] >= 12:
            win.append(lags[int(e.mean(1).argmin())])
    return lags[int(score.argmin())], dict(zip(lags, [round(float(s), 4) for s in score])), win


def half_to_full(wh):
    """Affine found on half-size images -> the same mapping in full-size pixel coordinates."""
    A, t = wh[:, :2].astype(np.float64), wh[:, 2].astype(np.float64)
    tf = 2.0 * t + 0.5 * (1.0 - A.sum(1))
    return np.hstack([A, tf[:, None]]).astype(np.float32)


def ecc(o_half, g_half, trust_half, init):
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-6)
    try:
        cc, w = cv2.findTransformECC(o_half, g_half, init.copy(), cv2.MOTION_AFFINE, crit, trust_half, 5)
        return float(cc), w
    except cv2.error:
        return 0.0, None


def fit_colour(o, g, m):
    """Per channel a, b with o ~ a*g + b on the trusted pixels (one trimmed refit)."""
    out = np.zeros((3, 2), np.float32)
    for c in range(3):
        x, y = g[..., c][m], o[..., c][m]
        if x.size < 500 or x.std() < 1.0:
            out[c] = (1.0, 0.0)
            continue
        a, b = np.polyfit(x, y, 1)
        r = y - (a * x + b)
        keep = np.abs(r) < 2.5 * (1.4826 * np.median(np.abs(r - np.median(r))) + 0.5)
        if keep.sum() > 500:
            a, b = np.polyfit(x[keep], y[keep], 1)
        out[c] = (a, b)
    return out


def smooth_shotwise(arr, shots, first, med=5, sigma=1.5):
    out = arr.copy()
    for s, e in shots:
        seg_ = arr[s - first:e - first + 1]
        if len(seg_) >= med:
            seg_ = median_filter(seg_, size=(med,) + (1,) * (arr.ndim - 1), mode='nearest')
        out[s - first:e - first + 1] = gaussian_filter1d(seg_, sigma, axis=0, mode='nearest')
    return out


def lowfreq_residual(o, g, trust, clamp=10.0):
    """Smooth field F so that g + F meets o in the trusted surroundings; defined inside the hole too."""
    q = 4
    r = cv2.resize((o - g) * trust[..., None], (W // q, H // q), interpolation=cv2.INTER_AREA)
    w = cv2.resize(trust.astype(np.float32), (W // q, H // q), interpolation=cv2.INTER_AREA)
    num1, den1 = cv2.GaussianBlur(r, (0, 0), 6), cv2.GaussianBlur(w, (0, 0), 6)
    num2, den2 = cv2.GaussianBlur(r, (0, 0), 24), cv2.GaussianBlur(w, (0, 0), 24)
    k = np.clip(den1 / 0.05, 0, 1)[..., None]
    f = k * num1 / np.maximum(den1, 1e-3)[..., None] + (1 - k) * num2 / np.maximum(den2, 1e-3)[..., None]
    f = cv2.resize(f, (W, H), interpolation=cv2.INTER_LINEAR)
    return np.clip(f, -clamp, clamp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('gen')
    ap.add_argument('--lag', type=int)
    ap.add_argument('--out', default=f'{ROOT}/work/comp')
    ap.add_argument('--diff', type=float, default=16.0, help='threshold for growing the mask over changed pixels')
    ap.add_argument('--no-grow', action='store_true')
    ap.add_argument('--man-band', type=int, default=8,
                    help='how far (px) changed pixels may be replaced inside the man, along his outline next to her')
    ap.add_argument('--support', type=int, default=3000,
                    help='edge pixels (half size) a frame needs outside the woman for its placement fit to count')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    name, first, last, pad = seg(a.name)
    n = last - first + 1
    shots = shots_in(first, last)
    skip = [(first + i) in BLENDS for i in range(n)]      # mixed transition frames: rebuilt at assembly

    Yo, Uo, Vo = read_yuv(SRC, first, last)
    assert len(Yo) == n
    gi = probe(a.gen)
    sc = None if (gi['width'], gi['height']) == (W, H) else (W, H)
    Yg, Ug, Vg = read_yuv(a.gen, scale=sc)
    ng = len(Yg)
    roles = np.load(f'{ROOT}/work/seg/src.roles.npz')
    Wo = unpack(roles['woman'][first:last + 1])
    Mo = unpack(roles['man'][first:last + 1])
    Bo = unpack(roles['band'][first:last + 1])     # she passes behind the man here and is not detected
    groles = np.load(os.path.splitext(a.gen)[0] + '.roles.npz')
    Wg_all, Mg_all = groles['woman'], groles['man']
    assert len(Wg_all) == ng, (len(Wg_all), ng)

    # what may be compared between source and generated frame: not the woman, not text, not watermarks
    big = ellipse(41)
    hulls = [text_hull(first + i) for i in range(n)]
    trust0 = []
    for i in range(n):
        bad = cv2.dilate((Wo[i] | Bo[i]).astype(np.uint8), big) > 0
        bad |= cv2.dilate(WM.astype(np.uint8), ellipse(9)) > 0
        if hulls[i] is not None:
            bad |= cv2.dilate(hulls[i].astype(np.uint8), ellipse(9)) > 0
        trust0.append(~bad)

    # 1. time ---------------------------------------------------------------------------------------------
    lag, scores, win = find_lag(Yo, Yg, trust0, pad, skip)
    if a.lag is not None:
        lag = a.lag
    kof = [int(np.clip(i + lag, 0, ng - 1)) for i in range(n)]
    # source frames the generated clip does not reach (its end, when the clip runs late and has no padding
    # left): nothing is composited there; assemble.py takes these frames from the neighbouring segment
    nogen = [not (0 <= i + lag <= ng - 1) for i in range(n)]
    skip = [x or y for x, y in zip(skip, nogen)]
    reach = [first + i for i in range(n) if not nogen[i]]
    if any(nogen):
        print(f'  no generated frame for source frames {[first + i for i in range(n) if nogen[i]]}', flush=True)
    print(f'{name}: {n} source frames, {ng} generated ({gi["width"]}x{gi["height"]} @ {gi["fps"]:.3f}), '
          f'lag {lag}  scores {scores}  per-second {win}', flush=True)

    # 2./3. first pass: placement and colour per frame -----------------------------------------------------
    hs = (W // 2, H // 2)
    warps = np.tile(np.eye(2, 3, dtype=np.float32), (n, 1, 1))
    ccs = np.zeros(n, np.float32)
    support = np.zeros(n, np.int64)      # trusted pixels that carry an edge: what the placement fit can hold on to
    cols = np.tile(np.array([[1, 0]] * 3, np.float32), (n, 1, 1))
    trust = []
    prev = np.eye(2, 3, dtype=np.float32)
    for i in range(n):
        k = kof[i]
        wg = unpack(Wg_all[k])
        t = trust0[i] & ~(cv2.dilate(wg.astype(np.uint8), big) > 0)
        trust.append(t)
        if skip[i]:
            continue
        th = (cv2.resize(t.astype(np.uint8), hs, interpolation=cv2.INTER_AREA) > 0).astype(np.uint8)
        oh = cv2.resize(Yo[i], hs, interpolation=cv2.INTER_AREA).astype(np.float32)
        gh = cv2.resize(Yg[k], hs, interpolation=cv2.INTER_AREA).astype(np.float32)
        ob = cv2.GaussianBlur(oh, (0, 0), 1.5)
        mag = np.hypot(cv2.Sobel(ob, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(ob, cv2.CV_32F, 0, 1, ksize=3)) / 8
        support[i] = int(((mag > 2.0) & (th > 0)).sum())
        if any(i == s - first for s, _ in shots):
            prev = np.eye(2, 3, dtype=np.float32)
        cc, wh = ecc(oh, gh, th, prev)
        if wh is None or abs(np.linalg.det(wh[:, :2]) - 1) > 0.15 or np.abs(wh[:, 2]).max() > 30:
            cc, wh = ecc(oh, gh, th, np.eye(2, 3, dtype=np.float32))
        if wh is None or abs(np.linalg.det(wh[:, :2]) - 1) > 0.15 or np.abs(wh[:, 2]).max() > 30:
            cc, wh = 0.0, prev
        prev = wh
        warps[i], ccs[i] = half_to_full(wh), cc
        if i % 50 == 0:
            print(f'  fit {i}/{n} cc {cc:.3f}', flush=True)
    # frames whose fit failed, or that show nothing to hold on to, take the neighbours' placement
    real_ = np.array([not x for x in skip])
    strong, weak = [], []
    for s, e in shots:
        allidx = np.arange(s - first, e - first + 1)
        idx = allidx[real_[allidx]]
        if len(idx) == 0:
            continue
        if len(idx) < len(allidx):       # frames without a generated picture: carry the nearest placement
            gap = allidx[~real_[allidx]]
            near = idx[np.abs(idx[None, :] - gap[:, None]).argmin(1)]
            warps[gap] = warps[near]
            ccs[gap] = ccs[near]
            support[gap] = support[near]
        ok = (ccs[idx] > max(0.3, 0.6 * float(np.median(ccs[idx])))) & (support[idx] >= a.support)
        if ok.sum() >= max(6, 0.3 * len(idx)):
            strong.append((s, e))
            if not ok.all():
                for p in range(6):
                    v = warps[idx].reshape(len(idx), 6)[:, p]
                    v[~ok] = np.interp(idx[~ok], idx[ok], v[ok])
                    warps[idx, p // 3, p % 3] = v
        else:
            weak.append((s, e))
    warps = smooth_shotwise(warps, strong, first)
    # a shot with no texture outside the woman (close-up in front of fog): the placement cannot be measured
    # there and does not show either; what would show is jitter, so it takes one fixed placement, that of the
    # nearest measured shot of the same clip (identity if there is none)
    placement = {}
    for s, e in weak:
        before = [x for x in strong if x[1] < s]
        after = [x for x in strong if x[0] > e]
        if before and (not after or s - before[-1][1] <= after[0][0] - e):
            w0, src_ = warps[before[-1][1] - first].copy(), f'end of {before[-1]}'
        elif after:
            w0, src_ = warps[after[0][0] - first].copy(), f'start of {after[0]}'
        else:
            w0, src_ = np.eye(2, 3, dtype=np.float32), 'identity'
        warps[s - first:e - first + 1] = w0
        placement[f'{s}-{e}'] = src_
        print(f'  shot {s}-{e}: no texture to place by (median support {int(np.median(support[s - first:e - first + 1]))} px)'
              f' -> fixed placement from {src_}', flush=True)

    def aligned(i, k=None):
        k = kof[i] if k is None else k
        g = yuv2bgr(Yg[k], Ug[k], Vg[k])
        g = cv2.warpAffine(g, warps[i], (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                           borderMode=cv2.BORDER_REPLICATE)
        return np.clip(g, 0, 255)

    def warp_mask(m, i):
        return cv2.warpAffine(m.astype(np.uint8) * 255, warps[i], (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_CONSTANT) > 127

    resid = np.zeros(n, np.float32)
    for i in range(n):
        if skip[i]:
            continue
        o = yuv2bgr(Yo[i], Uo[i], Vo[i])[::2, ::2]
        g = aligned(i)[::2, ::2]
        m = trust[i][::2, ::2]
        cols[i] = fit_colour(o, g, m)
        g2 = g * cols[i][:, 0] + cols[i][:, 1]
        resid[i] = float(np.abs(o - g2)[m].mean()) if m.any() else 99.0
    cols = smooth_shotwise(cols, shots, first, med=5, sigma=4.0)

    # a generated frame that does not match its source frame (a smeared cut, a glitch) is replaced by the
    # nearest good one of the same shot
    src_k = list(kof)
    held = []
    for s, e in shots:
        idx = np.arange(s - first, e - first + 1)
        med = float(np.median(resid[idx]))
        bad = resid[idx] > 2.5 * med + 2.0
        for j in idx[bad]:
            good = idx[~bad]
            if len(good):
                g = int(good[np.abs(good - j).argmin()])
                src_k[j] = kof[g]
                held.append((int(first + j), int(first + g)))
    if held:
        print('  held frames (source frame <- generated frame of source frame):', held, flush=True)

    # second pass: composite -------------------------------------------------------------------------------
    out_v = YuvWriter(f'{a.out}/{name}.mkv', 30, LOSSLESS)
    out_a = YuvWriter(f'{a.out}/{name}.alpha.mkv', 30, LOSSLESS)
    half_grey = np.full((H // 2, W // 2), 128, np.uint8)
    stats = []
    sheet = []
    for i in range(n):
        k = src_k[i]
        if skip[i]:
            out_v.write(Yo[i], Uo[i], Vo[i])
            out_a.write(np.zeros((H, W), np.uint8), half_grey, half_grey)
            stats.append({'frame': first + i, 'no_generated_frame': True} if nogen[i] else
                         {'frame': first + i, 'mixed_transition_frame': True})
            continue
        o = yuv2bgr(Yo[i], Uo[i], Vo[i])
        g = aligned(i, k) * cols[i][:, 0] + cols[i][:, 1]
        g = np.clip(g + lowfreq_residual(o, g, trust[i]), 0, 255)
        wg = warp_mask(unpack(Wg_all[k]), i)
        core0 = Wo[i] | wg
        # the man's own pixels: what the source shows of him and the new woman does not cover. They stay source.
        man_keep = Mo[i] & ~Wo[i] & ~(cv2.dilate(wg.astype(np.uint8), ellipse(5)) > 0) & ~Bo[i]
        # a margin around her, wider in close-ups: loose hair and soft edges of the original must not survive
        r = int(np.clip(round(0.03 * np.sqrt(max(int(core0.sum()), 1))), 3, 16))
        core = (cv2.dilate(core0.astype(np.uint8), ellipse(2 * r + 1)) > 0) & ~man_keep
        grown = core
        if not a.no_grow and (core.any() or Bo[i].any()):
            diff = cv2.GaussianBlur(np.abs(o - g).max(2), (0, 0), 1.5)
            band = (cv2.dilate(core.astype(np.uint8), ellipse(61)) > 0) | Bo[i]
            # along his outline next to her, up to --man-band px into him may still be replaced, but only where
            # the picture really changed there (loose strands of the original woman's hair lying over him)
            rm = int(np.clip(min(r, a.man_band), 1, 16))
            inside_man = cv2.erode(man_keep.astype(np.uint8), ellipse(2 * rm + 1)) > 0
            cand = (diff > a.diff) & band & ~inside_man
            if hulls[i] is not None:
                cand &= ~hulls[i]
            seed = core | (cand & Bo[i])
            lab = (core | cand).astype(np.uint8)
            nlab, labels = cv2.connectedComponents(lab, connectivity=8)
            keep = np.zeros(nlab, bool)
            keep[np.unique(labels[seed])] = True
            keep[0] = False
            grown = keep[labels]
            grown = cv2.morphologyEx(grown.astype(np.uint8), cv2.MORPH_CLOSE, ellipse(7)) > 0
            man_keep = man_keep & ~grown
        alpha = soft_edge(grown, 4.0, 6.0) if grown.any() else np.zeros((H, W), np.float32)
        if man_keep.any():  # fade the replacement out over the first 3 px inside the man, not 10 px into him
            tk = np.clip(cv2.distanceTransform(man_keep.astype(np.uint8), cv2.DIST_L2, 5) / 3.0, 0.0, 1.0)
            alpha *= 1.0 - tk * tk * (3.0 - 2.0 * tk)
        if hulls[i] is not None:
            alpha = np.maximum(alpha, soft_edge(hulls[i], 2.0, 5.0))
        a8 = np.clip(np.rint(alpha * 255), 0, 255).astype(np.uint8)
        alpha = a8.astype(np.float32) / 255.0
        c = o + alpha[..., None] * (g - o)
        c = wm_inpaint(c)
        changed = (a8 > 0) | WM
        Y, U, V = splice(Yo[i], Uo[i], Vo[i], c, changed)
        out_v.write(Y, U, V)
        out_a.write(a8, half_grey, half_grey)
        stats.append({'frame': first + i, 'gen': int(k), 'cc': round(float(ccs[i]), 4),
                      'resid': round(float(resid[i]), 3), 'alpha': round(float(alpha.mean()), 5),
                      'core': int(core.sum()), 'grown': int(grown.sum()), 'support': int(support[i]),
                      'margin': r, 'man_kept': int(man_keep.sum()),
                      'warp': [round(float(v), 5) for v in warps[i].ravel()],
                      'col': [round(float(v), 4) for v in cols[i].ravel()]})
        if i % max(1, n // 8) == 0 and len(sheet) < 8:
            ov = c.copy()
            ov[..., 1] = np.clip(ov[..., 1] + 90 * (alpha > 0.5), 0, 255)
            row = np.hstack([cv2.resize(x, (480, 270), interpolation=cv2.INTER_AREA) for x in (o, g, c, ov)])
            row = np.clip(row, 0, 255).astype(np.uint8)
            cv2.putText(row, f'{first + i}', (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            sheet.append(row)
        if i % 50 == 0:
            print(f'  comp {i}/{n}', flush=True)
    assert out_v.close() == n and out_a.close() == n
    cv2.imwrite(f'{a.out}/{name}.sheet.jpg', np.vstack(sheet), [cv2.IMWRITE_JPEG_QUALITY, 88])
    json.dump({'name': name, 'first': first, 'last': last, 'lag': lag, 'lag_scores': scores, 'lag_windows': win,
               'gen_frames': ng, 'held': held, 'fixed_placement': placement, 'valid': [reach[0], reach[-1]],
               'frames': stats}, open(f'{a.out}/{name}.json', 'w'))
    real = [s for s in stats if 'cc' in s]
    cc_ = np.array([s['cc'] for s in real])
    print(f'{name}: done. cc median {np.median(cc_):.3f} min {cc_.min():.3f}; residual median '
          f'{np.median([s["resid"] for s in real]):.2f}; mean replaced area '
          f'{100 * np.mean([s["alpha"] for s in real]):.1f}%', flush=True)


if __name__ == '__main__':
    main()
