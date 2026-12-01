"""The dimensioned drawings of the CAD parts (CAD.md C8): the part itself, as made, for the owner to approve and for
anyone making one. Each is generated from the same data as the part, never edited by hand: a change is marked on the
drawing, made in the data, and both generated again.

  plate_svg(a)    CAD/Drawings/Plate Drawing.svg: the base plate, from the assembly file and the standards, the data
                  Plate.svg is cut from

The plate's holes carry the mounting drawing's numbers, so the two drawings name every hole alike.
"""
import collections, json, math, os
from assembly import plate_size, repo_dir
from plate import holes

INK, DIM, GREY, FAINT = '#16202c', '#1f5fbf', '#7b8794', '#c9d1da'
WORDS = {1: 'one', 2: 'two', 3: 'three', 4: 'four'}


def esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;')


def _spread(vals, sep):
    """Label positions for sorted ordinates: each at its own value, pushed apart where two are closer than sep, each
    crowded group centred on its values."""
    groups = []
    for v in vals:
        if groups and v - groups[-1][-1] < sep:
            groups[-1].append(v)
        else:
            groups.append([v])
    out = []
    for g in groups:
        mid = (g[0] + g[-1]) / 2
        out += [mid + (i - (len(g) - 1) / 2) * sep for i in range(len(g))]
    for i in range(1, len(out)):   # groups pushed into each other: push on
        out[i] = max(out[i], out[i - 1] + sep)
    return out


def listed(a):
    """CAD/Drawings/Drawings.json: {part: its entry}, for each drawing this repository has; {} for none."""
    p = f"{repo_dir(a['_repo'])}/CAD/Drawings/Drawings.json"
    if not os.path.exists(p):
        return {}
    return {k: v for k, v in json.load(open(p)).items() if not k.startswith('_')}


def _callout_place(group, hs, taken, W, H, tw):
    """(hole, side, dy, label box) for a callout to one of the group's holes: the first place, nearest the plate's
    middle, where the label and its leader keep clear of every hole, every hole's number, the plate's edge and the
    other callouts."""
    def clear(h, side, dy):
        tx, ty = h.x + side * 14, h.y + dy
        x0, x1 = (tx - 1, tx + tw + 1) if side > 0 else (tx - tw - 1, tx + 1)
        box = (x0, ty - 6.5, x1, ty + 0.5)
        if box[0] < 4 or box[2] > W - 4 or box[1] < 4 or box[3] > H - 4:
            return None
        for o in hs:
            # the hole, and its number up and to its right
            if box[0] - 3 < o.x < box[2] + 3 and box[1] - 3 < o.y < box[3] + 3:
                return None
            if o is not h and box[0] - 8 < o.x < box[2] and box[1] < o.y - 1.8 < box[3] + 3:
                return None
            if o is not h and _seg_dist(o.x, o.y, h.x, h.y, tx, ty - 1.4) < o.d / 2 + 2.5:
                return None
        if any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in taken):
            return None
        return box
    order = sorted(group, key=lambda h: abs(h.x - W / 2) + abs(h.y - H / 2))
    for reach in (12, 20, 30):
        for h in order:
            for side, dy in ((1, reach), (-1, reach), (1, -reach + 6), (-1, -reach + 6)):
                box = clear(h, side, dy)
                if box:
                    return h, side, dy, box
    h = order[0]
    return h, 1, 12, (h.x + 13, h.y + 5.5, h.x + 15 + tw, h.y + 12.5)


def _seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    k = max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)))
    return ((px - x0 - k * dx) ** 2 + (py - y0 - k * dy) ** 2) ** 0.5


def status(a, part):
    """The drawing's status, from Drawings.json: approved on a date, or a draft."""
    ok = listed(a).get(part, {}).get('approved')
    return f'Approved by the owner, {ok}' if ok else 'Draft, for the owner’s approval'


def plate_svg(a):
    W, H = plate_size(a)
    R = a['plate']['radius']
    std = a['_std']
    sheet, layers, mat = std['sheet'], a['plate']['layers'], std['material']
    hs = holes(a)
    o = []
    A = o.append

    def t(x, y, s, size=3.2, anchor='start', fill=INK, weight='normal', rot=None):
        tr = f' transform="rotate({rot} {x:g} {y:g})"' if rot is not None else ''
        A(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}"{tr}>{esc(s)}</text>')

    def line(x0, y0, x1, y1, c=INK, w=0.25, extra=''):
        A(f'<line x1="{x0:g}" y1="{y0:g}" x2="{x1:g}" y2="{y1:g}" stroke="{c}" stroke-width="{w:g}"{extra}/>')

    def poly(pts, c=DIM, w=0.15):
        A('<polyline points="' + ' '.join(f'{x:g},{y:g}' for x, y in pts) + f'" fill="none" stroke="{c}" stroke-width="{w:g}"/>')

    ARW = ' marker-start="url(#a)" marker-end="url(#a)"'
    ARW1 = ' marker-end="url(#a)"'

    def hdim(x0, x1, y, yref, s):
        line(x0, yref, x0, y - 1.5, DIM, 0.15)
        line(x1, yref, x1, y - 1.5, DIM, 0.15)
        line(x0, y, x1, y, DIM, 0.22, ARW)
        t((x0 + x1) / 2, y - 1.3, s, 3.4, 'middle', DIM)

    def vdim(y0, y1, x, xref, s, side=-1):
        line(xref, y0, x + 1.5 * side, y0, DIM, 0.15)
        line(xref, y1, x + 1.5 * side, y1, DIM, 0.15)
        line(x, y0, x, y1, DIM, 0.22, ARW)
        t(x - 1.3 if side < 0 else x + 1.3 + 3, (y0 + y1) / 2, s, 3.4, 'middle', DIM, rot=-90)

    # the sheet: the plan view at 1:1, its ordinates above and to the left, the edge view below; tables to the right
    L, T = 58, 66                  # the plate's back-left corner on the sheet
    RX = L + W + 30                # the right-hand column
    A(f'<g transform="translate({L} {T})">')
    # the ordinates' faint lines across the plate, from each hole to the edge its ordinate is read from
    xs = sorted({h.x for h in hs})
    ys = sorted({h.y for h in hs})
    for h in hs:
        line(h.x, h.y, h.x, 0, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
        line(h.x, h.y, 0, h.y, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
    path = (f'M{R:g},0 L{W - R:g},0 A{R:g},{R:g} 0 0,1 {W:g},{R:g} L{W:g},{H - R:g} A{R:g},{R:g} 0 0,1 {W - R:g},{H:g} '
            f'L{R:g},{H:g} A{R:g},{R:g} 0 0,1 0,{H - R:g} L0,{R:g} A{R:g},{R:g} 0 0,1 {R:g},0z')
    A(f'<path d="{path}" fill="none" stroke="{INK}" stroke-width="0.5"/>')
    for h in hs:
        A(f'<circle cx="{h.x:g}" cy="{h.y:g}" r="{h.d / 2:g}" fill="#fff" stroke="{INK}" stroke-width="0.35"/>')
        line(h.x - h.d / 2 - 1.2, h.y, h.x + h.d / 2 + 1.2, h.y, GREY, 0.12)   # centre marks
        line(h.x, h.y - h.d / 2 - 1.2, h.x, h.y + h.d / 2 + 1.2, GREY, 0.12)
        left = h.x > W - 30
        t(h.x + (-2.6 if left else 2.6), h.y + (4.2 if h.y < 12 else -1.8), h.name, 2.6, 'end' if left else 'start', GREY)

    # x ordinates, read from the left edge, above the plate
    t(0, -14.5, '0', 3.2, 'middle', DIM, rot=-90)
    line(0, -1, 0, -12, DIM, 0.15)
    for v, p in zip(xs, _spread(xs, 4.4)):
        poly([(v, -1), (v, -6), (p, -9), (p, -12)])
        t(p + 1.1, -13, f'{v:g}', 3.2, 'start', DIM, rot=-90)
    # y ordinates, read from the back edge, left of the plate
    t(-14, 1.1, '0', 3.2, 'end', DIM)
    line(-1, 0, -12, 0, DIM, 0.15)
    for v, p in zip(ys, _spread(ys, 4.4)):
        poly([(-1, v), (-6, v), (-9, p), (-12, p)])
        t(-13, p + 1.1, f'{v:g}', 3.2, 'end', DIM)
    # the overall size, outside the ordinates
    hdim(0, W, -34, -16, f'{W:g}')
    vdim(0, H, -40, -26, f'{H:g}')

    # the hole callouts: one leader to a hole of each size, its label placed in clear plate
    by_d = collections.OrderedDict()
    for h in sorted(hs, key=lambda h: (-h.d, h.y, h.x)):
        by_d.setdefault(h.d, []).append(h)
    taken = []
    for d, group in by_d.items():
        label = f'{len(group)} × Ø{d:g} through'
        h, side, dy, box = _callout_place(group, hs, taken, W, H, len(label) * 3.2 * 0.56)
        taken.append(box)
        tx, ty = h.x + side * 14, h.y + dy
        tw = box[2] - box[0]
        ux, uy = (tx - h.x, ty - 1.4 - h.y)
        n = (ux * ux + uy * uy) ** 0.5
        line(tx - side, ty - 1.4, h.x + ux / n * d / 2, h.y + uy / n * d / 2, INK, 0.2, ' marker-end="url(#k)"')
        line(tx - side, ty - 1.4, tx + side * (tw + 1), ty - 1.4, INK, 0.2)
        t(tx, ty - 2.4, label, 3.2, 'start' if side > 0 else 'end', weight='bold')
    # the corner radius, at the front-right corner, its label below the plate
    cx, cy = W - R + R * 0.7071, H - R + R * 0.7071
    line(cx + 6, cy + 6, cx, cy, INK, 0.2, ' marker-end="url(#k)"')
    line(cx + 6, cy + 6, cx - 18, cy + 6, INK, 0.2)
    t(cx - 18, cy + 5, f'R{R:g}, 4 corners', 3.2, weight='bold')
    t(W / 2, H + 12, 'Plan, seen from above as the computer is used: front edge at the bottom. Scale 1:1.', 3.2, 'middle', GREY)

    # the edge view: one layer, seen from the front
    ey = H + 26
    A(f'<rect x="0" y="{ey:g}" width="{W:g}" height="{sheet:g}" fill="#eef1f4" stroke="{INK}" stroke-width="0.35"/>')
    vdim(ey, ey + sheet, W + 8, W + 1, '', side=1)
    t(W + 11, ey + sheet / 2 + 1.1, f'{sheet:g}', 3.4, 'start', DIM)
    t(W / 2, ey + sheet + 7, f'Edge, from the front: one layer. A plate is {WORDS[layers]} layers, each cut from Plate.svg, '
      f'{sheet * layers:g} mm in all.', 3.2, 'middle', GREY)
    A('</g>')
    plan_bottom = T + ey + sheet + 7

    # the right-hand column: the hole table, the notes, the title block
    ry = T - 20
    t(RX, ry, 'Holes', 4.4, weight='bold')
    t(RX + 18, ry, "centres from the plate's back-left corner", 3, fill=GREY)
    ry += 7
    cols = [(0, 'Hole'), (16, 'x'), (34, 'y'), (52, 'Ø')]
    for c, s in cols:
        t(RX + c, ry, s, 3.1, weight='bold')
    line(RX, ry + 1.4, RX + 66, ry + 1.4)
    ry += 6
    for h in hs:
        t(RX, ry, h.name, 3, weight='bold')
        t(RX + 16, ry, f'{h.x:g}', 3)
        t(RX + 34, ry, f'{h.y:g}', 3)
        t(RX + 52, ry, f'{h.d:g}', 3)
        ry += 5.05
    ry += 8
    t(RX, ry, 'Notes', 4.4, weight='bold')
    ry += 6.5
    notes = [f'Outline {W:g} × {H:g}, corners R{R:g}. Every hole goes through.',
             f'Hole numbers are the mounting drawing’s, which says what each hole is for.',
             f'Material: {sheet:g} mm {mat}. Cut {WORDS[layers]} layers from Plate.svg, the cut file generated with '
             f'this drawing, and stack them.',
             'All dimensions in mm.']
    for s in notes:
        for i, ln in enumerate(_wrap(s, 62)):
            t(RX, ry + i * 3.9, ln, 3)
        ry += len(_wrap(s, 62)) * 3.9 + 1.8

    # the title block, at the foot of the column
    SW = RX + 130
    bx, bw = RX, SW - 12 - RX
    by = max(ry + 10, plan_bottom - 52)
    rows = [('Part', f"{a['machine']} base plate"),
            ('Material', f'{sheet:g} mm {mat}, {WORDS[layers]} layers'),
            ('Cut file', 'CAD/Parts/Plate/Plate.svg'),
            ('Made from', 'CAD/Assembly.json, Tools/cad/standards.json'),
            ('Scale', '1:1 printed at full size'),
            ('Status', status(a, 'plate'))]
    rh = 7.4
    A(f'<rect x="{bx:g}" y="{by:g}" width="{bw:g}" height="{rh * len(rows):g}" fill="none" stroke="{INK}" stroke-width="0.4"/>')
    for i, (k, v) in enumerate(rows):
        yy = by + rh * i
        if i:
            line(bx, yy, bx + bw, yy, INK, 0.2)
        t(bx + 2.5, yy + 5, k, 2.9, fill=GREY)
        t(bx + 26, yy + 5, v, 3.3, weight='bold' if i == 0 else 'normal', fill='#b4561e' if k == 'Status' and 'Draft' in v else INK)
    line(bx + 23.5, by, bx + 23.5, by + rh * len(rows), INK, 0.2)
    SH = max(by + rh * len(rows), plan_bottom) + 20

    t(L - 46, 17, f"{a['machine']} base plate: dimensioned drawing", 7.2, weight='bold')
    t(L - 46, 25, 'The plate as it is cut. Where its holes are for, and how it goes together, is the mounting drawing.', 3.6, fill=GREY)
    line(12, SH - 11, SW - 12, SH - 11)
    t(12, SH - 6, f"6502-{a['_repo']} · CAD/Drawings/Plate Drawing.svg, generated from CAD/Assembly.json · "
      f"{WORDS[layers]} layers of {sheet:g} mm {mat}", 3, fill=GREY)
    t(SW - 12, SH - 6, '© ' + a.get('drawing', {}).get('year', '2026') + ' A.C. Wright Design', 3, 'end', GREY)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SW:g} {SH:g}" width="{SW:g}mm" height="{SH:g}mm" '
            f'font-family="Helvetica, Arial, sans-serif">'
            '<!-- Generated by Tools/cad/dimensioned.py from CAD/Assembly.json and the standards. Edit those, not this file. -->'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9z" fill="{DIM}"/></marker>'
            '<marker id="k" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9z" fill="{INK}"/></marker></defs>'
            f'<rect width="{SW:g}" height="{SH:g}" fill="#fff"/>')
    return head + '\n'.join(o) + '</svg>\n'


def _wrap(s, width):
    lines, ln = [], ''
    for w in s.split():
        if ln and len(ln) + len(w) + 1 > width:
            lines.append(ln)
            ln = w
        else:
            ln = (ln + ' ' + w).strip()
    return lines + ([ln] if ln else [])


# ---------------------------------------------------------------------------------------------------------------------
# A board's top (C8, the tops): drawn from the top's own SVG, which is what's cut, and the generator's report of each
# opening (its parts, its rule, its box), with the mounting and round holes dimensioned from the top's back-left corner.

KIND = {'access': 'to reach a header or switch', 'tall': 'round a tall part', 'module': 'round a module',
        'crystal': 'round a crystal', 'lcd': 'the LCD window', 'keys': 'the keyboard', 'window': 'a window',
        'merged': 'openings joined'}


def top_status(a, name, rev, enclosure=False):
    """A top's drawing's status, from Drawings.json's "tops": "<board>/Rev X", or "<board>/Rev X enclosure" for an
    enclosure's top, which is approved on its own."""
    ok = listed(a).get('tops', {}).get(f"{name}/Rev {rev}{' enclosure' if enclosure else ''}", {}).get('approved')
    return f'Approved by the owner, {ok}' if ok else 'Draft, for the owner’s approval'


def _parts_text(refs, values):
    """The parts an opening is for, as a builder reads them: a reference and its value, the keys counted."""
    keys = [r for r in refs if r.startswith('SW') and values.get(r, '') not in ('', 'RESET')]
    rest = [r for r in refs if r not in keys or len(keys) < 4]
    out = [f"{r} {values.get(r, '')}".strip() if not r.endswith('lever') else r.replace('lever', "ZIF lever")
           for r in rest]
    if len(keys) >= 4:
        out.append(f'the keyboard ({len(keys)} keys)')
    s = ', '.join(out)
    return s if len(s) <= 46 else s[:44].rsplit(',', 1)[0] + ' …'


def top_svg(a, q, report, top_text, enclosure=False):
    import re
    from assembly import board_data
    W, H = round(report['size'][0], 2), round(report['size'][1], 2)
    values = {p['ref']: p['value'] for p in board_data(q.pcb)['parts']}
    k = 1.0 if W >= 180 else (1.5 if W >= 110 else 2.0)   # the drawing's scale, so a small top reads
    paths = re.findall(r'<path d="([^"]*)"([^>]*)/>', top_text)
    o = []
    A = o.append

    def t(x, y, s, size=3.2, anchor='start', fill=INK, weight='normal', rot=None):
        tr = f' transform="rotate({rot} {x:g} {y:g})"' if rot is not None else ''
        A(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}"{tr}>{esc(s)}</text>')

    def line(x0, y0, x1, y1, c=INK, w=0.25, extra=''):
        A(f'<line x1="{x0:g}" y1="{y0:g}" x2="{x1:g}" y2="{y1:g}" stroke="{c}" stroke-width="{w:g}"{extra}/>')

    def poly(pts, c=DIM, w=0.15):
        A('<polyline points="' + ' '.join(f'{x:g},{y:g}' for x, y in pts) + f'" fill="none" stroke="{c}" stroke-width="{w:g}"/>')
    ARW = ' marker-start="url(#a)" marker-end="url(#a)"'

    L, T = 58, 66
    PW, PH = W * k, H * k
    # the top, as cut: the outline shaded, every opening and hole white
    A(f'<g transform="translate({L} {T}) scale({k:g})">')
    for i, (d, attr) in enumerate(paths):
        if i == 0:
            A(f'<path d="{d}" fill="#e9edf2" stroke="{INK}" stroke-width="{0.45 / k:g}"/>')
        else:
            A(f'<path d="{d}" fill="#fff" stroke="{INK}" stroke-width="{0.3 / k:g}"/>')
    A('</g>')
    P = lambda x, y: (L + x * k, T + y * k)

    # every round hole: the mounting holes and the others, centre marks and ordinates from the back-left corner
    rounds = [(x, y, a['_std']['top']['hole'], 'mount') for x, y in report['mount']] + \
             [(h['at'][0], h['at'][1], h['d'], 'hole') for h in report['holes']]
    for x, y, d, _ in rounds:
        cx, cy = P(x, y)
        line(cx - d / 2 * k - 1, cy, cx + d / 2 * k + 1, cy, GREY, 0.12)
        line(cx, cy - d / 2 * k - 1, cx, cy + d / 2 * k + 1, GREY, 0.12)
        line(cx, cy, cx, T, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
        line(cx, cy, L, cy, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
    xs = sorted({round(x, 2) for x, _, _, _ in rounds})
    ys = sorted({round(y, 2) for _, y, _, _ in rounds})
    t(L, T - 14.5, '0', 3.2, 'middle', DIM, rot=-90)
    line(L, T - 1, L, T - 12, DIM, 0.15)
    for v, p in zip(xs, _spread([L + v * k for v in xs], 4.4)):
        poly([(L + v * k, T - 1), (L + v * k, T - 6), (p, T - 9), (p, T - 12)])
        t(p + 1.1, T - 13, f'{v:g}', 3.2, 'start', DIM, rot=-90)
    t(L - 14, T + 1.1, '0', 3.2, 'end', DIM)
    line(L - 1, T, L - 12, T, DIM, 0.15)
    for v, p in zip(ys, _spread([T + v * k for v in ys], 4.4)):
        poly([(L - 1, T + v * k), (L - 6, T + v * k), (L - 9, p), (L - 12, p)])
        t(L - 13, p + 1.1, f'{v:g}', 3.2, 'end', DIM)
    # the overall size
    line(L, T - 16, L, T - 35.5, DIM, 0.15)
    line(L + PW, T - 1, L + PW, T - 35.5, DIM, 0.15)
    line(L, T - 34, L + PW, T - 34, DIM, 0.22, ARW)
    t(L + PW / 2, T - 35.3, f'{W:g}', 3.4, 'middle', DIM)
    line(L - 26, T, L - 41.5, T, DIM, 0.15)
    line(L - 1, T + PH, L - 41.5, T + PH, DIM, 0.15)
    line(L - 40, T, L - 40, T + PH, DIM, 0.22, ARW)
    t(L - 41.3, T + PH / 2, f'{H:g}', 3.4, 'middle', DIM, rot=-90)

    # the openings, numbered where each one is
    ops = []
    for i, op in enumerate(report['openings']):
        b = op['box']
        cb = [max(b[0], 0), max(b[1], 0), min(b[2], W), min(b[3], H)]
        edges = [n for n, out in (('back', b[1] < 0), ('front', b[3] > H), ('left', b[0] < 0), ('right', b[2] > W)) if out]
        ops.append((i + 1, op, cb, edges))
        cx, cy = P((cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2)
        A(f'<circle cx="{cx:g}" cy="{cy:g}" r="2.6" fill="{DIM}"/>')
        t(cx, cy + 1.1, str(i + 1), 3, 'middle', '#fff', 'bold')
    for d_ in sorted({h['d'] for h in report['holes']}):
        h = max((h for h in report['holes'] if h['d'] == d_), key=lambda h: (h['at'][0], -h['at'][1]))
        cx, cy = P(*h['at'])
        t(cx + h['d'] / 2 * k + 1.4, cy - 1.4, f"Ø{h['d']:g}", 2.8, fill=DIM, weight='bold')
    nm = len(report['mount'])
    if nm:
        x, y = report['mount'][0]
        cx, cy = P(x, y)
    t(L + PW / 2, T + PH + 10, f"Seen from above, as the board sits in the computer. Scale {k:g}:1.", 3.2, 'middle', GREY)

    # the right-hand column: the openings, the holes, the notes, the title block
    RX = L + PW + 30
    ry = T - 20
    t(RX, ry, 'Openings', 4.4, weight='bold')
    t(RX + 26, ry, "box from the top's back-left corner; as drawn where joined", 3, fill=GREY)
    ry += 7
    cols = [(0, 'No.'), (9, 'For'), (82, 'Rule'), (120, 'x'), (134, 'y'), (148, 'w × h'), (170, 'r')]
    for c, s in cols:
        t(RX + c, ry, s, 3.1, weight='bold')
    line(RX, ry + 1.4, RX + 178, ry + 1.4)
    ry += 6
    std = a['_std']['openings']
    if not ops:
        t(RX + 9, ry, 'None: nothing on the board reaches the top or needs a builder to reach it.', 3)
        ry += 5.05
    for n, op, cb, edges in ops:
        kinds = op.get('member_kinds') or [op['kind']]
        kinds = list(dict.fromkeys(kinds))
        rule = ' + '.join(kinds)
        t(RX, ry, str(n), 3, weight='bold')
        t(RX + 9, ry, _parts_text(op['refs'], values), 3)
        t(RX + 82, ry, rule + (f", out {'/'.join(edges)}" if edges else ''), 3)
        t(RX + 120, ry, f'{cb[0]:.1f}', 3)
        t(RX + 134, ry, f'{cb[1]:.1f}', 3)
        t(RX + 148, ry, f'{cb[2] - cb[0]:.1f} × {cb[3] - cb[1]:.1f}', 3)
        if op.get('radius') is not None:
            r_ = f"{op['radius']:g}"
        else:   # joined: each member keeps its own corners
            r_ = '/'.join(dict.fromkeys(f"{std[kk]['radius']:g}" for kk in kinds if 'radius' in std.get(kk, {}))) or '—'
        t(RX + 170, ry, r_, 3)
        ry += 5.05
    ry += 7
    t(RX, ry, 'Holes', 4.4, weight='bold')
    ry += 6.5
    # a line for each size and purpose: holes of one size for different things (the DEV Board's reset button and its
    # Run/Stop, Step and Clock buttons) each say what they are for
    whys = {(round(h['at'][0], 3), round(h['at'][1], 3)): h.get('why', '') for h in report['holes']}
    groups = collections.OrderedDict()
    for x, y, d, kind in rounds:
        why = '' if kind == 'mount' else whys.get((round(x, 3), round(y, 3)), '')
        groups.setdefault((kind, d, why), []).append((x, y))
    for (kind, d, why), pts in groups.items():
        what = 'the mounting holes, an M3 screw into each standoff' if kind == 'mount' else why
        t(RX, ry, f'{len(pts)} × Ø{d:g} through: {what}', 3)
        ry += 5.05
    ry += 7
    t(RX, ry, 'Rules', 4.4, weight='bold')
    ry += 6.5
    rules = []
    for kind in sorted({kk for _, op, _, _ in ops for kk in (op.get('member_kinds') or [op['kind']])}):
        s = std.get(kind, {})
        if kind == 'keys':
            rules.append(f"keys: {s['margin_x']:g} mm round the keys across, {s['margin_y']:g} mm front to back, corners R{s['radius']:g}")
        elif 'margin' in s:
            rules.append(f"{kind}: {s['margin']:g} mm round the part's 3D body" + (f", corners R{s['radius']:g}" if 'radius' in s else ''))
    rules += [f"Every opening grows outward to whole {std['round_to']:g} mm; two closer than {std['merge_below']:g} mm become one, "
              f"as does one closer than that to the edge, which runs out through it.",
              f"No opening comes within {a['_std']['top']['keep_round_holes']:g} mm of a mounting hole's centre."]
    for s in rules + list(dict.fromkeys(report['notes'])):
        for i_, ln in enumerate(_wrap(s, 96)):
            t(RX, ry + i_ * 3.9, ln, 3)
        ry += len(_wrap(s, 96)) * 3.9 + 1.6
    # the title block
    SW = RX + 190
    bx, bw = RX, SW - 12 - RX
    by = max(ry + 8, T + PH - 44)
    part = f'{q.name} Rev {q.rev} ' + ('enclosure top' if enclosure else 'top')
    path = f"CAD/Enclosures/{q.name}/Rev {q.rev}/Top.svg" if enclosure else f"CAD/Tops/{q.name}/Rev {q.rev}/{q.name} Top.svg"
    rows = [('Part', part),
            ('Material', f"{a['_std']['sheet']:g} mm {a['_std']['material']}, " + (f"the board's outline grown by {a['_std']['top']['enclosure_grow']:g} mm"
                          if enclosure else f"on {a['_std']['standoff']:g} mm standoffs")),
            ('Cut file', path),
            ('Made from', "CAD/Assembly.json, the board's PCB and 3D model, Tools/cad/standards.json"),
            ('Scale', f'{k:g}:1 printed at full size' if k != 1 else '1:1 printed at full size'),
            ('Status', top_status(a, q.name, q.rev, enclosure))]
    rh = 7.4
    A(f'<rect x="{bx:g}" y="{by:g}" width="{bw:g}" height="{rh * len(rows):g}" fill="none" stroke="{INK}" stroke-width="0.4"/>')
    for i, (kk, v) in enumerate(rows):
        yy = by + rh * i
        if i:
            line(bx, yy, bx + bw, yy, INK, 0.2)
        t(bx + 2.5, yy + 5, kk, 2.9, fill=GREY)
        t(bx + 26, yy + 5, v, 3.3, weight='bold' if i == 0 else 'normal', fill='#b4561e' if kk == 'Status' and 'Draft' in v else INK)
    line(bx + 23.5, by, bx + 23.5, by + rh * len(rows), INK, 0.2)
    SH = max(by + rh * len(rows), T + PH + 12) + 20
    t(L - 46, 17, f'{part}: dimensioned drawing', 7.2, weight='bold')
    t(L - 46, 25, 'The top as it is cut, each opening numbered with what it is for and the rule that sizes it.', 3.6, fill=GREY)
    line(12, SH - 11, SW - 12, SH - 11)
    rel = f"CAD/Drawings/{q.name}/Rev {q.rev}/{q.name} {'Enclosure ' if enclosure else ''}Top Drawing.svg"
    t(12, SH - 6, f"6502-{a['_repo']} · {rel}, generated from the top and its generator's report", 3, fill=GREY)
    t(SW - 12, SH - 6, '© 2026 A.C. Wright Design', 3, 'end', GREY)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SW:g} {SH:g}" width="{SW:g}mm" height="{SH:g}mm" '
            f'font-family="Helvetica, Arial, sans-serif">'
            '<!-- Generated by Tools/cad/dimensioned.py from the top and Tools/cad/tops.py\'s report. Edit the assembly file or the standards, not this file. -->'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9z" fill="{DIM}"/></marker></defs>'
            f'<rect width="{SW:g}" height="{SH:g}" fill="#fff"/>')
    return head + '\n'.join(o) + '</svg>\n'


# ---------------------------------------------------------------------------------------------------------------------
# A keyswitch jig (C18): drawn from jigs.py's geometry, the data its cut file and STL are made from.

def jig_status(a, name):
    ok = listed(a).get('parts', {}).get(name, {}).get('approved')
    return f'Approved by the owner, {ok}' if ok else 'Draft, for the owner’s approval'


def jig_svg(a, name, spec, g):
    W, H, r = g['W'], g['H'], g['corner']
    k = 1.0 if W >= 180 else (1.5 if W >= 110 else 2.0)
    s = g['hole'] / 2
    o = []
    A = o.append

    def t(x, y, s_, size=3.2, anchor='start', fill=INK, weight='normal', rot=None):
        tr = f' transform="rotate({rot} {x:g} {y:g})"' if rot is not None else ''
        A(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}"{tr}>{esc(s_)}</text>')

    def line(x0, y0, x1, y1, c=INK, w=0.25, extra=''):
        A(f'<line x1="{x0:g}" y1="{y0:g}" x2="{x1:g}" y2="{y1:g}" stroke="{c}" stroke-width="{w:g}"{extra}/>')

    def poly(pts, c=DIM, w=0.15):
        A('<polyline points="' + ' '.join(f'{x:g},{y:g}' for x, y in pts) + f'" fill="none" stroke="{c}" stroke-width="{w:g}"/>')
    ARW = ' marker-start="url(#a)" marker-end="url(#a)"'

    L, T = 58, 66
    PW, PH = W * k, H * k
    P = lambda x, y: (L + x * k, T + y * k)
    # the jig, as printed: the outline shaded, every hole white
    A(f'<g transform="translate({L} {T}) scale({k:g})">')
    A(f'<path d="{g["outline"]}" fill="#e9edf2" stroke="{INK}" stroke-width="{0.45 / k:g}"/>')
    for x, y, _, _ in g['keys']:
        A(f'<rect x="{x - s:g}" y="{y - s:g}" width="{2 * s:g}" height="{2 * s:g}" fill="#fff" stroke="{INK}" stroke-width="{0.3 / k:g}"/>')
    for x, y, d, _ in g['mounts']:
        A(f'<circle cx="{x:g}" cy="{y:g}" r="{d / 2:g}" fill="#fff" stroke="{INK}" stroke-width="{0.3 / k:g}"/>')
    A('</g>')
    # each switch hole numbered at its centre
    for i, (x, y, _, _) in enumerate(g['keys']):
        cx, cy = P(x, y)
        A(f'<circle cx="{cx:g}" cy="{cy:g}" r="2.6" fill="{DIM}"/>')
        t(cx, cy + 1.1, str(i + 1), 2.6 if i >= 99 else 3, 'middle', '#fff', 'bold')
    # ordinates from the back-left corner: the mounting holes' centres and the outline's edges
    for x, y, d, _ in g['mounts']:
        cx, cy = P(x, y)
        line(cx - d / 2 * k - 1, cy, cx + d / 2 * k + 1, cy, GREY, 0.12)
        line(cx, cy - d / 2 * k - 1, cx, cy + d / 2 * k + 1, GREY, 0.12)
        line(cx, cy, cx, T, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
        line(cx, cy, L, cy, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
    cuts = g['boxes'] + [n['box'] for n in g['notches']]
    edges_x = {round(v, 2) for b in cuts for v in (b[0], b[2])} - {0, round(W, 2)}
    edges_y = {round(v, 2) for b in cuts for v in (b[1], b[3])} - {0, round(H, 2)}
    xs = sorted({round(m[0], 2) for m in g['mounts']} | edges_x)
    ys = sorted({round(m[1], 2) for m in g['mounts']} | edges_y)
    t(L, T - 14.5, '0', 3.2, 'middle', DIM, rot=-90)
    line(L, T - 1, L, T - 12, DIM, 0.15)
    for v, p in zip(xs, _spread([L + v * k for v in xs], 4.4)):
        poly([(L + v * k, T - 1), (L + v * k, T - 6), (p, T - 9), (p, T - 12)])
        t(p + 1.1, T - 13, f'{v:g}', 3.2, 'start', DIM, rot=-90)
    t(L - 14, T + 1.1, '0', 3.2, 'end', DIM)
    line(L - 1, T, L - 12, T, DIM, 0.15)
    for v, p in zip(ys, _spread([T + v * k for v in ys], 4.4)):
        poly([(L - 1, T + v * k), (L - 6, T + v * k), (L - 9, p), (L - 12, p)])
        t(L - 13, p + 1.1, f'{v:g}', 3.2, 'end', DIM)
    line(L, T - 16, L, T - 35.5, DIM, 0.15)
    line(L + PW, T - 1, L + PW, T - 35.5, DIM, 0.15)
    line(L, T - 34, L + PW, T - 34, DIM, 0.22, ARW)
    t(L + PW / 2, T - 35.3, f'{W:g}', 3.4, 'middle', DIM)
    line(L - 26, T, L - 41.5, T, DIM, 0.15)
    line(L - 1, T + PH, L - 41.5, T + PH, DIM, 0.15)
    line(L - 40, T, L - 40, T + PH, DIM, 0.22, ARW)
    t(L - 41.3, T + PH / 2, f'{H:g}', 3.4, 'middle', DIM, rot=-90)
    x0, y0, _, _ = g['mounts'][-1][0], g['mounts'][-1][1], 0, 0
    cx, cy = P(x0, y0)
    t(cx + g['mounts'][-1][2] / 2 * k + 1.4, cy - 1.4, f"Ø{g['mounts'][-1][2]:g}", 2.8, fill=DIM, weight='bold')
    t(L + PW / 2, T + PH + 10, f'Seen from above, as it sits on the board. Scale {k:g}:1.', 3.2, 'middle', GREY)

    # the right-hand column: the switch holes, the mounting holes, what it fits, the notes, the title block
    RX = L + PW + 30
    ry = T - 20
    t(RX, ry, 'Switch holes', 4.4, weight='bold')
    t(RX + 34, ry, f"{len(g['keys'])} × {g['hole']:g} square, each on its switch's centre hole; centres from the back-left corner", 3, fill=GREY)
    ry += 7
    per = -(-len(g['keys']) // 3) if len(g['keys']) > 24 else len(g['keys'])
    ncol = -(-len(g['keys']) // per)
    CW = 70
    for c in range(ncol):
        for cc, s_ in ((0, 'No.'), (9, 'Key'), (42, 'x'), (55, 'y')):
            t(RX + c * CW + cc, ry, s_, 3.1, weight='bold')
        line(RX + c * CW, ry + 1.4, RX + c * CW + 64, ry + 1.4)
    for i, (x, y, u, v) in enumerate(g['keys']):
        c, row = divmod(i, per)
        yy = ry + 6 + row * 5.05
        t(RX + c * CW, yy, str(i + 1), 3, weight='bold')
        t(RX + c * CW + 9, yy, v + (f' {u:g}u' if u != 1 else ''), 3)
        t(RX + c * CW + 42, yy, f'{x:.2f}', 3)
        t(RX + c * CW + 55, yy, f'{y:.2f}', 3)
    ry += 6 + per * 5.05 + 7
    t(RX, ry, 'Holes', 4.4, weight='bold')
    ry += 6.5
    for x, y, d, who in g['mounts']:
        boards = '; '.join(f"{b} {ref}" for b, ref in dict.fromkeys((b, ref) for b, _, ref in who))
        t(RX, ry, f'Ø{d:g} through at {x:g}, {y:g}: {boards}', 3)
        ry += 5.05
    ry += 7
    t(RX, ry, 'Fits', 4.4, weight='bold')
    ry += 6.5
    by_board = {}
    for b, rev, worst in g['fits']:
        by_board.setdefault(b, []).append((rev, worst))
    for b, revs in by_board.items():
        s_ = f"{b} Rev " + ' and '.join(sorted((r for r, _ in revs), reverse=True))
        off = [f"Rev {r}'s keys up to {w:.2f} mm off the holes" for r, w in revs if w > 0.005]
        t(RX, ry, s_ + (f" ({'; '.join(off)})" if off else ''), 3)
        ry += 5.05
    ry += 7
    t(RX, ry, 'Notes', 4.4, weight='bold')
    ry += 6.5
    notes = [f"A tool for building the {'keyboard' if len(g['keys']) > 24 else 'keypad'}, not part of the computer: it holds the key switches square while they are soldered.",
             f"Printed, {g['thickness']:g} mm thick, flat. Outside corners R{r:g}, inside corners sharp.",
             f"A Cherry MX switch is 14 mm square: each hole leaves it {(g['hole'] - 14) / 2:g} mm a side."]
    if len(g['boxes']) > 1:
        notes.append("Its shape keeps it off the boards' taller parts: it sits on the switches about 5 mm above the board, "
                     "and only the parts lying flat pass under it.")
    for n in g['notches']:
        notes.append(f"Notched for the {n['board']}'s {n['part']} ({n['value']}): its courtyard and at least {n['clear']:g} mm more. "
                     "Fit the key switches before the boards' other tall parts: the jig sits on the switches about 5 mm "
                     "above the board, over everything else in its outline.")
    notes.append('All dimensions in mm.')
    for s_ in notes:
        for i_, ln in enumerate(_wrap(s_, 96)):
            t(RX, ry + i_ * 3.9, ln, 3)
        ry += len(_wrap(s_, 96)) * 3.9 + 1.6
    SW = RX + 3 * CW + 4 if ncol == 3 else RX + 190
    bx, bw = RX, SW - 12 - RX
    by = max(ry + 8, T + PH - 44)
    rows = [('Part', name), ('Material', f"{g['thickness']:g} mm, 3D-printed"),
            ('Print file', f'CAD/Parts/{name}/{name}.stl'),
            ('Made from', f"CAD/Parts/{name}/{name}.json and the boards' PCBs"),
            ('Scale', f'{k:g}:1 printed at full size' if k != 1 else '1:1 printed at full size'),
            ('Status', jig_status(a, name))]
    rh = 7.4
    A(f'<rect x="{bx:g}" y="{by:g}" width="{bw:g}" height="{rh * len(rows):g}" fill="none" stroke="{INK}" stroke-width="0.4"/>')
    for i, (kk, v) in enumerate(rows):
        yy = by + rh * i
        if i:
            line(bx, yy, bx + bw, yy, INK, 0.2)
        t(bx + 2.5, yy + 5, kk, 2.9, fill=GREY)
        t(bx + 26, yy + 5, v, 3.3, weight='bold' if i == 0 else 'normal', fill='#b4561e' if kk == 'Status' and 'Draft' in v else INK)
    line(bx + 23.5, by, bx + 23.5, by + rh * len(rows), INK, 0.2)
    SH = max(by + rh * len(rows), T + PH + 12) + 20
    t(L - 46, 17, f'{name}: dimensioned drawing', 7.2, weight='bold')
    t(L - 46, 25, 'The jig as it is printed, each switch hole numbered, and the boards it fits.', 3.6, fill=GREY)
    line(12, SH - 11, SW - 12, SH - 11)
    t(12, SH - 6, f"6502-{a['_repo']} · CAD/Drawings/{name} Drawing.svg, generated from CAD/Parts/{name}/{name}.json and the boards' PCBs", 3, fill=GREY)
    t(SW - 12, SH - 6, '© 2026 A.C. Wright Design', 3, 'end', GREY)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SW:g} {SH:g}" width="{SW:g}mm" height="{SH:g}mm" '
            f'font-family="Helvetica, Arial, sans-serif">'
            f'<!-- Generated by Tools/cad/dimensioned.py from CAD/Parts/{name}/{name}.json and the boards\' PCBs (jigs.py). Edit those, not this file. -->'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9z" fill="{DIM}"/></marker></defs>'
            f'<rect width="{SW:g}" height="{SH:g}" fill="#fff"/>')
    return head + '\n'.join(o) + '</svg>\n'


# ---------------------------------------------------------------------------------------------------------------------
# An enclosure base (C19): drawn from bases.py's geometry, the data its STL is made from.

def base_status(a, board, rev):
    ok = listed(a).get('bases', {}).get(f'{board}/Rev {rev}', {}).get('approved')
    return f'Approved by the owner, {ok}' if ok else 'Draft, for the owner’s approval'


def base_svg(a, board, rev, spec, g):
    W, H, w, R = g['W'], g['H'], g['wall'], g['corner']
    fl, top, bh, f = g['floor'], g['height'], g['boss_height'], g['foot']
    k = 1.0 if W >= 180 else (1.5 if W >= 110 else 2.0)
    o = []
    A = o.append

    def t(x, y, s_, size=3.2, anchor='start', fill=INK, weight='normal', rot=None):
        tr = f' transform="rotate({rot} {x:g} {y:g})"' if rot is not None else ''
        A(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}"{tr}>{esc(s_)}</text>')

    def line(x0, y0, x1, y1, c=INK, w_=0.25, extra=''):
        A(f'<line x1="{x0:g}" y1="{y0:g}" x2="{x1:g}" y2="{y1:g}" stroke="{c}" stroke-width="{w_:g}"{extra}/>')

    def poly(pts, c=DIM, w_=0.15):
        A('<polyline points="' + ' '.join(f'{x:g},{y:g}' for x, y in pts) + f'" fill="none" stroke="{c}" stroke-width="{w_:g}"/>')
    ARW = ' marker-start="url(#a)" marker-end="url(#a)"'

    def rrect(x, y, ww, hh, r):
        return (f'M{x + r:g},{y:g} H{x + ww - r:g} A{r:g},{r:g} 0 0,1 {x + ww:g},{y + r:g} V{y + hh - r:g} '
                f'A{r:g},{r:g} 0 0,1 {x + ww - r:g},{y + hh:g} H{x + r:g} A{r:g},{r:g} 0 0,1 {x:g},{y + hh - r:g} '
                f'V{y + r:g} A{r:g},{r:g} 0 0,1 {x + r:g},{y:g}z')

    L, T = 58, 66
    PW, PH = W * k, H * k
    P = lambda x, y: (L + x * k, T + y * k)
    bosses = g['bosses']
    # the plan, seen from above: the floor, the rim darker, the bosses and their pads, every hole white
    A(f'<g transform="translate({L} {T}) scale({k:g})">')
    A(f'<path d="{rrect(0, 0, W, H, R)}" fill="#c9d3de" stroke="{INK}" stroke-width="{0.45 / k:g}"/>')
    A(f'<path d="{rrect(w, w, g["board_W"], g["board_H"], g["board_R"])}" fill="#eef2f6" stroke="{INK}" stroke-width="{0.3 / k:g}"/>')
    for _, x, y, _, bd, join in bosses:
        r = bd / 2
        if join:
            dx, dy = join
            x0, x1 = (x - r, x + r) if dy else sorted((x, x + dx * (r + w)))
            y0, y1 = (y - r, y + r) if dx else sorted((y, y + dy * (r + w)))
            x0, x1, y0, y1 = max(x0, w), min(x1, W - w), max(y0, w), min(y1, H - w)
            A(f'<rect x="{x0:g}" y="{y0:g}" width="{x1 - x0:g}" height="{y1 - y0:g}" fill="#c9d3de"/>')
        A(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="#c9d3de" stroke="{INK}" stroke-width="{0.3 / k:g}"/>')
        if join:   # the pad's straight sides, out to the rim
            dx, dy = join
            for s_ in (-1, 1):
                if dy:
                    line(x + s_ * r, y, x + s_ * r, w if dy < 0 else H - w, INK, 0.3 / k)
                else:
                    line(x, y + s_ * r, w if dx < 0 else W - w, y + s_ * r, INK, 0.3 / k)
    for _, x, y, d, _, _ in bosses:
        A(f'<circle cx="{x:g}" cy="{y:g}" r="{d / 2:g}" fill="#fff" stroke="{INK}" stroke-width="{0.3 / k:g}"/>')
    A('</g>')
    # each hole numbered, up and to its right
    for i, (_, x, y, d, bd, _) in enumerate(bosses):
        cx, cy = P(x, y)
        nx, ny = cx + bd / 2 * k * 0.72 + 1.4, cy - bd / 2 * k * 0.72 - 1.4
        A(f'<circle cx="{nx:g}" cy="{ny:g}" r="2.4" fill="{DIM}"/>')
        t(nx, ny + 1.05, str(i + 1), 2.8, 'middle', '#fff', 'bold')
    # ordinates from the back-left corner: the holes' centres
    for _, x, y, d, _, _ in bosses:
        cx, cy = P(x, y)
        line(cx - d / 2 * k - 1, cy, cx + d / 2 * k + 1, cy, GREY, 0.12)
        line(cx, cy - d / 2 * k - 1, cx, cy + d / 2 * k + 1, GREY, 0.12)
        line(cx, cy, cx, T, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
        line(cx, cy, L, cy, FAINT, 0.12, ' stroke-dasharray="1 0.8"')
    xs = sorted({round(b[1], 2) for b in bosses})
    ys = sorted({round(b[2], 2) for b in bosses})
    t(L, T - 14.5, '0', 3.2, 'middle', DIM, rot=-90)
    line(L, T - 1, L, T - 12, DIM, 0.15)
    for v, p_ in zip(xs, _spread([L + v * k for v in xs], 4.4)):
        poly([(L + v * k, T - 1), (L + v * k, T - 6), (p_, T - 9), (p_, T - 12)])
        t(p_ + 1.1, T - 13, f'{v:g}', 3.2, 'start', DIM, rot=-90)
    t(L - 14, T + 1.1, '0', 3.2, 'end', DIM)
    line(L - 1, T, L - 12, T, DIM, 0.15)
    for v, p_ in zip(ys, _spread([T + v * k for v in ys], 4.4)):
        poly([(L - 1, T + v * k), (L - 6, T + v * k), (L - 9, p_), (L - 12, p_)])
        t(L - 13, p_ + 1.1, f'{v:g}', 3.2, 'end', DIM)
    line(L, T - 16, L, T - 35.5, DIM, 0.15)
    line(L + PW, T - 1, L + PW, T - 35.5, DIM, 0.15)
    line(L, T - 34, L + PW, T - 34, DIM, 0.22, ARW)
    t(L + PW / 2, T - 35.3, f'{W:g}', 3.4, 'middle', DIM)
    line(L - 26, T, L - 41.5, T, DIM, 0.15)
    line(L - 1, T + PH, L - 41.5, T + PH, DIM, 0.15)
    line(L - 40, T, L - 40, T + PH, DIM, 0.22, ARW)
    t(L - 41.3, T + PH / 2, f'{H:g}', 3.4, 'middle', DIM, rot=-90)
    # callouts under the plan: the rim's inside, the corners
    t(L + PW, T + PH + 6, f"R{R:g}, 4 corners. Rim {w:g} thick; inside it, the board's outline: "
      f"{g['board_W']:g} × {g['board_H']:g}, R{g['board_R']:g}", 3, 'end', DIM)
    t(L, T + PH + 6, f'Seen from above, as the board sits in it. Scale {k:g}:1.', 3.2, 'start', GREY)

    # two sections, 4:1: through a pad that joins the rim (or a corner boss), and through a boss that stands free
    S = 4
    SY = T + PH + 30
    joined = next((b for b in bosses if b[5]), None) or bosses[0]
    free = next((b for b in bosses if not b[5] and min(b[1], b[2], W - b[1], H - b[2]) > b[4] / 2 + w + f), None)
    sx = L

    def section(b, label, from_edge):
        nonlocal sx
        _, x, y, d, bd, join = b
        r = bd / 2
        # along the cut: u from the base's outer edge (if from_edge) through the boss's centre
        if from_edge:
            c = round(min(x, y, W - x, H - y), 4)   # the hole's centre from the nearest edge
            u0, u1 = 0, c + r + f + 5
        else:
            c = r + f + 4
            u0, u1 = 0, 2 * c
        Z = lambda z: SY + 34 - z * S
        U = lambda u: sx + (u - u0) * S
        A(f'<g>')
        # the profile, filled: floor, rim (from the edge), the boss with its foot rounds, less the hole
        pts = []
        if from_edge:
            pts = [(0, 0), (u1, 0), (u1, fl), (c + r + f, fl)]
            pts += [(c + r + f - f * math.sin(th / 12 * math.pi / 2), fl + f - f * math.cos(th / 12 * math.pi / 2)) for th in range(1, 13)]
            pts += [(c + r, fl + bh), (c + d / 2, fl + bh), (c + d / 2, 0), (c - d / 2, 0), (c - d / 2, fl + bh),
                    (w, fl + bh), (w, top), (0, top)]
        else:
            m = math
            pts = [(0, 0), (u1, 0), (u1, fl), (c + r + f, fl)]
            pts += [(c + r + f - f * m.sin(th / 12 * m.pi / 2), fl + f - f * m.cos(th / 12 * m.pi / 2)) for th in range(1, 13)]
            pts += [(c + r, fl + bh), (c + d / 2, fl + bh), (c + d / 2, 0), (c - d / 2, 0), (c - d / 2, fl + bh), (c - r, fl + bh)]
            pts += [(c - r - f + f * m.sin(th / 12 * m.pi / 2), fl + f - f * m.cos(th / 12 * m.pi / 2)) for th in range(12, 0, -1)]
            pts += [(c - r - f, fl), (0, fl)]
        A('<path d="M' + ' L'.join(f'{U(u):g},{Z(z):g}' for u, z in pts) + f'z" fill="#c9d3de" stroke="{INK}" stroke-width="0.35" fill-rule="evenodd"/>')
        # the board, resting on the boss
        bx0 = U(w if from_edge else 0)
        A(f'<rect x="{bx0:g}" y="{Z(fl + bh + 1.6):g}" width="{U(u1) - bx0:g}" height="{1.6 * S:g}" fill="none" stroke="{GREY}" '
          f'stroke-width="0.3" stroke-dasharray="2 1.2"/>')
        t(U(u1) - 1, Z(fl + bh + 1.6) - 1.5, 'the board', 2.8, 'end', GREY)
        line(U(c), Z(-0.8), U(c), Z(top + 2.6), GREY, 0.15, ' stroke-dasharray="3 1 0.6 1"')
        A('</g>')
        # dimensions: the floor, the boss's top, the height (from the edge), the hole, the boss
        lx = sx - 6
        for z1, s_ in ((fl, f'{fl:g}'), (fl + bh, f'{fl + bh:g}')) + (((top, f'{top:g}'),) if from_edge else ()):
            line(lx - 1, Z(z1), U(0) - 1, Z(z1), DIM, 0.12)
        line(lx - 1, Z(0), U(0) - 1, Z(0), DIM, 0.12)
        for i, (z1, s_) in enumerate(((fl, f'{fl:g}'), (fl + bh, f'{fl + bh:g}')) + (((top, f'{top:g}'),) if from_edge else ())):
            xx = lx - 4 - i * 7
            line(xx, Z(0), xx, Z(z1), DIM, 0.2, ARW)
            t(xx - 1.2, (Z(0) + Z(z1)) / 2, s_, 3, 'middle', DIM, rot=-90)
        yb = Z(-0.8) + 6
        line(U(c - d / 2), Z(0) + 1, U(c - d / 2), yb + 1, DIM, 0.12)
        line(U(c + d / 2), Z(0) + 1, U(c + d / 2), yb + 1, DIM, 0.12)
        line(U(c - d / 2), yb, U(c + d / 2), yb, DIM, 0.2, ARW)
        t(U(c + d / 2) + 1.5, yb + 1.1, f'Ø{d:g}', 3, 'start', DIM)
        if from_edge:   # the hole's centre from the base's edge
            yc = yb + 10
            line(U(0), Z(0) + 1, U(0), yc + 1, DIM, 0.12)
            line(U(c), yb + 1, U(c), yc + 1, DIM, 0.12)
            line(U(0), yc, U(c), yc, DIM, 0.2, ARW)
            t(U(c / 2), yc + 4.4, f'{c:g}', 3, 'middle', DIM)
        yt = Z(top + 2.6) - 3
        lo = c - r if not (from_edge and join) else w
        line(U(c + r), Z(fl + bh) - 1, U(c + r), yt - 1, DIM, 0.12)
        line(U(lo), Z(fl + bh) - 1, U(lo), yt - 1, DIM, 0.12)
        line(U(lo), yt, U(c + r), yt, DIM, 0.2, ARW)
        t((U(lo) + U(c + r)) / 2, yt - 1.4, f'{c + r - lo:g}' if lo == w else f'Ø{bd:g}', 3, 'middle', DIM)
        if from_edge:
            line(U(0), Z(top) - 1, U(0), yt - 1, DIM, 0.12)
            line(U(0), yt, U(w), yt, DIM, 0.2, ARW)
            t(U(w / 2), yt - 1.4, f'{w:g}', 3, 'middle', DIM)
        # the foot's round
        fx, fz = U(c + r + f * 0.3), Z(fl + f * 0.3)
        poly([(fx, fz), (fx + 6, fz - 8), (fx + 14, fz - 8)])
        t(fx + 14.5, fz - 7.2, f'R{f:g}', 3, fill=DIM)
        t(sx, yt - 9, label, 3.6, weight='bold')
        sx = U(u1) + 34
        return U(u1)

    n_joined = bosses.index(joined) + 1
    kind = 'a pad that joins the rim' if joined[5] else 'a corner boss'
    section(joined, f'Section through hole {n_joined}, {kind}, 4:1', True)
    if free:
        section(free, f'Section through hole {bosses.index(free) + 1}, a boss that stands free, 4:1', False)
    sections_bottom = SY + 34 + 26

    # the right-hand column: the holes, what it fits, the notes, the title block
    RX = L + PW + 30
    ry = T - 20
    t(RX, ry, 'Holes and bosses', 4.4, weight='bold')
    t(RX + 46, ry, 'centres from the back-left corner', 3, fill=GREY)
    ry += 7
    for cc, s_ in ((0, 'No.'), (9, 'Hole'), (30, 'Boss'), (48, 'x'), (62, 'y'), (76, 'Board'), (96, 'Pad')):
        t(RX + cc, ry, s_, 3.1, weight='bold')
    line(RX, ry + 1.4, RX + 180, ry + 1.4)
    for i, (ref, x, y, d, bd, join) in enumerate(bosses):
        yy = ry + 6 + i * 5.05
        corner = not join and min(x, y, W - x, H - y) <= bd / 2 + w + 1e-6
        pad = 'joins the rim, its own width' if join else ('follows the corner' if corner else 'stands free')
        for cc, s_ in ((0, str(i + 1)), (9, f'Ø{d:g} through'), (30, f'Ø{bd:g}'), (48, f'{x:.2f}'), (62, f'{y:.2f}'), (76, ref), (96, pad)):
            t(RX + cc, yy, s_, 3, weight='bold' if cc == 0 else 'normal')
    ry += 6 + len(bosses) * 5.05 + 7
    t(RX, ry, 'Fits', 4.4, weight='bold')
    ry += 6.5
    t(RX, ry, f"{board} Rev " + ' and '.join(sorted(g['fits'], reverse=True))
      + (': the same outline and mounting holes, checked from their PCBs' if len(g['fits']) > 1 else ''), 3)
    ry += 5.05 + 7
    t(RX, ry, 'Notes', 4.4, weight='bold')
    ry += 6.5
    nM = collections.Counter(b[3] for b in bosses)
    notes = [f"3D-printed, flat, floor down: {W:g} × {H:g} × {top:g}. A floor {fl:g} thick, the board's outline grown "
             f"by {w:g} on every side, and a rim {w:g} thick round the board, {top - fl:g} above the floor.",
             f"The board drops into the rim and rests on the bosses, {bh:g} above the floor: its leads, trimmed, clear "
             f"the floor. Nothing else is on its underside.",
             'A boss that touches a straight edge of the rim joins it by its own width; one on a corner follows the '
             f"corner's curve. Every boss's foot is rounded R{f:g} into the floor.",
             '; '.join(f"{n} × Ø{d:g} through, each on a Ø{spec['bosses'][f'{d:g}']:g} boss" for d, n in sorted(nM.items(), reverse=True)) + '.',
             "Printed whole, as drawn, even where it is bigger than a printer's bed: a builder with a smaller bed "
             'splits it.',
             'All dimensions in mm.']
    for s_ in notes:
        for i_, ln in enumerate(_wrap(s_, 96)):
            t(RX, ry + i_ * 3.9, ln, 3)
        ry += len(_wrap(s_, 96)) * 3.9 + 1.6
    SW = RX + 190
    bx, bw = RX, SW - 12 - RX
    by = max(ry + 8, sections_bottom - 44)
    rows = [('Part', f'{board} Rev {rev} enclosure base'), ('Material', f'3D-printed, {top:g} mm tall'),
            ('Print file', f'CAD/Enclosures/{board}/Rev {rev}/Base.stl'),
            ('Made from', f"CAD/Enclosures/{board}/Base.json and the board's PCB"),
            ('Scale', f'{k:g}:1, sections 4:1, printed at full size'),
            ('Status', base_status(a, board, rev))]
    rh = 7.4
    A(f'<rect x="{bx:g}" y="{by:g}" width="{bw:g}" height="{rh * len(rows):g}" fill="none" stroke="{INK}" stroke-width="0.4"/>')
    for i, (kk, v) in enumerate(rows):
        yy = by + rh * i
        if i:
            line(bx, yy, bx + bw, yy, INK, 0.2)
        t(bx + 2.5, yy + 5, kk, 2.9, fill=GREY)
        t(bx + 26, yy + 5, v, 3.3, weight='bold' if i == 0 else 'normal', fill='#b4561e' if kk == 'Status' and 'Draft' in v else INK)
    line(bx + 23.5, by, bx + 23.5, by + rh * len(rows), INK, 0.2)
    SH = max(by + rh * len(rows), sections_bottom) + 20
    t(L - 46, 17, f'{board} Rev {rev} enclosure base: dimensioned drawing', 7.2, weight='bold')
    t(L - 46, 25, 'The base as it is printed, each hole numbered, and sections through its bosses.', 3.6, fill=GREY)
    line(12, SH - 11, SW - 12, SH - 11)
    rel = f'CAD/Drawings/{board}/Rev {rev}/{board} Enclosure Base Drawing.svg'
    t(12, SH - 6, f"6502-{a['_repo']} · {rel}, generated from CAD/Enclosures/{board}/Base.json and the board's PCB", 3, fill=GREY)
    t(SW - 12, SH - 6, '© 2026 A.C. Wright Design', 3, 'end', GREY)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SW:g} {SH:g}" width="{SW:g}mm" height="{SH:g}mm" '
            f'font-family="Helvetica, Arial, sans-serif">'
            f'<!-- Generated by Tools/cad/dimensioned.py from CAD/Enclosures/{board}/Base.json and the board\'s PCB (bases.py). Edit those, not this file. -->'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9z" fill="{DIM}"/></marker></defs>'
            f'<rect width="{SW:g}" height="{SH:g}" fill="#fff"/>')
    return head + '\n'.join(o) + '</svg>\n'
