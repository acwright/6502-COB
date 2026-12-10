"""Drawing the build guides' figures, from the boards' own PCB files.

guides.py exports each board a guide names as SVG, through kicad-cli, into Tools/work/build-notes/<repo>/svg/: <key>-F
and <key>-B (silkscreen, mask and outline, the back mirrored), and <key>-F-cu and <key>-B-cu (copper as well). It reads
each board's parts and pads through pcb.py into BOARDS[key]. A figure is an SVG in the PCB file's own coordinates: the
board's image is placed centered on the center of its edges' box, so a part's position from the PCB lands on the part.
On the back, x is mirrored about that center (mx).

  part(key, ref), pad(key, 'U1:11')   a part's pad box, a pad's center
  marked(key, items, side='F')        the generic figure: the board cropped round the items, each outlined and named
"""
import os, re
SVGDIR = ''          # guides.py sets it
BOARDS = {}          # guides.py fills it: key -> {'cx', 'cy', 'parts': {ref: part}}
RED = '#c8102e'
BLUE = '#1f5fbf'


def vb(f):
    t = open(f'{SVGDIR}/{f}.svg').read()
    m = re.search(r'viewBox="([\d. ]+)"', t)
    return list(map(float, m.group(1).split()))[2:]


def lab(x, y, t, a='middle', s=1.7, w=700, c='#000'):
    return (f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{a}" font-size="{s}" font-weight="{w}" fill="{c}" stroke="#fff" '
            f'stroke-width="{s * .28:.2f}" paint-order="stroke" stroke-linejoin="round">{t}</text>')


def wlab(x, y, t, s=1.05):
    return (f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" font-size="{s}" font-weight="700" fill="#fff" stroke="#222" '
            f'stroke-width="{s * .3:.2f}" paint-order="stroke" stroke-linejoin="round">{t}</text>')


def line(x1, y1, x2, y2, c='#000', w=.22, arrow=False):
    a = ' marker-end="url(#arr)"' if arrow else ''
    return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" stroke-width="{w}"{a}/>'


DEFS = ('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" '
        'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker></defs>')


def rect(x1, y1, x2, y2, fill='none', stroke='#000', w=.3, dash=None, op=1):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return (f'<rect x="{min(x1, x2):.2f}" y="{min(y1, y2):.2f}" width="{abs(x2 - x1):.2f}" height="{abs(y2 - y1):.2f}" '
            f'fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{w}"{d}/>')


def circ(x, y, r, fill='none', stroke=RED, w=.3):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>'


def board(name, cx, cy):
    w, h = vb(name)
    return f'<image href="svg/{name}.svg" x="{cx - w / 2:.3f}" y="{cy - h / 2:.3f}" width="{w}" height="{h}" preserveAspectRatio="none"/>'


def svg(x, y, w, h, body, max_h=None):
    cap = f';max-height:{max_h}' if max_h else ''
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" style="width:100%;display:block{cap}">{DEFS}{body}</svg>'


def mask(x, w, y1, y2):
    return f'<rect x="{x}" y="{y1}" width="{w}" height="{y2 - y1}" fill="#fff"/>'


def badge(x, y, n, r=6.2):
    return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{RED}"/><text x="{x}" y="{y + r * .46:.2f}" text-anchor="middle" '
            f'font-size="{r * 1.32:.2f}" font-weight="700" fill="#fff">{n}</text>')


# --- the generic figure ---------------------------------------------------------------------------------------------

def part(key, ref):
    """The box round a part's pads, in the PCB's frame."""
    p = BOARDS[key]['parts'].get(ref)
    if p is None:
        raise SystemExit(f'build guide: {key} has no part {ref}')
    return p['box']


def pad(key, spec):
    """'U1:11' -> (x, y, w, h) of that pad, in the PCB's frame."""
    ref, n = spec.split(':')
    for q in BOARDS[key]['parts'][ref]['pads']:
        if q['n'] == n:
            return q['x'], q['y'], q['w'], q['h']
    raise SystemExit(f'build guide: {key} {ref} has no pad {n}')


def _box(key, it):
    if 'pad' in it:
        x, y, w, h = pad(key, it['pad'])
        return [x - w / 2, y - h / 2, x + w / 2, y + h / 2]
    if 'refs' in it:
        bs = [part(key, r) for r in it['refs']]
        return [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]
    return part(key, it['ref'])


def marked(key, items, side='F', margin=6, cu=False, min_w=32, size=None, max_h='2.6in'):
    """The board cropped round the items, each outlined and named. An item is a dict:
      {'ref': 'D2'} or {'refs': ['R1', 'R6']} or {'pad': 'U1:11'}, with 'label' (shown above it; the reference by
      default, '' for none), 'at' (where the label goes: 'above', 'below', 'left' or 'right'), 'color' (red by
      default) and 'grow' (mm round the box, 0.6 by default); or
      {'wire': ('U2:10', 'U1:11')}: a wire drawn between two pads, with an optional 'label'.
    side 'B' shows the back, mirrored as it is seen with the board turned over. max_h caps the figure's height on the
    page; a tall crop is drawn narrower to fit."""
    b = BOARDS[key]
    cx, cy = b['cx'], b['cy']
    X = (lambda x: 2 * cx - x) if side == 'B' else (lambda x: x)
    boxes, body = [], []
    name = f'{key}-{side}' + ('-cu' if cu else '')
    for it in items:
        if 'wire' in it:
            (x1, y1, _, _), (x2, y2, _, _) = pad(key, it['wire'][0]), pad(key, it['wire'][1])
            boxes.append([min(X(x1), X(x2)), min(y1, y2), max(X(x1), X(x2)), max(y1, y2)])
            continue
        bx = _box(key, it)
        g = it.get('grow', .6)
        x0, x1 = sorted((X(bx[0]), X(bx[2])))
        boxes.append([x0 - g, bx[1] - g, x1 + g, bx[3] + g])
    x0, y0 = min(q[0] for q in boxes) - margin, min(q[1] for q in boxes) - margin
    x1, y1 = max(q[2] for q in boxes) + margin, max(q[3] for q in boxes) + margin
    if x1 - x0 < min_w:
        d = (min_w - (x1 - x0)) / 2
        x0, x1 = x0 - d, x1 + d
    w, h = x1 - x0, y1 - y0
    s = size or max(1.1, min(3.2, w / 26))
    body.append(board(name, cx, cy))
    i = 0
    for it in items:
        c = it.get('color', RED)
        if 'wire' in it:
            (xa, ya, _, _), (xb, yb, _, _) = pad(key, it['wire'][0]), pad(key, it['wire'][1])
            body.append(line(X(xa), ya, X(xb), yb, c=c, w=s * .35))
            body.append(circ(X(xa), ya, s * .45, fill=c, stroke=c, w=0) + circ(X(xb), yb, s * .45, fill=c, stroke=c, w=0))
            if it.get('label'):
                body.append(lab((X(xa) + X(xb)) / 2, (ya + yb) / 2 - s * .6, it['label'], s=s, c=c))
            continue
        q = boxes[i]
        i += 1
        body.append(rect(q[0], q[1], q[2], q[3], fill='#ffd400', stroke=c, w=s * .14, op=.45))
        t = it.get('label', it.get('ref', it.get('pad', '').replace(':', ' pin ')))
        if t:
            at = it.get('at') or ('above' if q[1] - y0 > s * 1.6 else 'below')
            mx_, my_ = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2 + s * .35
            body.append({'above': lambda: lab(mx_, q[1] - s * .45, t, s=s, c=c),
                         'below': lambda: lab(mx_, q[3] + s * 1.05, t, s=s, c=c),
                         'left': lambda: lab(q[0] - s * .4, my_, t, a='end', s=s, c=c),
                         'right': lambda: lab(q[2] + s * .4, my_, t, a='start', s=s, c=c)}[at]())
    return svg(round(x0, 2), round(y0, 2), round(w, 2), round(h, 2), ''.join(body), max_h)
