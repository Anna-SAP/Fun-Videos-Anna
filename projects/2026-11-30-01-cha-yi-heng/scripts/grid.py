"""The beat grid and the song's sections. Everything that cuts or moves on the beat reads this file.

Measured: 92.00 BPM, no drift (comb fit over five sections gives the same phase within 4 ms), bar 1 beat 1 at
0.085 s. One beat is 19.57 frames at 30 fps, so every time is rounded to a frame on its own: F(B(bar, beat)).
"""
FPS = 30
BPM = 92.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
T1 = 0.085
DUR = 245.28
import math
NFRAMES = math.ceil(DUR * FPS)   # 7359: the picture covers the whole audio stream


def B(bar, beat=1.0):
    """Seconds at bar (1-based), beat (1-based, may be fractional)."""
    return T1 + (bar - 1) * BAR + (beat - 1) * BEAT


def F(t):
    """Frame that starts closest to t."""
    return int(round(t * FPS))


def snap(t):
    """t snapped to the frame grid (what the viewer actually gets)."""
    return F(t) / FPS


def beats(t):
    """Beats since bar 1 beat 1 (float)."""
    return (t - T1) / BEAT


def cut_at(t, tol=0.10):
    """The beat a cut for a line starting at t goes on: the nearest beat if it is within tol after t,
    otherwise the last beat before t."""
    b = beats(t)
    import math
    nxt = math.ceil(b - 1e-9)
    if nxt * BEAT + T1 - t <= tol:
        return T1 + nxt * BEAT
    return T1 + math.floor(b + 1e-9) * BEAT


# ---- sections (bars) -------------------------------------------------------------------------------------
DRUMS = [(12, 74), (77, 92)]                 # kick on every beat: bars [a, b)
MUFFLE = [(28, 35), (58, 60), (68, 74)]      # highs filtered out: picture goes behind frosted glass
SWEEP = (35, 36)                             # bar 35: highs sweep back before chorus 1
BREAK = (74, 77)                             # drums and bass stop; 197.04 = bar 76 beat 3 fill
LOUD = (88, 92)                              # the four loudest bars


def in_bars(t, spans):
    return any(B(a) <= t < B(b) for a, b in spans)


def drums_on(t):
    return in_bars(t, DRUMS)


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, a, b):
    return smooth((t - a) / (b - a)) if b > a else float(t >= b)


def frost(t):
    """0 = clear, 1 = behind frosted glass (glow and highlights off)."""
    for a, b in MUFFLE:
        if B(a) <= t < B(b):
            return ramp(t, B(a), B(a) + 0.12)
    if B(*SWEEP[:1]) <= t < B(SWEEP[1]):
        return 1.0 - ramp(t, B(35), B(36) - 0.05) * 0.55      # comes back little by little, then opens at once
    return 0.0


def kick_phase(t):
    """(whole beats, eased fraction): the grid steps one cell per kick and settles within ~40% of the beat."""
    b = beats(t)
    import math
    n = math.floor(b)
    f = b - n
    e = 1 - (1 - min(1.0, f / 0.42)) ** 3
    return n, e


def pulse8(t, sharp=5.0):
    """Eighth-note pulse 1 -> 0 (bass / cursor tick), period 0.326 s."""
    import math
    x = (beats(t) * 2) % 1.0
    return math.exp(-sharp * x)


def tick_on(t, sub=2):
    """Cursor state: lit for the first half of every eighth (sub=2) or sixteenth (sub=4)."""
    return ((beats(t) * sub) % 1.0) < 0.5
