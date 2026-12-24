#!/usr/bin/env python3
"""Prompts for the ten edit runs (Kling 4.0 Video Edit: @Video1 + reference images @Image1..).

  prompts.py [NAME]      print one prompt, or write all of them to work/prompts/NAME.txt

Reference images, in this order for every run:
  @Image1  the new performer, head and shoulders (identity: face, glasses, two buns + long hair)
  @Image2  the new performer, full body, front and back, wearing the outfit of the woman in the source video
  @Image3  the new performer in this film's night lighting (a still: first the prepared key frame, later a frame of an
           already finished segment)
  @Image4  (segments after the first) the finished frame this clip has to connect to: the last frame of
           the previous segment, or the same moment of the shot when a shot is split in two
"""
import os
import sys

LOOK = (
    "Edit @Video1: replace ONLY the woman in the blue leopard-print outfit with the woman from @Image1. "
    "Change nothing else.\n\n"
    "Her look, from the very first frame to the very last frame: the face of @Image1 (same facial features), "
    "thin round wire-rimmed glasses, dark hair worn in two small buns on top of her head with the rest of her "
    "long straight hair hanging loose down her back and over her shoulders, and the slim build and body "
    "proportions shown in @Image2. At no moment does she have curly or voluminous hair. She wears exactly the "
    "outfit of @Image2 (front and back view): cropped dark-blue jacket with light-blue leopard-print panels and "
    "rolled sleeves, red top, red sash at the waist, light-blue leopard-print cropped trousers, red high-heeled "
    "pumps, and small round red earrings (not hoop earrings). @Image3 shows her in this film's blue night light."
)
ACT = (
    "She does exactly what the woman in @Video1 does, frame for frame: the same position in the picture, the "
    "same poses, steps, turns, arm and hand gestures, head movements, expressions and timing, and the same "
    "interaction and eye contact with the man. {scene}"
)
SAME = (
    "Her identity is identical in every frame and in every shot of the clip: same face, same glasses, same two "
    "buns and long hair, same outfit. No morphing, no drifting, no second version of her."
)
KEEP = (
    "Keep everything else exactly as in @Video1: the man in the red leather jacket and red trousers is untouched "
    "(his face, hair, clothes, movements and position), and so are the night street, the fog, the lighting and "
    "colours, the camera movement and framing, and every cut, which stays on the same frame."
)
CLEAN = (
    "Remove all on-screen text: the lyric subtitles at the bottom and the two small watermarks, leaving clean "
    "picture behind them. Do not add any people, objects or text."
)
LINK_CUT = (
    "@Image4 is the last frame of the previous clip of the same film: she must look exactly like that here "
    "(same face, glasses, hair and outfit)."
)
LINK_SAME_SHOT = (
    "@Image4 is the first frame of this clip as it has to look after the edit: start exactly from it and keep "
    "that look."
)

SCENES = {
    'G01': ("The clip starts with a close-up of her face as she looks at the man off-screen with a slight smile, "
            "then cuts to a wide shot: she walks along the street in her red heels while the man dances beside "
            "her.", None),
    'G02': ("One medium two-shot: she stands on the left with her arms crossed, watching the man on the right "
            "and smiling while he sings to her.", LINK_CUT),
    'G03': ("One medium two-shot, continuing: she stands on the left with her arms crossed, watching the man on "
            "the right, smiling and laughing while he sings to her.", LINK_SAME_SHOT),
    'G04': ("One wide tracking shot on a foggy street: the two walk toward the camera, she walks steadily in her "
            "red heels while the man dances around her.", LINK_CUT),
    'G05': ("One wide tracking shot on a foggy street, continuing: she keeps walking in her red heels while the "
            "man dances around her.", LINK_SAME_SHOT),
    'G06': ("Three shots: first she is seen from behind in the foreground (the back of her head with the two "
            "buns and long hair, and the back of her jacket) while the man crouches in front of her, and she "
            "turns her head to profile; then a wide shot of the two walking; then a close-up of her laughing.",
            LINK_CUT),
    'G07': ("Three shots: a wide shot in which she stands and steps beside the man while he dances; a short "
            "shot from behind her shoulder with the man facing her, in which she turns and raises her hand; "
            "then a close-up in which she smiles and raises her hand to her face.", LINK_CUT),
    'G08': ("One wide shot on a wet, back-lit street: she walks and moves along with the man while he dances "
            "next to her.", LINK_CUT),
    'G09': ("One wide shot on a wet, back-lit street, continuing: she walks while the man dances, then he takes "
            "her by the shoulders from behind.", LINK_SAME_SHOT),
    'G10': ("One close two-shot: the two move quickly through the frame, then she is on the left, close to the "
            "man, laughing and looking at him.", LINK_CUT),
}


def prompt(name):
    scene, link = SCENES[name]
    parts = [LOOK, ACT.format(scene=scene)]
    if link:
        parts.append(link)
    parts += [SAME, KEEP, CLEAN]
    return '\n\n'.join(parts)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        print(prompt(sys.argv[1]))
    else:
        out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'prompts')
        os.makedirs(out, exist_ok=True)
        for n in SCENES:
            open(f'{out}/{n}.txt', 'w').write(prompt(n) + '\n')
            print(n, len(prompt(n)), 'chars')
