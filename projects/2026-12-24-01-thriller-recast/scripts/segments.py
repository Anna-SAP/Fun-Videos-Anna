"""The plan: which source frames go into which generation segment.

Source: 1280x720, 30 fps, 1687 frames (0..1686). Frame numbers below are 0-based source frames.

Every segment is re-timed to 24 fps before upload (one source frame = one uploaded frame), because the
edit model returns 24 fps: this keeps a 1:1 mapping between source frames and generated frames, so the
result can be laid back on the original 30 fps timeline without dropped or doubled frames.
Each segment is a whole number of seconds at 24 fps and at most 10 s.

  first, last : source frames (inclusive)
  pad         : copies of the last frame appended (the model's output lags the input by a frame or two,
                so a segment that ends on a cut needs spare frames at its tail)
A segment that ends inside a continuous shot overlaps the next one instead of padding.
"""

SRC_FRAMES = 1687
SRC_FPS = 30
GEN_FPS = 24

# shot table (hard cuts measured from the frame-difference profile). Four transitions are not clean cuts:
# one frame is a mix of the last frame of the outgoing shot and the first frame of the incoming shot.
# Those frames belong to no shot here; they are rebuilt at the end from their two finished neighbours.
SHOTS = [
    ('S0', 0, 43, 'man alone, cinema lobby (no woman)'),
    ('S1', 45, 116, 'close-up of the woman'),
    ('S2', 117, 256, 'wide: both walking'),
    ('S3', 258, 631, 'medium two-shot, she crosses her arms'),
    ('S4', 633, 1007, 'wide dolly: both walking through fog'),
    ('S5', 1008, 1082, 'over her shoulder, she turns to profile'),
    ('S6', 1083, 1104, 'wide'),
    ('S7', 1106, 1141, 'close-up, she laughs'),
    ('S8', 1142, 1222, 'wide: he dances around her'),
    ('S9', 1223, 1238, 'over her shoulder'),
    ('S10', 1239, 1273, 'close-up, hand to her face'),
    ('S11', 1274, 1531, 'wide: dancing, he takes her by the shoulders'),
    ('S12', 1532, 1686, 'close two-shot'),
]

# mixed transition frames: frame -> approximate share of the previous frame (measured again at assembly)
BLENDS = {44: 0.74, 257: 0.77, 632: 0.59, 1105: 0.63}

# a mixed frame that falls inside a segment is uploaded as a copy of the clean frame before it, so the
# model sees a plain cut (its output for that frame is not used)
UPLOAD_SUBST = {1105: 1104}

SEGMENTS = [
    # name, first, last, pad
    ('G01', 45, 256, 4),      # S1 + S2            216 f = 9 s
    ('G02', 258, 473, 0),     # S3 first part      216 f = 9 s
    ('G03', 445, 631, 5),     # S3 second part     192 f = 8 s   (overlaps G02 on 445..473)
    ('G04', 633, 848, 0),     # S4 first part      216 f = 9 s
    ('G05', 820, 1007, 4),    # S4 second part     192 f = 8 s   (overlaps G04 on 820..848)
    ('G06', 1008, 1141, 10),  # S5 + S6 + S7       144 f = 6 s
    ('G07', 1142, 1273, 12),  # S8 + S9 + S10      144 f = 6 s
    ('G08', 1274, 1417, 0),   # S11 first part     144 f = 6 s
    ('G09', 1396, 1531, 8),   # S11 second part    144 f = 6 s   (overlaps G08 on 1396..1417)
    ('G10', 1532, 1686, 13),  # S12                168 f = 7 s
]


def seg(name):
    for s in SEGMENTS:
        if s[0] == name:
            return s
    raise KeyError(name)


def n_frames(s):
    return s[2] - s[1] + 1 + s[3]


if __name__ == '__main__':
    tot = 0
    for s in SEGMENTS:
        n = n_frames(s)
        assert n % GEN_FPS == 0 and n // GEN_FPS <= 10, s
        tot += n // GEN_FPS
        print(f'{s[0]}  src {s[1]:4d}..{s[2]:4d}  +{s[3]:2d} pad  = {n:3d} f = {n // GEN_FPS:2d} s')
    print('total seconds to generate:', tot)

# Shots the tracker follows in two parts (film frame where the second part starts): in S12 the two cross and
# the man is hidden almost completely around frame 1580. A tracker follows somebody into such a moment much
# better than out of it, so each side of it is tracked towards it (seg_sam2.py --cut).
TRACK_CUTS = {'S12': 1581}
