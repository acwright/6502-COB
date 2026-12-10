"""Keycap legend sheets: a printable sheet of a keyboard's legends, stickers for blank keycaps or inserts
for clear keycaps that take one, generated from the board so it never disagrees with the keyboard.

  sheets(repo)       the sheets CAD/Parts/Keycaps/Keycaps.json lists
  svg(repo, sheet)   the sheet's SVG text
  check(repo)        [fault]: a listed revision whose keys aren't the drawn one's, a value with no printed form

Each key is read from its switch on the PCB: its value is its legend, its footprint its width (1u, 1.25u …), its
courtyard's center its place. The family's printed forms (BACKSPACE as ←) and sizes are in keycaps.json beside this
file. A character key's shifted legend comes from the keyboard firmware's shift table, where the sheet names one.

The sheet is laid out like the keyboard, one set (owner, 2026-11-29). Every legend is its key's true size, so the
keyboard's spacing is closed up just enough to fit the page: x and y are each mapped through one function shared by
every key, so the keys of a column stay in line, and each legend keeps at least the standard gap from its neighbors.
"""
import functools, json, os, re
import boards
from common import repo_dir

CAD = os.path.dirname(os.path.abspath(__file__))
U = 19.05
STD = json.load(open(os.path.join(CAD, 'keycaps.json')))
FONT = os.path.join(os.path.dirname(CAD), 'logos', 'BebasNeue-Regular.woff2')
FILE = 'CAD/Parts/Keycaps/Keycaps.json'
INK, PAPER, LINE, GRAY = '#000', '#fff', '#b8b8b8', '#6b6b6b'
ARROWS = '▲▼◀▶←↵'


def sheets(repo):
    p = f'{repo_dir(repo)}/{FILE}'
    if not os.path.exists(p):
        return []
    return json.load(open(p))['sheets']


class Key:
    def __init__(self, value, u, x, y):
        self.value, self.u, self.x, self.y = value, u, x, y
        self.legend = STD['forms'].get(value, value)
        self.char = len(self.legend) == 1 and self.legend not in ARROWS
        self.w = round(u * U - (U - STD['legend']), 3)
        self.h = STD['legend']


def keys(repo, board, rev):
    """[Key] for every key switch on the board, its place relative to the keyboard's back-left corner."""
    d = boards.board(repo, board, rev)
    out = []
    for p in d['parts']:
        m = re.search(r'SW_Cherry_MX_([\d.]+)u', p['fpid'])
        if not m:
            continue
        c = p['courtyard']
        out.append(Key(p['value'], float(m.group(1)), (c[0] + c[2]) / 2, (c[1] + c[3]) / 2))
    x0 = min(k.x - k.u * U / 2 for k in out)
    y0 = min(k.y - U / 2 for k in out)
    for k in out:
        k.x, k.y = round(k.x - x0, 2), round(k.y - y0, 2)
    return sorted(out, key=lambda k: (k.y, k.x))


def shift_map(repo, path):
    """{base character: shifted character} from a keyboard firmware's shift table:
    `if (baseKey == 0x31) return 0x21;` lines inside `if (matrixShiftPressed) {`."""
    src = open(f'{repo_dir(repo)}/{path}').read()
    block = src[src.index('if (matrixShiftPressed) {'):]
    block = block[:block.index('\n  }')]
    return {chr(int(a, 16)): chr(int(b, 16)) for a, b in re.findall(r'baseKey == 0x([0-9A-Fa-f]{2}).*?return 0x([0-9A-Fa-f]{2})', block)}


def _map(edges, sizes, s, gap):
    """A mapping of the keyboard's coordinate along one axis to the sheet's: breakpoints at every key's edges, each
    step at least s of the keyboard's own, and every key's slot at least its legend's size and the gap."""
    pts = sorted({e for lo, hi in edges for e in (lo, hi)})
    need = {}
    for (lo, hi), size in zip(edges, sizes):
        need.setdefault(hi, []).append((lo, size + gap))
    f = {pts[0]: 0.0}
    for a, b in zip(pts, pts[1:]):
        v = f[a] + (b - a) * s
        for lo, n in need.get(b, []):
            v = max(v, f[lo] + n)
        f[b] = v
    return f


def _merge(edges, tol=0.5):
    """Key edges within tol of each other are one edge: two keys that meet (the right-hand Alt and FN) can be placed
    a few hundredths apart, and as two edges the closing up could slide one legend over the other."""
    vals = sorted({round(e, 3) for pair in edges for e in pair})
    rep, cur = {}, None
    for v in vals:
        if cur is None or v - cur > tol:
            cur = v
        rep[v] = cur
    return [(rep[round(a, 3)], rep[round(b, 3)]) for a, b in edges]


def layout(ks, width, height):
    """{key: (x, y)} the legend's top-left corner on the sheet, and the block's size: the largest s (the share of the
    keyboard's own spacing kept, 1 = as built) that fits width × height."""
    gap = STD['gap']
    ex = _merge([(k.x - k.u * U / 2, k.x + k.u * U / 2) for k in ks])
    ey = _merge([(k.y - U / 2, k.y + U / 2) for k in ks])

    def fit(s):
        fx = _map(ex, [k.w for k in ks], s, gap)
        fy = _map(ey, [k.h for k in ks], s, gap)
        return fx, fy, max(fx.values()) - gap, max(fy.values()) - gap
    lo, hi = 0.0, 1.0
    if fit(1.0)[2] <= width and fit(1.0)[3] <= height:
        lo = 1.0
    else:
        for _ in range(30):
            mid = (lo + hi) / 2
            _, _, w, h = fit(mid)
            lo, hi = (mid, hi) if w <= width and h <= height else (lo, mid)
    fx, fy, w, h = fit(lo)
    pos = {}
    for k, (l, r), (t, b) in zip(ks, ex, ey):
        # centered in its slot; the slot's ends carry half the gap each
        pos[k] = ((fx[l] + fx[r] - gap) / 2 - k.w / 2, (fy[t] + fy[b] - gap) / 2 - k.h / 2)
    x0 = min(p[0] for p in pos.values())
    y0 = min(p[1] for p in pos.values())
    pos = {k: (round(x - x0, 3), round(y - y0, 3)) for k, (x, y) in pos.items()}
    return pos, max(p[0] + k.w for k, p in pos.items()), max(p[1] + k.h for k, p in pos.items()), lo


@functools.lru_cache(None)
def _font():
    from fontTools.ttLib import TTFont
    f = TTFont(FONT)
    return f.getGlyphSet(), f.getBestCmap(), f['OS/2'].sCapHeight


def _draw(s, cap, cx, base, pen, maxw=None):
    """Draws s in Bebas Neue into a fontTools pen, its cap height cap, centered on cx with its baseline at base (y down,
    as on the sheet); shrunk to maxw."""
    from fontTools.pens.transformPen import TransformPen
    gs, cmap, ch = _font()
    names = [cmap[ord(c)] for c in s]
    adv = sum(gs[n].width for n in names)
    k = cap / ch
    if maxw and adv * k > maxw:
        k = maxw / adv
    x = cx - adv * k / 2
    for n in names:
        gs[n].draw(TransformPen(pen, (k, 0, 0, -k, x, base)))
        x += gs[n].width * k


def text(s, cap, cx, base, fill, maxw=None):
    """An SVG path of s in Bebas Neue, its cap height cap, centered on cx with its baseline at base; shrunk to maxw."""
    from fontTools.pens.svgPathPen import SVGPathPen
    gs, _, _ = _font()
    pen = SVGPathPen(gs)
    _draw(s, cap, cx, base, pen, maxw)
    return f'<path d="{pen.getCommands()}" fill="{fill}"/>'


def arrow_parts(a, cx, cy, size, w):
    """An arrow legend as shapes, the font having none: ('fill', points) or ('stroke', points, width)."""
    h = size
    if a in '▲▼◀▶':
        t = h * 1.08     # the triangle's side
        pts = {'▲': [(0, -h / 2), (t / 2, h / 2), (-t / 2, h / 2)], '▼': [(0, h / 2), (t / 2, -h / 2), (-t / 2, -h / 2)],
               '◀': [(-h / 2, 0), (h / 2, -t / 2), (h / 2, t / 2)], '▶': [(h / 2, 0), (-h / 2, -t / 2), (-h / 2, t / 2)]}[a]
        return [('fill', [(cx + x, cy + y) for x, y in pts])]
    sw = 0.55
    hw, hl = h * 0.5, h * 0.55          # the head's width and length
    if a == '←':
        L = min(w - 7, 4.5 * h)
        x0, x1 = cx - L / 2, cx + L / 2
        return [('fill', [(x0, cy), (x0 + hl, cy - hw / 2), (x0 + hl, cy + hw / 2)]),
                ('stroke', [(x0 + hl - 0.1, cy), (x1, cy)], sw)]
    # ↵: down from the top right, then left to the head
    L = min(w - 7, 3.2 * h)
    x0, x1, yt = cx - L / 2, cx + L / 2, cy - h * 0.55
    yb = cy + h * 0.3
    return [('fill', [(x0, yb), (x0 + hl, yb - hw / 2), (x0 + hl, yb + hw / 2)]),
            ('stroke', [(x1, yt), (x1, yb), (x0 + hl - 0.1, yb)], sw)]


def arrow(a, cx, cy, size, fill, w):
    """An arrow legend as SVG."""
    out = ''
    for part in arrow_parts(a, cx, cy, size, w):
        if part[0] == 'fill':
            out += '<path d="M' + ' L'.join(f'{x:.3f},{y:.3f}' for x, y in part[1]) + f'z" fill="{fill}"/>'
        elif len(part[1]) == 2:
            (x1, y1), (x2, y2) = part[1]
            out += f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" stroke="{fill}" stroke-width="{part[2]}"/>'
        else:
            out += (f'<polyline points="{" ".join(f"{x:.3f},{y:.3f}" for x, y in part[1])}" fill="none" stroke="{fill}" '
                    f'stroke-width="{part[2]}" stroke-linejoin="miter"/>')
    return out


def dark(k):
    """A key printed white on black: any but a character key (owner, 2026-11-29)."""
    return not k.char


def marks(k, cx, cy, shifted):
    """What is printed on a key, centered on (cx, cy), y down: ('arrow', a, cx, cy, size, w) or ('text', s, cap, cx,
    base, maxw). The sheet draws them, and so does the keycap's 3D legend (cad/keycaps3d.py)."""
    cap = STD['cap']
    if k.legend in ARROWS:
        return [('arrow', k.legend, cx, cy, cap['arrow'], k.w)]
    if dark(k):
        return [('text', k.legend, cap['word'], cx, cy + cap['word'] / 2, k.w - 2.6)]
    if shifted.get(k.legend, k.legend) != k.legend:
        return [('text', shifted[k.legend], cap['two'], cx, cy - 0.9, None),
                ('text', k.legend, cap['two'], cx, cy + 0.9 + cap['two'], None)]
    return [('text', k.legend, cap['one'], cx, cy + cap['one'] / 2, None)]


def legend(k, x, y, shifted):
    r = STD['radius']
    cx, cy = x + k.w / 2, y + k.h / 2
    fg = PAPER if dark(k) else INK
    out = [f'<rect x="{x:.3f}" y="{y:.3f}" width="{k.w:g}" height="{k.h:g}" rx="{r:g}" '
           + (f'fill="{INK}"/>' if dark(k) else f'fill="{PAPER}" stroke="{LINE}" stroke-width="0.25"/>')]
    for m in marks(k, cx, cy, shifted):
        if m[0] == 'arrow':
            out.append(arrow(m[1], m[2], m[3], m[4], fg, m[5]))
        else:
            out.append(text(m[1], m[2], m[3], m[4], fg, m[5]))
    return out


def svg(repo, sheet):
    first = sheet['boards'][0]
    ks = [k for k in keys(repo, first['board'], first['revs'][0]) if k.legend]
    shifted = shift_map(repo, sheet['shift']) if sheet.get('shift') else {}
    PW, PH = STD['page']['size']
    mx, my = STD['page']['safe']
    top, bottom = my + 40, PH - my - 16
    pos, bw, bh, s = layout(ks, PW - 2 * mx, bottom - top)
    ox, oy = (PW - bw) / 2, top + (bottom - top - bh) / 2
    o = []
    A = o.append

    def t(x, y, s_, size, anchor='start', fill=INK, weight='normal'):
        A(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}">'
          + s_.replace('&', '&amp;').replace('<', '&lt;') + '</text>')
    boards = ' and '.join(f"the {b['board']}" + (f" (Rev {' and '.join(b['revs'])})") for b in sheet['boards'])
    t(mx, my + 7, f"{sheet['name']} keycap legends", 6.4, weight='bold')
    t(mx, my + 14, f'For {boards}: one set, laid out like the keyboard.', 3.4, fill=GRAY)
    t(mx, my + 19, 'Print on sticker paper for blank keycaps, or on paper to cut out as inserts for clear keycaps.', 3.4, fill=GRAY)
    if any(not k.legend for k in keys(repo, first['board'], first['revs'][0])):
        t(mx, my + 24, 'The space bar has no legend.', 3.4, fill=GRAY)
    # the print note and its check, at the top right
    rx = PW - mx
    t(rx, my + 7, f"Print at 100% (actual size), {STD['page']['name']}; A4 works too.", 3.8, 'end', weight='bold')
    t(rx, my + 13, 'Check the print: the bar below is 50 mm.', 3.4, 'end', fill=GRAY)
    by = my + 18
    A(f'<rect x="{rx - 50:g}" y="{by:g}" width="50" height="2" fill="{INK}"/>')
    for i in range(6):
        A(f'<line x1="{rx - 50 + i * 10:g}" y1="{by:g}" x2="{rx - 50 + i * 10:g}" y2="{by + 3.4:g}" stroke="{INK}" stroke-width="0.3"/>')
    t(rx - 25, by + 7.6, '50 mm', 3.2, 'middle', GRAY)
    for k in ks:
        x, y = pos[k]
        o += legend(k, ox + x, oy + y, shifted)
    src = f"the {first['board']}'s PCB" + (f" and {sheet['shift'].split('/src/')[0]}'s shift table" if sheet.get('shift') else '')
    t(mx, PH - my - 2, f"AC6502-{repo} · CAD/Parts/Keycaps/{sheet['name']} Keycaps.svg", 3, fill=GRAY)
    t(PW - mx, PH - my - 2, '© 2026 A.C. Wright Design', 3, 'end', GRAY)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW:g}mm" height="{PH:g}mm" viewBox="0 0 {PW:g} {PH:g}" '
            f'font-family="Helvetica, Arial, sans-serif">'
            f'<!-- Made by Tools/forge from {src} and CAD/Parts/Keycaps/Keycaps.json. Edit those, not this file. '
            f'Spacing kept: {s:.3f} of the keyboard\'s. -->'
            f'<rect width="{PW:g}" height="{PH:g}" fill="#fff"/>')
    return head + '\n'.join(o) + '</svg>\n'


def check(repo):
    """Every listed revision has the drawn one's keys, in the same places, with the same widths and (unless the
    revision is listed unlabeled) the same values; every value has a printed form; the shift table reads."""
    bad = []
    for sh in sheets(repo):
        first = sh['boards'][0]
        ref = keys(repo, first['board'], first['revs'][0])
        for b in sh['boards']:
            for rev in b['revs']:
                ks = keys(repo, b['board'], rev)
                vals = rev not in b.get('unlabeled', [])
                # the same keys within 0.3 mm: a made revision can sit a little off (the Keypad Helper 1.0's do)
                same = len(ks) == len(ref) and all(abs(k.x - r.x) <= 0.3 and abs(k.y - r.y) <= 0.3 and k.u == r.u
                                                   and (not vals or k.value == r.value) for k, r in zip(ks, ref))
                if not same:
                    bad.append(f"{repo}: {b['board']} Rev {rev}'s keys aren't {first['board']} Rev {first['revs'][0]}'s, "
                               f"so the {sh['name']} keycap sheet doesn't fit it")
        for k in ref:
            if k.legend and len(k.legend) > 1 and k.legend not in ARROWS and not re.fullmatch(r'[A-Z0-9 ]+', k.legend):
                bad.append(f"{repo}: {first['board']}'s key {k.value!r} has no printed form: add it to Tools/cad/keycaps.json")
        if sh.get('shift'):
            try:
                if not shift_map(repo, sh['shift']):
                    raise ValueError
            except (OSError, ValueError):
                bad.append(f"{repo}: no shift table read from {sh['shift']}")
    return bad
