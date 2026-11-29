#!/usr/bin/env python3
"""A top's mock-up: the board rendered top-down by KiCad, square-on and to scale, turned as it sits, with the
generated top drawn over it as frosted acrylic, so the owner and a builder can see how the top lies on the board.
A part the top covers but shouldn't is marked: red for one taller than the standoffs, orange for one a builder
reaches. make.py writes one beside every generated top; run it with Tools/work/venv (it needs shapely and the
3D bodies tops.py reads).

  mockup.py REPO BOARD REV TOP.svg OUT.png [--enclosure]

The PNG carries the sha1 of everything it was made from (mockup_inputs in assembly.py) and the number of parts it
marks, so make.py --check needs neither KiCad's renderer nor the 3D tools to tell a stale or failing mock-up.
KiCad's renders are slow, so they are kept in Tools/work/renders, keyed by the PCB's bytes and KiCad's version.
"""
import hashlib, os, subprocess, sys, tempfile
CAD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CAD)
import assembly, tops, fusion  # noqa: E402
from cache import kicad_version, KC  # noqa: E402
from shapely.geometry import Polygon, Point, box as sbox  # noqa: E402
from shapely.ops import unary_union  # noqa: E402
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin  # noqa: E402

RENDERS = os.path.join(os.path.dirname(CAD), 'work', 'renders')
MARGIN = 14           # mm of the render kept round the board, for parts that overhang its edge
PX_PER_MM = 11        # the render's resolution, before the mock-up is scaled to WIDTH
WIDTH = 2000          # px: the widest a mock-up is saved, in 256 colours, about 250 KB (owner, 2026-11-29)
ACRYLIC = (255, 255, 255, 120)
SWATCH = (215, 220, 228, 255)
EDGE = (15, 20, 30, 255)
RED = (225, 30, 30, 190)
ORANGE = (245, 140, 0, 190)
INK, GREY = (22, 32, 44, 255), (70, 80, 95, 255)
FONT = '/System/Library/Fonts/Helvetica.ttc'


def strip_models(src, dst):
    """The PCB with its 3D models taken out: rendered, it shows only the board, whose box gives the render's scale."""
    t = open(src).read()
    out, i = [], 0
    while True:
        j = t.find('(model "', i)
        if j < 0:
            out.append(t[i:])
            break
        out.append(t[i:j])
        d, k = 0, j
        while True:
            if t[k] == '(':
                d += 1
            elif t[k] == ')':
                d -= 1
                if d == 0:
                    break
            k += 1
        i = k + 1
    open(dst, 'w').write(''.join(out))


def render(pcb, w_mm, h_mm):
    """(the render, k px/mm, (left, top) px of the board's back-left corner), the board as drawn in its PCB file.
    kicad-cli renders orthographic and frames the board's outline, so the bare board's box in the second render is
    the board's box in the first."""
    os.makedirs(RENDERS, exist_ok=True)
    key = hashlib.sha1(open(pcb, 'rb').read() + kicad_version().encode()).hexdigest()[:16]
    full, bare = f'{RENDERS}/{key}-full.png', f'{RENDERS}/{key}-bare.png'
    W, H = int(w_mm * PX_PER_MM) + 300, int(h_mm * PX_PER_MM) + 300
    s = min(1.0, 6000 / max(W, H))
    W, H = int(W * s), int(H * s)
    args = ['pcb', 'render', '--side', 'top', '--width', str(W), '--height', str(H), '--quality', 'basic',
            '--background', 'transparent', '--zoom', '1']
    if not os.path.exists(full):
        subprocess.run([KC, *args, '-o', full + '.tmp.png', pcb], capture_output=True, check=True)
        os.replace(full + '.tmp.png', full)
    if not os.path.exists(bare):
        with tempfile.TemporaryDirectory() as t:
            strip_models(pcb, t + '/bare.kicad_pcb')
            subprocess.run([KC, *args, '-o', bare + '.tmp.png', t + '/bare.kicad_pcb'], capture_output=True, check=True)
        os.replace(bare + '.tmp.png', bare)
    im = Image.open(full).convert('RGBA')
    bb = Image.open(bare).getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    k = ((bb[2] - bb[0]) / w_mm + (bb[3] - bb[1]) / h_mm) / 2
    return im, k, (bb[0], bb[1])


def board_image(q, g):
    """The render cropped to the board and MARGIN (plus an enclosure's growth g) round it, turned as the board sits.
    Returns (image, k): the top's own (0, 0) is at (MARGIN*k, MARGIN*k)."""
    e = q.data['edge_box']
    w, h = e[2] - e[0], e[3] - e[1]
    im, k, (bx, by) = render(q.pcb, w, h)
    m = (MARGIN + g) * k
    crop = im.crop((int(round(bx - m)), int(round(by - m)), int(round(bx + w * k + m)), int(round(by + h * k + m))))
    if q.rot:
        crop = crop.rotate(-q.rot, expand=True)
    bg = Image.new('RGBA', crop.size, (236, 239, 243, 255))
    bg.alpha_composite(crop)
    return bg, k


def part_shape(path, g):
    """A top's SVG as shapely, in the board's frame as placed (back-left at 0, 0): (acrylic, outline)."""
    p = fusion.read(path)
    T = lambda x, y: (x - g, y - g)
    outline = Polygon([T(x, y) for x, y in p.outline.points]).buffer(0)
    cuts = [Polygon([T(x, y) for x, y in c.points]).buffer(0) for c in p.cutouts]
    holes = [Point(*T(h.x, h.y)).buffer(h.d / 2, quad_segs=24) for h in p.holes]
    return outline.difference(unary_union(cuts + holes)), outline


def problems(t, acrylic):
    """[(kind, ref, shape)]: tall parts the acrylic covers (red), and parts a builder reaches that it covers (orange)."""
    out = []
    named = {r for o in t.spec.get('openings', []) for r in o.get('refs', [])}
    # a part the top gives a round hole on purpose (a reset button, a trimmer) is reached through that hole
    holed = {r for h in t.holes for r in h['refs']} | {h['ref'] for h in t.spec.get('holes', [])}
    # a part screwed to the top through its own drilled pads (the DEV LCD Board's TFT) sits against its underside on
    # purpose, with only its screen through the window
    fastened = {h['ref'] for h in t.spec.get('holes', []) if 'pads' in h}
    for p in t.q.data['parts']:
        if p['side'] != 'F' or p['ref'] in fastened:
            continue
        if p['slice'] is not None:
            c = sbox(*t.tb(p['slice'])).intersection(acrylic)
            if c.area > 0.5:
                out.append(('tall', p['ref'], c))
                continue
        kind = t.kind_of(p)
        reach = kind in ('access', 'tall', 'keys') or p['ref'] in named or ('SW_PUSH' in p['fpid'] and 'RESET' in p['value'].upper())
        if reach and p['ref'] in holed:
            continue
        if reach and (p['body'] or p['pads']):
            s = sbox(*t.tb(p['body'] or p['pads']))
            c = s.intersection(acrylic)
            if c.area > max(2.0, 0.1 * s.area):
                out.append(('reach', p['ref'], c))
    return out


def draw(base, k, acrylic, probs, small):
    """The acrylic over the board: frosted, its edges dark, and any part it shouldn't cover marked and named."""
    im = base.copy()
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    o = MARGIN * k
    P = lambda pts: [(o + x * k, o + y * k) for x, y in pts]
    geoms = list(acrylic.geoms) if acrylic.geom_type == 'MultiPolygon' else [acrylic]
    mask = Image.new('L', im.size, 0)
    md = ImageDraw.Draw(mask)
    for g in geoms:
        md.polygon(P(g.exterior.coords), fill=255)
        for r in g.interiors:
            md.polygon(P(r.coords), fill=0)
    ov.paste(Image.new('RGBA', im.size, ACRYLIC), (0, 0), mask)
    for g in geoms:
        for r in [g.exterior] + list(g.interiors):
            d.line(P(r.coords) + P(r.coords)[:1], fill=EDGE, width=max(2, int(k * 0.35)))
    for kind, ref, s in probs:
        for g in (list(s.geoms) if hasattr(s, 'geoms') else [s]):
            if g.geom_type == 'Polygon' and not g.is_empty:
                d.polygon(P(g.exterior.coords), fill=RED if kind == 'tall' else ORANGE)
    im.alpha_composite(ov)
    d2 = ImageDraw.Draw(im)
    for kind, ref, s in probs:
        c = s.centroid
        d2.text((o + c.x * k, o + c.y * k), ref, fill=(255, 255, 255, 255), font=small, anchor='mm', stroke_width=3,
                stroke_fill=(0, 0, 0, 255))
    return im


def wrap(text, font, width):
    """The text in lines no wider than width px, broken between words."""
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    out, cur = [], ''
    for w in text.split():
        t = f'{cur} {w}'.strip()
        if cur and probe.textlength(t, font=font) > width:
            out.append(cur)
            cur = w
        else:
            cur = t
    return out + ([cur] if cur else [])


def make(repo, board, rev, svg, out, enclosure):
    """Writes the mock-up; returns the parts it marks."""
    a = assembly.load(repo)
    q = tops.find(a, board, rev)
    t = tops.Top(a, q, enclosure=enclosure)
    g = t.std['top']['enclosure_grow'] if enclosure else 0
    base, k = board_image(q, g)
    # drawn at the render's scale, then scaled to WIDTH: the text sizes follow k so they come out the same at any size
    fsz = max(18, int(k * 4.2))
    font, small = ImageFont.truetype(FONT, fsz), ImageFont.truetype(FONT, max(12, int(k * 2.4)))
    big = ImageFont.truetype(FONT, int(fsz * 1.35))
    # the board's frame as placed, so the acrylic's (0, 0) sits g further in for an enclosure's top
    acrylic, _ = part_shape(svg, g)
    probs = problems(t, acrylic)
    panel = draw(base, k, acrylic.buffer(0), probs, small) if not g else None
    if g:
        from shapely.affinity import translate
        panel = draw(base, k, translate(acrylic, g, g), [(kd, r, translate(s, g, g)) for kd, r, s in probs], small)
    gap = int(8 * k)
    name = f'{board} Rev {rev}' + (", its enclosure's top" if enclosure else ' top')
    W0, H0 = t.W + 2 * g, t.H + 2 * g
    fname = os.path.basename(svg)
    lines = [f'Clear acrylic, {t.std["sheet"]:g} mm, {W0:.1f} × {H0:.1f} mm, cut from {fname}. Seen from above, as the '
             f'computer is used.',
             f'It sits on {t.std["standoff"]:g} mm standoffs over the board, with an M3 × 6 pan head at each of its '
             f'{len(t.mount)} mounting holes.']
    legend = [(SWATCH, 'the top, frosted here so it shows')]
    if any(p[0] == 'tall' for p in probs):
        legend.append((RED, 'a part taller than the standoffs, under acrylic'))
    if any(p[0] != 'tall' for p in probs):
        legend.append((ORANGE, 'a part a builder reaches, under acrylic'))
    W = panel.width + 2 * gap
    lines = wrap(' '.join(lines), font, W - 2 * gap)
    title_h = int(fsz * 2.2)
    sub_h = int(fsz * 1.5) * len(lines) + int(fsz * 0.4)
    line_h = int(fsz * 1.9)
    H = title_h + sub_h + panel.height + line_h * len(legend) + int(fsz * 0.6)
    im = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.text((gap, title_h // 2 + int(fsz * 0.3)), name, fill=INK, font=big, anchor='lm')
    for i, tx in enumerate(lines):
        d.text((gap, title_h + int(fsz * 1.5) * i + int(fsz * 0.6)), tx, fill=GREY, font=font, anchor='lm')
    im.paste(panel, (gap, title_h + sub_h))
    ly = title_h + sub_h + panel.height + line_h // 2
    for col, tx in legend:
        d.rectangle((gap, ly - fsz // 2, gap + fsz * 2, ly + fsz // 2), fill=col[:3] + (255,), outline=(40, 40, 40, 255))
        d.text((gap + fsz * 2 + 12, ly), tx, fill=INK, font=font, anchor='lm')
        ly += line_h
    im = im.convert('RGB')
    if im.width > WIDTH:
        im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
    # 256 colours: a quarter of the size, and no difference to see (owner, 2026-11-29: keep the mock-ups small)
    im = im.quantize(256, method=Image.Quantize.FASTOCTREE)
    info = PngImagePlugin.PngInfo()
    info.add_text('inputs sha1', assembly.mockup_inputs(a, q, svg))
    info.add_text('covered', ', '.join(f'{r} ({kd})' for kd, r, _ in probs))
    tmp = out + '.tmp.png'
    im.save(tmp, optimize=True, pnginfo=info)
    os.replace(tmp, out)
    assembly.save_cache()
    return probs


if __name__ == '__main__':
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    probs = make(*args, '--enclosure' in sys.argv)
    for kd, r, _ in probs:
        print(f'  covers {r}: ' + ('taller than the standoffs' if kd == 'tall' else 'a part a builder reaches'))
