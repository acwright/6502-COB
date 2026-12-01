"""Keyswitch jigs (CAD.md C18): a flat printed plate with a square hole for every key switch, that holds the switches
square while they are soldered. A tool for the builder, not part of the computer. Generated from the boards' PCBs,
so a jig never disagrees with the keyboard it is for.

  jigs(repo)            [(name, spec)] for every CAD/Parts/<name>/<name>.json that says "kind": "keyswitch jig"
  geometry(repo, spec)  the jig as drawn: its size, its keys and its mounting holes, in the jig's own frame
  svg(repo, name)       CAD/Parts/<name>/<name>.svg: the jig's plan, in the cut files' style, which solid.py makes
                        <name>.stl from at the jig's thickness
  check(repo)           [fault]: a listed board whose keys aren't the frame board's, a hole that isn't there or that
                        meets a switch hole

The data file names the boards the jig fits. The first is the frame: the jig's outline is a box, or the union of
boxes, in that board's frame (x right, y towards the front, from the board's back-left corner), with its outside
corners rounded to the given radius and its inside corners sharp; the jig's own frame starts at the outline's
back-left corner. A union of boxes keeps a jig off a board's taller parts. A notch clears one part the builder may
have fitted before the switches (the Keypad Jig's, the Keypad Helper's J1, its GPIO connector: owner, 2026-11-30): it
is the frame board's courtyard of that part, grown by the clearance given and rounded out to 0.5 mm, cut in from the
nearest edge. Every other board, and every other revision, is laid on the frame board by its keys: its keys must
fall on the frame board's within 0.01 mm, or within the tolerance its "near" gives a revision (the Keypad Helper
1.0's are up to 0.19 mm off; owner, 2026-11-30: drawn for the aligned keys, it should still fit). Each board names the
holes the jig screws to it by, and the jig has a hole wherever any board has one. Every key's switch hole is a square
of the given size on the switch's centre: its 4 mm locating hole on the PCB.

The jig is the same part in every repository that keeps it (the ACE's and the COB's Keyboard Jig): it reads every
board's PCB from its own repository, so all five repositories must be checked out beside each other.
"""
import hashlib, json, math, os, re
from assembly import board_data, pcb_path
from common import repo_dir

PARTS = 'CAD/Parts'
TOL = 0.01


def jigs(repo):
    out = []
    root = f'{repo_dir(repo)}/{PARTS}'
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        p = f'{root}/{name}/{name}.json'
        if os.path.exists(p):
            spec = json.load(open(p))
            if spec.get('kind') == 'keyswitch jig':
                out.append((name, spec))
    return out


def board(b, rev):
    """(keys, holes, box) of one board revision, in its own frame: keys [(x, y, u, value, ref)] at their switches'
    centres, holes {ref: (x, y, drill)}, box (W, H)."""
    d = board_data(pcb_path(b['repo'], {'repo': b['repo'], 'board': b['board'], 'rev': rev}))
    x0, y0, x1, y1 = d['edge_box']
    keys = []
    for p in d['parts']:
        m = re.search(r'SW_Cherry_MX_([\d.]+)u', p['fpid'])
        if m:
            # the switch's centre: its 4 mm locating hole, the one nearest its courtyard's centre (a wide key's
            # stabiliser has 4 mm holes too)
            c = p['courtyard']
            cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
            hx, hy, _ = min((h for h in p['drills'] if abs(h[2] - 4.0) < 0.05), key=lambda h: (h[0] - cx) ** 2 + (h[1] - cy) ** 2)
            keys.append((round(hx - x0, 4), round(hy - y0, 4), float(m.group(1)), p['value'], p['ref']))
    holes = {h['ref']: (round(h['x'] - x0, 4), round(h['y'] - y0, 4), h['drill']) for h in d['holes']}
    return rows(keys), holes, (round(x1 - x0, 4), round(y1 - y0, 4))


def rows(keys):
    """The keys in reading order: row by row from the back, each left to right. A row is keys within 5 mm of each
    other front to back: a board can place a wide key a little off its row (the Keyboard Helper's ENTER and right
    SHIFT sit 0.05 mm behind theirs)."""
    out, row = [], []
    for k in sorted(keys, key=lambda k: k[1]):
        if row and k[1] - row[-1][1] > 5:
            out += sorted(row, key=lambda k: k[0])
            row = []
        row.append(k)
    return out + sorted(row, key=lambda k: k[0])


def geometry(repo, spec):
    """{W, H, corner, thickness, hole, keys, mounts, fits, faults}: keys [(x, y, u, value)] and mounts
    [(x, y, d, [(board, rev, ref)])], in the jig's frame."""
    faults = []
    first = spec['boards'][0]
    fkeys, _, _ = board(first, first['revs'][0])
    boxes = spec['outline'] if isinstance(spec['outline'][0], list) else [spec['outline']]
    bx0, by0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    W, H = round(max(b[2] for b in boxes) - bx0, 4), round(max(b[3] for b in boxes) - by0, 4)
    from shapely.geometry import box as sbox, Point
    from shapely.ops import unary_union
    shape = unary_union([sbox(b[0] - bx0, b[1] - by0, b[2] - bx0, b[3] - by0) for b in boxes])
    notches = []
    if spec.get('notches'):
        fd = board_data(pcb_path(first['repo'], {'repo': first['repo'], 'board': first['board'], 'rev': first['revs'][0]}))
        ex0, ey0 = fd['edge_box'][0], fd['edge_box'][1]
        for n in spec['notches']:
            p = next((p for p in fd['parts'] if p['ref'] == n['part']), None)
            if not p:
                faults.append(f"{first['board']} Rev {first['revs'][0]} has no {n['part']} for the {spec['name']}'s notch")
                continue
            c, cl = p['courtyard'], n.get('clear', 0)
            nx0, ny0 = math.floor((c[0] - ex0 - cl - bx0) * 2) / 2, math.floor((c[1] - ey0 - cl - by0) * 2) / 2
            nx1, ny1 = math.ceil((c[2] - ex0 + cl - bx0) * 2) / 2, math.ceil((c[3] - ey0 + cl - by0) * 2) / 2
            # cut in from the nearest edge of the jig
            side = min((ny0, 'back'), (H - ny1, 'front'), (nx0, 'left'), (W - nx1, 'right'))[1]
            nx0, ny0, nx1, ny1 = (0 if side == 'left' else nx0, 0 if side == 'back' else ny0,
                                  W if side == 'right' else nx1, H if side == 'front' else ny1)
            notches.append({'box': [nx0, ny0, nx1, ny1], 'part': n['part'], 'value': p['value'], 'board': first['board'], 'clear': cl})
            shape = shape.difference(sbox(nx0 - (1 if side == 'left' else 0), ny0 - (1 if side == 'back' else 0),
                                          nx1 + (1 if side == 'right' else 0), ny1 + (1 if side == 'front' else 0)))
    inner = shape.buffer(-spec['web'], join_style=2)
    keys = [(round(x - bx0, 4), round(y - by0, 4), u, v) for x, y, u, v, _ in fkeys]
    mounts, fits = [], []
    for b in spec['boards']:
        for rev in b['revs']:
            ks, holes, _ = board(b, rev)
            tol = b.get('near', {}).get(rev, TOL)
            # laid on the frame board by its first key (the back row's leftmost)
            dx, dy = round(fkeys[0][0] - ks[0][0], 4), round(fkeys[0][1] - ks[0][1], 4)
            worst = max((max(abs(k[0] + dx - f[0]), abs(k[1] + dy - f[1])) for k, f in zip(ks, fkeys)), default=0)
            if len(ks) != len(fkeys) or any(k[2] != f[2] for k, f in zip(ks, fkeys)) or worst > tol:
                faults.append(f"{b['board']} Rev {rev}'s keys aren't {first['board']} Rev {first['revs'][0]}'s within "
                              f"{tol:g} mm (worst {worst:.3f}), so the {spec['name']} doesn't fit it")
                continue
            fits.append((b['board'], rev, worst))
            for ref in b['holes']:
                if ref not in holes:
                    faults.append(f"{b['board']} Rev {rev} has no hole {ref} for the {spec['name']}")
                    continue
                x, y, d = holes[ref]
                x, y = round(x + dx - bx0, 3), round(y + dy - by0, 3)
                m = next((m for m in mounts if abs(m[0] - x) <= TOL and abs(m[1] - y) <= TOL and m[2] == d), None)
                if m:
                    if (b['board'], ref) not in [(q[0], q[2]) for q in m[3]]:
                        m[3].append((b['board'], rev, ref))
                else:
                    mounts.append((x, y, d, [(b['board'], rev, ref)]))
    s = spec['switch_hole'] / 2
    for x, y, d, who in mounts:
        if not inner.contains(Point(x, y).buffer(d / 2)):
            faults.append(f"the {spec['name']}'s hole for {who[0][0]} {who[0][2]} is off the jig, or within {spec['web']:g} mm of its edge")
        for kx, ky, _, v in keys:
            if abs(x - kx) < s + d / 2 + spec['web'] and abs(y - ky) < s + d / 2 + spec['web']:
                faults.append(f"the {spec['name']}'s hole for {who[0][0]} {who[0][2]} is within {spec['web']:g} mm of key {v}'s switch hole")
    for kx, ky, _, v in keys:
        if not inner.contains(sbox(kx - s, ky - s, kx + s, ky + s)):
            faults.append(f"key {v}'s switch hole is within {spec['web']:g} mm of the {spec['name']}'s edge")
    mounts.sort(key=lambda m: (m[1], m[0]))
    return {'W': W, 'H': H, 'outline': outline_path(shape, spec['corner']), 'corner': spec['corner'],
            'thickness': spec['thickness'], 'hole': spec['switch_hole'], 'keys': keys, 'mounts': mounts, 'fits': fits,
            'faults': faults, 'boxes': [[round(v - (bx0 if i % 2 == 0 else by0), 4) for i, v in enumerate(b)] for b in boxes],
            'notches': notches}


def outline_path(shape, r):
    """The SVG path of an outline made of boxes, less its notches: its outside corners rounded to r, its inside
    corners sharp."""
    pts = list(shape.exterior.coords)[:-1]
    # drop points on a straight run, then go clockwise as the SVG sees it (y down): the shoelace sum is positive
    pts = [p for i, p in enumerate(pts)
           if (pts[i - 1][0] - p[0]) * (pts[(i + 1) % len(pts)][1] - p[1]) - (pts[i - 1][1] - p[1]) * (pts[(i + 1) % len(pts)][0] - p[0])]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
        pts.reverse()
    f = lambda v: f'{round(v, 3):g}'
    d = []
    n = len(pts)
    for i, p in enumerate(pts):
        a, c = pts[i - 1], pts[(i + 1) % n]
        turn = (p[0] - a[0]) * (c[1] - p[1]) - (p[1] - a[1]) * (c[0] - p[0])
        if turn > 0:   # an outside corner, clockwise as drawn: round it
            ux, uy = (p[0] - a[0]) / abs(p[0] - a[0] or p[1] - a[1]), (p[1] - a[1]) / abs(p[0] - a[0] or p[1] - a[1])
            vx, vy = (c[0] - p[0]) / abs(c[0] - p[0] or c[1] - p[1]), (c[1] - p[1]) / abs(c[0] - p[0] or c[1] - p[1])
            s0, s1 = (p[0] - ux * r, p[1] - uy * r), (p[0] + vx * r, p[1] + vy * r)
            d.append(f"{'M' if not d else 'L'}{f(s0[0])},{f(s0[1])} A{f(r)},{f(r)} 0 0,1 {f(s1[0])},{f(s1[1])}")
        else:
            d.append(f"{'M' if not d else 'L'}{f(p[0])},{f(p[1])}")
    return ' '.join(d) + 'z'


def inputs(repo, name, spec):
    """The sha1 of everything the jig is made from: its data file, this file, and every listed board's PCB."""
    h = hashlib.sha1(open(f'{repo_dir(repo)}/{PARTS}/{name}/{name}.json', 'rb').read())
    h.update(open(os.path.abspath(__file__), 'rb').read())
    for b in spec['boards']:
        for rev in b['revs']:
            h.update(open(pcb_path(b['repo'], {'repo': b['repo'], 'board': b['board'], 'rev': rev}), 'rb').read())
    return h.hexdigest()


def svg(repo, name, spec):
    g = geometry(repo, spec)
    W, H, r, s = g['W'], g['H'], g['corner'], g['hole'] / 2
    f = lambda v: f'{round(v, 3):g}'
    white = 'fill="rgb(255,255,255)" stroke="rgb(0,0,0)" stroke-width="0.01" stroke-linecap="round" stroke-linejoin="round"'
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           f'<!-- Generated by Tools/cad/make.py (jigs.py) from {PARTS}/{name}/{name}.json and the boards\' PCBs. Edit those, not this file. inputs sha1 {inputs(repo, name, spec)} -->',
           f'<!-- {name}: a keyswitch jig, seen from above as it sits on the board. {f(g["thickness"])} mm, printed. -->',
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(W)}mm" height="{f(H)}mm" viewBox="0 0 {f(W)} {f(H)}" version="1.1" '
           f'data-thickness="{f(g["thickness"])}" style="background-color:rgb(255,255,255)">',
           f'<path d="{g["outline"]}" fill="rgb(0,0,0)" stroke-linecap="round" stroke-linejoin="round" />']
    for x, y, _, _ in g['keys']:
        out.append(f'<path d="M{f(x - s)},{f(y - s)} L{f(x + s)},{f(y - s)} L{f(x + s)},{f(y + s)} L{f(x - s)},{f(y + s)}z" {white} />')
    for x, y, d, _ in g['mounts']:
        out.append(f'<path d="M{f(x - d / 2)},{f(y)} a{f(d / 2)},{f(d / 2)} 0 1,1 {f(d)},0 a{f(d / 2)},{f(d / 2)} 0 1,1 {f(-d)},0z" {white} />')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


def check(repo):
    return [f'{repo}: {x}' for name, spec in jigs(repo) for x in geometry(repo, spec)['faults']]
