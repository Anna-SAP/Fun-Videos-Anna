"""Program-drawn worlds for the upper part of the frame: the terminal, the ruled grid running to the door,
the land inside the door, the wall of tally marks, the clock, the abacus, the ID card, the man."""
import math
import os
import random

import cv2
import numpy as np
import skia
from PIL import Image, ImageDraw, ImageFont

import dot
import hz
from grid import B, BEAT, beats, drums_on, kick_phase, pulse8, ramp, smooth, tick_on
from look import AMBER, CYAN, INK, RED
from page import KF, W, load_rgba, over, paper_tex, lamp_map

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, '..', 'work', 'fonts')
SEAM = 1150
_c = {}
DOOR = np.array([1.0, 0.90, 0.74], np.float32)      # the light inside the door


def col(c, a=1.0):
    return skia.Color(int(255 * min(1, c[0])), int(255 * min(1, c[1])), int(255 * min(1, c[2])), int(255 * min(1, max(0, a))))


def stroke(c, w, a=1.0):
    return skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w, Color=col(c, a),
                      StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)


def fill(c, a=1.0):
    return skia.Paint(AntiAlias=True, Style=skia.Paint.kFill_Style, Color=col(c, a))


_layers = {}


def layer(w, h, key=0):
    k = (w, h, key)
    if k not in _layers:
        _layers[k] = hz.Layer(w, h)
    _layers[k].clear()
    return _layers[k]


def add(img, lay, gain=1.0):
    """Add a drawn layer as light."""
    a = lay.rgba()
    img += a[..., :3] * gain


def keyframe(name, h=SEAM):
    """A still, scaled to fill 1080 x h."""
    k = ('kf', name, h)
    if k not in _c:
        im = load_rgba(name)[..., :3]
        ih, iw = im.shape[:2]
        s = max(W / iw, h / ih)
        im = cv2.resize(im, (int(round(iw * s)), int(round(ih * s))), interpolation=cv2.INTER_AREA)
        x, y = (im.shape[1] - W) // 2, (im.shape[0] - h) // 2
        _c[k] = np.ascontiguousarray(im[y:y + h, x:x + W])
    return _c[k]


# ---------------------------------------------------------------------------------------------- terminal
P = 4                 # dot pitch of normal terminal text: a 16-dot glyph is 64 px
ROWH = 80
MX, MY = 28, 44


def term_bg(h=SEAM):
    k = ('termbg', h)
    if k not in _c:
        yy, xx = np.mgrid[0:h, 0:W].astype(np.float32)
        d = ((xx - W / 2) / (W * 0.7)) ** 2 + ((yy - h / 2) / (h * 0.7)) ** 2
        _c[k] = (CYAN * 0.020 * np.clip(1 - d, 0, 1)[..., None]).astype(np.float32)
    return _c[k].copy()


def tput(img, row, c, s, level=1.0, p=P, strike=False, color=None, y=None, x=None):
    """Text at terminal row/column (column in half-width cells)."""
    m = dot.text(s, p, strike)
    xx = MX + c * 8 * P if x is None else x
    yy = MY + row * ROWH if y is None else y
    dot.put(img, m, int(xx), int(yy), CYAN if color is None else color, level)


def cursor(img, row, c, on, p=P, level=1.0, y=None, x=None, color=None):
    if not on:
        return
    xx = MX + c * 8 * P if x is None else x
    yy = MY + row * ROWH if y is None else y
    m = np.kron(np.ones((16, 8), np.float32), dot.kernel(p))
    dot.put(img, m, int(xx), int(yy), CYAN if color is None else color, level)


def zheng4(p):
    """The title glyph: the tally character with its last (bottom) stroke missing, as a dot mask."""
    b = dot.bitmap('正').copy()
    rows = b.sum(1)
    last = max(i for i in range(16) if rows[i] >= 8)
    b[last, :] = 0
    return np.kron(b, dot.kernel(p))


# ---------------------------------------------------------------------------------------------- grid world
Q = 0.20        # perspective: a row r cells away is drawn at scale 1 / (1 + r Q)


def gridworld(img, t, yh, yb=SEAM, cell=150, x0=15, gain=1.0, moving=True, door=None, glow=1.0, rows=40, reveal=None, lay_key=1):
    """Red ruled floor from the seam (yb) to the horizon (yh), with the door standing on the horizon.

    door = (cx, w, h): centre x, width, height in px. glow: how brightly the door is lit.
    reveal: 0..1, rows light up from the far end toward the viewer (the two-beat fill before the last chorus).
    """
    H = img.shape[0]
    lay = layer(W, H, lay_key)
    c = lay.c
    n, e = kick_phase(t) if (moving and drums_on(t)) else (0, 1.0)
    breathe = (0.70 + 0.30 * pulse8(t, 3.0)) if (moving and drums_on(t)) else 0.70
    g = gain * breathe
    vx = W / 2
    # column lines
    for k in range(-30, 38):
        xb = x0 + k * cell
        xf = vx + (xb - vx) / (1 + rows * Q)
        yf = yh + (yb - yh) / (1 + rows * Q)
        a = 0.85 * g if 0 <= k <= (W - 2 * x0) // cell else 0.55 * g
        c.drawLine(xb, yb, xf, yf, stroke(RED, 2.2, a))
    # row lines, stepping one cell toward the viewer per kick
    for j in range(0, rows + 1):
        r = j + 1 - e
        s = 1 / (1 + r * Q)
        y = yh + (yb - yh) * s
        a = g * min(1.0, 0.06 + s * 1.9)
        if reveal is not None:
            a *= float(reveal * (rows + 1) >= (rows - j))
        c.drawLine(vx - (vx + 30 * cell) * s, y, vx + (vx + 30 * cell) * s, y, stroke(RED, 0.9 + 2.0 * s, a))
    c.drawLine(0, yh, W, yh, stroke(RED, 1.2, 0.5 * gain))
    if door is not None:
        cx, dw, dh = door
        x0d, y0d = cx - dw / 2, yh - dh
        # light inside the door and its spill on the floor
        if glow > 0:
            sh = skia.GradientShader.MakeLinear([(cx, y0d), (cx, yh)], [col(DOOR, 0.45 * glow), col(DOOR, 0.85 * glow)])
            pf = skia.Paint(AntiAlias=True, Shader=sh)
            c.drawRect(skia.Rect.MakeXYWH(x0d, y0d, dw, dh), pf)
            path = skia.Path()
            path.moveTo(x0d, yh); path.lineTo(x0d + dw, yh)
            path.lineTo(cx + dw * 2.6, yb); path.lineTo(cx - dw * 2.6, yb); path.close()
            sh2 = skia.GradientShader.MakeLinear([(cx, yh), (cx, yb)], [col(AMBER, 0.42 * glow), col(AMBER, 0.0)])
            c.drawPath(path, skia.Paint(AntiAlias=True, Shader=sh2))
        c.drawRect(skia.Rect.MakeXYWH(x0d, y0d, dw, dh), stroke(AMBER, max(2.0, dw * 0.035), 0.9))
    add(img, lay)


def floor_xy(r, xb, yh, yb=SEAM):
    """Screen point of the floor point that is r cells beyond the seam, at seam abscissa xb."""
    s = 1 / (1 + r * Q)
    return W / 2 + (xb - W / 2) * s, yh + (yb - yh) * s, s


# ---------------------------------------------------------------------------------------------- the man
def man(name):
    """-> dict(rgba premultiplied float, outline polylines and inner edge polylines in pixel coords, bbox)."""
    k = ('man', name)
    if k not in _c:
        im = load_rgba(name).copy()
        a = (im[..., 3] > 0.5).astype(np.uint8)
        ys, xs = np.nonzero(a)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        im = im[y0:y1, x0:x1]
        a = a[y0:y1, x0:x1]
        cs, _ = cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        outer = [cv2.approxPolyDP(cc, 1.5, True)[:, 0, :].astype(np.float32) for cc in cs if len(cc) > 60]
        g = cv2.cvtColor((im[..., :3] * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
        g = cv2.GaussianBlur(g, (0, 0), 2.0)
        ed = cv2.Canny(g, 14, 40) * cv2.erode(a, np.ones((9, 9), np.uint8))
        cs2, _ = cv2.findContours(ed, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        inner = [cv2.approxPolyDP(cc, 2.0, False)[:, 0, :].astype(np.float32) for cc in cs2 if cv2.arcLength(cc, False) > 70]
        im[..., 3] = np.clip((im[..., 3] - 0.3) / 0.6, 0, 1)
        im[..., :3] *= im[..., 3:4]
        _c[k] = {'rgba': np.ascontiguousarray(im), 'outer': outer, 'inner': inner, 'w': x1 - x0, 'h': y1 - y0}
    return _c[k]


def draw_man(img, name, cx, foot_y, height, wire=1.0, color=0.0, warm=0.0, blocks=None, dark=0.85, trace=None,
             crop=None, lay_key=2, wire_w=1.6):
    """The man: a dark body, his outline as the system draws it (cyan), optionally re-drawn warm, and his colour.

    wire: brightness of the cyan wireframe.  color: 0..1 how much of his real colour shows (blocks: an array of
    per-block weights for the block-by-block return).  warm: 0..1 warm-white outline; trace: 0..1 fraction of the
    outline that has been re-drawn.  crop: (u0, v0, u1, v1) part of the sprite to show (for the closer shots).
    """
    m = man(name)
    s = height / m['h']
    spr = m['rgba']
    if crop:
        u0, v0, u1, v1 = crop
        px0, py0, px1, py1 = int(u0 * m['w']), int(v0 * m['h']), int(u1 * m['w']), int(v1 * m['h'])
        spr = spr[py0:py1, px0:px1]
    else:
        px0 = py0 = 0
    sw, shh = max(1, int(round(spr.shape[1] * s))), max(1, int(round(spr.shape[0] * s)))
    rs = cv2.resize(spr, (sw, shh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    x, y = int(round(cx - sw / 2)), int(round(foot_y - shh))
    H, Wd = img.shape[:2]
    X0, Y0, X1, Y1 = max(0, x), max(0, y), min(Wd, x + sw), min(H, y + shh)
    if X1 <= X0 or Y1 <= Y0:
        return
    sub = rs[Y0 - y:Y1 - y, X0 - x:X1 - x]
    a = sub[..., 3:4]
    cw = color
    if blocks is not None:
        by, bx = blocks.shape
        bm = cv2.resize(blocks.astype(np.float32), (sw, shh), interpolation=cv2.INTER_NEAREST)[Y0 - y:Y1 - y, X0 - x:X1 - x, None]
        cw = bm * color
    img[Y0:Y1, X0:X1] = img[Y0:Y1, X0:X1] * (1 - a * dark) + sub[..., :3] * cw * 1.35
    lay = layer(Wd, H, lay_key)
    c = lay.c
    c.save()
    c.translate(x - px0 * s, y - py0 * s)
    c.scale(s, s)
    if crop:
        c.clipRect(skia.Rect.MakeLTRB(px0, py0, px1, py1))

    def path_of(pl, close):
        p = skia.Path()
        p.moveTo(float(pl[0][0]), float(pl[0][1]))
        for q in pl[1:]:
            p.lineTo(float(q[0]), float(q[1]))
        if close:
            p.close()
        return p
    if wire > 0:
        for pl in m['inner']:
            c.drawPath(path_of(pl, False), stroke(CYAN, wire_w * 0.6 / s, 0.55 * wire))
        for pl in m['outer']:
            c.drawPath(path_of(pl, True), stroke(CYAN, wire_w / s, 0.95 * wire))
    if warm > 0:
        for pl in m['outer']:
            p = path_of(pl, True)
            pt = stroke(AMBER, (wire_w + 1.6) / s, warm)
            if trace is not None and trace < 1:
                L = skia.PathMeasure(p, False).getLength()
                pt.setPathEffect(skia.DashPathEffect.Make([L * trace, L], 0))
            c.drawPath(p, pt)
    c.restore()
    add(img, lay)


# ---------------------------------------------------------------------------------------------- inside the door
def _h(x, z):
    """Fixed terrain: a plain near the viewer, a ridge of mountains far away."""
    m = smooth((z - 9) / 9.0)
    r = (math.sin(x * 0.31 + 1.3) * 1.6 + math.sin(x * 0.83 + z * 0.9) * 0.9 + math.sin(x * 0.17 - z * 0.4 + 2.0) * 2.3
         + math.sin(x * 1.9 + z * 2.3) * 0.35)
    return m * (3.2 + r) * 1.15 + (1 - m) * 0.06 * math.sin(x * 0.9 + z * 1.7)


def inland(img, yh, sun=(790, 250, 150), plain_y=None, wire=1.0, lay_key=3, f=760.0, cam=2.6, houses=True):
    """The registered land as the system holds it: outline only. Nothing here moves."""
    H = img.shape[0]
    lay = layer(W, H, lay_key)
    c = lay.c
    sx, sy, sr = sun
    # the sun: a circle of scan lines, stopped
    c.drawCircle(sx, sy, sr, stroke(CYAN, 2.0, 0.9 * wire))
    for i in range(-int(sr) + 9, int(sr), 13):
        hw = math.sqrt(max(0, sr * sr - i * i))
        c.drawLine(sx - hw, sy + i, sx + hw, sy + i, stroke(CYAN, 1.2 + 2.2 * (i + sr) / (2 * sr), 0.55 * wire))
    ink = fill(INK * 0.6, 1.0)

    def proj(x, z, h):
        return W / 2 + f * x / z, yh + f * (cam - h) / z
    zs = [26 - i * 1.0 for i in range(0, 17)] + [9 - i * 0.6 for i in range(0, 12)]
    xs = np.linspace(-34, 34, 137)
    prev = None
    for z in zs:
        pts = [proj(x, z, _h(x, z)) for x in xs]
        path = skia.Path()
        path.moveTo(*pts[0])
        for p in pts[1:]:
            path.lineTo(*p)
        closed = skia.Path(path)
        closed.lineTo(pts[-1][0], H + 10); closed.lineTo(pts[0][0], H + 10); closed.close()
        c.drawPath(closed, ink)
        a = min(1.0, 0.35 + 3.0 / z)
        c.drawPath(path, stroke(CYAN, 1.0 + 3.0 / z, a * wire))
        if prev is not None:
            for i in range(0, len(xs), 4):
                c.drawLine(prev[i][0], prev[i][1], pts[i][0], pts[i][1], stroke(CYAN, 0.8 + 2.0 / z, a * 0.55 * wire))
        prev = pts
    # a river: two lines across the plain
    for off in (0.0, 0.5):
        path = skia.Path()
        first = True
        for i in range(60):
            z = 8.6 - i * 0.11
            x = -6 + math.sin(i * 0.16) * 3.2 + i * 0.12 + off * (9 / z)
            p = proj(x, z, 0)
            path.moveTo(*p) if first else path.lineTo(*p)
            first = False
        c.drawPath(path, stroke(CYAN, 1.4, 0.7 * wire))
    if houses:
        rnd = random.Random(5)
        for (hx, hz_) in [(-7.5, 7.6), (-4.2, 6.1), (5.6, 7.0), (8.4, 5.6), (-9.6, 5.2), (2.2, 8.3), (10.5, 8.0), (-2.0, 7.4), (6.9, 4.7), (-6.4, 4.4)]:
            wd, dp, ht = 1.5 + rnd.random() * 0.6, 1.0, 0.95 + rnd.random() * 0.3
            P3 = {}
            for i, (ax, az) in enumerate([(0, 0), (wd, 0), (wd, dp), (0, dp)]):
                P3[i] = proj(hx + ax, hz_ + az, 0)
                P3[i + 4] = proj(hx + ax, hz_ + az, ht)
            P3[8] = proj(hx + wd / 2, hz_, ht + 0.55)
            P3[9] = proj(hx + wd / 2, hz_ + dp, ht + 0.55)
            body = skia.Path()
            for i in (0, 1, 5, 8, 4):
                body.moveTo(*P3[i]) if i == 0 else body.lineTo(*P3[i])
            body.close()
            c.drawPath(body, ink)
            pen = stroke(CYAN, 1.5, 0.9 * wire)
            for a_, b_ in [(0, 1), (1, 5), (4, 0), (4, 8), (8, 5), (4, 5), (1, 2), (2, 6), (5, 6), (8, 9), (9, 6), (0, 3)]:
                c.drawLine(P3[a_][0], P3[a_][1], P3[b_][0], P3[b_][1], pen)
    add(img, lay)


def smoke(img, x, y, t, scale=1.0, gain=1.0):
    """Chimney smoke: the one thing that moves inside the door. Soft puffs rising and drifting, read off t."""
    k = ('puff',)
    if k not in _c:
        yy, xx = np.mgrid[-48:49, -48:49].astype(np.float32)
        _c[k] = np.exp(-(xx * xx + yy * yy) / (2 * 20.0 ** 2))
    puff = _c[k]
    rate, life = 7.0, 5.2
    n0 = int(math.floor(t * rate))
    for i in range(n0 - int(rate * life), n0 + 1):
        age = t - i / rate
        if age < 0 or age > life:
            continue
        rnd = random.Random(i * 7919)
        u = age / life
        px = x + (rnd.uniform(-6, 6) + age * 26 + math.sin(age * 1.3 + rnd.uniform(0, 6.28)) * (10 + 22 * u)) * scale
        py = y - (age * (62 + rnd.uniform(-8, 8)) - 6 * age * age * 0.4) * scale
        sz = (0.35 + 1.5 * u) * scale
        a = 0.22 * (1 - u) ** 1.3 * min(1, age / 0.25) * gain
        w = max(5, int(97 * sz)) | 1
        ps = cv2.resize(puff, (w, w), interpolation=cv2.INTER_LINEAR)
        x0, y0 = int(px - w / 2), int(py - w / 2)
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(img.shape[1], x0 + w), min(img.shape[0], y0 + w)
        if X1 <= X0 or Y1 <= Y0:
            continue
        m = ps[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None] * a
        img[Y0:Y1, X0:X1] = img[Y0:Y1, X0:X1] * (1 - m) + np.array([0.80, 0.74, 0.66], np.float32) * m


# ---------------------------------------------------------------------------------------------- seven-segment clock
SEG = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg'}


def seven(c, x, y, w, h, ch, level=1.0, ghost=0.06):
    t = w * 0.16
    segs = {'a': (x + t, y, w - 2 * t, t), 'g': (x + t, y + h / 2 - t / 2, w - 2 * t, t), 'd': (x + t, y + h - t, w - 2 * t, t),
            'f': (x, y + t, t, h / 2 - 1.5 * t), 'b': (x + w - t, y + t, t, h / 2 - 1.5 * t),
            'e': (x, y + h / 2 + t / 2, t, h / 2 - 1.5 * t), 'c': (x + w - t, y + h / 2 + t / 2, t, h / 2 - 1.5 * t)}
    on = SEG.get(ch, '')
    for k, (sx, sy, sw, sh) in segs.items():
        a = level if k in on else ghost
        c.drawRoundRect(skia.Rect.MakeXYWH(sx, sy, sw, sh), t * 0.3, t * 0.3, fill(CYAN, a))


def clock(img, text, level=1.0, y=300, dw=118, dh=220, lay_key=4):
    """text like '23:59:60'."""
    lay = layer(W, img.shape[0], lay_key)
    c = lay.c
    n = len(text)
    widths = [dw * 0.42 if ch == ':' else dw for ch in text]
    total = sum(widths) + (n - 1) * dw * 0.2
    x = (W - total) / 2
    for ch, wd in zip(text, widths):
        if ch == ':':
            c.drawCircle(x + wd / 2, y + dh * 0.32, dw * 0.08, fill(CYAN, level))
            c.drawCircle(x + wd / 2, y + dh * 0.68, dw * 0.08, fill(CYAN, level))
        else:
            seven(c, x, y, wd, dh, ch, level)
        x += wd + dw * 0.2
    add(img, lay)


# ---------------------------------------------------------------------------------------------- abacus
def bead_sprite(w=132, h=62, tint=CYAN):
    k = ('bead', w, h, tuple(np.round(tint, 3)))
    if k not in _c:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        u, v = (xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)
        d = u * u + v * v
        a = np.clip((1 - d) * 9, 0, 1)
        body = 0.10 + 0.42 * np.clip(1 - d, 0, 1) ** 0.6
        rim = np.exp(-((d - 0.82) / 0.13) ** 2) * 0.55
        hi = np.exp(-(((u + 0.38) / 0.22) ** 2 + ((v + 0.42) / 0.20) ** 2)) * 1.2
        lo = np.exp(-(((u - 0.3) / 0.4) ** 2 + ((v - 0.55) / 0.2) ** 2)) * 0.35
        rgb = (body + rim)[..., None] * tint + hi[..., None] * AMBER + lo[..., None] * AMBER * 0.8
        _c[k] = np.dstack([rgb * a[..., None], a * 0.82]).astype(np.float32)
    return _c[k]


class Abacus:
    """A suanpan: rods run vertically, two beads above the beam, five below. One bead is flicked on every
    sixteenth note; a flicked bead slides to the beam (or back) and flashes."""

    def __init__(self, rods=7, pitch=150, x0=90, beam_y=470, bead=(132, 62)):
        self.rods, self.pitch, self.x0, self.beam_y, self.bead = rods, pitch, x0, beam_y, bead
        rnd = random.Random(11)
        seq = []
        order = [3, 1, 4, 2, 5, 0, 6]
        for i in range(400):
            rod = order[i % 7]
            part = 'L' if (i // 7) % 3 != 2 else 'U'
            seq.append((rod, part))
        self.seq = seq

    def counts(self, k):
        """Bead counts pushed to the beam per rod after k flicks: (upper 0..2, lower 0..5)."""
        up = [0] * self.rods
        lo = [0] * self.rods
        last = None
        for i in range(k):
            rod, part = self.seq[i]
            if part == 'L':
                lo[rod] = (lo[rod] + 1) % 6
            else:
                up[rod] = (up[rod] + 1) % 3
            last = (rod, part)
        return up, lo, last

    def draw(self, img, k, frac, ox=0, oy=0, gain=1.0, lay_key=5):
        """k flicks done; frac 0..1 through the current sixteenth (for the slide and the flash)."""
        H = img.shape[0]
        lay = layer(W, H, lay_key)
        c = lay.c
        bw, bh = self.bead
        top, bot = self.beam_y - 250, self.beam_y + 470
        wood = np.array([0.30, 0.17, 0.09], np.float32)
        for r in range(self.rods):
            x = self.x0 + r * self.pitch + ox
            c.drawLine(x, top + oy, x, bot + oy, stroke(AMBER * 0.5, 5, 0.9 * gain))
        c.drawRect(skia.Rect.MakeXYWH(ox + self.x0 - 110, self.beam_y - 13 + oy, self.pitch * (self.rods - 1) + 220, 26), fill(wood * 1.3, gain))
        c.drawRect(skia.Rect.MakeXYWH(ox + self.x0 - 110, top - 34 + oy, self.pitch * (self.rods - 1) + 220, 30), fill(wood, gain))
        c.drawRect(skia.Rect.MakeXYWH(ox + self.x0 - 110, bot + 4 + oy, self.pitch * (self.rods - 1) + 220, 30), fill(wood, gain))
        add(img, lay)
        up0, lo0, _ = self.counts(max(0, k - 1))
        up1, lo1, last = self.counts(k)
        e = 1 - (1 - min(1.0, frac / 0.45)) ** 3
        sp = bead_sprite(bw, bh)
        gap = bh + 3
        for r in range(self.rods):
            x = self.x0 + r * self.pitch + ox - bw // 2
            u = up0[r] + (up1[r] - up0[r]) * e
            l = lo0[r] + (lo1[r] - lo0[r]) * e
            for j in range(2):        # upper beads: rest at the top, pushed down to the beam
                pushed = min(1.0, max(0.0, u - (1 - j)))
                y = (top + 6 + j * gap) + pushed * ((self.beam_y - 16 - (2 - j) * gap + 3) - (top + 6 + j * gap))
                fl = 1.0 + 1.6 * math.exp(-frac * 5) * (last == (r, 'U') and int(math.ceil(u)) == 2 - j)
                over(img, sp, int(x), int(y + oy), gain=gain * fl)
            for j in range(5):        # lower beads: rest at the bottom, pushed up to the beam
                pushed = min(1.0, max(0.0, l - j))
                rest = bot - (5 - j) * gap
                y = rest + pushed * ((self.beam_y + 16 + j * gap) - rest)
                fl = 1.0 + 1.6 * math.exp(-frac * 5) * (last == (r, 'L') and int(math.ceil(l)) == j + 1)
                over(img, sp, int(x), int(y + oy), gain=gain * fl)


# ---------------------------------------------------------------------------------------------- ID card
def _font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def idcard(name_alpha=1.0, glow=(0, 0), h=SEAM):
    """The work card lying on the desk. name_alpha: how dark the two written characters of the name still are.
    glow: extra warm light on each of the two characters (for the line that spells them out)."""
    k = ('card',)
    if k not in _c:
        cw, ch = 860, 540
        base = paper_tex(ch, cw, 3) * np.array([0.95, 0.93, 0.86], np.float32)
        im = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, cw, 104], fill=(150, 38, 28))
        d.text((cw // 2, 52), '工 作 证', font=_font('NotoSerifSC-Bold.ttf', 58), fill=(238, 220, 190), anchor='mm')
        d.rectangle([54, 150, 54 + 230, 150 + 300], outline=(90, 80, 70), width=3, fill=(196, 188, 170))
        d.ellipse([54 + 70, 190, 54 + 160, 280], fill=(120, 114, 104))
        d.pieslice([54 + 30, 290, 54 + 200, 520], 180, 360, fill=(120, 114, 104))
        f = _font('NotoSerifSC-Medium.ttf', 40)
        for i, lab in enumerate(['姓 名', '职 务', '编 号']):
            y = 190 + i * 104
            d.text((330, y), lab, font=f, fill=(70, 60, 55))
            d.line([450, y + 54, 800, y + 54], fill=(110, 95, 85), width=2)
        d.text((470, 190 + 104 - 2), '调 查 员', font=_font('NotoSerifSC-Medium.ttf', 42), fill=(60, 52, 48))
        d.text((470, 190 + 208 - 2), '0 3 9 2', font=_font('IBMPlexMono-Medium.ttf', 42), fill=(60, 52, 48))
        card = np.asarray(im).astype(np.float32) / 255.0
        _c[k] = card
    card = _c[('card',)].copy()
    lay = layer(860, 540, 6)
    for i, chh in enumerate('归余'):
        hz.draw(lay.c, chh, 480 + i * 150, 136, 128, seed=40 + i)
    a = lay.alpha()[..., None]
    wgt = np.zeros((540, 860, 1), np.float32)
    wgt[:, 470:630] = 1.0
    g2 = glow[0] * wgt + glow[1] * (1 - wgt)
    card = card * (1 - a * 0.9 * name_alpha) + np.array([0.06, 0.05, 0.10], np.float32) * a * 0.9 * name_alpha
    card = card + a * g2 * AMBER * 0.0
    # desk + lamp
    img = np.zeros((h, W, 3), np.float32)
    yy, xx = np.mgrid[0:h, 0:W].astype(np.float32)
    k2 = ('desk', h)
    if k2 not in _c:
        rng = np.random.RandomState(3)
        n = cv2.GaussianBlur(rng.normal(0, 1, (h, W)).astype(np.float32), (0, 0), sigmaX=40, sigmaY=1.5)
        wood = np.array([0.20, 0.12, 0.075], np.float32) * (1 + 0.35 * n[..., None])
        _c[k2] = wood * lamp_map(h, W, 520, 520, 520, 520, 0.03)
    img += _c[k2]
    M = cv2.getRotationMatrix2D((430, 270), 5.0, 1.0)
    M[0, 2] += (W - 860) / 2 + 10
    M[1, 2] += (h - 540) / 2 - 10
    ca = np.dstack([card, np.ones((540, 860, 1), np.float32)])
    wc = cv2.warpAffine(ca, M, (W, h), flags=cv2.INTER_LINEAR)
    sh = cv2.GaussianBlur(np.roll(np.roll(wc[..., 3], 14, 0), 10, 1), (0, 0), 12)
    img *= 1 - 0.6 * sh[..., None]
    L = lamp_map(h, W, 520, 520, 560, 560, 0.05)
    img = img * (1 - wc[..., 3:4]) + wc[..., :3] * wc[..., 3:4] * L * (AMBER * 1.1)
    if glow[0] > 0 or glow[1] > 0:
        ga = np.dstack([a * g2, np.zeros_like(a), np.zeros_like(a)])
        gw = cv2.warpAffine(ga[..., 0], M, (W, h), flags=cv2.INTER_LINEAR)
        img += cv2.GaussianBlur(gw, (0, 0), 6)[..., None] * AMBER * 0.9
    return img


# ---------------------------------------------------------------------------------------------- wall of tally marks
def chalk_noise(h, w, seed=1):
    k = ('chalk', h, w, seed)
    if k not in _c:
        rng = np.random.RandomState(seed)
        n = rng.uniform(0, 1, (h, w)).astype(np.float32)
        n2 = cv2.GaussianBlur(rng.normal(0, 1, (h // 3 + 1, w // 3 + 1)).astype(np.float32), (0, 0), 1.0)
        n2 = cv2.resize(n2, (w, h))
        _c[k] = np.clip(0.62 + 0.38 * n + 0.22 * n2, 0.25, 1.0)
    return _c[k]


def chalk_onto(img, lay, color=(0.93, 0.91, 0.86), gain=1.0, seed=1):
    """Lay a drawn layer onto a wall as chalk: grainy, slightly translucent."""
    a = lay.alpha()
    a = a * chalk_noise(a.shape[0], a.shape[1], seed) * gain
    a = a[..., None]
    img *= 1 - a * 0.9
    img += np.asarray(color, np.float32) * a * 0.9


def raised_hands():
    """Outline polylines of the row of raised hands (unit coordinates: x 0..1, y 0..1 of the source image)."""
    k = ('hands',)
    if k not in _c:
        im = cv2.imread(os.path.join(KF, 'S05.png'), cv2.IMREAD_GRAYSCALE)
        m = (im < 110).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        h, w = im.shape
        _c[k] = [cv2.approxPolyDP(cc, 1.5, True)[:, 0, :].astype(np.float32) / np.array([w, h], np.float32) for cc in cs if cv2.contourArea(cc) > 3000]
        _c[k].sort(key=lambda p: p[:, 0].mean())
    return _c[k]
