"""The film: which picture every frame gets. Every hard cut is a beat of the measured grid (grid.B).

frame(f) -> uint8 RGB 1920 x 1080 x 3 for frame number f (time f / 30).
"""
import math
import os
import random
import sys

import cv2
import numpy as np
import skia

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dot
import hz
import layout
import look
import world as wd
from grid import B, BEAT, FPS, T1, beats, drums_on, frost as frost_at, kick_phase, pulse8, ramp, smooth, tick_on
from look import AMBER, CYAN, INK, RED
from page import Page, W, hand_sprite, lamp_map, over, paper_tex
from world import SEAM, add, col, fill, layer, stroke, tput, cursor

H = 1920
T, ITEMS, VIEWS = layout.build()
VIEW = {v['keys'][0]: (v['c0'], v['n']) for v in VIEWS}
PAGE = Page(SEAM, H)
INKM = 0.08           # glyph margin inside a cell
ON = lambda k: T[k]['on']


def zeros(h=H):
    return np.zeros((h, W, 3), np.float32)


# ------------------------------------------------------------------------------------------ handwriting on the page
def item_state(it, t):
    """-> None (not started) or dict(u=..) / dict(hold=(k, f)) and tip progress for the hand."""
    if t < it['a']:
        return None
    g = hz.glyph(it['ch'])
    if it['last'] and it['hold'] and it['key'] in ('P3', 'G5'):
        # the slowest stroke: everything but the last stroke is done when the syllable opens, the last stroke
        # is drawn through the whole held note
        t1, he = it['t1'], it['hold']
        if t < t1:
            return {'u': min(0.999, (t - it['a']) / max(0.05, t1 - it['a'])) * g.t0[g.n - 1] * 0.999}
        return {'hold': (g.n - 1, min(1.0, (t - t1) / (he - t1)))}
    return {'u': min(1.0, (t - it['a']) / (it['b'] - it['a']))}


def view_items(c0, n, t_from=None):
    s0 = max(0, 5 - n)
    out = []
    for it in ITEMS:
        slot = s0 + it['col'] - c0
        if 0 <= slot <= 6:
            out.append((slot, it))
    return out


def page_marks(page, t, c0, n):
    marks, active = [], None
    vis = view_items(c0, n)
    for slot, it in vis:
        st = item_state(it, t)
        if st is None:
            continue
        x, y = page.cell_xy(slot, it['row'])
        m = {'ch': it['ch'], 'x': x + page.cell * INKM, 'y': y + page.cell * INKM, 'size': page.cell * (1 - 2 * INKM), 'seed': it['col'] * 7 + it['row']}
        m.update(st)
        marks.append(m)
    return marks, vis


def hand_pos(page, t, vis):
    """Where the brush tip is: on the stroke being written, or gliding to the next character."""
    if not vis:
        return None
    its = [(s, it) for s, it in vis]
    cur = None
    for j, (s, it) in enumerate(its):
        if it['a'] <= t:
            cur = j

    def tip(j, u=None, hold=None):
        s, it = its[j]
        x, y = page.cell_xy(s, it['row'])
        x, y, sz = x + page.cell * INKM, y + page.cell * INKM, page.cell * (1 - 2 * INKM)
        seed = it['col'] * 7 + it['row']
        if hold is not None:
            g = hz.glyph(it['ch'])
            return hz.tip_xy(it['ch'], x, y, sz, seed, (g.t0[hold[0]] + (g.t1[hold[0]] - g.t0[hold[0]]) * (0.2 + 0.8 * hold[1])) * 0.9999)
        return hz.tip_xy(it['ch'], x, y, sz, seed, u)
    if cur is None:
        x, y, _ = tip(0, 0.0)
        return x - 8, y + 4, False
    s, it = its[cur]
    st = item_state(it, t)
    end = it['hold'] if (it['last'] and it['hold'] and it['key'] in ('P3', 'G5')) else it['b']
    if t <= end:
        if 'hold' in st:
            x, y, d = tip(cur, hold=st['hold'])
            return x, y, True
        return tip(cur, st['u'])
    x0, y0, _ = tip(cur, 1.0)
    if cur + 1 < len(its):
        nxt = its[cur + 1][1]
        x1, y1, _ = tip(cur + 1, 0.0)
        q = smooth((t - end) / max(0.08, min(nxt['a'] - end, 0.5))) if nxt['a'] - end < 2.5 else smooth((t - (nxt['a'] - 0.5)) / 0.5)
        return x0 + (x1 - x0) * q, y0 + (y1 - y0) * q, False
    return x0 + 6, y0 + 4, False


def draw_hand(frame, tipx, tipy, down, yoff=SEAM, name='H1', scale=0.62, flip=True, rot=0.0, gain=1.0, t=0.0):
    spr, tip, sh = hand_sprite(name, scale, flip, rot)
    lift = 0 if down else 9
    wob = math.sin(t * 2.1) * 1.5
    x = int(round(tipx - tip[0] + wob * (not down)))
    y = int(round(tipy + yoff - tip[1] - lift))
    L = 0.45 + 0.75 * math.exp(-(((tipx - 600) / 700) ** 2 + ((tipy - 420) / 700) ** 2))
    over(frame, spr, x, y, gain=gain * L, shadow=sh, sdx=-(14 + lift), sdy=18 + lift, sden=0.45, tint=np.array([1.0, 0.9, 0.76], np.float32))


def std(t, top, view, light=1.0, rules=1.0, moving=True, hand=True, seam_fade=True, extra=None, hand_kw=None):
    """The standing layout: picture above the seam, her page below it."""
    fr = zeros()
    if seam_fade:
        k = np.clip((SEAM - np.arange(SEAM, dtype=np.float32)) / 80.0, 0, 1)[:, None, None]
        top = top * (0.06 + 0.94 * k)
    fr[:SEAM] = top
    c0, n = view
    pg = PAGE.base(t, light=light, rules=rules, moving=moving, fade_top=seam_fade)
    marks, vis = page_marks(PAGE, t, c0, n)
    if extra:
        marks += extra
    PAGE.ink(pg, marks, t, light=light)
    fr[SEAM:] = pg
    if hand:
        hp = hand_pos(PAGE, t, [v for v in vis])
        if hp:
            draw_hand(fr, hp[0], hp[1], hp[2], t=t, gain=light, **(hand_kw or {}))
    return fr


def margin_tally(t):
    """The strokes she draws in the margin, one for each of the first two choruses."""
    marks = []
    x, y = PAGE.cell_xy(6, 0)
    t_a, t_b = ON('C1h')[0], ON('E1h')[0]
    if t >= t_a:
        g = hz.glyph('正')
        if t < t_b:
            marks.append({'ch': '正', 'x': x + 14, 'y': y + 14, 'size': 122, 'seed': 991, 'hold': (0, min(1.0, (t - t_a) / 0.9))})
        else:
            marks.append({'ch': '正', 'x': x + 14, 'y': y + 14, 'size': 122, 'seed': 991, 'hold': (1, min(1.0, (t - t_b) / 0.9))})
    return marks


# ------------------------------------------------------------------------------------------ segments
ABACUS = wd.Abacus(rods=7, pitch=150, x0=90, beam_y=760)
ABACUS2 = wd.Abacus(rods=7, pitch=150, x0=90, beam_y=430)


def seg_abacus(t, f):
    fr = zeros()
    b16 = (t - T1) / (BEAT / 4)
    k = int(math.floor(b16)) + 1 if t >= T1 else 0
    frac = b16 - math.floor(b16) if t >= T1 else 1.0
    op = ramp(t, 0.1, 5.0)
    ABACUS.draw(fr, k, frac, gain=0.03 + 0.97 * op ** 1.6)
    z = 1.62                                  # a close-up: five rods fill the frame
    M = np.float32([[z, 0, W / 2 - z * 540], [0, z, H * 0.50 - z * 800]])
    fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR)
    sig = 34.0 * (1 - ramp(t, 0.0, 4.9)) ** 1.5
    if sig > 0.4:
        fr = cv2.GaussianBlur(fr, (0, 0), sig)
    return fr, dict(glow=0.2 + 1.0 * op, frost=0.0)


def term_intro(t):
    img = wd.term_bg()
    if t < 7.78:
        # the title: the tally character with four strokes, its bottom stroke missing
        m = wd.zheng4(36)
        fl = 1.0 + 1.2 * math.exp(-(t - B(3)) * 6)
        dot.put(img, m, (W - m.shape[1]) // 2, 150, CYAN, 0.95 * fl)
        s = '差一横'
        mm = dot.text(s, 6)
        x = (W - mm.shape[1]) // 2 - 24
        dot.put(img, mm, x, 820, CYAN, 0.8)
        cursor(img, 0, 0, tick_on(t), p=6, x=x + mm.shape[1] + 12, y=820)
        return img
    a, b = ON('I1'), ON('I2')
    lab = ''.join(c for c, tt in zip('一年', a[0:2]) if t >= tt)
    if lab:
        tput(img, 0, 0, lab, 0.8, p=6, x=60, y=150)
    s = ''
    for ch, tt in (('3', a[2]), ('6', a[4]), ('5', a[6]), ('.', a[8]), ('2', a[9]), ('4', a[10]), ('2', a[11]), ('2', a[12])):
        if t >= tt:
            s += ch
    P12 = 12
    if s:
        dot.put(img, dot.text(s, P12), 60, 330, CYAN, 1.0)
    cx = 60 + dot.cells(s) * 8 * P12
    if t >= a[7]:
        dot.put(img, dot.text('天', 6), 60 + 8 * 8 * P12 + 24, 330 + 96, CYAN, 0.8)
    sub = 4 if t >= B(11) else 2
    if t < b[0]:
        cursor(img, 0, 0, tick_on(t, sub), p=P12, x=cx + 8, y=330)
    # four small lights, one for each year's leftover, gathered into one day
    if t >= b[0]:
        q = ramp(t, b[4], b[7])
        for i in range(4):
            if t < b[i]:
                continue
            x0 = 170 + i * 200
            x = x0 + (480 - x0) * q
            y = 700
            if t < b[7]:
                pop = 1.0 + 1.5 * math.exp(-(t - b[i]) * 7)
                img[y:y + 44, int(x):int(x) + 44] += CYAN * 0.9 * pop
                if q < 0.05:
                    dot.put(img, dot.text('.2422', 3), x0 - 38, y + 70, CYAN, 0.55)
        if t >= b[7]:
            pop = 1.0 + 1.5 * math.exp(-(t - b[7]) * 6)
            dot.put(img, dot.text('+1', P12), 60, 640, CYAN, 1.0 * pop)
            if t >= b[8]:
                dot.put(img, dot.text('天', 6), 60 + 2 * 8 * P12 + 24, 640 + 96, CYAN, 0.8)
            cursor(img, 0, 0, tick_on(t, sub), p=P12, x=60 + 2 * 8 * P12 + (140 if t >= b[8] else 8), y=640)
    return img


def seg_intro(t, f):
    top = term_intro(t)
    fr = std(t, top, (0, 6), light=0.62, rules=0.4, moving=False)
    return fr, dict(glow=0.75)


def rules_flash(t):
    return 1.0 + 0.9 * math.exp(-(t - B(12)) * 5) if t >= B(12) else 0.4


def kf_top(name, t, gain=1.0):
    img = wd.keyframe(name).copy() * gain
    return img


def seg_a1(t, f):
    top = kf_top('K01', t)
    # the CRT in the still breathes with the tick
    top[560:760, 80:300] *= 1.0 + 0.10 * pulse8(t, 4.0)
    return std(t, top, VIEW['A1'], rules=rules_flash(t)), dict(glow=0.8)


def seg_a2(t, f):
    """The terminal builds the leap character out of dots; the camera pushes into it and its gate becomes the door."""
    a = ON('A2')
    img = wd.term_bg()
    p = 44
    b = dot.bitmap('闰')
    built = ramp(t, a[0], a[5]) * 16.0
    m = b.copy()
    rows_on = int(built)
    m[rows_on:, :] = 0
    if rows_on < 16:
        m[rows_on, :] = b[rows_on, :] * (built - rows_on)
    z = ramp(t, a[6], a[11] + 1.2)
    sc = 1.0 + 1.9 * z
    big = np.kron(m, dot.kernel(p))
    gx, gy = (W - 16 * p) / 2, 200
    # zoom about the middle of the gate (where the king stands)
    cxp, cyp = W / 2, gy + 16 * p * 0.56
    M = np.float32([[sc, 0, cxp - sc * (cxp - gx)], [0, sc, cyp - sc * (cyp - gy)]])
    g = cv2.warpAffine(big, M, (W, SEAM), flags=cv2.INTER_LINEAR)
    fade = 1 - ramp(t, a[8], a[11] + 0.9)
    img += g[..., None] * CYAN * (0.25 + 0.75 * fade)
    wv = ramp(t, a[7], a[11] + 0.6)
    if wv > 0:
        gw = zeros(SEAM)
        yh = int(cyp + 150 * sc * 0.55)
        yh = min(820, yh)
        dw, dh = 16 * p * 0.72 * sc * 0.58, 16 * p * 0.80 * sc * 0.58
        wd.gridworld(gw, t, yh, gain=0.9, door=(W / 2, dw, dh), glow=0.25 + 0.4 * wv)
        # a very small figure in the middle of the gate
        wd.draw_man(gw, 'S02', W / 2, yh, dh * 0.30, wire=0.0, dark=1.0)
        img += gw * wv
    return std(t, img, VIEW['A2']), dict(glow=0.9)


def seg_a3(t, f):
    """Struck-out rows and torn calendar leaves slide along the ruled floor and in behind the door."""
    img = zeros(SEAM)
    yh = 430
    wd.gridworld(img, t, yh, door=(W / 2, 130, 230), glow=0.55)
    t0 = B(15, 4)
    rnd = random.Random(3)
    for i in range(14):
        st = t0 + 0.15 + i * 0.33
        if t < st:
            continue
        r = ((t - st) * 3.4) ** 1.25
        lane = rnd.choice([-420, -260, -120, 60, 200, 380, -340, 300])
        x, y, s = wd.floor_xy(r, W / 2 + lane, yh)
        if s < 0.09:
            continue
        if i % 2 == 0:
            m = dot.text('%03d ▒▒▒▒' % rnd.randint(1, 99), 4, True)
            hh, ww = max(2, int(m.shape[0] * s * 0.5)), max(2, int(m.shape[1] * s))
            ms = cv2.resize(m, (ww, hh), interpolation=cv2.INTER_AREA)
            dot.put(img, ms, int(x - ww / 2), int(y - hh), CYAN, 0.9)
        else:
            ww, hh = int(120 * s), int(150 * s * 0.55)
            if ww > 3 and hh > 3:
                X0, Y0 = int(x - ww / 2), int(y - hh)
                X1, Y1 = min(W, X0 + ww), min(SEAM, Y0 + hh)
                X0, Y0 = max(0, X0), max(0, Y0)
                img[Y0:Y1, X0:X1] = np.array([0.86, 0.78, 0.60], np.float32) * (0.5 + 0.5 * s)
                img[Y0:Y0 + max(1, hh // 4), X0:X1] = RED * (0.6 + 0.4 * s)
    return std(t, img, VIEW['A3'], seam_fade=False), dict(glow=1.0)


def seg_a4(t, f):
    """The door, closer. A cursor waits on its threshold for someone to come and call the roll."""
    img = zeros(SEAM)
    yh = 640
    wd.gridworld(img, t, yh, door=(W / 2, 300, 520), glow=0.38)
    if tick_on(t):
        img[yh + 26:yh + 96, 500:548] += CYAN * 0.95
    return std(t, img, VIEW['A4'], seam_fade=False), dict(glow=1.0)


def seg_b1(t, f):
    a = ON('B1')
    g1 = (ramp(t, a[4], a[4] + .15) - ramp(t, a[8] - .1, a[8] + .2)) * 0.9
    g2 = (ramp(t, a[8], a[8] + .15) - ramp(t, a[11] + .5, a[11] + .9)) * 0.9
    img = wd.idcard(1.0, (g1, g2))
    return std(t, img, VIEW['B1']), dict(glow=0.7)


def seg_b2(t, f):
    """He checks the list all night: the window behind the terminal goes from black to grey-white."""
    img = kf_top('K02', t)
    k = ('winmask',)
    if k not in wd._c:
        base = wd.keyframe('K02')
        lum = base.mean(2)
        m = np.zeros((SEAM, W), np.float32)
        m[40:520, 630:1080] = 1.0
        m *= 1 - np.clip((lum - 0.035) / 0.07, 0, 1)
        wd._c[k] = cv2.GaussianBlur(m, (0, 0), 2.0)[..., None]
    w = ramp(t, B(21, 3) + 0.2, B(23, 3) - 0.3)
    dawn = np.array([0.60, 0.66, 0.72], np.float32)
    img += wd._c[k] * dawn * (w ** 1.3) * 0.8
    img *= 1 + 0.25 * w * lamp_map(SEAM, W, 860, 280, 700, 700, 0.0)
    img[540:690, 800:900] *= 1.0 + 0.10 * pulse8(t, 4.0)
    return std(t, img, VIEW['B2']), dict(glow=0.8)


PAGE_TOP = Page(0, SEAM, cell=170, x0=30, top=40, lamp=(520, 0.50, 640, 620), seed=5)


def seg_b3(t, f):
    """The old book: its total, written long ago, is one hundred and eleven."""
    img = PAGE_TOP.base(t, moving=False, beatlines=False, fade_top=False, light=0.72) * np.array([0.95, 0.9, 0.8], np.float32)
    marks = []
    for slot, txt, r0 in ((0, '户册', 0), (1, '第叁册', 0), (3, '合计', 0), (4, '壹佰壹拾壹户', 0)):
        for i, ch in enumerate(txt):
            x, y = PAGE_TOP.cell_xy(slot, r0 + i)
            marks.append({'ch': ch, 'x': x + 14, 'y': y + 14, 'size': 142, 'seed': 500 + slot * 10 + i})
    PAGE_TOP.ink(img, marks, t, color=(0.22, 0.14, 0.09))
    return std(t, img, VIEW['B3']), dict(glow=0.7)


def list_rows(first, n=7):
    rnd_rows = []
    for k in range(first, first + n):
        r = random.Random(k * 31)
        rnd_rows.append('%03d %s 在册' % (k, '▒' * (r.randint(2, 5) * 2)))
    return rnd_rows


def term_list(t, t_in, mode='count'):
    """The household list. mode 'count': scroll to the end, the cursor lands on the empty row 111.
    mode 'reg': a new row is registered while the operator's own row dims."""
    img = wd.term_bg()
    tput(img, 0, 0, '户册清单', 0.9)
    lvl = 1.0
    if mode == 'reg':
        d5 = ON('D5')
        lvl = 1.0 - 0.5 * ramp(t, d5[7], d5[7] + 0.12)
    tput(img, 1, 0, '经办 归余', lvl)
    tput(img, 2, 0, '━' * 16, 0.45)
    if mode == 'count':
        b4 = ON('B4')
        q = ramp(t, t_in + 0.1, b4[6] + 0.3)
        top_row = int(round(1 + (105 - 1) * (1 - (1 - q) ** 2.2)))
        rows = list_rows(top_row, 6)
        cur = min(5, int((t - t_in) / (BEAT / 2)) % 6) if q < 1 else 6
        for i, s in enumerate(rows):
            tput(img, 3 + i, 0, s, 0.85)
        if q >= 1:
            tput(img, 9, 0, '111', 0.85)
            cursor(img, 9, 4, tick_on(t))
        else:
            cursor(img, 3 + cur, 15, True, level=0.5)
        tput(img, 10, 0, '━' * 16, 0.45)
        tput(img, 11, 0, '旧册 111 户', 0.9)
        if t >= b4[7]:
            fl = 1.0 if tick_on(t) else 0.55
            tput(img, 12, 0, '在册 110 户', fl)
    else:
        d5 = ON('D5')
        rows = list_rows(105, 6)
        for i, s in enumerate(rows):
            tput(img, 3 + i, 0, s, 0.85)
        new = '111 ' + '▒' * 6 + ' 在册'
        nshow = int(max(0, min(len(new), (t - d5[1]) / (d5[5] - d5[1]) * len(new))))
        tput(img, 9, 0, new[:nshow], 1.15)
        tput(img, 10, 0, '━' * 16, 0.45)
        tput(img, 11, 0, '旧册 111 户', 0.9)
        tput(img, 12, 0, '在册 %d 户' % (111 if nshow >= len(new) else 110), 0.9)
    return img


def seg_b4(t, f):
    return std(t, term_list(t, B(25, 2)), VIEW['B4']), dict(glow=0.9)


def wall_row(img, marks_done, y, size=200, x0=40, pitch=205, n=5, last_strokes=4, seed=3, color=(0.93, 0.91, 0.86), extra=None, lay_key=7):
    lay = layer(W, img.shape[0], lay_key)
    for i in range(n):
        up = None if i < n - 1 else last_strokes
        hz.draw(lay.c, '正', x0 + i * pitch, y, size, seed=seed * 13 + i, style='line', weight=1.25, upto=up, amt=1.6)
    if extra is not None:        # the last stroke of the last mark, being drawn: (fraction, colour)
        pass
    wd.chalk_onto(img, lay, color=color, seed=seed)


def seg_p1(t, f):
    img = kf_top('K03', t, 0.9)
    wall_row(img, None, 430, size=196, x0=28, pitch=206, n=5, last_strokes=4)
    wall_row(img, None, 150, size=196, x0=28, pitch=206, n=5, last_strokes=5, seed=5)
    return std(t, img, VIEW['P1']), dict(glow=0.7)


def seg_p2(t, f):
    return std(t, kf_top('K04', t), VIEW['P2']), dict(glow=0.7)


def seg_p3(t, f):
    name = 'K05' if t < B(33, 2) else 'K06'
    return std(t, kf_top(name, t), VIEW['P3']), dict(glow=0.7)


def sky_row(img, t, y, t_del, t_type, level=1.0, p=6, text='经办 归余'):
    """His row hanging over the horizon: eaten from the right by the cursor one cell per sixteenth, then typed
    back following her hand."""
    n = dot.cells(text)
    x = (W - n * 8 * p) // 2
    if t < t_del:
        keep, cur = n, None
    else:
        gone = int((t - t_del) / (BEAT / 4)) + 1
        keep = max(0, n - gone)
        cur = keep
    if t_type is not None and t >= t_type[0]:
        k = sum(1 for tt in t_type if t >= tt)
        chars = list(text)
        shown = ''.join(chars[:min(len(chars), k + (1 if k >= 2 else 0))])
        m = dot.text(shown, p)
        dot.put(img, m, x, y, CYAN, level * 1.1)
        cursor(img, 0, 0, tick_on(t), p=p, x=x + m.shape[1], y=y)
        return
    # cut the string to `keep` half cells
    out, wsum = '', 0
    for ch in text:
        cw = dot.cells(ch)
        if wsum + cw > keep:
            break
        out += ch
        wsum += cw
    if out:
        dot.put(img, dot.text(out, p), x, y, CYAN, level)
    if cur is not None:
        cursor(img, 0, 0, True, p=p, x=x + wsum * 8 * p, y=y)


def floor_chars(lay, yh, keys, t, col_x=465, r0=0.6, cell=150, yb=SEAM, step=1.0):
    """Her characters as warm light on the ruled floor: each written character lights the next cell ahead."""
    c = lay.c
    k = 0
    for it in ITEMS:
        if it['key'] not in keys:
            continue
        r = r0 + k * step
        k += 1
        if t < it['b']:
            continue
        xa, ya, sa = wd.floor_xy(r + step, col_x, yh, yb)
        xb, yb_, sb = wd.floor_xy(r + step, col_x + cell, yh, yb)
        xc, yc, sc = wd.floor_xy(r, col_x + cell, yh, yb)
        xd, yd, sd = wd.floor_xy(r, col_x, yh, yb)
        a = min(1.0, (t - it['b']) / 0.25)
        path = skia.Path()
        path.moveTo(xa, ya); path.lineTo(xb, yb_); path.lineTo(xc, yc); path.lineTo(xd, yd); path.close()
        c.drawPath(path, fill(AMBER, 0.20 * a))
        m = skia.Matrix()
        m.setPolyToPoly([skia.Point(0, 0), skia.Point(1, 0), skia.Point(1, 1), skia.Point(0, 1)],
                        [skia.Point(xa, ya), skia.Point(xb, yb_), skia.Point(xc, yc), skia.Point(xd, yd)])
        c.save()
        c.concat(m)
        hz.draw(c, it['ch'], 0.1, 0.1, 0.8, seed=it['col'] * 7 + it['row'], paint=skia.Paint(AntiAlias=True, Color=col(AMBER * 1.0, a)))
        c.restore()


def chorus_top(t, n, variant=1):
    """Chorus picture above the seam. n: which half-line pair (0..3). variant 1 / 2 = first / second chorus."""
    K = ['C1', 'E1'][variant - 1]
    img = zeros(SEAM)
    lvl = 1.0 if variant == 1 else 0.6
    tA = B(36) if variant == 1 else B(60)
    if n == 0 and variant == 2:
        yh = 930
        wd.gridworld(img, t, yh, door=(W / 2, 560, 770), glow=0.95)
        wd.draw_man(img, 'S02', W / 2, yh + 6, 600, wire=0.75, dark=0.92)
        sky_row(img, t, 28, tA, ON(K + 'b'), level=0.9, p=5)
        e = ON('E1a')
        s_ = ''.join(ch for ch, tt in zip(layout.chars_of('E1a', T), e) if t >= tt)
        if s_:
            dot.put(img, dot.text(s_, 3), 10, 190, CYAN, 1.1)
    elif n == 0:
        yh = 470
        wd.gridworld(img, t, yh, door=(W / 2, 150, 225), glow=1.0)
        r = 0.9 + (t - tA) * 0.28
        x, y, s = wd.floor_xy(r, W / 2, yh)
        bob = 5 * s * abs(math.sin(beats(t) * math.pi))
        wd.draw_man(img, 'S01', x, y - bob, 560 * s, wire=1.0 * lvl + 0.2)
        sky_row(img, t, 56, tA, ON(K + 'b'), level=lvl)
        if variant == 2:
            e = ON('E1a')
            s_ = ''.join(ch for ch, tt in zip(layout.chars_of('E1a', T), e) if t >= tt)
            if s_:
                dot.put(img, dot.text(s_, 4), (W - 5 * 16 * 4) // 2, 166, CYAN, 0.75)
    elif n == 1:
        yh = 360
        wd.gridworld(img, t, yh, door=(W / 2, 120, 210), glow=1.0)
        lay = layer(W, SEAM, 9)
        floor_chars(lay, yh, (K + 'c', K + 'd'), t, r0=1.2)
        add(img, lay, 1.25)
        tC = B(37, 3) if variant == 1 else B(61, 3)
        r = 0.55 + (t - tC) * 0.55
        x, y, s = wd.floor_xy(r, W / 2, yh)
        bob = 6 * s * abs(math.sin(beats(t) * math.pi))
        wd.draw_man(img, 'S01', x, y - bob, 600 * s, wire=1.0 * lvl + 0.2)
    elif n == 2:
        yh = 300
        wd.gridworld(img, t, yh, door=(W / 2, 110, 190), glow=1.0)
        a = ON(K + 'e')
        b = ON(K + 'f')
        tr = ramp(t, a[0], b[-1] + 0.5)
        wd.draw_man(img, 'S01', W / 2, SEAM + 60, 900, wire=1.0 * lvl + 0.15, warm=1.0, trace=tr,
                    color=(0.25 if variant == 1 else 0.6) * tr, wire_w=2.0)
    else:
        yh = 520
        wd.gridworld(img, t, yh, door=(W / 2, 200, 330), glow=1.15)
        tG = B(41, 3) if variant == 1 else B(65, 3)
        r = 7.0 + (t - tG) * 0.5
        x, y, s = wd.floor_xy(r, W / 2, yh)
        wd.draw_man(img, 'S01', x, y, 600 * s, wire=0.9 * lvl + 0.2, warm=0.9)
        sky_row(img, t, 56, 1e9, None, level=lvl)
    return img


def seg_chorus(t, f, n, variant=1):
    K = ['C1', 'E1'][variant - 1]
    key = [K + 'a', K + 'c', K + 'e', K + 'g'][n]
    top = chorus_top(t, n, variant)
    fr = std(t, top, VIEW[key], seam_fade=False, extra=margin_tally(t) if n == 3 else None)
    if variant == 2:
        # her writing runs off the paper onto the ruled floor
        c0, nn = VIEW[key]
        s0 = max(0, 5 - nn)
        lay = layer(W, SEAM, 10)
        yh = [930, 360, 300, 520][n]
        for slot, it in view_items(c0, nn):
            if t < it['b'] or it['key'][:2] != 'E1':
                continue
            xcol = PAGE.col_x(slot)
            r = 0.15 + (4 - it['row']) * 1.0
            a = min(1.0, (t - it['b']) / 0.4)
            pts = [wd.floor_xy(r + 1, xcol, yh), wd.floor_xy(r + 1, xcol + 150, yh), wd.floor_xy(r, xcol + 150, yh), wd.floor_xy(r, xcol, yh)]
            m = skia.Matrix()
            m.setPolyToPoly([skia.Point(0, 0), skia.Point(1, 0), skia.Point(1, 1), skia.Point(0, 1)], [skia.Point(p[0], p[1]) for p in pts])
            lay.c.save(); lay.c.concat(m)
            hz.draw(lay.c, it['ch'], 0.1, 0.1, 0.8, seed=it['col'] * 7 + it['row'], paint=skia.Paint(AntiAlias=True, Color=col(AMBER, 0.85 * a)))
            lay.c.restore()
        fr[:SEAM] += lay.rgba()[..., :3]
    return fr, dict(glow=1.35 if variant == 1 else 1.5)


# ---- verse 3: inside the door. The picture's time has stopped: no grid step, no cursor, the sun does not move.
CHALK = {'D1': [5, 8], 'D2': [5, 6], 'D3': [7, 5], 'D4': [4, 8]}


def brick(seed):
    k = ('brick', seed)
    if k not in wd._c:
        b = wd.keyframe('K08', SEAM)
        b = b[:, ::-1] if seed % 2 else b
        y = [0, 300, 150, 380][seed % 4]
        wd._c[k] = np.ascontiguousarray(b[y:y + (H - SEAM)]) * 0.92
    return wd._c[k].copy()


def chalk_line(img, key, t, seed):
    v = T[key]
    chars = layout.chars_of(key, T)
    win = layout.windows(v)
    lay = layer(W, img.shape[0], 11)
    i = 0
    size = 118
    for rowi, n in enumerate(CHALK[key]):
        x0 = 44 + (rowi * 60)
        y = 120 + rowi * 250
        pitch = min(128, (W - 80 - rowi * 60) / n)
        for j in range(n):
            a, b = win[i]
            if t >= a:
                gap = 40 if (key == 'D4' and rowi == 0 and j >= 2) else (40 if (key == 'D4' and rowi == 1 and j >= 5) else 0)
                hz.draw(lay.c, chars[i], x0 + j * pitch + gap, y, size, u=min(1.0, (t - a) / (b - a)), seed=seed * 50 + i, style='line', weight=1.5, amt=1.5)
            i += 1
    wd.chalk_onto(img, lay, seed=seed + 2)


def seg_inland(t, f, n):
    fr = zeros()
    top = fr[:SEAM]
    if n == 0:
        wd.inland(top, 760, sun=(640, 380, 250), houses=False)
    elif n == 1:
        wd.inland(top, 520, sun=(820, 230, 120))
    else:
        yh = 520 if n == 2 else 430
        wd.inland(top, yh, sun=(820, 230, 120) if n == 2 else (900, 150, 110))
        hs = load_house()
        sc = 0.50 if n == 2 else 0.80
        hh = cv2.resize(hs, (int(hs.shape[1] * sc), int(hs.shape[0] * sc)), interpolation=cv2.INTER_AREA)
        hx, hy = (190, 560) if n == 2 else (40, 330)
        over(top, hh, hx, hy, gain=1.0)
        chim = HOUSE_CHIM
        wd.smoke(top, hx + chim[0] * sc, hy + chim[1] * sc, t - 100.0, scale=1.0 if n == 2 else 1.5)
    # the grey-blue brick wall he writes on
    wall = brick(n)
    k = np.clip(np.arange(H - SEAM, dtype=np.float32) / 26.0, 0, 1)[:, None, None]
    wall *= 0.25 + 0.75 * k
    chalk_line(wall, ['D1', 'D2', 'D3', 'D4'][n], t, n)
    fr[SEAM:] = wall
    fr[SEAM - 6:SEAM + 4] *= 0.3
    return fr, dict(glow=0.9)


HOUSE_CHIM = (0, 0)


def load_house():
    global HOUSE_CHIM
    k = ('house',)
    if k not in wd._c:
        from page import load_rgba
        im = load_rgba('K09').copy()
        a = np.clip((im[..., 3] - 0.3) / 0.6, 0, 1)
        ys, xs = np.nonzero(a > 0.5)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        im = im[y0:y1, x0:x1]
        a = a[y0:y1, x0:x1]
        im[..., 3] = a
        im[..., :3] *= a[..., None]
        # chimney top: the highest opaque pixel in the left third
        sub = a[:, :im.shape[1] // 3]
        yy, xx = np.nonzero(sub > 0.5)
        j = np.argmin(yy)
        top_y = yy[j]
        cxs = xx[yy < top_y + 6]
        wd._c[k] = np.ascontiguousarray(im)
        wd._c[('chim',)] = (float(cxs.mean()), float(top_y) + 2)
    HOUSE_CHIM = wd._c[('chim',)]
    return wd._c[k]


def seg_d5(t, f):
    return std(t, term_list(t, B(51, 3), 'reg'), VIEW['D5']), dict(glow=0.9)


def seg_d6(t, f):
    # the name on the card: a little paler on every beat
    n, _ = kick_phase(t)
    n0, _ = kick_phase(B(53, 3))
    al = max(0.22, 0.85 - 0.075 * (n - n0))
    return std(t, wd.idcard(al), VIEW['D6']), dict(glow=0.7)


def seg_q(t, f, n):
    """The door on the horizon, nobody in it. Then he walks into the frame of the door and stands: gate plus the
    one inside it make the leap character."""
    img = zeros(SEAM)
    yh = 760
    dw, dh = 330, 600
    wd.gridworld(img, t, yh, door=(W / 2, dw, dh), glow=0.75)
    lay = layer(W, SEAM, 12)
    # the small stroke that tops the left post of the gate character
    lay.c.drawLine(W / 2 - dw / 2 - 2, yh - dh - 46, W / 2 - dw / 2 + 34, yh - dh - 18, stroke(AMBER, 12, 0.9))
    add(img, lay)
    if n == 1:
        q2 = ON('Q2')
        w = ramp(t, q2[0], q2[3] + 0.5)
        r = 0.0 + 2.2 * w
        s = 1 / (1 + r * 0.5)
        foot = SEAM + 240 - (SEAM + 240 - (yh - 6)) * w
        hgt = 1000 - (1000 - dh * 0.74) * w
        fr_ = frost_at(t)
        wd.draw_man(img, 'S02', W / 2, foot, hgt, wire=0.9 * (1 - fr_), dark=1.0)
        if t >= q2[7]:
            m = dot.text('闰', 6)
            dot.put(img, m, W - 150, 60, CYAN, 0.8)
    view = VIEW['Q1'] if n == 0 else VIEW['Q2']
    return std(t, img, view, seam_fade=False), dict(glow=1.0)


def seg_g1a(t, f):
    """One show of hands, in outline."""
    img = zeros(SEAM)
    lay = layer(W, SEAM, 13)
    g = ON('G1')
    up = ramp(t, B(67, 4) + 0.03, B(67, 4) + 0.8)
    for i, pl in enumerate(wd.raised_hands()):
        d = 1 - smooth(up * 1.5 - i * 0.055)
        p = skia.Path()
        pts = pl * np.array([W * 1.08, SEAM * 0.9], np.float32) + np.array([-40, 150 + d * 900], np.float32)
        p.moveTo(float(pts[0][0]), float(pts[0][1]))
        for q in pts[1:]:
            p.lineTo(float(q[0]), float(q[1]))
        p.close()
        lay.c.drawPath(p, fill(INK, 1.0))
        lay.c.drawPath(p, stroke(CYAN, 2.2, 0.9))
    add(img, lay)
    return std(t, img, VIEW['G1']), dict(glow=1.0)


def clock_scene(t, seq, t_start, cells, skip=None):
    """seq: list of time strings, one per beat from t_start. cells: the seconds strip under the clock."""
    img = zeros(SEAM)
    i = max(0, min(len(seq) - 1, int((t - t_start) / BEAT + 1e-6)))
    wd.clock(img, seq[i], y=250)
    lay = layer(W, SEAM, 14)
    n = len(cells)
    cw = 150
    x0 = (W - n * cw) / 2
    cur = seq[i][-2:]
    for j, lab in enumerate(cells):
        r = skia.Rect.MakeXYWH(x0 + j * cw + 8, 640, cw - 16, 120)
        lit = (lab == cur) and lab != skip
        lay.c.drawRect(r, stroke(CYAN, 2.0, 0.9 if lab != skip else 0.35))
        if lit:
            lay.c.drawRect(r, fill(CYAN, 0.9))
    add(img, lay)
    for j, lab in enumerate(cells):
        lit = (lab == cur) and lab != skip
        m = dot.text(lab, 5)
        if lit:
            xx, yy = int(x0 + j * cw + (cw - m.shape[1]) / 2), 660
            img[yy:yy + m.shape[0], xx:xx + m.shape[1]] *= (1 - m[..., None])
        else:
            dot.put(img, m, int(x0 + j * cw + (cw - m.shape[1]) / 2), 660, CYAN, 0.6 if lab != skip else 0.13)
    return img


def seg_g1b(t, f):
    seq = ['23:59:58', '23:59:59', '23:59:60', '23:59:60', '00:00:00', '00:00:01', '00:00:02']
    return std(t, clock_scene(t, seq, B(68, 2), ['57', '58', '59', '60', '00', '01']), VIEW['G1']), dict(glow=1.0)


def seg_g2(t, f):
    seq = ['23:59:58', '23:59:59', '00:00:00', '00:00:01', '00:00:02', '00:00:03', '00:00:04']
    return std(t, clock_scene(t, seq, B(70), ['57', '58', '59', '60', '00', '01'], skip='60'), VIEW['G2']), dict(glow=1.0)


def seg_g3(t, f):
    """She pushes the abacus aside."""
    img = zeros(SEAM)
    g = ON('G3')
    q = ramp(t, g[4] - 0.1, g[7] + 0.4)
    L = lamp_map(SEAM, W, 480, 560, 620, 620, 0.04)
    ABACUS2.draw(img, 9, 1.0, ox=int(q * q * 1150), oy=140, gain=0.9)
    img *= L * 1.2
    return std(t, img, VIEW['G3']), dict(glow=0.8)


def seg_g4(t, f):
    return std(t, kf_top('K06', t), VIEW['G4']), dict(glow=0.7)


# ---- break: only the lamp, the page and the one empty cell
PAGE_BR = Page(0, H, cell=180, x0=0, top=150, lamp=(720, 0.56, 520, 600), seed=2)
BC = 180


def _g5_items():
    v = T['G5']
    ch = layout.chars_of('G5', T)
    win = layout.windows(v)
    out, i = [], 0
    for c, n in enumerate(layout.SPLIT['G5']):
        for r in range(n):
            out.append({'key': 'G5', 'ch': ch[i], 'i': i, 'col': c, 'row': r, 'a': win[i][0], 'b': win[i][1], 'last': i == len(ch) - 1,
                        'hold': v['hold'], 't1': v['t1']})
            i += 1
    return out


G5_ITEMS = _g5_items()


def seg_break(t, f):
    pg = PAGE_BR
    t0 = B(74)
    rv = ramp(t, B(76, 3), B(77)) if t >= B(76, 3) else 0.0
    img = pg.base(t, light=1.0, rules=0.07, moving=False, beatlines=False, fade_top=False)
    marks = []
    sz, mg = BC * 0.84, BC * 0.08
    g4 = [it for it in ITEMS if it['key'] == 'G4' and it['col'] == VIEW['G4'][0] + 2]
    for it in g4:
        x, y = pg.cell_xy(1, it['row'] + 1)
        marks.append({'ch': it['ch'], 'x': x + mg, 'y': y + mg, 'size': sz, 'seed': it['col'] * 7 + it['row']})
    bx, by = pg.cell_xy(1, 5)                # the cell left empty, under the last character of the line before
    vis = []
    for it in G5_ITEMS:
        slot = 2 + it['col']
        row = it['row'] + (2 if slot < 4 else 3)
        st = item_state(it, t)
        x, y = pg.cell_xy(slot, row)
        vis.append((x, y, it))
        if st is None:
            continue
        m = {'ch': it['ch'], 'x': x + mg, 'y': y + mg, 'size': sz, 'seed': 300 + it['col'] * 7 + it['row']}
        m.update(st)
        marks.append(m)
    pg.ink(img, marks, t)
    # the grid comes back row by row from the far end in the two-beat fill
    if rv > 0:
        lay = layer(W, H, 15)
        rows = H // BC + 2
        for j in range(rows):
            if rv * rows >= j + 0.5:
                y = pg.top + (j - 1) * BC
                lay.c.drawLine(0, y, W, y, stroke(RED, 2.4, 0.9))
        for k in range(7):
            lay.c.drawLine(k * BC, 0, k * BC, min(H, rv * H * 1.05), stroke(RED, 2.4, 0.9))
        img += lay.rgba()[..., :3] * 0.8
    # the cursor in the empty cell, on the eighth-note tick
    lay = layer(W, H, 15)
    lay.c.drawRect(skia.Rect.MakeXYWH(bx, by, BC, BC), stroke(RED, 2.0, 0.55))
    a_ = lay.alpha()[..., None]
    img = img * (1 - a_ * 0.8) + RED * 0.8 * a_ * 0.8
    cl = 0.8 if tick_on(t) else 0.10
    img[by + 34:by + 146, bx + 60:bx + 120] = img[by + 34:by + 146, bx + 60:bx + 120] * (1 - cl) + CYAN * cl
    cur = None
    for x, y, it in vis:
        if it['a'] <= t:
            cur = (x, y, it)
    if cur:
        x, y, it = cur
        st = item_state(it, t)
        g = hz.glyph(it['ch'])
        if 'hold' in st:
            u = (g.t0[g.n - 1] + (g.t1[g.n - 1] - g.t0[g.n - 1]) * (0.2 + 0.8 * st['hold'][1])) * 0.9999
        else:
            u = st['u']
        hx, hy, dn = hz.tip_xy(it['ch'], x + mg, y + mg, sz, 300 + it['col'] * 7 + it['row'], u)
        draw_hand(img, hx, hy, dn or 'hold' in st, yoff=0, scale=0.74, t=t)
    # a very slow push toward the empty cell
    z = 1.0 + 0.13 * (t - t0) / (B(77) - t0)
    cx, cy = bx + BC / 2, by + BC / 2
    M = np.float32([[z, 0, (1 - z) * cx], [0, z, (1 - z) * cy]])
    img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return img, dict(glow=0.0 + 0.9 * rv, scan=0.6)


# ---- final chorus: the widest view. Nothing is deleted any more; many hands write the same line.
KINK = 560
PAGE_F = Page(KINK, H, cell=108, x0=0, top=24, lamp=(540, 0.50, 760, 900), seed=4)
HANDS = [  # sprite, flip, rotation, style, weight, colour, wobble, size factor, delay
    ('H1', False, 0.0, 'ink', 1.0, (0.05, 0.045, 0.07), 1.0, 1.0, 0.00),
    ('H3', False, -28.0, 'line', 0.55, (0.26, 0.26, 0.28), 1.5, 0.92, 0.09),
    ('H5', False, -40.0, 'line', 2.1, (0.92, 0.42, 0.08), 3.0, 1.06, 0.16),
    ('H2', True, 28.0, 'line', 0.7, (0.05, 0.08, 0.30), 1.2, 0.95, 0.05),
    ('H4', True, 0.0, 'line', 1.5, (0.97, 0.96, 0.93), 1.6, 1.0, 0.12),
]


def seg_final(t, f, part):
    fr = zeros()
    yh = 300
    wd.gridworld(fr[:KINK], t, yh, yb=KINK, cell=108, x0=0, door=(W / 2, 150, 250), glow=1.4, rows=60)
    pg = PAGE_F
    img = pg.base(t, light=1.12, fade_top=False)
    keys = [['F1b'], ['F1c', 'F1d']] if part == 0 else [['F1e', 'F1f'], ['F1g', 'F1h']]
    tips = []
    for h, (spr, flip, rot, style, wgt, colr, amt, sf, dl) in enumerate(HANDS):
        marks = []
        tip = None
        last_end = None
        for ci, ks in enumerate(keys):
            slot = h * 2 + ci
            row = (h * 2) % 3 if (ci == 0 and part == 0) else 0
            for k in ks:
                v = T[k]
                chars = layout.chars_of(k, T)
                win = layout.windows(v)
                for i, ch in enumerate(chars):
                    a, b = win[i][0] + dl, win[i][1] + dl
                    x, y = pg.cell_xy(slot, row)
                    row += 1
                    sz = 92 * sf
                    xx, yy = x + (108 - sz) / 2, y + (108 - sz) / 2
                    seed = h * 1000 + ci * 100 + row
                    if t >= a:
                        u = min(1.0, (t - a) / (b - a))
                        marks.append({'ch': ch, 'x': xx, 'y': yy, 'size': sz, 'seed': seed, 'u': u, 'style': style, 'weight': wgt, 'amt': amt})
                        px, py, dn = hz.tip_xy(ch, xx, yy, sz, seed, min(u, 0.9999), amt)
                        tip = (px, py, dn and u < 1)
                    elif tip is None:
                        px, py, dn = hz.tip_xy(ch, xx, yy, sz, seed, 0.0, amt)
                        tip = (px, py, False)
        if style == 'line' and colr[0] > 0.9 and colr[2] > 0.9:     # chalk: needs a shadow to read on paper
            pg.ink(img, [dict(m, weight=wgt * 1.5) for m in marks], t, color=(0.25, 0.2, 0.15))
        pg.ink(img, marks, t, color=colr)
        tips.append((tip, spr, flip, rot))
    fr[KINK:] = img
    for tip, spr, flip, rot in tips:
        if tip:
            draw_hand(fr, tip[0], tip[1], tip[2], yoff=KINK, name=spr, scale=0.5, flip=flip, rot=rot, t=t)
    return fr, dict(glow=1.5)


# ---- the wall: every "count me in" adds a stroke, each from a different hand
WALL_ROWS = [(90, 3), (350, 5), (610, 7), (870, 9)]
REPLY = [('H3', False, -15.0, (0.80, 0.80, 0.82)), ('H5', False, -35.0, (0.95, 0.50, 0.12)), ('H4', True, 10.0, (0.93, 0.91, 0.86))]


def reply_times():
    return [ON('R1')[0], ON('R2b')[0], ON('R3')[5]]


def seg_wall(t, f):
    img = kf_top('K03', t, 0.9)
    rt = reply_times()
    hands = []
    for ri, (y, seed) in enumerate(WALL_ROWS):
        lay = layer(W, SEAM, 7)
        for i in range(5):
            hz.draw(lay.c, '正', 36 + i * 206, y, 190, seed=seed * 13 + i, style='line', weight=1.25, upto=None if i < 4 else 4, amt=1.6)
        wd.chalk_onto(img, lay, seed=seed)
        if ri < 3 and t >= rt[ri]:
            fq = min(1.0, (t - rt[ri]) / 0.55)
            lay = layer(W, SEAM, 7)
            hz.draw(lay.c, '正', 36 + 4 * 206, y, 190, seed=seed * 13 + 4, style='line', weight=1.3, hold=(4, fq), amt=1.6)
            # keep only the fifth stroke (the first four are already on the wall)
            lay2 = layer(W, SEAM, 8)
            hz.draw(lay2.c, '正', 36 + 4 * 206, y, 190, seed=seed * 13 + 4, style='line', weight=1.3, upto=4, amt=1.6)
            a = np.clip(lay.alpha() - lay2.alpha(), 0, 1) * wd.chalk_noise(SEAM, W, 9)
            img *= 1 - a[..., None] * 0.9
            img += np.asarray(REPLY[ri][3], np.float32) * a[..., None] * 0.9
            if t < rt[ri] + 1.3:
                g = hz.glyph('正')
                u = (g.t0[4] + (g.t1[4] - g.t0[4]) * (0.2 + 0.8 * fq)) * 0.9999
                px, py, _ = hz.tip_xy('正', 36 + 4 * 206, y, 190, seed * 13 + 4, u, 1.6)
                out = smooth((t - rt[ri] - 0.7) / 0.6)
                hands.append((px + out * 200 * (1 if not REPLY[ri][1] else -1), py + out * 260, ri))
    # the terminal prints the reply in dots, following the voices
    for key, row in (('R1', 0), ('R2b', 1), ('R3', 2)):
        on = ON(key)
        chars = layout.chars_of(key, T)
        if key == 'R3':
            on, chars = on[5:], chars[5:]
        s = ''.join(ch for ch, tt in zip(chars, on) if t >= tt)
        if s:
            dot.put(img, dot.text(s, 4), 40 + row * 340, SEAM - 150, CYAN, 1.0)
    c0, n = VIEW['R2a']
    fr = std(t, img, (c0, n))
    for px, py, ri in hands:
        spr, flip, rot, _ = REPLY[ri]
        draw_hand(fr, px, py, True, yoff=0, name=spr, scale=0.62, flip=flip, rot=rot, t=t)
    return fr, dict(glow=1.0)


def seg_last_stroke(t, f):
    """Bar 88 beat 1: the last stroke of the last mark, from a hand that reaches in from this side of the lens."""
    k = ('wallfull',)
    if k not in wd._c:
        wd._c[k] = wd.keyframe('K03', H) * 1.25
    img = wd._c[k].copy()
    x, y, size = 150, 380, 780
    lay = layer(W, H, 16)
    hz.draw(lay.c, '正', x, y, size, seed=9 * 13 + 4, style='line', weight=1.15, upto=4, amt=1.2)
    wd.chalk_onto(img, lay, seed=4)
    fq = smooth((t - B(88)) / (2 * BEAT))          # the stroke lands on beat 3 of the bar
    lay = layer(W, H, 16)
    hz.draw(lay.c, '正', x, y, size, seed=9 * 13 + 4, style='line', weight=1.15, hold=(4, fq), amt=1.2)
    lay2 = layer(W, H, 17)
    hz.draw(lay2.c, '正', x, y, size, seed=9 * 13 + 4, style='line', weight=1.15, upto=4, amt=1.2)
    a = np.clip(lay.alpha() - lay2.alpha(), 0, 1) * wd.chalk_noise(H, W, 9)
    img *= 1 - a[..., None] * 0.92
    img += np.array([1.0, 0.98, 0.94], np.float32) * a[..., None] * 1.05
    g = hz.glyph('正')
    u = (g.t0[4] + (g.t1[4] - g.t0[4]) * (0.2 + 0.8 * fq)) * 0.9999
    px, py, _ = hz.tip_xy('正', x, y, size, 9 * 13 + 4, u, 1.2)
    out = smooth((t - B(88, 3) - 0.25) / 0.9)
    draw_hand(img, px + out * 120, py + out * 500, True, yoff=0, name='H4', scale=1.25, flip=False, rot=-42.0, t=t)
    done = 1.0 + 0.5 * math.exp(-max(0, t - B(88, 3)) * 3) * (round(t * FPS) >= round(B(88, 3) * FPS))
    return img * done, dict(glow=1.2)


def seg_climax(t, f):
    """The brightest, fullest picture: his name deepens on the card and the screen, his colour comes back block by block."""
    img = zeros(SEAM)
    o = ON('O1')
    q = ramp(t, o[0], o[-1] + 1.2)
    yh = 800
    dw, dh = 470, 760
    wd.gridworld(img, t, yh, door=(W / 2, dw, dh), glow=1.25 + 0.5 * q, gain=1.25)
    # colour returns one block per eighth note
    by, bx = 10, 6
    order = list(range(by * bx))
    random.Random(21).shuffle(order)
    nb = int(max(0, (t - B(89)) / (BEAT / 2)) * (by * bx) / 19.0)
    blocks = np.zeros(by * bx, np.float32)
    blocks[order[:min(len(order), nb)]] = 1.0
    wd.draw_man(img, 'S02', W / 2, yh + 150, 800, wire=1.0, warm=0.6 * q, color=1.0, blocks=blocks.reshape(by, bx), dark=0.9, wire_w=2.0)
    # his row on the screen, from faint to full
    sky_lv = 0.18 + 0.95 * q
    m = dot.text('经办 归余', 6)
    dot.put(img, m, W - m.shape[1] - 40, 40, CYAN, sky_lv)
    # the card, small, upper left
    card = wd.idcard(0.2 + 0.8 * q)
    sm = cv2.resize(card[250:900, 80:1000], (414, 292), interpolation=cv2.INTER_AREA)
    img[36:36 + 292, 30:30 + 414] = sm * 1.1
    fr = std(t, img, VIEW['O1'], seam_fade=False, light=1.15)
    return fr, dict(glow=1.7)


PAGE_END = Page(SEAM, H, lamp=(110, 0.22, 230, 300))


def seg_outro(t, f):
    fr = zeros()
    top = fr[:SEAM]
    o2, o3 = ON('O2'), ON('O3')
    # the cursor, alone, on the eighth-note tick
    cursor(top, 0, 0, True, p=6, x=96, y=110, level=1.0 if tick_on(t) else 0.10)
    # she calls his name: two characters, very large, each written through its note
    lay = layer(W, SEAM, 18)
    for i, (ch, a, b) in enumerate((('归', o3[0], o3[0] + 0.62), ('余', o3[1], o3[1] + 0.85))):
        if t >= a:
            hz.draw(lay.c, ch, 150, 80 + i * 520, 500, u=min(1.0, (t - a) / (b - a)), seed=70 + i, paint=skia.Paint(AntiAlias=True, Color=col(AMBER, 1.0)))
    add(top, lay, 1.0)
    # the door she calls into: barely an outline, until 241.36, the first answer, when the light inside comes on for a moment
    ta = T['O4']['t0']
    fl = math.exp(-(t - ta) * 2.2) if t >= ta else 0.0
    lay = layer(W, SEAM, 19)
    r = skia.Rect.MakeXYWH(790, 330, 200, 370)
    if fl > 0:
        lay.c.drawRect(r, fill(wd.DOOR, 0.95 * fl + 0.10))
    lay.c.drawRect(r, stroke(AMBER, 4, 0.22 + 0.7 * fl))
    add(top, lay, 1.2)
    # the last line of the ledger, small: the phrase breathed under the tick
    pg = PAGE_END.base(t, light=0.42, rules=0.6, moving=False, fade_top=True)
    marks = []
    win = layout.windows(T['O2'])
    for i, ch in enumerate(layout.chars_of('O2', T)):
        if t >= win[i][0]:
            x, y = PAGE.cell_xy(6, 0)
            marks.append({'ch': ch, 'x': x + 40, 'y': y + 16 + i * 84, 'size': 74, 'seed': 80 + i, 'u': min(1.0, (t - win[i][0]) / 0.3)})
    PAGE_END.ink(pg, marks, t, color=(0.03, 0.03, 0.04), light=0.42)
    fr[SEAM:] = pg
    return fr, dict(glow=1.0)


def seg_lookback(t, f, n):
    """The long bass note, three beats: the one inside the door, outline and colour both, turns his head. Far, mid, near."""
    fr = zeros()
    if n == 0:
        yh = 1180
        wd.gridworld(fr, t, yh, yb=H, door=(W / 2, 360, 640), glow=1.3, moving=False)
        wd.draw_man(fr, 'S03', W / 2, yh + 4, 450, wire=1.0, color=1.0, dark=0.9, wire_w=1.6)
    elif n == 1:
        lay = layer(W, H, 20)
        sh = skia.GradientShader.MakeLinear([(540, 0), (540, H)], [col(AMBER, 0.95), col(AMBER, 0.55)])
        lay.c.drawRect(skia.Rect.MakeXYWH(170, 220, 740, 1700), skia.Paint(AntiAlias=True, Shader=sh))
        lay.c.drawRect(skia.Rect.MakeXYWH(170, 220, 740, 1720), stroke(AMBER, 10, 0.9))
        add(fr, lay)
        wd.draw_man(fr, 'S03', W / 2 + 10, H + 20, 2350, wire=1.0, color=1.0, dark=0.92, crop=(0, 0, 1, 0.56), wire_w=2.2)
    else:
        fr += AMBER * 0.85 * lamp_map(H, W, 300, 800, 700, 1100, 0.25)
        wd.draw_man(fr, 'S04', W / 2 + 40, H + 10, 1560, wire=1.0, color=1.0, dark=0.94, wire_w=2.6)
    return fr, dict(glow=1.3)


def seg_zai(t, f):
    """The fourth beat never comes. One character, cinnabar red, alone, to the end."""
    fr = zeros()
    lay = layer(W, H, 21)
    hz.draw(lay.c, '在', 150, 520, 780, seed=5, amt=0.5)
    a = lay.alpha()[..., None]
    fr += a * RED * 1.08
    return fr, dict(glow=0.55, scan=0.5)


# ------------------------------------------------------------------------------------------ the shot list
# (start time in seconds, function, extra args). Every start is a beat; see storyboard.md for the reasons.
SHOTS = [
    (0.0, seg_abacus, ()),
    (B(3), seg_intro, ()),
    (B(12), seg_a1, ()),
    (B(13, 4), seg_a2, ()),
    (B(15, 4), seg_a3, ()),
    (B(17, 3), seg_a4, ()),
    (B(19, 4), seg_b1, ()),
    (B(21, 3), seg_b2, ()),
    (B(23, 3), seg_b3, ()),
    (B(25, 2), seg_b4, ()),
    (B(27, 3), seg_p1, ()),
    (B(29, 2), seg_p2, ()),
    (B(31, 3), seg_p3, ()),
    (B(36), seg_chorus, (0, 1)),
    (B(37, 3), seg_chorus, (1, 1)),
    (B(39, 3), seg_chorus, (2, 1)),
    (B(41, 3), seg_chorus, (3, 1)),
    (B(43, 4), seg_inland, (0,)),
    (B(45, 3), seg_inland, (1,)),
    (B(47, 3), seg_inland, (2,)),
    (B(49, 3), seg_inland, (3,)),
    (B(51, 3), seg_d5, ()),
    (B(53, 3), seg_d6, ()),
    (B(55, 3), seg_q, (0,)),
    (B(57, 3), seg_q, (1,)),
    (B(60), seg_chorus, (0, 2)),
    (B(61, 3), seg_chorus, (1, 2)),
    (B(63, 3), seg_chorus, (2, 2)),
    (B(65, 3), seg_chorus, (3, 2)),
    (B(67, 4), seg_g1a, ()),
    (B(68, 2), seg_g1b, ()),
    (B(70), seg_g2, ()),
    (B(71, 3), seg_g3, ()),
    (B(72, 3), seg_g4, ()),
    (B(74), seg_break, ()),
    (B(77), seg_final, (0,)),
    (B(80, 3), seg_final, (1,)),
    (B(84), seg_wall, ()),
    (B(88), seg_last_stroke, ()),
    (B(89), seg_climax, ()),
    (B(92), seg_outro, ()),
    (B(94), seg_lookback, (0,)),
    (B(94, 2), seg_lookback, (1,)),
    (B(94, 3), seg_lookback, (2,)),
    (244.533, seg_zai, ()),          # on the voice, not on the grid: beat 4 (244.652) is the beat that never comes
]
STARTS = [int(round(s[0] * FPS)) for s in SHOTS]


def shot_index(f):
    i = 0
    for k, s in enumerate(STARTS):
        if f >= s:
            i = k
    return i


def frame(f):
    t = f / FPS
    i = shot_index(f)
    _, fn, args = SHOTS[i]
    img, lk = fn(t, f, *args)
    fr = frost_at(t)
    glow = lk.get('glow', 1.0)
    if B(74) <= t < B(76, 3):
        glow = 0.0
    return look.finish(img, f, glow=glow, frost=lk.get('frost', fr), scan=lk.get('scan', 1.0))
