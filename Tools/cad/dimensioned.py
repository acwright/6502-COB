"""The dimensioned drawings of the CAD parts (CAD.md C8): the part itself, as made, for the owner to approve and for
anyone making one. Each is generated from the same data as the part, never edited by hand: a change is marked on the
drawing, made in the data, and both generated again.

  plate_svg(a)    CAD/Drawings/Plate Drawing.svg: the base plate, from the assembly file and the standards, the data
                  Plate.svg is cut from

The plate's holes carry the mounting drawing's numbers, so the two drawings name every hole alike.
"""
import collections, json, os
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
