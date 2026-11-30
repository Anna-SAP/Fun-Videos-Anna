"""Handwriting from stroke data (hanzi-writer-data, Arphic PL KaitiM outlines + medians, one JSON per character).

A character is written stroke by stroke in the real stroke order: each stroke's outline is revealed along its
median by a wide round brush, so the pen can be anywhere along any stroke at any time. The same data drawn as
bare medians gives the chalk / pencil / crayon hands.
"""
import json
import math
import os
import random

import numpy as np
import skia

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'work', 'hz', 'data')
_cache = {}


def svg_path(d):
    """Minimal SVG path reader: absolute M L Q C Z, which is all the stroke data uses."""
    p = skia.Path()
    tok = d.replace(',', ' ').split()
    i, cmd = 0, None
    need = {'M': 2, 'L': 2, 'Q': 4, 'C': 6, 'Z': 0}
    while i < len(tok):
        if tok[i] in need:
            cmd = tok[i]
            i += 1
            if cmd == 'Z':
                p.close()
            continue
        n = need[cmd]
        v = [float(x) for x in tok[i:i + n]]
        i += n
        if cmd == 'M':
            p.moveTo(*v)
            cmd = 'L'
        elif cmd == 'L':
            p.lineTo(*v)
        elif cmd == 'Q':
            p.quadTo(*v)
        elif cmd == 'C':
            p.cubicTo(*v)
    return p


class Glyph:
    def __init__(self, ch):
        d = json.load(open(os.path.join(DATA, ch + '.json'), encoding='utf-8'))
        m = skia.Matrix()
        m.setAll(1 / 1024, 0, 0, 0, -1 / 1024, 900 / 1024, 0, 0, 1)
        self.paths = []
        for s in d['strokes']:
            p = svg_path(s)
            p.transform(m)
            self.paths.append(p)
        self.med = [np.array([[x / 1024, (900 - y) / 1024] for x, y in md], np.float32) for md in d['medians']]
        self.cum = []
        for md in self.med:
            seg = np.hypot(*(md[1:] - md[:-1]).T)
            self.cum.append(np.concatenate([[0], np.cumsum(seg)]))
        self.len = [c[-1] for c in self.cum]
        self.n = len(self.paths)
        # share of the writing time each stroke takes (length plus a constant for the pen lift)
        w = np.array([l + 0.22 for l in self.len])
        self.t1 = np.cumsum(w) / w.sum()
        self.t0 = np.concatenate([[0], self.t1[:-1]])

    def point(self, k, p):
        """Point at fraction p along the median of stroke k (unit box)."""
        c, md = self.cum[k], self.med[k]
        d = p * c[-1]
        i = min(len(c) - 2, int(np.searchsorted(c, d, 'right')) - 1)
        i = max(0, i)
        f = (d - c[i]) / max(1e-6, c[i + 1] - c[i])
        return md[i] + (md[i + 1] - md[i]) * f

    def partial(self, k, p):
        """Median polyline of stroke k up to fraction p, with the start pulled back a little."""
        c, md = self.cum[k], self.med[k]
        d = p * c[-1]
        i = max(0, min(len(c) - 2, int(np.searchsorted(c, d, 'right')) - 1))
        pts = [md[j] for j in range(i + 1)] + [self.point(k, p)]
        if len(md) > 1:
            v = md[0] - md[1]
            v = v / (np.hypot(*v) + 1e-6)
            pts[0] = md[0] + v * 0.06
        return pts

    def state(self, u):
        """u in [0,1] over the whole character -> (stroke index, fraction along it, pen is down)."""
        if u >= 1:
            return self.n, 0.0, False
        if u <= 0:
            return 0, 0.0, False
        k = int(np.searchsorted(self.t1, u, 'right'))
        k = min(k, self.n - 1)
        f = (u - self.t0[k]) / (self.t1[k] - self.t0[k])
        lift = 0.22 / (self.len[k] + 0.22) * 0.8          # the first part of each slot is the pen travelling
        if f < lift:
            return k, 0.0, False
        return k, (f - lift) / (1 - lift), True


def glyph(ch):
    if ch not in _cache:
        _cache[ch] = Glyph(ch)
    return _cache[ch]


def jitter(seed, amt=1.0):
    r = random.Random(seed)
    return (r.uniform(-2.6, 2.6) * amt, 1 + r.uniform(-0.05, 0.05) * amt, r.uniform(-0.035, 0.035) * amt, r.uniform(-0.03, 0.03) * amt)


def _poly(pts):
    p = skia.Path()
    p.moveTo(float(pts[0][0]), float(pts[0][1]))
    for q in pts[1:]:
        p.lineTo(float(q[0]), float(q[1]))
    return p


def place(canvas, x, y, size, seed, amt=1.0):
    """Set the canvas so the unit box maps to the cell at (x, y) of side `size`, with this character's wobble."""
    rot, sc, dx, dy = jitter(seed, amt)
    canvas.translate(x + size * (0.5 + dx), y + size * (0.5 + dy))
    canvas.rotate(rot)
    canvas.scale(size * sc, size * sc)
    canvas.translate(-0.5, -0.47)
    return rot, sc, dx, dy


def tip_xy(ch, x, y, size, seed, u, amt=1.0):
    """Screen position of the pen for character progress u (also between strokes: glides to the next start)."""
    g = glyph(ch)
    k, f, down = g.state(u)
    if k >= g.n:
        pt = g.point(g.n - 1, 1.0)
    elif down:
        pt = g.point(k, f)
    else:
        # travelling: from the end of the previous stroke to the start of this one
        a = g.point(k - 1, 1.0) if k > 0 else g.point(0, 0.0) + np.array([0.0, 0.0])
        b = g.point(k, 0.0)
        span = (g.t1[k] - g.t0[k]) * 0.22 / (g.len[k] + 0.22) * 0.8
        q = (u - g.t0[k]) / max(1e-6, span)
        q = min(1.0, max(0.0, q))
        q = q * q * (3 - 2 * q)
        pt = a + (b - a) * q
    rot, sc, dx, dy = jitter(seed, amt)
    px, py = (pt[0] - 0.5) * size * sc, (pt[1] - 0.47) * size * sc
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return x + size * (0.5 + dx) + px * c - py * s, y + size * (0.5 + dy) + px * s + py * c, down


def draw(canvas, ch, x, y, size, u=1.0, seed=0, style='ink', paint=None, weight=1.0, amt=1.0, upto=None, hold=None):
    """Draw character ch in the cell (x, y, size) written up to progress u (0..1).

    style 'ink': filled brush outlines.  'line': bare medians of width weight*0.055 (chalk, pencil, crayon).
    upto: draw only the first `upto` strokes fully (ignores u).
    hold: (k, f) forces stroke k to fraction f with all earlier strokes complete (the two slowest strokes).
    """
    g = glyph(ch)
    if paint is None:
        paint = skia.Paint(AntiAlias=True, Color=skia.ColorWHITE)
    if hold is not None:
        k, f, down = hold[0], hold[1], True
    elif upto is not None:
        k, f, down = upto, 0.0, False
    else:
        k, f, down = g.state(u)
    canvas.save()
    place(canvas, x, y, size, seed, amt)
    if style == 'ink':
        paint.setStyle(skia.Paint.kFill_Style)
        for i in range(min(k, g.n)):
            canvas.drawPath(g.paths[i], paint)
        if k < g.n and down and f > 0:
            sp = skia.Paint(Style=skia.Paint.kStroke_Style, StrokeWidth=0.30, StrokeCap=skia.Paint.kRound_Cap,
                            StrokeJoin=skia.Paint.kRound_Join)
            clip = skia.Path()
            sp.getFillPath(_poly(g.partial(k, f)), clip)
            canvas.save()
            canvas.clipPath(clip, skia.ClipOp.kIntersect, True)
            canvas.drawPath(g.paths[k], paint)
            canvas.restore()
    else:
        paint.setStyle(skia.Paint.kStroke_Style)
        paint.setStrokeWidth(0.055 * weight)
        paint.setStrokeCap(skia.Paint.kRound_Cap)
        paint.setStrokeJoin(skia.Paint.kRound_Join)
        for i in range(min(k, g.n)):
            canvas.drawPath(_poly(list(g.med[i])), paint)
        if k < g.n and down and f > 0:
            pts = g.partial(k, f)
            pts[0] = g.med[k][0]
            canvas.drawPath(_poly(pts), paint)
    canvas.restore()


class Layer:
    """A Skia raster surface that hands back float arrays."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.surface = skia.Surface(w, h)
        self.c = self.surface.getCanvas()
        self.c.clear(skia.ColorTRANSPARENT)

    def clear(self):
        self.c.clear(skia.ColorTRANSPARENT)

    def rgba(self):
        a = self.surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
        return a.astype(np.float32) / 255.0

    def alpha(self):
        return self.rgba()[..., 3]
