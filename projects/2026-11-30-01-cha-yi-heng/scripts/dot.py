"""Dot-matrix terminal text. Glyphs are the 16-px bitmaps of GNU Unifont; every lit pixel becomes one phosphor
dot. Returned as float masks so the caller can type, delete and dim text one cell at a time."""
import functools

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/opentype/unifont/unifont.otf'
_font = None


def _f():
    global _font
    if _font is None:
        _font = ImageFont.truetype(FONT, 16)
    return _font


def cells(s):
    """Width of s in half-width cells (CJK = 2)."""
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


@functools.lru_cache(maxsize=4096)
def bitmap(s):
    w = cells(s) * 8
    im = Image.new('1', (max(8, w), 16), 0)
    d = ImageDraw.Draw(im)
    x = 0
    for c in s:
        d.text((x, 0), c, font=_f(), fill=1)
        x += 16 if ord(c) > 0x2E7F else 8
    return np.array(im, np.float32)


@functools.lru_cache(maxsize=64)
def kernel(p, fill=0.72):
    """One dot of pitch p px: a soft-cornered square."""
    k = np.zeros((p, p), np.float32)
    n = max(1, int(round(p * fill)))
    o = (p - n) // 2
    k[o:o + n, o:o + n] = 1.0
    if n >= 4:
        for a, b in ((o, o), (o, o + n - 1), (o + n - 1, o), (o + n - 1, o + n - 1)):
            k[a, b] = 0.45
    return k


@functools.lru_cache(maxsize=2048)
def text(s, p=4, strike=False):
    """Float mask (16p high) of s at dot pitch p. strike adds a strike-through row."""
    b = bitmap(s).copy()
    if strike:
        b[8, :] = 1.0
    return np.kron(b, kernel(p))


def put(dst, mask, x, y, color, gain=1.0):
    """Add mask*color into dst (H x W x 3 float) at (x, y), clipped."""
    h, w = mask.shape
    H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x]
    dst[y0:y1, x0:x1] += m[..., None] * (np.asarray(color, np.float32) * gain)
