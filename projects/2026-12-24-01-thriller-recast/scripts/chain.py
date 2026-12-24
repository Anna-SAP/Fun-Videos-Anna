#!/usr/bin/env python3
"""The still each segment is given as "the frame you have to connect to" (@Image4), cut from finished composites.

  chain.py            list what every segment needs and whether it can be exported yet
  chain.py NAME       export the link frame for segment NAME to work/chain/NAME_link.png

A segment that starts on a cut gets the last finished frame of the segment before it.
A segment that starts inside a shot (the shot was split in two) gets the finished frame of the very moment
it starts at, taken from the overlapping part of the segment before it.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from segments import SEGMENTS  # noqa: E402
from vlib import ROOT  # noqa: E402

COMP = os.environ.get('COMP_DIR') or f'{ROOT}/work/comp'
COMP = COMP if os.path.isabs(COMP) else f'{ROOT}/{COMP}'


def plan():
    out = {}
    for (pn, pf, pl, _), (n, f, l, _) in zip(SEGMENTS, SEGMENTS[1:]):
        same_shot = f <= pl
        out[n] = {'from': pn, 'frame': f if same_shot else pl, 'kind': 'same shot' if same_shot else 'previous clip'}
    return out


def export(name):
    p = plan()[name]
    src = f'{COMP}/{p["from"]}.mkv'
    first = [s for s in SEGMENTS if s[0] == p['from']][0][1]
    frame = p['frame']
    try:
        valid = json.load(open(f'{COMP}/{p["from"]}.json'))['valid']
        frame = min(frame, valid[1])                  # a clip that runs late does not reach its last frames
    except (FileNotFoundError, KeyError):
        pass
    os.makedirs(f'{os.path.dirname(COMP)}/chain', exist_ok=True)
    out = f'{os.path.dirname(COMP)}/chain/{name}_link.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf',
                    f"select='eq(n\\,{frame - first})',scale=in_color_matrix=bt709:in_range=tv:out_range=pc",
                    '-fps_mode', 'passthrough', '-frames:v', '1', '-pix_fmt', 'rgb24', out], check=True)
    print(f'{name}: {p["kind"]} -> frame {frame} of {p["from"]} -> {out}')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        export(sys.argv[1])
    else:
        for n, p in plan().items():
            ready = os.path.exists(f'{COMP}/{p["from"]}.mkv')
            print(f'{n}: needs frame {p["frame"]} of {p["from"]} ({p["kind"]}){"  [ready]" if ready else ""}')
