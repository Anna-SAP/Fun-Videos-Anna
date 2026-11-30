"""The ledger page: lamp-lit paper with red ruled columns, her handwriting, the writing hand.

Coordinates are screen pixels. The page fills a rectangle (x 0..1080, y Y0..Y1); cells are CELL px, columns run
right to left. Nothing here knows about shots: film.py says which columns are in view and what time it is.
"""
import math
import os

import cv2
import numpy as np
import skia

import hz
from grid import B, BEAT, beats, drums_on, kick_phase, pulse8
from look import AMBER, INK, RED

HERE = os.path.dirname(os.path.abspath(__file__))
KF = os.path.join(HERE, '..', 'work', 'keyframes')
W = 1080
_cache = {}
LAMP = np.array([0.90, 0.82, 0.68], np.float32)      # lamp light on paper: warm, not orange


def load_rgba(name):
    k = ('rgba', name)
    if k not in _cache:
        p = os.path.join(KF, name + '.png')
        if not os.path.exists(p):               # the copies kept in the repo (WebP q95)
            p = os.path.join(HERE, '..', 'materials', 'keyframes', name + '.webp')
        im = cv2.imread(p, cv2.IMREAD_UNCHANGED)
        if im.shape[2] == 3:
            im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
        im = cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA).astype(np.float32) / 255.0
        _cache[k] = im
    return _cache[k]


def paper_tex(h, w=W, seed=0):
    k = ('paper', h, w, seed)
    if k not in _cache:
        p = load_rgba('P01')[..., :3]
        p = cv2.resize(p, (w, max(h, int(w * 1.5))), interpolation=cv2.INTER_AREA)
        y = (seed * 137) % max(1, p.shape[0] - h)
        p = p[y:y + h]
        if seed % 2:
            p = p[:, ::-1]
        g = p.mean(2, keepdims=True)
        p = g + (p - g) * 0.6
        _cache[k] = np.ascontiguousarray(p * np.array([1.0, 0.97, 0.92], np.float32))
    return _cache[k]


def lamp_map(h, w, cx, cy, sx, sy, floor=0.05):
    k = ('lamp', h, w, cx, cy, sx, sy, floor)
    if k not in _cache:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = ((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2
        _cache[k] = (floor + (1 - floor) * np.exp(-d * 0.9))[..., None]
    return _cache[k]


def hand_sprite(name, scale, flip=False, rot=0.0, reach=1500):
    """-> (rgba float premultiplied, tip (x, y) in sprite pixels, shadow mask).

    The tip is the opaque pixel farthest along the direction the tool points (upper left in the source image).
    The sleeve has to leave the frame, so the far end of the arm is extruded along the arm for `reach` px and
    falls off into shadow away from the lamp."""
    k = ('hand', name, scale, flip, rot)
    if k not in _cache:
        im = load_rgba(name).copy()
        a = np.clip((im[..., 3] - 0.25) / 0.6, 0, 1)          # drop the soft halo
        im[..., 3] = a
        ys, xs = np.nonzero(a > 0.6)
        i = np.argmin(xs + ys)
        tip = np.array([xs[i], ys[i], 1.0], np.float32)
        h, w = im.shape[:2]
        pad = int(0.25 * w)
        im = cv2.copyMakeBorder(im, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
        tip[:2] += pad
        if flip:
            im = np.ascontiguousarray(im[:, ::-1])
            tip[0] = im.shape[1] - 1 - tip[0]
        H2, W2 = im.shape[:2]
        M = cv2.getRotationMatrix2D((W2 / 2, H2 / 2), rot, scale)
        M[0, 2] += W2 * scale / 2 - W2 / 2
        M[1, 2] += H2 * scale / 2 - H2 / 2
        im = cv2.warpAffine(im, M, (int(W2 * scale), int(H2 * scale)), flags=cv2.INTER_AREA if scale < 0.7 else cv2.INTER_LINEAR)
        tip = M @ tip
        a = im[..., 3]
        ys, xs = np.nonzero(a > 0.5)
        v = np.array([xs.mean(), ys.mean()]) - tip
        proj = (xs - tip[0]) * v[0] + (ys - tip[1]) * v[1]
        sel = proj > np.percentile(proj, 75)
        d = np.array([xs[sel].mean(), ys[sel].mean()]) - np.array([xs.mean(), ys.mean()])
        d = d / (np.hypot(*d) + 1e-6)
        pr = (xs - tip[0]) * d[0] + (ys - tip[1]) * d[1]
        cut = pr.max() - 0.20 * (pr.max() - pr.min())           # extrude from where the arm still has its full width
        px0, py0 = (reach if d[0] < -0.2 else 0), (reach if d[1] < -0.2 else 0)
        px1, py1 = (reach if d[0] > 0.2 else 0), (reach if d[1] > 0.2 else 0)
        hh, ww = im.shape[:2]
        yy, xx = np.mgrid[-py0:hh + py1, -px0:ww + px1].astype(np.float32)
        kk = np.maximum(0, (xx - tip[0]) * d[0] + (yy - tip[1]) * d[1] - cut)
        im = cv2.remap(im, (xx - kk * d[0]).astype(np.float32), (yy - kk * d[1]).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        fall = np.clip(1 - kk / 900.0, 0.12, 1)[..., None] ** 1.5
        im[..., :3] *= fall
        tip = np.array([tip[0] + px0, tip[1] + py0], np.float32)
        im[..., :3] *= im[..., 3:4]
        sh = cv2.GaussianBlur(im[..., 3], (0, 0), 14 * scale + 4)
        _cache[k] = (np.ascontiguousarray(im), tip, sh)
    return _cache[k]


def over(dst, rgba, x, y, gain=1.0, shadow=None, sdx=16, sdy=20, sden=0.5, tint=None):
    """Composite a premultiplied RGBA sprite at integer (x, y) onto dst (float RGB), with an optional shadow."""
    H, Wd = dst.shape[:2]
    h, w = rgba.shape[:2]
    if shadow is not None:
        xs, ys = x + sdx, y + sdy
        x0, y0, x1, y1 = max(0, xs), max(0, ys), min(Wd, xs + w), min(H, ys + h)
        if x1 > x0 and y1 > y0:
            dst[y0:y1, x0:x1] *= 1 - sden * shadow[y0 - ys:y1 - ys, x0 - xs:x1 - xs, None]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(Wd, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    s = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    col = s[..., :3] * gain
    if tint is not None:
        col = col * tint
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - s[..., 3:4]) + col


class Page:
    """One rectangle of ruled paper on screen."""

    def __init__(self, y0, y1, cell=150, x0=15, top=20, lamp=(600, 0.62, 560, 520), seed=0):
        self.y0, self.y1, self.h = y0, y1, y1 - y0
        self.cell, self.x0, self.top = cell, x0, top
        self.ncol = (W - 2 * x0) // cell
        self.lamp = lamp
        self.seed = seed
        self.layer = hz.Layer(W, self.h)

    def col_x(self, slot):
        """Left edge of the column in slot `slot` (0 = rightmost)."""
        return W - self.x0 - self.cell * (slot + 1)

    def cell_xy(self, slot, row):
        return self.col_x(slot), self.top + self.cell * row

    def base(self, t, light=1.0, rules=1.0, beatlines=True, fade_top=True, moving=True):
        """Paper under the lamp with the red rules. Returns float RGB (h x W x 3)."""
        h = self.h
        cx, cyf, sx, sy = self.lamp
        L = lamp_map(h, W, cx, int(h * cyf), sx, sy)
        img = paper_tex(h, W, self.seed) * L * LAMP * light
        # rules: vertical column lines (fixed) and row lines that step one cell toward the viewer on every kick
        lay = self.layer
        lay.clear()
        c = lay.c
        breathe = 0.72 + 0.28 * pulse8(t, 3.0) if (moving and drums_on(t)) else 0.72
        p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=2.2,
                       Color=skia.Color(255, 255, 255, int(255 * min(1, 0.95 * rules))))
        for k in range(self.ncol + 1):
            x = self.x0 + k * self.cell
            c.drawLine(x, 0, x, h, p)
        p.setStrokeWidth(1.4)
        c.drawLine(self.x0 - 7, 0, self.x0 - 7, h, p)
        c.drawLine(W - self.x0 + 7, 0, W - self.x0 + 7, h, p)
        if beatlines:
            n, e = kick_phase(t) if (moving and drums_on(t)) else (0, 1.0)
            p2 = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.3,
                            Color=skia.Color(255, 255, 255, int(255 * min(1, 0.42 * rules))))
            for j in range(-1, h // self.cell + 2):
                y = self.top + (j + e - 1) * self.cell
                c.drawLine(self.x0, y, W - self.x0, y, p2)
        a = lay.alpha()[..., None] * breathe
        red = RED * L * 1.05 * light
        img = img * (1 - a * 0.9) + red * a * 0.9
        if fade_top:
            k = np.clip(np.arange(h, dtype=np.float32) / 46.0, 0, 1)[:, None, None]
            img = img * (0.1 + 0.9 * k * k)
        return img

    def ink(self, img, marks, t, light=1.0, color=None):
        """marks: list of dicts with x, y, size, ch, seed and either u (0..1) or hold=(k, f). Darkens the paper."""
        lay = self.layer
        lay.clear()
        for m in marks:
            hz.draw(lay.c, m['ch'], m['x'], m['y'], m['size'], u=m.get('u', 1.0), seed=m['seed'], hold=m.get('hold'),
                    style=m.get('style', 'ink'), weight=m.get('weight', 1.0), amt=m.get('amt', 1.0))
        a = lay.alpha()[..., None]
        col = (np.array([0.05, 0.045, 0.07], np.float32) if color is None else np.asarray(color, np.float32)) * light
        img *= 1 - a * 0.93
        img += col * a * 0.93
        return img
