#!/usr/bin/env python3
"""Build the soundtrack of the 天坑鹰猎 promo short.

  audio.py VOCALS.wav NO_VOCALS.wav FLUFFING.mp3 SNEAKY.mp3 OUT.wav

Four buses, all cut from edl.py:
  dialogue  the separated dialogue stem of the source (the source's own score is left out), per clip,
            each spoken clip levelled to the same loudness
  foley     the source's non-dialogue stem high-passed at 1.8 kHz: keeps beak, wing and chirp sounds,
            drops almost all of the original score
  music     Sneaky Snitch for the egg, Fluffing a Duck from the fluffball on; ducked 10 dB under speech
  sfx       synthesised here: pops, bloops, cracks, a boing, risers, the reveal hit
"""
import sys

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt

import edl
from edl import T, TE, FPS

SR = 48000
voc_p, nov_p, fad_p, ss_p, out_p = sys.argv[1:6]
N = int(edl.DURATION * SR)
rng = np.random.RandomState(3)


def load(p, mono=False):
    y, _ = librosa.load(p, sr=SR, mono=mono)
    return y if mono else (np.stack([y, y]) if y.ndim == 1 else y)


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-9)


def gain_to(x, target_db):
    return x * 10 ** ((target_db - db(x)) / 20)


def fade(x, fi=0.012, fo=0.012):
    x = x.copy()
    a, b = int(fi * SR), int(fo * SR)
    n = x.shape[-1]
    if a and n > a:
        x[..., :a] *= np.linspace(0, 1, a)
    if b and n > b:
        x[..., -b:] *= np.linspace(1, 0, b)
    return x


def put(bus, x, t, g=1.0):
    i = int(round(t * SR))
    if x.ndim == 1:
        x = np.stack([x, x])
    if i < 0:
        x, i = x[:, -i:], 0
    n = min(x.shape[1], N - i)
    if n > 0:
        bus[:, i:i + n] += x[:, :n] * g


def active_db(x, thr=-42):
    m = x.mean(0)
    hop = int(0.02 * SR)
    e = np.array([np.sqrt(np.mean(m[i:i + hop] ** 2)) for i in range(0, len(m) - hop, hop)])
    d = 20 * np.log10(e + 1e-9)
    act = d[d > thr]
    return 20 * np.log10(np.sqrt(np.mean((10 ** (act / 20)) ** 2))) if len(act) > 3 else None


# ------------------------------------------------------------------------------------------- dialogue / foley
voc = load(voc_p)
nov = load(nov_p)
foley_src = sosfilt(butter(4, 1800, 'hp', fs=SR, output='sos'), nov, axis=1)
dialog = np.zeros((2, N))
speech = np.zeros((2, N))        # spoken clips only: the side-chain that ducks the music
foley = np.zeros((2, N))
DIALOG_DB = -20.0


def cut(src, a, b):
    return src[:, int(a * SR):int(b * SR)]


for c in edl.CLIPS:
    if c['kind'] != 'src':
        continue
    if c['speed'] == 1.0 and not c['mute']:
        seg = cut(voc, c['a'], c['b'])
        if c['vo']:
            lv = active_db(seg)
            g = 10 ** ((DIALOG_DB - lv) / 20) if lv is not None else 1.0
            g = min(g, 6.0)
            print(f"{c['id']:4s} speech {lv:6.1f} dB -> gain {20 * np.log10(g):+5.1f} dB")
        else:
            g = 0.9
        put(dialog, fade(seg, 0.015, 0.05), c['t0'], g)
        if c['vo']:
            put(speech, fade(seg, 0.015, 0.05), c['t0'], g)
    if c['foley']:
        seg = cut(foley_src, c['a'], c['b'])
        if c['speed'] != 1.0:
            seg = librosa.resample(seg, orig_sr=SR, target_sr=int(SR / c['speed']))
        put(foley, fade(seg, 0.02, 0.03), c['t0'], 1.5)
for cid, off, a, b in edl.VOICE_OVER:
    seg = cut(voc, a, b)
    for bus in (dialog, speech):
        put(bus, fade(seg, 0.03, 0.05), T(cid, off=off), 10 ** ((DIALOG_DB + 1 - active_db(seg)) / 20))

# ------------------------------------------------------------------------------------------------- music
fad = gain_to(load(fad_p), -19.0)
ss = gain_to(load(ss_p), -19.0)
music = np.zeros((2, N))

t0, t1 = edl.MUSIC['hook']
put(music, fade(cut(fad, edl.FAD_START, edl.FAD_START + (t1 - t0)), 0.005, 0.03), t0)

t0, t1 = edl.MUSIC['rewind']                       # the bars just heard, backwards and twice as fast
rev = cut(fad, edl.FAD_START, edl.FAD_START + T('H3'))[:, ::-1]
rev = librosa.resample(rev, orig_sr=SR, target_sr=int(SR * (t1 - t0) / T('H3')))
rev = rev[:, :int((t1 - t0) * SR)]
trem = 0.75 + 0.25 * np.sin(2 * np.pi * 17 * np.arange(rev.shape[1]) / SR)
put(music, fade(rev * trem, 0.02, 0.06), t0, 0.85)

t0, t1 = edl.MUSIC['sneaky']
put(music, fade(cut(ss, 0.0, t1 - t0), 0.005, 0.03), t0, 0.95)

t0, t1 = edl.MUSIC['fluff']                        # runs to the end of act 3, then the tape stops
STOP = 0.75
n_run = int((t1 - t0 - 0.1) * SR)
n_stop = int(STOP * SR)
rate = np.concatenate([np.ones(n_run), np.linspace(1, 0, n_stop) ** 1.3])
pos = edl.FAD_START * SR + np.cumsum(rate)
pos = np.clip(pos, 0, fad.shape[1] - 2)
i0 = pos.astype(int)
fr = pos - i0
seg = fad[:, i0] * (1 - fr) + fad[:, i0 + 1] * fr
seg[:, -n_stop:] *= np.linspace(1, 0.0, n_stop) ** 0.5
put(music, fade(seg, 0.005, 0.02), t0)

t0, t1 = edl.MUSIC['finale']
put(music, fade(cut(fad, edl.FAD_LAST_BAR, edl.FAD_LAST_BAR + (t1 - t0) + 0.2), 0.01, 0.35), t0, 0.92)

# duck the music under speech
m = np.abs(speech).max(0)
hop = int(0.01 * SR)
e = np.array([np.sqrt(np.mean(m[i:i + hop] ** 2)) for i in range(0, N, hop)])
gate = (20 * np.log10(e + 1e-9) > -40).astype(float)
gate = np.maximum.reduce([np.roll(gate, k) for k in range(-12, 26)])      # look ahead 0.12 s, hold 0.25 s
env = np.zeros_like(gate)
v = 0.0
for i, g in enumerate(gate):
    v += (g - v) * (0.22 if g > v else 0.045)
    env[i] = v
env = np.interp(np.arange(N), np.arange(len(env)) * hop, env)
music *= 1 - 0.70 * env                                                     # about -10.5 dB under speech


# -------------------------------------------------------------------------------------------------- sfx
def tt(d):
    return np.arange(int(d * SR)) / SR


def sweep(f0, f1, d, exp=True):
    t = tt(d)
    f = f0 * (f1 / f0) ** (t / d) if exp else f0 + (f1 - f0) * t / d
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def lp_noise(d, cutoff):
    return sosfilt(butter(2, cutoff, 'lp', fs=SR, output='sos'), rng.randn(int(d * SR)))


def hp_noise(d, cutoff):
    return sosfilt(butter(2, cutoff, 'hp', fs=SR, output='sos'), rng.randn(int(d * SR)))


def pop():
    d = 0.16
    y = sweep(1300, 180, d) * np.exp(-tt(d) / 0.022)
    y[:int(0.004 * SR)] += hp_noise(0.004, 2500) * 0.9
    y += 0.5 * np.concatenate([lp_noise(0.05, 900) * np.exp(-tt(0.05) / 0.012), np.zeros(len(y) - int(0.05 * SR))])
    return y


def bloop(f=520):
    d = 0.13
    return sweep(f, f * 1.9, d) * np.exp(-tt(d) / 0.035) * np.minimum(1, tt(d) / 0.004)


def thud():
    d = 0.22
    y = sweep(170, 55, d) * np.exp(-tt(d) / 0.05)
    y[:int(0.03 * SR)] += lp_noise(0.03, 1800) * np.exp(-tt(0.03) / 0.008) * 0.6
    return y


def boing():
    d = 0.75
    t = tt(d)
    f = 150 + 300 * np.exp(-t * 5) + 55 * np.sin(2 * np.pi * 10 * t) * np.exp(-t * 2.5)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * np.exp(-t * 4.2)
    return y * np.minimum(1, t / 0.004)


def whoosh(d=0.4, lo=300, hi=5000, up=True):
    n = int(d * SR)
    x = rng.randn(n)
    y = np.zeros(n)
    v = 0.0
    for i in range(n):
        p = i / n
        fc = lo * (hi / lo) ** (p if up else 1 - p)
        a = 1 - np.exp(-2 * np.pi * fc / SR)
        v += a * (x[i] - v)
        y[i] = v
    return y * np.sin(np.pi * np.arange(n) / n) ** 1.5


def riser(d=1.1):
    t = tt(d)
    y = sweep(180, 1500, d) * (t / d) ** 2 * 0.5
    y += whoosh(d, 400, 7000) * 0.9 * (t / d)
    roll = np.zeros(len(t))                                # an accelerating tick roll
    k, gap = 0.0, 0.16
    while k < d - 0.02:
        i = int(k * SR)
        tick = hp_noise(0.02, 1500) * np.exp(-tt(0.02) / 0.004)
        roll[i:i + len(tick)] += tick[:len(roll) - i] * (0.3 + 0.7 * k / d)
        k += gap
        gap = max(0.03, gap * 0.86)
    return y + roll * 0.7


def crack():
    y = np.zeros(int(0.32 * SR))
    for k in range(5):
        i = int(rng.uniform(0, 0.2) * SR) if k else 0
        dd = rng.uniform(0.006, 0.02)
        b = hp_noise(dd, 2200) * np.exp(-tt(dd) / (dd / 4)) * rng.uniform(0.5, 1.0)
        y[i:i + len(b)] += b
    y[:int(0.05 * SR)] += sweep(900, 300, 0.05) * np.exp(-tt(0.05) / 0.01) * 0.5
    return y


def bell(f=1320, d=1.0, parts=((1, 1.0), (2.0, 0.5), (3.01, 0.3), (4.2, 0.18))):
    t = tt(d)
    return sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t / (d / (3 + m))) for m, a in parts) * np.minimum(1, t / 0.002)


def boom(d=1.4):
    t = tt(d)
    y = sweep(85, 36, d) * np.exp(-t / 0.45)
    y[:int(0.12 * SR)] += lp_noise(0.12, 600) * np.exp(-tt(0.12) / 0.04) * 0.8
    return y * np.minimum(1, t / 0.003)


def gong(d=3.2):
    t = tt(d)
    y = np.zeros(len(t))
    for m, a, tau in ((1, 1.0, 1.3), (1.5, 0.5, 1.0), (2.0, 0.55, 0.9), (2.74, 0.3, 0.7), (3.76, 0.22, 0.5), (5.1, 0.12, 0.4)):
        y += a * np.sin(2 * np.pi * 146.8 * m * t + rng.rand() * 6) * np.exp(-t / tau)
    shim = sum(np.sin(2 * np.pi * f * t + rng.rand() * 6) * np.exp(-t / 0.9) for f in (2349, 2794, 3520, 4186, 4699))
    shim *= (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t)) * 0.07 * np.minimum(1, t / 0.05)
    return (y * 0.5 + shim) * np.minimum(1, t / 0.004)


def drone(d):
    t = tt(d)
    y = np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t + 1) + 0.35 * np.sin(2 * np.pi * 110.4 * t)
    y *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.45 * t)
    y += lp_noise(d, 260) * 0.5
    beat = np.zeros(len(t))
    k = 0.5
    while k < d - 0.5:                                    # a slow two-part heartbeat
        for off, a in ((0, 1.0), (0.23, 0.7)):
            b = sweep(70, 42, 0.2) * np.exp(-tt(0.2) / 0.06) * a
            i = int((k + off) * SR)
            beat[i:i + len(b)] += b[:len(beat) - i]
        k += 1.15
    return fade(y * 0.5 + beat * 1.6, 0.6, 0.15)


sfx = np.zeros((2, N))


def fx(x, t, g):
    """Place a synthesised effect, peak-normalised so g is its actual peak level."""
    put(sfx, x / (np.abs(x).max() + 1e-9), t, g)


pop_h, pop_e = T('H1', edl.POP_SRC), T('E3', edl.POP_SRC)
for tp in (pop_h, pop_e):
    fx(pop(), tp - 0.01, 0.55)
fx(whoosh(0.35, 500, 6000, up=False), T('H3') - 0.08, 0.5)
fx(whoosh(0.3, 400, 5000), T('B1') - 0.26, 0.5)
fx(crack(), T('B3') + 0.02, 0.4)
fx(crack(), T('B3') + 0.62, 0.3)
fx(crack(), T('B5') + 0.25, 0.3)
fx(riser(TE('CARD') - T('CARD')), T('CARD'), 0.34)
fx(boing(), T('D1'), 0.4)
fx(thud(), T('D1'), 0.4)
for i, s in enumerate(edl.STICKERS):                       # every sticker lands with a small sound
    if s['style'] == 'burst' or abs(s['t0'] - T('D1')) < 0.12:
        continue
    if s['style'] == 'stamp' or s['anim'] == 'slam':
        fx(thud(), s['t0'] + 0.05, 0.36)
    elif s['anim'] == 'pop':
        fx(bloop(480 + 70 * (i % 4)), s['t0'], 0.16)
fx(bell(1568, 0.7), edl.CARD_STATES[0][0], 0.16)
fx(bell(1760, 0.7), edl.CARD_STATES[1][0] + 0.05, 0.16)
# ending
t0, t1 = edl.MUSIC['drone']
fx(drone(t1 - t0), t0, 0.2)
fx(riser(1.2), t1 - 1.2, 0.2)
fx(boom(), T('F3'), 0.4)
fx(thud(), edl.REVEAL[0][0], 0.32)
fx(thud(), edl.REVEAL[1][0], 0.34)
fx(boom(1.8), edl.REVEAL[2][0], 0.42)
fx(gong(), edl.REVEAL[2][0], 0.36)
fx(bell(2093, 1.2), edl.REVEAL[2][0] + 0.02, 0.14)
fx(thud(), T('F4') + 0.14, 0.34)
fx(bloop(700), T('F4') + 1.46, 0.25)

mix = dialog + foley * 0.9 + music + sfx
mix = np.tanh(mix * 0.9) / 0.9                             # only rounds off the rare sum above full scale
print('buses dB: dialog %.1f foley %.1f music %.1f sfx %.1f | mix %.1f peak %.2f' % (
    db(dialog), db(foley), db(music), db(sfx), db(mix), np.abs(mix).max()))
sf.write(out_p, mix.T, SR, subtype='PCM_24')
if len(sys.argv) > 6:                                       # optional: write the buses for inspection
    for name, b in (('dialog', dialog), ('foley', foley), ('music', music), ('sfx', sfx)):
        sf.write(f'{sys.argv[6]}_{name}.wav', b.T, SR, subtype='PCM_16')
