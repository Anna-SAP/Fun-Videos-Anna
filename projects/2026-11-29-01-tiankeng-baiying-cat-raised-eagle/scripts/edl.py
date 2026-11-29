#!/usr/bin/env python3
"""Edit decision list for the 天坑鹰猎 EP09 "把鹰当猫养" promo short.

Everything that decides WHAT is on screen and WHEN lives here: the clip table (source in/out, speed,
framing), subtitles, stickers (花字), headlines, the archive card states and the music cue points.
render.py and audio.py only read this file.

All source times are seconds in the 3:18 source clip, decoded at a constant 25 fps.
"""
FPS = 25
SRC_W, SRC_H = 720, 406

# Fluffing a Duck (Kevin MacLeod): the tune stops twice and comes back in; measured on the file.
FAD_START = 0.03        # first downbeat
FAD_BEAT = 0.4876       # 123 BPM
FAD_REENTRY_1 = 19.12   # after the first stop (18.0-19.1 s is nearly silent)
FAD_REENTRY_2 = 31.45   # after the second stop (30.0-31.4 s)
FAD_LAST_BAR = 58.54    # last bar: final chords at 60.0 / 60.5 / 61.0


def C(id, a, b, **kw):
    d = dict(id=id, kind='src', a=a, b=b, speed=1.0, cx=360, cy=203, z0=1.0, z1=1.035, desub=False,
             vo=False, foley=True, grade=None, mute=False)
    d.update(kw)
    return d


CLIPS = [
    # ---- HOOK: the last bubble gum ------------------------------------------------------------------
    C('H1', 183.28, 186.00, cx=335, z0=1.0, z1=1.06),
    C('H2', 186.00, 187.20, z0=1.06, z1=1.12),
    dict(id='H3', kind='rewind', dur=1.92, a=181.0, b=12.0),
    # ---- ACT 1: the egg -----------------------------------------------------------------------------
    C('B1', 9.40, 11.68, cx=392, desub=True, vo=True),
    C('B2a', 19.60, 20.72, cx=340, desub=True, vo=True, z0=1.0, z1=1.02),
    C('B2b', 21.36, 22.84, cx=335, cy=190, desub=True, vo=True, z0=1.16, z1=1.2),
    C('B3', 22.84, 24.68, cx=400, cy=215, z0=1.0, z1=1.14),
    C('B4', 26.76, 30.04, desub=True, vo=True, z0=1.05, z1=1.14),
    C('B5', 36.44, 39.24, speed=1.4, cx=380, z0=1.0, z1=1.06),
    C('B6', 42.36, 44.28, cx=380, z0=1.04, z1=1.1),
    C('B7', 44.96, 46.16, cx=350, z0=1.0, z1=1.04),
    C('B8', 55.32, 57.40, cx=305, desub=True, vo=True, z0=1.0, z1=1.06),
    # ---- "a few days later" ---------------------------------------------------------------------------
    C('CARD', 61.00, 61.84, speed=0.7, z0=1.0, z1=1.05, foley=False),
    # ---- ACT 2: the fluffball -------------------------------------------------------------------------
    C('D1', 61.92, 63.36, cx=335, z0=1.0, z1=1.1),
    C('D2', 81.64, 83.16, desub=True, z0=1.0, z1=1.08, mute=True),   # half a line of dialogue falls in this shot
    C('D3', 93.12, 95.68, desub=True, vo=True, z0=1.0, z1=1.06),
    C('D4', 96.92, 100.64, cx=335, desub=True, vo=True),
    C('D5', 100.64, 102.92, cx=410, desub=True, vo=True, z0=1.0, z1=1.05),
    C('D6', 105.80, 107.44, z0=1.0, z1=1.1),
    C('D7', 116.84, 120.72, desub=True, vo=True, z0=1.0, z1=1.1),
    C('D8', 120.72, 122.76, cx=410, desub=True, vo=True, z0=1.0, z1=1.05),
    C('D9', 134.16, 137.92, cx=345, desub=True, vo=True, z0=1.0, z1=1.06),
    # ---- ACT 3: "free-range" -------------------------------------------------------------------------
    C('E1', 155.40, 157.88, z0=1.0, z1=1.06),
    C('E2', 159.40, 162.12, cx=385, z0=1.0, z1=1.06),
    C('EX', 162.40, 164.20, cx=350, z0=1.0, z1=1.05),
    C('E3', 184.44, 186.00, cx=335, z0=1.04, z1=1.1),
    C('E4', 186.00, 190.32, desub=True, vo=True, z0=1.0, z1=1.05),
    C('E5', 192.32, 193.88, cx=340, desub=True, vo=True),
    C('E6', 194.20, 195.72, desub=True, vo=True, z0=1.0, z1=1.04),
    # ---- ENDING: the turn and the reveal ---------------------------------------------------------------
    C('F1', 172.00, 176.48, desub=True, vo=True, z0=1.0, z1=1.1, grade='cold'),
    C('F2', 181.24, 183.16, cx=392, z0=1.0, z1=1.12, grade='cold'),
    dict(id='F3', kind='freeze', dur=3.44, a=82.92, cx=388, cy=168, z0=1.1, z1=1.22, desub=True),
    dict(id='F4', kind='endcard', dur=3.60, a=61.60),
]

# voice laid over a different picture: (clip, offset into clip, source in, source out)
VOICE_OVER = [('EX', 0.25, 166.05, 167.50)]


def build():
    """Give every clip its output start/end (seconds, snapped to frames)."""
    t = 0
    for c in CLIPS:
        if c['kind'] == 'src':
            n = int(round((c['b'] - c['a']) / c['speed'] * FPS))
        else:
            n = int(round(c['dur'] * FPS))
        c['f0'], c['n'] = t, n
        c['t0'], c['t1'] = t / FPS, (t + n) / FPS
        t += n
    return t


TOTAL_FRAMES = build()
DURATION = TOTAL_FRAMES / FPS
BY_ID = {c['id']: c for c in CLIPS}


def T(cid, src_t=None, off=0.0):
    """Output time of a source time inside a clip (or the clip start + off)."""
    c = BY_ID[cid]
    if src_t is None:
        return c['t0'] + off
    return c['t0'] + (src_t - c['a']) / c['speed'] + off


def TE(cid, off=0.0):
    return BY_ID[cid]['t1'] + off


# ---- subtitles: (clip, source start, source end, text, speaker) ---------------------------------------
Z, S4 = 'zhang', 'sijiuye'
SUBS = [
    ('B1', 9.80, 11.40, '也不知道你能不能孵出来', Z),
    ('B2a', 19.66, 20.70, '不是吧？', Z),
    ('B2b', 21.40, 22.70, '怎么裂了！', Z),
    ('B4', 27.00, 28.55, '这这……这咋整', Z),
    ('B4', 28.78, 30.04, '没接生过鹰啊！', Z),
    ('B8', 55.62, 57.20, '我也有鹰了', Z),
    ('D3', 93.20, 94.50, '这才几天啊', Z),
    ('D3', 94.60, 95.68, '就长这么大了', Z),
    ('D4', 96.96, 98.95, '四舅爷，您见多识广', Z),
    ('D4', 99.02, 100.64, '瞧瞧，这什么品种？', Z),
    ('D5', 100.70, 101.75, '看不懂', S4),
    ('D5', 101.88, 102.92, '就是个畜生', S4),
    ('D7', 116.90, 118.68, '像你这么宠着溺着', S4),
    ('D7', 118.74, 120.72, '同吃同睡，当猫养', S4),
    ('D8', 120.98, 122.76, '早晚得把这鹰给废了', S4),
    ('D9', 134.26, 136.60, '我这个当爹的，讲究自由生长', Z),
    ('D9', 136.72, 137.92, '兴趣发挥', Z),
    ('E4', 187.36, 190.25, '这可是小爷我最后一个泡泡糖啊！', Z),
    ('E5', 192.60, 193.88, '这性子随我', Z),
    ('E6', 194.40, 195.50, '随我', Z),
    ('F1', 172.15, 174.20, '不是所有人都能玩鹰', S4),
    ('F1', 174.78, 176.48, '小心鹰把你玩了', S4),
]
SUBS_ABS = [(T(c, a), T(c, b), txt, who) for c, a, b, txt, who in SUBS]
SUBS_ABS.append((T('EX', off=0.45), T('EX', off=1.7), '小白，吃', Z))

# ---- headlines (top of the canvas): (start, end, line1, line2); *x* marks highlighted words -------------
HEADLINES = [
    (0.0, T('H3'), '把*鹰*当*猫*养', '是种什么体验？'),
    (T('H3'), T('CARD'), '事情要从', '一颗*鹰蛋*说起'),
    (T('CARD'), T('E1'), '*几天后*', '画风逐渐跑偏…'),
    (T('E1'), T('F1'), '“自由生长”', '的*后果*'),
    (T('F1'), T('F3'), '可四舅爷', '*话里有话*'),
    (T('F3'), T('F4'), '谁也没想到', '它的*真实身份*是…'),
]

# ---- archive card (below the subtitles): (start, breed text, method text, emphasis) ----------------------
CARD_STATES = [
    (T('B8', 56.3), '？？？', '——'),
    (T('D7', 120.05), '？？？', '当猫养'),
    (T('F3', off=2.05), '海东青', '当猫养'),
]
CARD_END = T('F4')

# ---- stickers (花字): dicts; x, y are in window coordinates (1080 x 720) --------------------------------
def ST(t0, t1, text, x, y, style='pop', size=78, rot=-6, color='yellow', anim='pop', **kw):
    d = dict(t0=t0, t1=t1, text=text, x=x, y=y, style=style, size=size, rot=rot, color=color, anim=anim)
    d.update(kw)
    return d


POP_SRC = 185.74     # the beak hits the bubble
STICKERS = [
    # hook
    ST(T('H1', off=0.25), T('H1', POP_SRC), '这是一只鹰（真的）', 300, 96, size=60, rot=-4, color='white'),
    ST(T('H1', POP_SRC), T('H2', off=0.5), '啪！', 560, 300, style='burst', size=150, rot=-10),
    ST(T('H2', off=0.3), TE('H2'), '受害者：张保庆', 700, 600, style='tag', size=58, rot=-3),
    # act 1
    ST(T('B1', off=0.2), TE('B1'), '捡回来的鹰蛋 ↓', 330, 430, size=54, rot=-5, color='white', anim='fade'),
    ST(T('B2b', off=0.05), TE('B2b'), '？！', 850, 150, size=130, rot=12),
    ST(T('B3', off=0.15), TE('B3'), '咔——', 300, 190, size=120, rot=-12, color='white', shake=6),
    ST(T('B4', 27.6), TE('B4'), '新手奶爸·在线慌张', 540, 110, size=70, rot=-3),
    ST(T('B5', off=0.3), TE('B5'), '破壳！', 250, 150, size=100, rot=-8),
    ST(T('B6', off=0.25), TE('B6'), '丑是丑了点…', 760, 130, size=62, rot=5, color='white'),
    ST(T('B8', 56.3), TE('B8'), '喜当爹', 830, 200, style='stamp', size=96, rot=-14),
    # card
    ST(T('CARD', off=0.05), TE('CARD'), '几天后', 540, 330, style='title', size=190, rot=0, anim='slam'),
    # act 2
    ST(T('D1', off=0.08), TE('D1'), '？？？', 790, 170, size=130, rot=10),
    ST(T('D1', off=0.5), TE('D1'), '馒头成精了？', 700, 420, size=66, rot=-4, color='white'),
    ST(T('D2', off=0.1), TE('D2'), '说好的鹰呢', 560, 110, size=88, rot=-4),
    ST(T('D3', off=0.35), T('D3', 94.5), '鹰 ↘', 515, 200, size=74, rot=-6, color='yellow', anim='pop'),
    ST(T('D5', 101.2), TE('D5'), '鉴定结果：看不懂', 310, 108, style='stamp', size=62, rot=-8),
    ST(T('D6', off=0.3), TE('D6'), '你礼貌吗？', 800, 150, style='bubble', size=64, rot=4),
    ST(T('D7', 120.05), TE('D7'), '当·猫·养', 540, 130, size=120, rot=-4, anim='slam'),
    ST(T('D9', 134.7), T('D9', 136.6), '↙ 鹰爹本爹', 840, 150, size=58, rot=5, color='white'),
    ST(T('D9', 136.8), TE('D9'), '育儿理念：放养', 790, 150, style='stamp', size=62, rot=-8),
    # act 3
    ST(T('E1', off=0.3), TE('E1'), '同睡 ✓', 800, 170, size=96, rot=8),
    ST(T('E2', off=0.3), TE('E2'), '叫醒服务（窒息版）', 560, 620, size=64, rot=-3, color='white'),
    ST(T('EX', off=0.3), TE('EX'), '同吃 ✓', 220, 150, size=96, rot=-8),
    ST(T('EX', off=0.9), TE('EX'), '等等，这是生肉', 780, 560, size=54, rot=3, color='white'),
    ST(T('E3', off=0.1), T('E3', POP_SRC), '兴趣发挥 ing', 320, 100, size=64, rot=-4, color='white'),
    ST(T('E3', POP_SRC), T('E4', off=0.55), '啪！', 560, 300, style='burst', size=150, rot=-10),
    ST(T('E4', off=0.7), T('E4', 187.3), '泡泡糖 −1', 800, 170, size=68, rot=6, color='pink'),
    ST(T('E6', 194.5), TE('E6'), '亲生的无疑', 300, 130, style='stamp', size=70, rot=-10),
    # ending
    ST(T('F2', off=0.25), TE('F2'), '毕竟…是猛禽', 300, 130, size=66, rot=-4, color='white', anim='fade'),
]

# ---- reveal text (drawn inside the window on the frozen frame) --------------------------------------------
REVEAL = [
    (T('F3', off=0.20), '这只被当猫养的白团子', 84, 62, 'white'),
    (T('F3', off=1.10), '其实是鹰中最难得的白鹰', 170, 62, 'white'),
    (T('F3', off=2.05), '海东青', 570, 230, 'gold'),
]

# ---- effects -----------------------------------------------------------------------------------------
FLASHES = [(T('H1', POP_SRC), 0.5), (T('D1'), 0.85), (T('E3', POP_SRC), 0.5), (T('F3'), 0.7),
           (T('F3', off=2.05), 0.5), (T('B3'), 0.25)]
SHAKES = [(T('H1', POP_SRC), 0.25, 14), (T('D1'), 0.3, 18), (T('B3', off=0.1), 0.5, 7), (T('E3', POP_SRC), 0.25, 14),
          (T('D7', 120.05), 0.2, 10), (T('F3', off=2.05), 0.3, 16), (T('CARD', off=0.05), 0.2, 10)]

# ---- music cues (output time) ---------------------------------------------------------------------------
MUSIC = dict(
    hook=(0.0, T('H3')),                 # Fluffing a Duck from its first downbeat
    rewind=(T('H3'), T('B1')),           # the same bars played backwards, twice as fast
    sneaky=(T('B1'), T('D1')),           # Sneaky Snitch from the top
    fluff=(T('D1'), T('F1')),            # Fluffing a Duck from the top; tape-stop at the end
    drone=(T('F1'), T('F3')),
    finale=(T('F4'), DURATION),          # last bar of Fluffing a Duck
)

if __name__ == '__main__':
    for c in CLIPS:
        print(f"{c['id']:5s} {c['t0']:6.2f}-{c['t1']:6.2f} ({c['t1'] - c['t0']:.2f})  "
              f"src {c.get('a', 0):7.2f}-{c.get('b', 0):7.2f} x{c.get('speed', 1)}")
    print('duration', DURATION)
    d1 = T('D1')
    print('D9 starts %.2f after the fluffball music; re-entry 1 at %.2f' % (T('D9') - d1, FAD_REENTRY_1 - FAD_START))
    print('E4 starts %.2f after the fluffball music; re-entry 2 at %.2f' % (T('E4') - d1, FAD_REENTRY_2 - FAD_START))
    print('hook pop at %.2f; beats of %.4f -> %.2f beats' % (T('H1', POP_SRC), FAD_BEAT, T('H1', POP_SRC) / FAD_BEAT))
