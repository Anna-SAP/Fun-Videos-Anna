#!/usr/bin/env python3
"""Compose the picture of the 天坑鹰猎 promo short, frame by frame.

  render.py SRC_RAW FONT_DIR OUT.mp4 [--scale 0.5] [--crf 18]
  render.py SRC_RAW FONT_DIR OUT_DIR --frames 1.0,2.5,...        # stills only

SRC_RAW is the source decoded to constant 25 fps raw RGB (720x406):
  ffmpeg -i source.mp4 -vf fps=25 -pix_fmt rgb24 -f rawvideo src_720x406_25.rgb

Canvas 1080x1920. The 16:9 source is shown as a 1080x720 window (3:2 crop, framed per shot), over a blurred
copy of itself; headline above, subtitles and the "archive card" below, stickers on the window.
The burned-in subtitles of the source are inpainted away and re-set larger under the window.
"""
import argparse
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import cv2
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

import edl
from edl import FPS, SRC_W, SRC_H, T, TE

W, H = 1080, 1920
WIN_Y, WIN_W, WIN_H = 540, 1080, 720
CROP_W = SRC_H * WIN_W / WIN_H            # 609 source pixels wide at zoom 1
SUB_Y = 1338
CARD_Y = 1474
HEAD_Y = (296, 422)
CHIP_Y = 178

YELLOW = (255, 221, 64, 255)
WHITE = (255, 255, 255, 255)
PINK = (255, 132, 176, 255)
RED = (232, 52, 42, 255)
GOLD = (255, 206, 92, 255)
INK = (18, 18, 22, 255)
SUB_COL = {'zhang': (255, 255, 255, 255), 'sijiuye': (255, 232, 160, 255)}

ap = argparse.ArgumentParser()
ap.add_argument('src')
ap.add_argument('fontdir')
ap.add_argument('out')
ap.add_argument('--scale', type=float, default=1.0)
ap.add_argument('--crf', type=int, default=18)
ap.add_argument('--frames', default='')
ap.add_argument('--jobs', type=int, default=4)
args = ap.parse_args()

M = np.memmap(args.src, dtype=np.uint8, mode='r').reshape(-1, SRC_H, SRC_W, 3)

# ---------------------------------------------------------------------------------------------------- fonts
FONT_FILES = {
    'kuaile': 'ZCOOLKuaiLe-Regular.ttf',
    'brush': 'MaShanZheng-Regular.ttf',
    'noto': 'NotoSansSC[wght].ttf',
}
_cmaps, _fonts = {}, {}


def cmap(key):
    base = key.rstrip('0123456789')
    if base not in _cmaps:
        _cmaps[base] = TTFont(os.path.join(args.fontdir, FONT_FILES[base])).getBestCmap()
    return _cmaps[base]


def font(key, size):
    k = (key, size)
    if k not in _fonts:
        base = key.rstrip('0123456789')
        f = ImageFont.truetype(os.path.join(args.fontdir, FONT_FILES[base]), size)
        if base == 'noto':
            f.set_variation_by_axes([int(key[4:] or 700)])
        _fonts[k] = f
    return _fonts[k]


def parse(text):
    """'把*鹰*当猫养' -> [(char, highlighted)]"""
    out, hl = [], False
    for ch in text:
        if ch == '*':
            hl = not hl
        else:
            out.append((ch, hl))
    return out


def render_text(text, key='kuaile', size=80, fill=WHITE, hl_fill=YELLOW, stroke=9, stroke_fill=INK,
                shadow=(4, 7), tracking=0, fb='noto900'):
    """Text with outline and drop shadow -> RGBA PIL image. Characters the font lacks fall back to Noto."""
    chars = parse(text)
    fm, ff = font(key, size), font(fb, size)
    cm = cmap(key)
    items, x = [], 0.0
    for ch, hl in chars:
        f = fm if (ord(ch) in cm or ch == ' ') else ff
        if f is ff and ord(ch) not in cmap(fb):
            print('WARNING: no glyph for', repr(ch), file=sys.stderr)
        items.append((ch, f, hl_fill if hl else fill, x))
        x += f.getlength(ch) + tracking
    asc, desc = fm.getmetrics()
    pad = stroke + max(shadow) + 8
    img = Image.new('RGBA', (int(x) + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = pad + asc
    if shadow != (0, 0):
        for ch, f, col, cx in items:
            d.text((pad + cx + shadow[0], base + shadow[1]), ch, font=f, fill=(0, 0, 0, 150), anchor='ls',
                   stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
    if stroke:
        for ch, f, col, cx in items:
            d.text((pad + cx, base), ch, font=f, fill=stroke_fill, anchor='ls', stroke_width=stroke,
                   stroke_fill=stroke_fill)
    for ch, f, col, cx in items:
        d.text((pad + cx, base), ch, font=f, fill=col, anchor='ls')
    return img


def premult(img, rot=0):
    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    a = np.asarray(img).astype(np.float32)
    a[..., :3] *= a[..., 3:4] / 255.0
    return a


def boxed(text, key, size, fill, box_fill, outline=None, outline_w=0, radius=24, padx=34, pady=18, inner=None,
          left_bar=None):
    """Text on a rounded box."""
    t = render_text(text, key, size, fill=fill, stroke=0, shadow=(0, 0))
    tw, th = t.size
    w, h = tw + 2 * padx + (left_bar[0] if left_bar else 0), th + 2 * pady - 16
    m = 14
    img = Image.new('RGBA', (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((m + 5, m + 8, m + w + 5, m + h + 8), radius, fill=(0, 0, 0, 110))
    d.rounded_rectangle((m, m, m + w, m + h), radius, fill=box_fill, outline=outline, width=outline_w)
    if inner:
        g = outline_w + 6
        d.rounded_rectangle((m + g, m + g, m + w - g, m + h - g), max(4, radius - g), outline=inner, width=3)
    if left_bar:
        d.rounded_rectangle((m, m, m + left_bar[0] + radius, m + h), radius, fill=left_bar[1])
        d.rectangle((m + left_bar[0], m, m + left_bar[0] + radius, m + h), fill=box_fill)
    img.alpha_composite(t, (m + padx + (left_bar[0] if left_bar else 0), m + (h - th) // 2))
    return img


def burst(text, size):
    t = render_text(text, 'kuaile', size, fill=RED, stroke=10, stroke_fill=WHITE, shadow=(0, 0))
    R = int(max(t.size) * 0.74)
    img = Image.new('RGBA', (2 * R + 40, 2 * R + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = R + 20
    rng = np.random.RandomState(7)
    pts = []
    n = 14
    for k in range(2 * n):
        r = R * (1.0 if k % 2 == 0 else 0.66) * (0.9 + 0.1 * rng.rand())
        ang = math.pi * k / n
        pts.append((c + r * math.cos(ang), c + r * 0.82 * math.sin(ang)))
    d.polygon([(x + 6, y + 9) for x, y in pts], fill=(0, 0, 0, 130))
    d.polygon(pts, fill=YELLOW, outline=INK)
    d.line(pts + [pts[0]], fill=INK, width=9, joint='curve')
    img.alpha_composite(t, (c - t.size[0] // 2, c - t.size[1] // 2 - 4))
    return img


def bubble(text, size):
    t = render_text(text, 'kuaile', size, fill=INK, stroke=0, shadow=(0, 0))
    tw, th = t.size
    w, h = tw + 50, th + 8
    img = Image.new('RGBA', (w + 40, h + 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(60, h + 10), (30, h + 66), (120, h + 10)], fill=WHITE, outline=INK)
    d.rounded_rectangle((14, 14, 14 + w, 14 + h), 38, fill=WHITE, outline=INK, width=7)
    d.polygon([(66, h + 8), (38, h + 56), (114, h + 8)], fill=WHITE)
    d.line([(60, h + 12), (30, h + 66), (120, h + 12)], fill=INK, width=7, joint='curve')
    img.alpha_composite(t, (14 + 25, 14 + 2))
    return img


def sticker_sprite(s):
    col = {'yellow': YELLOW, 'white': WHITE, 'pink': PINK, 'gold': GOLD}[s['color']]
    st = s['style']
    if st == 'pop':
        img = render_text(s['text'], 'kuaile', s['size'], fill=col, stroke=max(7, s['size'] // 9))
    elif st == 'burst':
        img = burst(s['text'], s['size'])
    elif st == 'tag':
        img = boxed(s['text'], 'noto800', s['size'], WHITE, (20, 20, 24, 235), left_bar=(16, YELLOW), radius=14)
    elif st == 'stamp':
        img = boxed(s['text'], 'noto900', s['size'], RED, (255, 250, 240, 248), outline=RED, outline_w=7,
                    inner=RED, radius=20, padx=40, pady=30)
    elif st == 'bubble':
        img = bubble(s['text'], s['size'])
    elif st == 'title':
        img = render_text(s['text'], 'brush', s['size'], fill=WHITE, stroke=10, shadow=(6, 10), tracking=24)
    else:
        raise ValueError(st)
    return premult(img, s['rot'])


# ---------------------------------------------------------------------------------------------------- sprites
def build_sprites():
    sp = {}
    sp['chip'] = premult(boxed('《天坑鹰猎》第9集 · 名场面', 'noto700', 38, (255, 255, 255, 235), (0, 0, 0, 120),
                               outline=(255, 221, 64, 170), outline_w=2, radius=36, padx=34, pady=22))
    for i, (t0, t1, l1, l2) in enumerate(edl.HEADLINES):
        sp['head', i, 0] = premult(render_text(l1, 'noto900', 104, stroke=9))
        sp['head', i, 1] = premult(render_text(l2, 'noto900', 104, stroke=9))
    for i, (t0, t1, txt, who) in enumerate(edl.SUBS_ABS):
        size = 62 if len(txt) <= 13 else 56
        sp['sub', i] = premult(render_text(txt, 'noto800', size, fill=SUB_COL[who], stroke=7, shadow=(0, 5)))
    for i, s in enumerate(edl.STICKERS):
        sp['st', i] = sticker_sprite(s)
    for i, (t0, breed, method) in enumerate(edl.CARD_STATES):
        sp['card', i] = premult(card_image(breed, method, gold=(breed != '？？？')))
    for i, (t0, txt, y, size, col) in enumerate(edl.REVEAL):
        if col == 'gold':
            img = render_text(txt, 'brush', size, fill=GOLD, stroke=12, shadow=(6, 10), tracking=30)
        else:
            img = render_text(txt, 'noto900', size, fill=WHITE, stroke=8)
        sp['rev', i] = premult(img)
    sp['rew'] = premult(render_text('◀◀ 倒带', 'noto900', 84, fill=WHITE, stroke=8))
    # end card
    sp['end_title'] = premult(render_text('天坑鹰猎', 'brush', 215, fill=WHITE, stroke=11, shadow=(8, 12), tracking=0))
    sp['end_l1'] = premult(render_text('一人一鹰的故事', 'noto800', 70, fill=WHITE, stroke=7))
    sp['end_l2'] = premult(render_text('才刚刚*开始*', 'noto800', 70, fill=WHITE, stroke=7))
    sp['end_cta'] = premult(boxed('▶  想看小白长大？去追剧', 'noto900', 54, INK, YELLOW, radius=52, padx=48, pady=30))
    sp['end_bgm'] = premult(render_text('BGM：Kevin MacLeod《Sneaky Snitch》《Fluffing a Duck》 CC BY 4.0', 'noto700', 28,
                                        fill=(255, 255, 255, 200), stroke=4, shadow=(0, 3)))
    sp['end_ep'] = premult(render_text('本片段出自 第 9 集', 'noto700', 40, fill=(255, 255, 255, 220), stroke=5,
                                       shadow=(0, 4)))
    return sp


def card_image(breed, method, gold=False):
    lab = render_text('养鹰档案', 'noto900', 40, fill=INK, stroke=0, shadow=(0, 0))
    a = render_text('品种：', 'noto700', 42, fill=(255, 255, 255, 215), stroke=0, shadow=(0, 0))
    b = render_text(breed, 'noto900', 46, fill=GOLD if gold else WHITE, stroke=0, shadow=(0, 0))
    c = render_text('养法：', 'noto700', 42, fill=(255, 255, 255, 215), stroke=0, shadow=(0, 0))
    e = render_text(method, 'noto900', 46, fill=YELLOW if method != '——' else (255, 255, 255, 150), stroke=0,
                    shadow=(0, 0))
    wtot, hh = 900, 92
    img = Image.new('RGBA', (wtot + 28, hh + 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((14, 14, 14 + wtot, 14 + hh), 46, fill=(0, 0, 0, 150),
                        outline=GOLD if gold else (255, 255, 255, 110), width=3)
    lw = lab.size[0] - 16
    d.rounded_rectangle((22, 22, 22 + lw + 36, 6 + hh), 38, fill=YELLOW)
    y = lambda im: 14 + (hh - im.size[1]) // 2 - 3
    img.alpha_composite(lab, (22 + 18 - 12, y(lab)))
    x = 22 + lw + 36 + 12
    for im in (a, b):
        img.alpha_composite(im, (x, y(im)))
        x += im.size[0] - 30
    x = 14 + wtot - 36 - (c.size[0] - 30) - (e.size[0] - 30) - 10
    x = max(x, 560)
    for im in (c, e):
        img.alpha_composite(im, (x, y(im)))
        x += im.size[0] - 30
    return img


def blit(canvas, spr, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01:
        return
    if abs(scale - 1.0) > 2e-3:
        w, h = max(2, int(round(spr.shape[1] * scale))), max(2, int(round(spr.shape[0] * scale)))
        spr = cv2.resize(spr, (w, h), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    h, w = spr.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    sx0, sy0 = max(0, -x0), max(0, -y0)
    x1, y1 = min(W, x0 + w), min(H, y0 + h)
    x0, y0 = max(0, x0), max(0, y0)
    if x1 <= x0 or y1 <= y0:
        return
    s = spr[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    a = s[..., 3:4] * (alpha / 255.0)
    canvas[y0:y1, x0:x1] = np.clip(roi * (1 - a) + s[..., :3] * alpha, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------------------------------- picture
_K9 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
_K7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
BAND = (332, 376)


def desub(f):
    """Inpaint the burned-in subtitle (white, centred, rows 343-364) if this frame has one."""
    band = f[BAND[0]:BAND[1]]
    g = cv2.cvtColor(band, cv2.COLOR_RGB2GRAY)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, _K9)
    sat = band.max(2).astype(np.int16) - band.min(2)
    strong = (th > 55) & (g > 185) & (sat < 45)
    strong[:9] = False
    strong[-9:] = False
    if strong.sum() < 30:
        return f
    cols = np.where(strong.any(0))[0]
    hw = min(SRC_W // 2 - cols.min(), cols.max() - SRC_W // 2) + 16
    if hw < 24:
        return f
    x0, x1 = max(0, SRC_W // 2 - hw), min(SRC_W, SRC_W // 2 + hw)
    mask = np.zeros(g.shape, np.uint8)
    mask[:, x0:x1] = (((th > 30) & (g > 118))[:, x0:x1]).astype(np.uint8) * 255
    mask[:5] = 0
    mask[-5:] = 0
    mask = cv2.dilate(mask, _K7)
    out = f.copy()
    out[BAND[0]:BAND[1]] = cv2.inpaint(band, mask, 4, cv2.INPAINT_TELEA)
    return out


_x = np.arange(256) / 255.0
LUT_BASE = np.clip(255 * (_x ** 0.9) * 1.03, 0, 255).astype(np.uint8)
LUT_COLD = np.clip(255 * (((_x ** 0.78) - 0.5) * 1.08 + 0.5), 0, 255).astype(np.uint8)


def grade(img, mode):
    if mode == 'cold':
        g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)[..., None]
        img = cv2.addWeighted(img, 0.5, np.repeat(g, 3, 2), 0.5, 0)
        img = cv2.LUT(img, LUT_COLD)
        return np.clip(img * np.array([0.9, 0.97, 1.06], np.float32), 0, 255).astype(np.uint8)
    img = cv2.LUT(img, LUT_BASE)
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    hsv[..., 1] = np.clip(hsv[..., 1].astype(np.float32) * 1.1, 0, 255).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)


def ease(p):
    return p * p * (3 - 2 * p)


def shake_at(t):
    dx = dy = 0.0
    for t0, dur, amp in edl.SHAKES:
        if t0 <= t < t0 + dur:
            k = 1 - (t - t0) / dur
            rng = np.random.RandomState(int(t * FPS) * 7 + 3)
            dx += (rng.rand() * 2 - 1) * amp * k
            dy += (rng.rand() * 2 - 1) * amp * k
    return dx, dy


def frame_window(frame, cx, cy, z, t):
    """Crop the 3:2 window out of a 720x406 frame at zoom z around (cx, cy) -> 1080x720."""
    w, h = CROP_W / z, SRC_H / z
    dx, dy = shake_at(t)
    s = WIN_W / w
    cx = min(max(cx, w / 2), SRC_W - w / 2) + dx / s
    cy = min(max(cy, h / 2), SRC_H - h / 2) + dy / s
    mat = np.float32([[s, 0, -(cx - w / 2) * s], [0, s, -(cy - h / 2) * s]])
    win = cv2.warpAffine(frame, mat, (WIN_W, WIN_H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
    blur = cv2.GaussianBlur(win, (0, 0), 1.4)
    return cv2.addWeighted(win, 1.45, blur, -0.45, 0)


def src_frame(c, k):
    st = c['a'] + k * c['speed'] / FPS
    x = st * FPS + 1e-4
    i = int(x)
    last = int(c['b'] * FPS - 1e-4)
    i = min(i, last)
    f = np.array(M[i])
    if c['speed'] < 1 and i + 1 <= last:                # blend neighbours when slowed down
        fr = x - i
        f = cv2.addWeighted(f, 1 - fr, np.array(M[i + 1]), fr, 0)
    return f


def rewind_window(c, k, t):
    p = k / max(1, c['n'] - 1)
    st = c['a'] + (c['b'] - c['a']) * (p ** 1.3)
    f = desub(np.array(M[int(st * FPS)]))
    f2 = desub(np.array(M[int(max(st - 0.6, 0) * FPS)]))
    f = cv2.addWeighted(f, 0.65, f2, 0.35, 0)
    win = frame_window(f, 360, 203, 1.04, t).astype(np.int16)
    rng = np.random.RandomState(k + 11)
    g = win.mean(2, keepdims=True)
    win = (win * 0.45 + g * 0.55)
    out = np.empty_like(win)
    out[..., 0] = np.roll(win[..., 0], 9, 1)
    out[..., 1] = win[..., 1]
    out[..., 2] = np.roll(win[..., 2], -9, 1)
    for _ in range(5):                                   # torn bands
        y = rng.randint(0, WIN_H - 60)
        hgt = rng.randint(12, 60)
        out[y:y + hgt] = np.roll(out[y:y + hgt], rng.randint(-90, 90), 1)
    for _ in range(7):                                   # noise lines
        y = rng.randint(0, WIN_H - 4)
        out[y:y + rng.randint(1, 4)] += rng.randint(60, 150)
    out[::3] *= 0.82
    return np.clip(out, 0, 255).astype(np.uint8)


_vy, _vx = np.mgrid[0:240, 0:135].astype(np.float32)
VIG = 1.0 - 0.45 * np.clip((((_vx - 67) / 95) ** 2 + ((_vy - 120) / 170) ** 2), 0, 1)[..., None]
SNOW = np.random.RandomState(5).rand(46, 6)


def background(win, dark=0.40):
    crop = win[:, (WIN_W - 405) // 2:(WIN_W + 405) // 2]
    small = cv2.resize(crop, (135, 240), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 9).astype(np.float32)
    small = small * dark * VIG + np.array([10, 12, 18], np.float32)
    return cv2.resize(np.clip(small, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)


def snow(canvas, t, skip_window=True):
    for x0, y0, v, r, ph, br in SNOW:
        y = (y0 * H + (60 + 110 * v) * t) % H
        x = (x0 * W + 26 * math.sin(t * (0.5 + v) + ph * 6.28)) % W
        if skip_window and WIN_Y - 8 < y < WIN_Y + WIN_H + 8:
            continue
        g = int(70 + 90 * br)
        cv2.circle(canvas, (int(x), int(y)), int(2 + 3.4 * r), (g, g, min(255, g + 12)), -1, cv2.LINE_AA)


def flash_at(t):
    a = 0.0
    for t0, amp in edl.FLASHES:
        if t0 <= t < t0 + 0.24:
            a = max(a, amp * math.exp(-(t - t0) / 0.07))
    return a


def anim_scale_alpha(s, t):
    u = t - s['t0']
    out = min(1.0, max(0.0, (s['t1'] - t) / 0.10))
    if s['anim'] == 'pop':
        p = min(1.0, u / 0.22)
        c1 = 2.2
        sc = 1 + (c1 + 1) * (p - 1) ** 3 + c1 * (p - 1) ** 2      # ease-out-back
        sc = 0.35 + 0.65 * sc
        al = min(1.0, u / 0.07)
    elif s['anim'] == 'slam':
        p = min(1.0, u / 0.13)
        sc = 2.4 - 1.4 * p * p
        if p >= 1:
            sc = 1.0 + 0.06 * math.exp(-(u - 0.13) / 0.08)
        al = min(1.0, u / 0.06)
    else:
        sc, al = 1.0, min(1.0, u / 0.18)
    sc *= 1 + 0.012 * math.sin(2 * math.pi * 1.3 * u)
    return sc, al * out


def overlays(canvas, t, sp):
    blit(canvas, sp['chip'], W / 2, CHIP_Y)
    for i, (t0, t1, l1, l2) in enumerate(edl.HEADLINES):
        if t0 <= t < t1:
            out = min(1.0, (t1 - t) / 0.12)
            for j in (0, 1):
                u = t - t0 - 0.09 * j + (1.0 if i == 0 else 0.0)     # the first headline is there on frame 0
                if u <= 0:
                    continue
                p = min(1.0, u / 0.26)
                e = 1 - (1 - p) ** 3
                blit(canvas, sp['head', i, j], W / 2, HEAD_Y[j] - 44 * (1 - e), alpha=min(1.0, u / 0.16) * out)
    for i, (t0, t1, txt, who) in enumerate(edl.SUBS_ABS):
        if t0 <= t < t1:
            u = t - t0
            blit(canvas, sp['sub', i], W / 2, SUB_Y + 10 * (1 - min(1.0, u / 0.1)), alpha=min(1.0, u / 0.08))
    if edl.CARD_STATES[0][0] <= t < edl.CARD_END:
        idx = max(i for i, st in enumerate(edl.CARD_STATES) if st[0] <= t)
        u = t - edl.CARD_STATES[idx][0]
        sc = 1 + 0.16 * math.exp(-u / 0.09) * math.cos(u * 22)
        blit(canvas, sp['card', idx], W / 2, CARD_Y, scale=sc, alpha=min(1.0, u / 0.1) if idx == 0 else 1.0)
    for i, s in enumerate(edl.STICKERS):
        if s['t0'] <= t < s['t1']:
            sc, al = anim_scale_alpha(s, t)
            x, y = s['x'], WIN_Y + s['y']
            if s.get('shake'):
                rng = np.random.RandomState(int(t * FPS) + i * 31)
                x += (rng.rand() * 2 - 1) * s['shake']
                y += (rng.rand() * 2 - 1) * s['shake']
            blit(canvas, sp['st', i], x, y, scale=sc, alpha=al)
    for i, (t0, txt, y, size, col) in enumerate(edl.REVEAL):
        if t0 <= t < T('F4'):
            u = t - t0
            if col == 'gold':
                p = min(1.0, u / 0.14)
                sc = 2.6 - 1.6 * p * p if p < 1 else 1.0 + 0.07 * math.exp(-(u - 0.14) / 0.1)
            else:
                sc = 1.0
            blit(canvas, sp['rev', i], W / 2, WIN_Y + y + (0 if col == 'gold' else 16 * (1 - min(1.0, u / 0.15))),
                 scale=sc, alpha=min(1.0, u / 0.1))


SPARK = np.random.RandomState(9).rand(70, 5)


def sparkles(canvas, u):
    """Gold dust drifting up after the reveal word lands (u = seconds since)."""
    if u < 0:
        return
    for x0, y0, v, r, ph in SPARK:
        life = (u * (0.5 + 0.6 * v) + ph) % 1.0
        x = x0 * W + 30 * math.sin(u * 2 + ph * 9)
        y = WIN_Y + WIN_H - 40 - (y0 * 0.3 + life) * (WIN_H * 0.9)
        if not (WIN_Y < y < WIN_Y + WIN_H):
            continue
        a = math.sin(life * math.pi) * min(1.0, u / 0.3)
        rad = 1 + 3 * r
        col = (int(255 * a), int(215 * a), int(110 * a))
        cv2.circle(canvas, (int(x), int(y)), int(rad), col, -1, cv2.LINE_AA)


def endcard(c, k, t, sp):
    u = k / FPS
    f = np.array(M[int(c['a'] * FPS)])
    z = 1.0 + 0.05 * u / c['dur']
    cw, ch = SRC_H * 9 / 16 / z, SRC_H / z
    s = H / ch
    mat = np.float32([[s, 0, -(SRC_W / 2 - cw / 2) * s], [0, s, -(SRC_H / 2 - ch / 2) * s]])
    bg = cv2.warpAffine(f, mat, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    bg = cv2.GaussianBlur(bg, (0, 0), 5).astype(np.float32)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    shade = 0.62 - 0.22 * np.abs(yy - 0.42) * 2
    canvas = np.clip(bg * shade * np.array([0.88, 0.96, 1.08], np.float32), 0, 255).astype(np.uint8)
    snow(canvas, t, skip_window=False)
    fi = min(1.0, u / 0.2)
    blit(canvas, sp['end_ep'], W / 2, 520, alpha=min(1.0, max(0.0, (u - 0.5) / 0.3)))
    p = min(1.0, u / 0.16)
    sc = 2.2 - 1.2 * p * p if p < 1 else 1.0 + 0.05 * math.exp(-(u - 0.16) / 0.1)
    blit(canvas, sp['end_title'], W / 2, 720, scale=sc, alpha=fi)
    for j, key in enumerate(('end_l1', 'end_l2')):
        uu = u - 0.55 - 0.18 * j
        if uu > 0:
            blit(canvas, sp[key], W / 2, 930 + 96 * j + 20 * (1 - min(1.0, uu / 0.2)), alpha=min(1.0, uu / 0.2))
    blit(canvas, sp['end_bgm'], W / 2, 1400, alpha=0.9 * min(1.0, max(0.0, (u - 0.9) / 0.3)))
    uu = u - 1.46
    if uu > 0:
        pp = min(1.0, uu / 0.2)
        sc = 0.4 + 0.6 * (1 + 3.2 * (pp - 1) ** 3 + 2.2 * (pp - 1) ** 2)
        sc *= 1 + 0.02 * math.sin(2 * math.pi * 2.05 * uu)
        blit(canvas, sp['end_cta'], W / 2, 1230, scale=sc, alpha=min(1.0, uu / 0.08))
    if u < 0.3:                                           # come in from white
        a = 0.8 * math.exp(-u / 0.08)
        canvas = cv2.addWeighted(canvas, 1 - a, np.full_like(canvas, 255), a, 0)
    tail = c['dur'] - u
    if tail < 0.4:
        canvas = (canvas * max(0.0, tail / 0.4)).astype(np.uint8)
    return canvas


SP = None


def render_frame(i):
    global SP
    if SP is None:
        SP = build_sprites()
    t = i / FPS
    c = next(c for c in edl.CLIPS if c['f0'] <= i < c['f0'] + c['n'])
    k = i - c['f0']
    p = k / max(1, c['n'] - 1)
    if c['kind'] == 'endcard':
        return endcard(c, k, t, SP)
    if c['kind'] == 'rewind':
        win = rewind_window(c, k, t)
    elif c['kind'] == 'freeze':
        f = desub(np.array(M[int(c['a'] * FPS)]))
        z = c['z0'] + (c['z1'] - c['z0']) * (1 - (1 - p) ** 2)
        win = grade(frame_window(f, c['cx'], c['cy'], z, t), None)
        win = (win * 0.88).astype(np.uint8)
    else:
        f = src_frame(c, k)
        if c['desub']:
            f = desub(f)
        z = c['z0'] + (c['z1'] - c['z0']) * p
        win = grade(frame_window(f, c['cx'], c['cy'], z, t), c['grade'])
    a = flash_at(t)
    if a > 0.01:
        win = cv2.addWeighted(win, 1 - a, np.full_like(win, 255), a, 0)
    canvas = background(win)
    snow(canvas, t)
    canvas[WIN_Y:WIN_Y + WIN_H] = win
    canvas[WIN_Y - 4:WIN_Y] = (245, 245, 245)
    canvas[WIN_Y + WIN_H:WIN_Y + WIN_H + 4] = (245, 245, 245)
    if c['kind'] == 'freeze':
        sparkles(canvas, t - edl.REVEAL[-1][0])
    if c['kind'] == 'rewind' and (k // 5) % 2 == 0:
        blit(canvas, SP['rew'], 230, WIN_Y + 90)
    overlays(canvas, t, SP)
    return canvas


def job(i):
    f = render_frame(i)
    if args.scale != 1.0:
        f = cv2.resize(f, (int(W * args.scale) // 2 * 2, int(H * args.scale) // 2 * 2), interpolation=cv2.INTER_AREA)
    return f.tobytes()


if __name__ == '__main__':
    if args.frames:
        os.makedirs(args.out, exist_ok=True)
        for ts in args.frames.split(','):
            i = min(edl.TOTAL_FRAMES - 1, int(round(float(ts) * FPS)))
            Image.fromarray(render_frame(i)).save(os.path.join(args.out, 'f_%06.2f.jpg' % (i / FPS)), quality=90)
        sys.exit(0)
    ow, oh = int(W * args.scale) // 2 * 2, int(H * args.scale) // 2 * 2
    enc = subprocess.Popen(
        ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{ow}x{oh}', '-r', str(FPS),
         '-i', '-', '-c:v', 'libx264', '-preset', 'slow' if args.scale == 1.0 else 'veryfast', '-crf', str(args.crf),
         '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
         '-color_trc', 'bt709', '-movflags', '+faststart', args.out], stdin=subprocess.PIPE)
    with Pool(args.jobs) as pool:
        for n, b in enumerate(pool.imap(job, range(edl.TOTAL_FRAMES), chunksize=8)):
            enc.stdin.write(b)
            if n % 250 == 0:
                print('frame', n, '/', edl.TOTAL_FRAMES, flush=True)
    enc.stdin.close()
    sys.exit(enc.wait())
