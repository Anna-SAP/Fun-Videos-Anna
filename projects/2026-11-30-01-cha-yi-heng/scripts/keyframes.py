#!/usr/bin/env python3
"""Generate the stills: scene keyframes (gpt-image-2) and cut-out sprites on transparent ground (gpt-image-1.5).

  keyframes.py [--force] [NAME ...]

Nothing that has to hit a beat or hold still is painted here: no screen text, no cursor, no smoke, no tally
marks, no handwriting, no abacus. Those are drawn by the renderer. Usage is appended to work/keyframes/usage.jsonl.
"""
import base64, json, os, sys, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'keyframes')
CAP = 4.00   # USD, stop when the running estimate passes this

STYLE = (" Retro science fiction set in a small county records office at night, late 1980s: a monochrome CRT terminal, "
         "continuous dot-matrix printer paper, sheet-metal filing cabinets, a single desk lamp. Palette: a near-black "
         "ink-blue base; cold fluorescent cyan-green only where the CRT glows; warm amber-white only where the desk lamp "
         "falls. Shot on 35mm film, grainy, underexposed, restrained, unglamorous, documentary, not an advertisement, "
         "not a stock photo. No sunset, no palm trees, no cars, no city skyline, no purple or pink. No readable text, "
         "letters, numbers, logos or brand marks anywhere; any screen is blank and only glows; paper is blank. "
         "No visible faces: people are seen only from behind, as hands, or as a dark silhouette.")
MAN = ("a man about forty with short black hair, in a worn dark grey cotton work jacket, dark trousers and plain black "
       "cloth shoes, carrying one thick cloth-bound ledger")
WOMAN = "a woman with black hair tied low at the nape, in an indigo cotton jacket"
CUT = (" Isolated subject on a fully transparent background: no ground, no cast shadow, no glow, no halo, no backdrop, "
       "nothing else in the image. Photographic, 35mm film look. No text.")
HAND = (" seen from directly above. The forearm enters from the lower right corner of the image and the writing tip points "
        "to the upper left; the tip is the upper-leftmost point of the whole subject and is clearly visible, not hidden "
        "by fingers. Warm tungsten lamp light from the upper left, soft shading on the skin.")

K = {
 'K01': ('2', "Wide shot from behind and slightly above: " + WOMAN + " sits at a wooden desk in a dark archive room, seen "
         "from behind, bent over a large open ledger under a single tungsten desk lamp, the only warm light in the room. "
         "At the left end of the desk an old monochrome CRT terminal glows faint cyan-green, its screen blank. Tall "
         "sheet-metal filing cabinets recede into darkness on both sides; a stack of fan-fold printer paper on the floor. "
         "Her figure sits in the lower-middle of the frame with deep darkness above her." + STYLE),
 'K02': ('2', "Seen from behind: " + MAN + " open beside him, sits at a desk facing a monochrome CRT terminal whose blank "
         "screen glows cyan-green on his shoulders. In the upper right third of the frame there is one large plain window "
         "with a simple wooden frame divided into four panes; the glass is a flat, completely black rectangle, deep night "
         "outside, nothing visible through it, no curtains, no reflections. Filing cabinets on the left." + STYLE),
 'K03': ('2', "Straight-on view of a bare interior wall of an old county office at night, filling the entire frame: old "
         "dark blue-grey oil paint, slightly glossy, scuffed, with hairline cracks and a few patched areas. A warm desk "
         "lamp out of frame at the lower left throws a soft pool of amber light across the lower left of the wall, falling "
         "off to near black at the upper right. The wall is completely empty: no marks, no writing, no chalk, no posters, "
         "no nails, no objects, no shadows of people." + STYLE),
 'K04': ('2', "Three-quarter back view: " + MAN + ", closed and held under his left arm, has just risen from a wooden chair at "
         "a desk and is turning to leave. He is rim-lit by the cyan-green glow of a blank CRT terminal on the desk behind "
         "him; ahead of him a dark open doorway. On the desk a single warm desk lamp. His face is turned away and not "
         "visible." + STYLE),
 'K05': ('2', "Close-up from above: a woman's hand in an indigo cotton sleeve holds a small Chinese calligraphy brush and "
         "dips its tip into a shallow black stone inkwell full of glossy black ink on a worn wooden desk. Warm tungsten "
         "lamp light from the left, deep shadows. At the lower edge of the frame, part of an open ledger page with faint "
         "red vertical ruled lines and no writing on it." + STYLE),
 'K06': ('2', "Extreme macro photograph, side view, filling the frame: only the pointed hair tip of a small Chinese "
         "calligraphy brush, swollen with glossy wet black ink, hovering one centimetre above a sheet of blank "
         "cream-coloured old paper with two faint red vertical ruled lines. Nothing else is in the picture: no hand, no "
         "person, no room, no furniture, no screen. The brush tip is in the centre of the frame and takes up about a third "
         "of the frame height; the paper surface runs across the lower third. Warm tungsten lamp light from the left "
         "glints on the wet ink; the background above the paper is out-of-focus near-black ink blue; very shallow depth of "
         "field; 35mm film grain, underexposed. Nothing is written on the paper; no ink drops, no stains, no text."),
 'K07': ('2', "Side view at desk height: the profile of " + WOMAN + " sitting at a desk at night, as a pure dark "
         "silhouette against the warm glow of a desk lamp behind her, no facial features visible at all. Her right hand "
         "holds a calligraphy brush still in the air above an open ledger with blank pages. Far behind her, out of focus, "
         "the faint cyan-green glow of a blank CRT screen." + STYLE),
 'K08': ('2', "Straight-on view of an old Chinese grey-blue brick wall filling the entire frame edge to edge: weathered "
         "hand-made grey-blue bricks in running bond with pale lime mortar joints, a little moss green and ochre staining, "
         "soft warm late-afternoon light raking from the left so the bricks have real colour, volume and warmth. The wall "
         "is completely empty: no writing, no chalk marks, no posters, no windows, no objects, no plants. Photographic, "
         "35mm film, slightly underexposed. No text."),
 'K09': ('t', "A small old Chinese village house in front three-quarter view: walls of weathered grey-blue brick, a wooden "
         "plank door of warm brown wood, a dark grey tile roof, and one brick chimney on the roof with no smoke at all. "
         "Beside the house a bamboo pole with a few faded cotton clothes hung out to dry, and an old person in a blue "
         "cotton jacket sitting on a low stool by the door, seen from behind. Warm late-afternoon sunlight, full natural "
         "colour, solid and three-dimensional. The whole house is visible with a margin around it; the chimney top is "
         "well inside the frame." + CUT, '1536x1024'),
 'S01': ('t', "Full-body back view of " + MAN + " in his right hand at his side, walking away from the camera in mid-stride. "
         "A warm white light far ahead of him rims his shoulders, arms and legs, while his back keeps visible fabric "
         "detail and colour. The entire figure from head to shoes is in frame with a margin; the back of his head faces "
         "the camera, no face." + CUT, '1024x1536'),
 'S02': ('t', "Full-body back view of " + MAN + " in his right hand at his side, standing still and upright, feet slightly "
         "apart, facing directly away from the camera. A warm white light far ahead of him rims his shoulders, arms and "
         "legs, while his back keeps visible fabric detail and colour. The entire figure from head to shoes is in frame "
         "with a margin; the back of his head faces the camera, no face." + CUT, '1024x1536'),
 'S03': ('t', "Full-body view from behind of " + MAN + " in his right hand, standing with his back to the camera and "
         "turning his head and shoulders to look back over his right shoulder. He is backlit by a strong warm white light "
         "ahead of him: his face is in deep shadow, only the outline of his profile shows as a silhouette with a thin warm "
         "rim of light, no facial features. His jacket and trousers keep visible colour and fabric detail. The entire "
         "figure from head to shoes is in frame with a margin." + CUT, '1024x1536'),
 'S04': ('t', "Head-and-shoulders view from behind of a man about forty with short black hair in a worn dark grey cotton "
         "work jacket, turning his head to look back over his right shoulder. He is backlit by a strong warm white light "
         "ahead of him: his face is in deep shadow, only the outline of his profile (forehead, nose, chin) shows as a "
         "silhouette with a thin warm rim of light, no facial features, no eyes visible. The collar and shoulder of the "
         "jacket keep visible colour and fabric detail." + CUT, '1024x1024'),
 'S05': ('2', "Flat graphic silhouette, like a paper cut-out: a row of nine raised right arms with open hands, in suit "
         "sleeves, all raised straight up to the same height as in a show-of-hands vote, evenly spaced across the full "
         "width of the image, rising from the bottom edge. Pure solid black shapes on a pure white background. No heads, "
         "no faces, no bodies, no text, no shading, no gradients, no outlines.", '1536x1024'),
 'H1': ('t', "A woman's right hand in an indigo cotton sleeve holding a small Chinese calligraphy brush with a bamboo shaft "
        "and a dark pointed tip wet with black ink," + HAND + CUT, '1024x1024'),
 'H2': ('t', "A middle-aged man's right hand in a grey wool sleeve holding a black fountain pen with a steel nib," + HAND + CUT, '1024x1024'),
 'H3': ('t', "An old person's wrinkled right hand in a faded blue cotton sleeve holding a short yellow wooden pencil," + HAND + CUT, '1024x1024'),
 'H4': ('t', "A workman's right hand with chalk dust on the fingers, rolled-up khaki sleeve, holding a stick of white "
        "blackboard chalk," + HAND + CUT, '1024x1024'),
 'H5': ('t', "A small child's right hand in a red knitted sleeve gripping a thick orange wax crayon in a fist-like child's "
        "grip," + HAND + CUT, '1024x1024'),
 'P01': ('2', "Flat top-down scan of a single blank sheet of aged handmade Chinese paper filling the entire frame edge to "
         "edge: warm cream-ochre colour, visible long fibres, faint foxing spots and a few pale water stains, slightly "
         "uneven tone, evenly lit, no vignette. Completely blank: no lines, no writing, no stamps, no objects, no folds, "
         "no edges of the sheet visible.", '1024x1536'),
}
SIZE2 = '1088x1152'
PRICE = {'2': (5e-6, 30e-6), 't': (5e-6, 32e-6)}   # rough $/token (text in, image out); an estimate, not a bill


def call(name):
    kind, prompt = K[name][0], K[name][1]
    size = K[name][2] if len(K[name]) > 2 else SIZE2
    body = {'model': 'gpt-image-2' if kind == '2' else 'gpt-image-1.5', 'prompt': prompt, 'size': size, 'quality': 'medium'}
    if kind == 't':
        body['background'] = 'transparent'
    open(os.path.join(OUT, 'prompts', name + '.txt'), 'w').write(prompt)
    req = urllib.request.Request('https://api.openai.com/v1/images/generations', json.dumps(body).encode(),
                                 {'Authorization': 'Bearer ' + os.environ.get('OPENAI_API_KEY', 'x'), 'Content-Type': 'application/json'})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=400))
    except urllib.error.HTTPError as e:
        return name, 'HTTP %d %s' % (e.code, e.read().decode()[:300])
    p = os.path.join(OUT, name + '.png')
    if os.path.exists(p):
        v = 1
        while os.path.exists(os.path.join(OUT, f'{name}.v{v}.png')):
            v += 1
        os.rename(p, os.path.join(OUT, f'{name}.v{v}.png'))
    open(p, 'wb').write(base64.b64decode(d['data'][0]['b64_json']))
    u = d.get('usage') or {}
    cost = u.get('input_tokens', 0) * PRICE[kind][0] + u.get('output_tokens', 0) * PRICE[kind][1]
    open(os.path.join(OUT, 'usage.jsonl'), 'a').write(json.dumps({'name': name, 'model': body['model'], 'size': size, 'usage': u, 'usd_est': round(cost, 4)}) + '\n')
    return name, 'ok $%.3f' % cost


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    force = '--force' in sys.argv
    names = args or list(K)
    names = [n for n in names if force or not os.path.exists(os.path.join(OUT, n + '.png'))]
    spent = sum(json.loads(l)['usd_est'] for l in open(os.path.join(OUT, 'usage.jsonl'))) if os.path.exists(os.path.join(OUT, 'usage.jsonl')) else 0
    if spent > CAP:
        sys.exit('cap reached')
    with ThreadPoolExecutor(5) as ex:
        for n, r in ex.map(call, names):
            print(n, r, flush=True)
