"""The cart shell: the two printed halves that close round a cart, and the cartridge label's template, from
CAD/Parts/<Shell>/<Shell>.json, the card edge standard (Tools/cardedge/standard.json) and the carts' PCBs.

  geometry(repo, spec)      the shell's numbers, in the card's frame, and its faults: a cart whose outline or holes
                            the shell doesn't take, a part or a lead where a post is, a sleeve that doesn't clear the
                            connector or a top's slot opening, a label that runs off the flat of the front
  solids(g)                 {'Back': part, 'Front': part}, with build123d, in that frame
  print_stl(part, half)     a half's STL as bytes, its outside face down on the bed
  drawing(repo, g, parts)   the dimensioned drawing, its views and sections cut from the solids themselves
  label_svg(g, repo)        the label's template, at full size, with its bleed, its safe area and the symbols' strip

The frame: x to the right and y down from the card's top-left corner, seen from its component side, and z towards the
viewer, 0 in the middle of the card. The solids have y turned (build123d's is up), so y there is minus the card's y.

The shell is symmetrical about the card: each half is half the thickness. The back half holds the card, component side
up: it lies on four posts, two pins go up through its M2 holes and two screws through its M3 holes. The front half's
posts press it down: they take the pins' ends, and the screws cut their own thread in them, so there are no nuts. The
screws go in from the back, so the front has only the label. Round the edge the back half's lip goes up into the front
half; a snap tab on each side, near the connector's end, where there are no screws, holds that end shut.
The sleeve goes over the connector's body while the tab goes into it, and the end wall rests on the connector's top.
The label's place is a shallow groove round it in the front face.
"""
import json, math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assembly import board_data, pcb_path  # noqa: E402
from common import repo_dir  # noqa: E402

CARDEDGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cardedge', 'standard.json')


def geometry(repo, spec):
    std = json.load(open(CARDEDGE))
    cart, out = std['cart'], std['outline']
    cw, body, tall = cart['width'], out['body'], out['height']
    tab0, tab1 = cart['tab_left'], cart['tab_left'] + out['tab_width']
    holes = {h: (v['x'], v['y'], 3.2 if 'M3' in v['footprint'] else 2.2) for h, v in cart['holes'].items()}
    faults, fits = [], []
    gp, w, T = spec['gaps'], spec['wall'], spec['thickness'] / 2
    b2 = spec['board'] / 2
    # the cavity and the body round it
    cav = (-gp['side'], -gp['top'], cw + gp['side'], body + gp['shoulder'])
    box = (cav[0] - w, cav[1] - w, cav[2] + w, cav[3] + spec['end_wall'])
    s = spec['sleeve']
    cx = (tab0 + tab1) / 2
    iw, ih = s['inside']
    sleeve = {'in': (cx - iw / 2, cx + iw / 2, ih / 2), 'out': (cx - iw / 2 - s['wall'], cx + iw / 2 + s['wall'], ih / 2 + s['wall']),
              'y0': box[3], 'y1': box[3] + s['length']}
    cn, so = spec['connector'], spec['slot_opening']
    if iw <= cn[0] or ih <= cn[1]:
        faults.append(f"the sleeve's inside, {iw:g} × {ih:g}, doesn't go over the connector's {cn[0]:g} × {cn[1]:g}")
    if iw + 2 * s['wall'] >= so[0] or ih + 2 * s['wall'] >= so[1]:
        faults.append(f"the sleeve's outside doesn't go through a top's slot opening, {so[0]:g} × {so[1]:g}")
    sc, pn = spec['screw'], spec['pin']
    bite = sc['length'] - sc['grip']
    if not 2 * sc['thread'] <= bite <= sc['pilot_depth'] - 0.5:
        faults.append(f"the screw goes {bite:g} into the front half's post: at least twice its thread's {sc['thread']:g}, and 0.5 short of the pilot's {sc['pilot_depth']:g}")
    if not 0.8 * sc['thread'] <= sc['pilot'] < 0.92 * sc['thread'] or sc['hole'] < sc['thread'] + 0.3:
        faults.append(f"the pilot, Ø{sc['pilot']:g}, or the hole, Ø{sc['hole']:g}, doesn't suit a {sc['size']} screw")
    # the carts
    play = {**{h: (3.2 - sc['hole']) / 2 for h in sc['holes']}, **{h: (2.2 - pn['pin']) / 2 for h in pn['holes']}}
    for board, revs in spec['boards'].items():
        for rev in revs:
            d = board_data(pcb_path(repo, {'board': board, 'rev': rev}))
            x0, y0, x1, y1 = d['edge_box']
            what = f'{board} Rev {rev}'
            if abs(x1 - x0 - cw) > 0.01 or abs(y1 - y0 - tall) > 0.01:
                faults.append(f'{what} is {x1 - x0:.2f} × {y1 - y0:.2f}, not the cart outline')
            hs = {h['ref']: (h['x'] - x0, h['y'] - y0) for h in d['holes']}
            off = [(h, hs[h][0] - holes[h][0], hs[h][1] - holes[h][1]) for h in holes if h in hs]
            if len(off) != 4:
                faults.append(f"{what} doesn't have the cart's four holes")
                continue
            # the card may shift to suit its holes: by the middle of their errors, and by less than half the sides' gap
            mx = (min(o[1] for o in off) + max(o[1] for o in off)) / 2
            my = (min(o[2] for o in off) + max(o[2] for o in off)) / 2
            for h, dx, dy in off:
                if math.hypot(dx - mx, dy - my) > play[h] - 0.02:
                    faults.append(f"{what}'s {h} is {math.hypot(dx - mx, dy - my):.3f} off, more than its play of {play[h]:.3f}")
            for p in d['parts']:
                c, q = p['courtyard'], p['pads']
                if p['ref'].startswith('J1') or not q or p['ref'] in holes:
                    continue
                for h, (hx, hy, _) in holes.items():
                    screw = h in sc['holes']
                    for bx, r, side in (((c, (sc['front_post'] if screw else pn['post']) / 2, 'front') if p['models'] else (None, 0, '')),
                                        ((q, (sc['back_post'] if screw else pn['post']) / 2, 'back') if 'THT' in p['fpid'] or 'DIP' in p['fpid'] else (None, 0, ''))):
                        if bx is None:
                            continue
                        dx = max(bx[0] - x0 - hx, hx - (bx[2] - x0), 0)
                        dy = max(bx[1] - y0 - hy, hy - (bx[3] - y0), 0)
                        if math.hypot(dx, dy) < r + 0.2:
                            faults.append(f"{what}'s {p['ref']} is {math.hypot(dx, dy):.2f} from {h}: the {side} post there needs {r + 0.2:g}")
                if p['side'] == 'B' and p['models']:
                    faults.append(f"{what}'s {p['ref']} is on its back: not looked at here")
            fits.append(what)
    lb = spec['label']
    lcx, lcy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    label = (lcx - lb['size'][0] / 2, lcy - lb['size'][1] / 2, lcx + lb['size'][0] / 2, lcy + lb['size'][1] / 2)
    m = min(label[0] - box[0], label[1] - box[1]) - lb['groove'] - spec['chamfer']
    if m < 1:
        faults.append(f"the label's groove is {m:.2f} from the front's bevel: at least 1")
    cl = spec['clip']
    last = spec['grips']['first'] + (spec['grips']['count'] - 1) * spec['grips']['pitch'] + spec['grips']['radius']
    if last + 1 > cl['from'] or cl['from'] + cl['length'] > cav[3] - 2:
        faults.append('the snap tab runs into the grips or the end wall')
    return {'spec': spec, 'card': (cw, body, tall, tab0, tab1, out['corner'], out['tab_fillet'], out['tab_corner']), 'holes': holes,
            'cav': cav, 'box': box, 'sleeve': sleeve, 'T': T, 'b2': b2, 'front_room': round(T - spec['face'] - b2, 3),
            'label': label, 'cx': cx, 'fits': fits, 'faults': faults,
            'W': round(box[2] - box[0], 3), 'H': round(sleeve['y1'] - box[1], 3), 'body_H': round(box[3] - box[1], 3)}


def _box(x0, x1, y0, y1, z0, z1):
    """A box by the card's x and y and z."""
    from build123d import Box, Pos
    return Pos((x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def _rr(x0, y0, x1, y1, r):
    from build123d import Pos, Rectangle, RectangleRounded
    return Pos((x0 + x1) / 2, -(y0 + y1) / 2) * (RectangleRounded(x1 - x0, y1 - y0, r) if r > 0 else Rectangle(x1 - x0, y1 - y0))


def _cyl(x, y, d, z0, z1, d1=None):
    """An upright cylinder, or a cone from d at z0 to d1 at z1."""
    from build123d import Cone, Cylinder, Pos
    c = Cylinder(d / 2, z1 - z0) if d1 is None else Cone(d / 2, d1 / 2, z1 - z0)
    return Pos(x, -y, (z0 + z1) / 2) * c


def solids(g):
    from build123d import Cylinder, Plane, Polygon, Pos, Rectangle, RectangleRounded, Rot, chamfer, extrude, loft
    sp, T, b2 = g['spec'], g['T'], g['b2']
    x0, y0, x1, y1 = g['box']
    c0, d0, c1, d1 = g['cav']
    w, face, j = sp['wall'], sp['face'], sp['joint']
    s, sl = sp['sleeve'], g['sleeve']
    tab0, tab1 = g['card'][3], g['card'][4]
    ts, sc, pn, cl, gr, lb = (sp[k] for k in ('tab_slot', 'screw', 'pin', 'clip', 'grips', 'label'))
    in_r = max(sp['corner'] - w, 0.5)

    # the whole shell: the body with its bevelled faces, less the cavity, and the sleeve on its end
    body = Pos(0, 0, -T) * extrude(_rr(x0, y0, x1, y1, sp['corner']), amount=2 * T)
    body = body.chamfer(sp['chamfer'], None, body.edges().filter_by(lambda e: abs(e.bounding_box().size.Z) < 1e-6))
    body -= Pos(0, 0, -T + face) * extrude(_rr(c0, d0, c1, d1, in_r), amount=2 * (T - face))
    pl = Plane(origin=(g['cx'], -sl['y0'], 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    ox, oz = sl['out'][1] - sl['out'][0], 2 * sl['out'][2]
    ix, iz = sl['in'][1] - sl['in'][0], 2 * sl['in'][2]
    inner = Rectangle(ix, iz)
    inner = chamfer(inner.vertices(), s['inside_corner'])
    tube = extrude(RectangleRounded(ox, oz, s['outside_corner']) - inner, amount=s['length'])
    lead = s['lead_in']
    a = Pos(0, 0, s['length'] - lead) * inner
    b = Pos(0, 0, s['length']) * chamfer(Rectangle(ix + 2 * lead, iz + 2 * lead).vertices(), s['inside_corner'] + lead)
    tube -= loft([a, b])
    shell = body + pl * tube
    # the tab's slot through the end wall, wider inside for the card's fillets
    hz = ts['height'] / 2
    u0, u1 = tab0 - ts['clear'], tab1 + ts['clear']
    shell -= _box(u0, u1, d1 - 0.5, y1 + 0.5, -hz, hz)
    r = ts['relief']
    for u, k in ((u0, -1), (u1, 1)):
        tri = Polygon((u, -(d1 - 0.1)), (u + k * (r + 0.1), -(d1 - 0.1)), (u, -(d1 + r)), align=None)
        shell -= extrude(tri, amount=hz, both=True)      # both ways: the triangle's normal depends on its side
    # the grips
    for i in range(gr['count']):
        for x in (x0, x1):
            shell -= _cyl(x, gr['first'] + i * gr['pitch'], 2 * gr['radius'], -T - 1, T + 1)

    big = 200
    back = shell & _box(-big, big, -big, big, -big, 0)
    front = shell & _box(-big, big, -big, big, 0, big)
    # the lip: the inner half of the side and top walls and of the end wall's shoulders, and of the sleeve's side walls
    lip = extrude(_rr(x0 + w / 2, y0 + w / 2, x1 - w / 2, y1 - sp['end_wall'] / 2, (sp['corner'] + in_r) / 2)
                  - _rr(c0, d0, c1, d1, in_r), amount=j)
    lip -= _box(u0 - r - 1, u1 + r + 1, d1 - 1, y1 + 1, -1, j + 1)
    h = s['wall'] / 2
    laps = [_box(sl['in'][0] - h, sl['in'][0], sl['y0'], sl['y1'], 0, s['lap']), _box(sl['in'][1], sl['in'][1] + h, sl['y0'], sl['y1'], 0, s['lap'])]
    lead_cut = loft([pl * a, pl * b])
    back, front = back + lip, front - lip
    for q in laps:
        back, front = back + (q - lead_cut), front - q
    # the posts
    zf = T - face
    for hn, (x, y, _) in g['holes'].items():
        screw = hn in sc['holes']
        bp, fp, foot = (sc['back_post'], sc['front_post'], sc['foot']) if screw else (pn['post'], pn['post'], pn['foot'])
        back = _foot(back + _cyl(x, y, bp, -zf - 0.1, -b2), x, y, bp / 2, -zf, foot)
        front = _foot(front + _cyl(x, y, fp, b2, zf + 0.1), x, y, fp / 2, zf, foot)
        if screw:
            zs = b2 - sc['grip']         # where the head's cone begins
            back -= _cyl(x, y, sc['head'], -T - 1, zs) + _cyl(x, y, sc['head'], zs, zs + sc['cone'], sc['hole']) + _cyl(x, y, sc['hole'], zs, T)
            front -= _cyl(x, y, sc['pilot'], b2 - 1, b2 + sc['pilot_depth'])
        else:
            top = b2 + pn['into']
            back += _cyl(x, y, pn['pin'], -b2 - 0.5, top - pn['tip']) + _cyl(x, y, pn['pin'], top - pn['tip'], top, pn['pin'] - 2 * pn['tip'])
            front -= _cyl(x, y, pn['socket'], b2 - 1, b2 + pn['socket_depth'])
    # the snap tabs: up from the back half's side walls, inside the front half's, a bead on each in a groove there
    for x, k in ((c0, 1), (c1, -1)):     # k: inwards
        ya, yb = cl['from'], cl['from'] + cl['length']
        prof = Polygon((x - k * 0.2, -cl['below']), (x, -cl['below']), (x + k * cl['thick'], -cl['below'] + cl['thick']),
                       (x + k * cl['thick'], cl['above']), (x, cl['above']), (x, 0), (x - k * 0.2, 0), align=None)
        sk = Plane(origin=(0, -ya, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * prof
        back += extrude(sk, amount=cl['length'], dir=(0, -1, 0))
        rod = lambda e: Pos(x, -(ya + yb) / 2, cl['bead_at']) * Rot(90, 0, 0) * Cylinder(cl['bead'], yb - ya + 2 * e)
        back += rod(0)
        front -= rod(cl['end_clear'])
    # the label's groove
    L, gw = g['label'], lb['groove']
    ring = _rr(L[0] - gw, L[1] - gw, L[2] + gw, L[3] + gw, lb['radius'] + gw) - _rr(*L, lb['radius'])
    front -= Pos(0, 0, T - lb['depth']) * extrude(ring, amount=lb['depth'] + 1)
    out = {'Back': back.clean(), 'Front': front.clean()}
    for n, p in out.items():
        if not p.is_valid or len(p.solids()) != 1:
            raise SystemExit(f'Cart Shell {n}: build123d made {len(p.solids())} solids, valid {p.is_valid}')
    return out


def _foot(part, x, y, r, z, f):
    """Round a post's foot into the face at z."""
    es = [e for e in part.edges() if abs(e.bounding_box().min.Z - z) < 1e-5 and abs(e.bounding_box().max.Z - z) < 1e-5
          and abs(math.hypot(e.bounding_box().center().X - x, e.bounding_box().center().Y + y)) < 0.01 and abs(e.bounding_box().size.X - 2 * r) < 0.01]
    if len(es) != 1:
        raise SystemExit(f'Cart Shell: {len(es)} edges at the foot of the post at {x:g}, {y:g}')
    return part.fillet(f, es)


def card(g):
    """The card as a solid, for checks and drawings."""
    from build123d import extrude, Pos
    cw, body, tall, t0, t1, r, fr, tc = g['card']
    sk = _rr(0, 0, cw, body, r) + _rr(t0, body - 2, t1, tall, 0)
    p = Pos(0, 0, -g['b2']) * extrude(sk, amount=2 * g['b2'])
    for x, y, d in g['holes'].values():
        p -= _cyl(x, y, d, -5, 5)
    return p


def print_stl(part, half, name):
    from build123d import Pos, Rot
    p = (Rot(180, 0, 0) * part) if half == 'Front' else part
    bb = p.bounding_box()
    p = Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * p
    verts, tris = p.tessellate(0.02, 0.2)
    body = bytearray()
    for a, b, c in tris:
        A, B, C = verts[a], verts[b], verts[c]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    return f'{name} {half}.stl: made by Tools/forge'.encode().ljust(80, b' ') + struct.pack('<I', len(tris)) + bytes(body)


# ---------------------------------------------------------------------------------------------------------------------
# the drawing

def _pts(e):
    from build123d import GeomType
    n = 1 if e.geom_type == GeomType.LINE else max(8, min(64, math.ceil(e.length / 0.3)))
    k = [i / n for i in range(n + 1)]
    return [(q.X, q.Y, q.Z) for q in (e.position_at(t) for t in k)]


def _view(part, frm, up=(0, 1, 0)):
    """The visible edges from a direction, as polylines in the view's own x (right) and y (up)."""
    d = 500
    vis, _ = part.project_to_viewport(tuple(d * v for v in frm), up, (0, 0, 0))
    out = [[(round(x, 3) + 0.0, round(y, 3) + 0.0) for x, y, _ in _pts(e)] for e in vis]
    return sorted(out)


def _cut(part, axis, at):
    """The part cut at x or y (the card's): [[ring]] of (depth z, the other coordinate, the card's y downwards)."""
    from build123d import Plane, section
    pl = Plane(origin=(at, 0, 0), z_dir=(1, 0, 0)) if axis == 'x' else Plane(origin=(0, -at, 0), z_dir=(0, 1, 0))
    out = []
    for f in section(part, section_by=pl).faces():
        rings = []
        for w in [f.outer_wire()] + list(f.inner_wires()):
            r = []
            for e in w.order_edges():
                q = _pts(e)
                if r and math.dist(q[0], r[-1]) > math.dist(q[-1], r[-1]):
                    q = q[::-1]
                elif not r and len(w.edges()) > 1:
                    nxt = _pts(w.order_edges()[1])
                    if min(math.dist(q[0], nxt[0]), math.dist(q[0], nxt[-1])) < min(math.dist(q[-1], nxt[0]), math.dist(q[-1], nxt[-1])):
                        q = q[::-1]
                r += q
            rings.append([(round(z, 3), round(-y if axis == 'x' else x, 3)) for x, y, z in r])
        out.append(rings)
    return sorted(out)      # OCCT gives the faces in no fixed order


def drawing(repo, g, parts):
    from dimensioned import DIM, FAINT, GREY, INK, _wrap, esc, status_of
    sp, T = g['spec'], g['T']
    name = sp['name']
    sc, pn, cl, lb, sl, s, ts = sp['screw'], sp['pin'], sp['clip'], sp['label'], g['sleeve'], sp['sleeve'], sp['tab_slot']
    x0, y0, x1, y1 = g['box']
    o = []
    A = o.append
    ARW = ' marker-start="url(#a)" marker-end="url(#a)"'
    f2 = lambda v: f'{round(v, 2):g}'

    def t(x, y, txt, size=3.2, anchor='start', fill=INK, weight='normal', rot=None):
        tr = f' transform="rotate({rot} {x:g} {y:g})"' if rot is not None else ''
        A(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}"{tr}>{esc(txt)}</text>')

    def line(xa, ya, xb, yb, c=INK, w=0.25, extra=''):
        A(f'<line x1="{xa:.6g}" y1="{ya:.6g}" x2="{xb:.6g}" y2="{yb:.6g}" stroke="{c}" stroke-width="{w:g}"{extra}/>')

    def poly(pts, c=DIM, w=0.15, extra=''):
        A('<polyline points="' + ' '.join(f'{x:.6g},{y:.6g}' for x, y in pts) + f'" fill="none" stroke="{c}" stroke-width="{w:g}"{extra}/>')

    def hdim(xa, xb, y, yfrom, txt, below=False):
        """A dimension across, at y, its witness lines from yfrom; the text beside it if it's too narrow."""
        for x in (xa, xb):
            line(x, yfrom, x, y + (1 if y > yfrom else -1), DIM, 0.12)
        if abs(xb - xa) > len(txt) * 1.8 + 1:
            line(xa, y, xb, y, DIM, 0.2, ARW)
            t((xa + xb) / 2, y - 1.2 if not below else y + 3.8, txt, 3, 'middle', DIM)
        else:
            line(min(xa, xb) - 4, y, min(xa, xb), y, DIM, 0.2, ' marker-end="url(#a)"')
            line(max(xa, xb) + 4, y, max(xa, xb), y, DIM, 0.2, ' marker-end="url(#a)"')
            t(max(xa, xb) + 4.8, y + 1.1, txt, 3, 'start', DIM)

    def vdim(ya, yb, x, xfrom, txt):
        for y in (ya, yb):
            line(xfrom, y, x + (1 if x > xfrom else -1), y, DIM, 0.12)
        if abs(yb - ya) > len(txt) * 1.8 + 1:
            line(x, ya, x, yb, DIM, 0.2, ARW)
            t(x - 1.2, (ya + yb) / 2, txt, 3, 'middle', DIM, rot=-90)
        else:
            line(x, min(ya, yb) - 4, x, min(ya, yb), DIM, 0.2, ' marker-end="url(#a)"')
            line(x, max(ya, yb) + 4, x, max(ya, yb), DIM, 0.2, ' marker-end="url(#a)"')
            t(x + 1.2, min(ya, yb) - 2.2, txt, 3, 'start', DIM)

    # the four views
    k, S = 1.5, 3
    VW, VH = g['W'] * k, g['H'] * k
    L, TT = 40, 66
    cols, rows_ = (L, L + VW + 52), (TT, TT + VH + 48)

    def view(half, side, col, row, title):
        """side 1 seen from the front, -1 from the back, which turns x round."""
        ox, oy = cols[col], rows_[row]
        X = (lambda x: ox + (x - x0) * k) if side > 0 else (lambda x: ox + (x1 - x) * k)
        Y = lambda y: oy + (y - y0) * k
        A(f'<g stroke="{INK}" stroke-width="0.25" fill="none" stroke-linecap="round">')
        for p in _view(parts[half], (0, 0, side)):
            A('<polyline points="' + ' '.join(f'{ox + (x - (x0 if side > 0 else -x1)) * k:.2f},{oy + (-y - y0) * k:.2f}' for x, y in p) + '"/>')
        A('</g>')
        t(ox, oy + VH + 13, title, 3.8, weight='bold')
        return X, Y

    X, Y = view('Front', 1, 0, 0, 'Front half, outside')
    hdim(X(x0), X(x1), Y(y0) - 9, Y(y0) - 1, f2(g['W']))
    vdim(Y(y0), Y(sl['y1']), X(x0) - 18, X(x0) - 1, f2(g['H']))
    vdim(Y(y0), Y(y1), X(x0) - 8, X(x0) - 1, f2(g['body_H']))
    hdim(X(sl['out'][0]), X(sl['out'][1]), Y(sl['y1']) + 5.5, Y(sl['y1']) + 1, f2(sl['out'][1] - sl['out'][0]), True)
    lx0, ly0, lx1, ly1 = g['label']
    t(X(g['cx']), Y((ly0 + ly1) / 2) - 3, 'The label', 4.2, 'middle', GREY, 'bold')
    t(X(g['cx']), Y((ly0 + ly1) / 2) + 2.5, f"{lb['size'][0]:g} × {lb['size'][1]:g}, R{lb['radius']:g}", 3.6, 'middle', DIM)
    t(X(g['cx']), Y((ly0 + ly1) / 2) + 7.5, f"(3 × 1½ in), inside a groove {lb['groove']:g} wide, {lb['depth']:g} deep", 3, 'middle', DIM)
    gr = sp['grips']
    t(X(x1) + 3, Y(gr['first'] + 3 * gr['pitch']) + 1, f"{gr['count']} × R{gr['radius']:g}", 2.8, fill=DIM)
    t(X(x1) + 3, Y(gr['first'] + 3 * gr['pitch']) + 5, f"{gr['pitch']:g} apart", 2.8, fill=DIM)

    X, Y = view('Back', -1, 1, 0, 'Back half, outside')
    xs = [g['holes'][h] for h in sc['holes']]
    hdim(X(xs[1][0]), X(xs[0][0]), Y(y0) - 9, Y(xs[0][1]) - 5, f2(xs[1][0] - xs[0][0]))
    hdim(X(x1), X(xs[1][0]), Y(y0) - 9, Y(y0) - 1, f2(x1 - xs[1][0]))
    vdim(Y(y0), Y(xs[0][1]), X(x1) - 8, X(x1) - 1, f2(xs[0][1] - y0))
    t(X(g['cx']), Y(xs[0][1]) + 1, f"2 × Ø{sc['head']:g} for the screws' heads", 3, 'middle', DIM)

    X, Y = view('Back', 1, 0, 1, 'Back half, inside: the card lies in it, component side up')
    XF, YF = view('Front', -1, 1, 1, 'Front half, inside')
    nums = [h for h in ('H1', 'H2', 'H3', 'H4')]
    for XX, YY in ((X, Y), (XF, YF)):
        for i, h in enumerate(nums):
            hx, hy, _ = g['holes'][h]
            px, py = XX(hx), YY(hy) + (11 if h in sc['holes'] else -9)
            A(f'<circle cx="{px:g}" cy="{py:g}" r="2.6" fill="{DIM}"/>')
            t(px, py + 1.1, str(i + 1), 3, 'middle', '#fff', 'bold')
    vdim(Y(cl['from']), Y(cl['from'] + cl['length']), X(x0) - 8, X(x0) - 1, f2(cl['length']))
    t(X(g['cx']), Y(30), 'The card, 81.8 × 57.62, in grey', 3, 'middle', GREY)
    cw, cb, tall, t0, t1, cr, _, _ = g['card']
    A(f'<path d="M{X(cr):g},{Y(0):g} H{X(cw - cr):g} A{cr * k:g},{cr * k:g} 0 0 1 {X(cw):g},{Y(cr):g} V{Y(cb - cr):g} A{cr * k:g},{cr * k:g} 0 0 1 {X(cw - cr):g},{Y(cb):g} '
      f'H{X(t1):g} V{Y(tall):g} H{X(t0):g} V{Y(cb):g} H{X(cr):g} A{cr * k:g},{cr * k:g} 0 0 1 {X(0):g},{Y(cb - cr):g} V{Y(cr):g} A{cr * k:g},{cr * k:g} 0 0 1 {X(cr):g},{Y(0):g}z" '
      f'fill="none" stroke="{GREY}" stroke-width="0.25" stroke-dasharray="2 1.2"/>')

    # the right-hand column
    RX = cols[1] + VW + 34
    ry = TT - 20
    t(RX, ry, "The card's holes", 4.4, weight='bold')
    t(RX + 40, ry, "centres from the card's top-left corner, component side up", 3, fill=GREY)
    ry += 7
    cc = (0, 9, 24, 36, 48, 96)
    for c, q in zip(cc, ('No.', 'Hole', 'x', 'y', 'Back half', 'Front half')):
        t(RX + c, ry, q, 3.1, weight='bold')
    line(RX, ry + 1.4, RX + 150, ry + 1.4)
    ry += 6
    for i, h in enumerate(nums):
        hx, hy, d = g['holes'][h]
        screw = h in sc['holes']
        row = (str(i + 1), h, f2(hx), f2(hy),
               f"post Ø{sc['back_post']:g}, Ø{sc['hole']:g} through" if screw else f"post Ø{pn['post']:g}, pin Ø{pn['pin']:g}",
               f"post Ø{sc['front_post']:g}, Ø{sc['pilot']:g} × {sc['pilot_depth']:g} deep" if screw else f"post Ø{pn['post']:g}, socket Ø{pn['socket']:g} × {pn['socket_depth']:g} deep")
        for c, q in zip(cc, row):
            t(RX + c, ry, q, 3, weight='bold' if c == 0 else 'normal')
        ry += 5.05
    ry += 7
    t(RX, ry, 'Fits', 4.4, weight='bold')
    ry += 6.5
    for b in sp['boards']:
        t(RX, ry, f"{b} Rev " + ', '.join(sp['boards'][b]), 3)
        ry += 5.05
    ry += 7
    t(RX, ry, 'Notes', 4.4, weight='bold')
    ry += 6.5
    notes = [
        f"Two halves, 3D-printed, each with its outside face down on the bed. Only the sleeve needs support under it. "
        f"Closed, {g['W']:g} × {g['H']:g} × {2 * T:g}, the same either side of the card.",
        f"Two screws go in from the back, through the card's M3 holes, and cut their own thread in the front half: no nuts. "
        f"{sc['size']} × {sc['length']:g} countersunk self-tapping screws, heads up to Ø{sc['head']:g}.",
        "Two printed pins go through the card's M2 holes.",
        "A snap tab on each side holds the connector's end shut, and the lip round the edge lines them up.",
        f"The sleeve goes over the card connector, {sp['connector'][0]:g} × {sp['connector'][1]:g}: {s['inside'][0]:g} × {s['inside'][1]:g} inside. "
        f"Outside it goes through every top's slot opening, {sp['slot_opening'][0]:g} × {sp['slot_opening'][1]:g} or bigger.",
        f"{g['front_room']:g} of room in front of the card, for a ROM in its socket.",
        'All dimensions in mm.']
    for n in notes:
        ls = _wrap(n, 100)
        for i, ln in enumerate(ls):
            t(RX, ry + i * 3.9, ln, 3)
        ry += len(ls) * 3.9 + 1.6
    # the two halves apart, for the eye
    ry += 10
    ek = 0.95
    iso = _view(parts['Back'], (0.35, 0.55, 1)), _view(parts['Front'], (0.35, 0.55, 1))
    for i, (vv, cap) in enumerate(zip(iso, ('The back half', 'The front half'))):
        mx, my = min(x for p in vv for x, _ in p), max(y for p in vv for _, y in p)
        wy = my - min(y for p in vv for _, y in p)
        ex = RX + i * 96
        A(f'<g stroke="{INK}" stroke-width="0.2" fill="none" stroke-linecap="round">')
        for p in vv:
            A('<polyline points="' + ' '.join(f'{ex + (x - mx) * ek:.2f},{ry + (my - y) * ek:.2f}' for x, y in p) + '"/>')
        A('</g>')
        t(ex + 44, ry + wy * ek + 7, cap, 3.2, 'middle', GREY)
        eb = ry + wy * ek + 12
    SW = RX + 200
    bx, bw = RX, SW - 12 - RX
    rows = [('Part', name), ('Material', f"3D-printed, two halves, {2 * T:g} mm thick closed"),
            ('Print files', f'CAD/Parts/{name}/{name} Back.stl and Front.stl, once approved'),
            ('Label', f'CAD/Parts/{name}/Cart Label Template.svg and .pdf'),
            ('Scale', f'{k:g}:1, sections {S}:1, printed at full size'), ('Status', status_of(sp.get('approved')))]
    if sp.get('approved'):
        rows[2] = ('Print files', f'CAD/Parts/{name}/{name} Back.stl and Front.stl')
    rh = 7.4
    by = eb + 6
    A(f'<rect x="{bx:g}" y="{by:g}" width="{bw:g}" height="{rh * len(rows):g}" fill="none" stroke="{INK}" stroke-width="0.4"/>')
    for i, (kk, v) in enumerate(rows):
        yy = by + rh * i
        if i:
            line(bx, yy, bx + bw, yy, INK, 0.2)
        t(bx + 2.5, yy + 5, kk, 2.9, fill=GREY)
        t(bx + 26, yy + 5, v, 3.3, weight='bold' if i == 0 else 'normal', fill='#b4561e' if kk == 'Status' and 'Draft' in v else INK)
    line(bx + 23.5, by, bx + 23.5, by + rh * len(rows), INK, 0.2)
    # the sections, 3:1, the back half on the left and the front half on the right
    SY = max(rows_[1] + VH + 44, by + rh * len(rows) + 26)
    cardp = card(g)
    sx = [L + 4]

    def sect(axis, at, lo, hi, title, tag):
        ox = sx[0] + T * S
        Z = lambda z: ox + z * S
        V = lambda v: SY + (v - lo) * S
        cid = f'c{len(sx)}'
        A(f'<clipPath id="{cid}"><rect x="{Z(-T) - 1:g}" y="{V(lo):g}" width="{2 * T * S + 2:g}" height="{(hi - lo) * S:g}"/></clipPath><g clip-path="url(#{cid})">')
        for p, fill in ((cardp, '#cfe3cf'), (parts['Back'], '#c9d3de'), (parts['Front'], '#e6d9c3')):
            for rings in _cut(p, axis, at):
                A('<path d="' + ' '.join('M' + ' L'.join(f'{Z(z):.2f},{V(v):.2f}' for z, v in r) + 'z' for r in rings)
                  + f'" fill="{fill}" stroke="{INK}" stroke-width="0.3" fill-rule="evenodd"/>')
        A('</g>')
        t(Z(-T), V(lo) - 14, title, 3.6, weight='bold')
        t(Z(-T), V(lo) - 9.5, tag, 2.9, fill=GREY)
        sx.append(0)
        sx[0] = Z(T) + 40
        return Z, V

    b2 = g['b2']
    Z, V = sect('x', xs[0][0], y0 - 0.5, 14, 'Through a screw', 'cut down through No. 1')
    zs = b2 - sc['grip']
    yb = V(14)
    hdim(Z(-T), Z(T), yb + 22, yb + 1, f2(2 * T), True)
    hdim(Z(-T), Z(zs), yb + 6, yb + 1, f2(zs + T), True)
    hdim(Z(zs), Z(b2), yb + 6, yb + 1, f2(sc['grip']), True)
    hdim(Z(b2), Z(b2 + sc['pilot_depth']), yb + 14, yb + 1, f2(sc['pilot_depth']), True)
    hdim(Z(-T), Z(-T + sp['face']), yb + 14, yb + 1, f2(sp['face']), True)
    yy = V(xs[0][1])
    line(Z(-T) - 3, yy, Z(T) + 2, yy, GREY, 0.15, ' stroke-dasharray="3 1 0.6 1"')
    for zz, txt in ((b2 + 5, f"Ø{sc['pilot']:g}"), (-2.6, f"Ø{sc['hole']:g}"), (-9.8, f"Ø{sc['head']:g}")):
        t(Z(zz), yy + 1.1, txt, 2.8, 'middle', DIM, 'bold')
    px = g['holes'][pn['holes'][0]][0]
    Z, V = sect('x', px, 38, sl['y1'] + 0.5, 'Through a pin, and the sleeve', 'cut down through No. 3')
    yb = V(sl['y1'] + 0.5)
    py = g['holes'][pn['holes'][0]][1]
    t(Z(-6), V(py) + 1.1, f"post Ø{pn['post']:g}", 2.8, 'middle', DIM, 'bold')
    poly([(Z(b2 + 0.5), V(py)), (Z(3), V(py - 5)), (Z(3.6), V(py - 5))])
    t(Z(3.8), V(py - 5) - 2, f"pin Ø{pn['pin']:g}", 2.8, fill=DIM)
    t(Z(3.8), V(py - 5) + 2, f"socket Ø{pn['socket']:g}", 2.8, fill=DIM)
    vdim(V(sl['y0']), V(sl['y1']), Z(T) + 6, Z(sl['out'][2]) + 1, f2(s['length']))
    vdim(V(g['cav'][3]), V(y1), Z(T) + 14, Z(T) + 1, f2(sp['end_wall']))
    hdim(Z(-sl['in'][2]), Z(sl['in'][2]), yb + 6, yb, f2(2 * sl['in'][2]), True)
    hdim(Z(-sl['out'][2]), Z(sl['out'][2]), yb + 14, yb, f2(2 * sl['out'][2]), True)
    Z, V = sect('x', g['cx'], 38, sl['y1'] + 0.5, 'Through the middle, on a connector', 'the connector dashed, by the calipers')
    cn = sp['connector'][1] / 2
    yb = V(sl['y1'] + 0.5)
    A(f'<path d="M{Z(-cn):g},{yb:g} V{V(y1):g} H{Z(cn):g} V{yb:g}" fill="none" stroke="#b4561e" stroke-width="0.35" stroke-dasharray="2 1.2"/>')
    hdim(Z(-cn), Z(cn), yb + 6, yb, f2(2 * cn), True)
    vdim(V(y1), V(tall), Z(T) + 6, Z(b2) + 1, f2(tall - y1))
    hdim(Z(b2), Z(T - sp['face']), V(42), V(43), f2(g['front_room']))
    t(Z((b2 + T) / 2 - 0.5), V(45), 'room for parts', 2.8, 'middle', DIM)
    Z, V = sect('y', cl['from'] + cl['length'] / 2, x0 - 0.5, 10, 'Through a snap tab', 'cut across, seen from the top')
    yb = V(10)
    hdim(Z(0), Z(cl['bead_at']), yb + 6, yb, f2(cl['bead_at']), True)
    hdim(Z(0), Z(cl['above']), yb + 14, yb, f2(cl['above']), True)
    hdim(Z(-cl['below']), Z(0), yb + 14, yb, f2(cl['below']), True)
    vdim(V(x0), V(g['cav'][0]), Z(-T) - 5, Z(-T) - 1, f2(sp['wall']))
    vdim(V(0), V(g['cav'][0]), Z(T) + 6, Z(b2) + 1, f2(sp['gaps']['side']))
    t(Z(5), V(1.2), f"bead R{cl['bead']:g}", 2.8, fill=DIM)
    bottom = SY + (sl['y1'] + 0.5 - 38) * S + 22

    SH = bottom + 20
    t(12, 17, f'{name}: dimensioned drawing', 7.2, weight='bold')
    t(12, 25, 'The two halves as they are printed, sections through the closed shell with a card in it, and where its label goes.', 3.6, fill=GREY)
    line(12, SH - 11, SW - 12, SH - 11)
    t(12, SH - 6, f'6502-{repo} · CAD/Drawings/{name} Drawing.svg', 3, fill=GREY)
    t(SW - 12, SH - 6, '© 2026 A.C. Wright Design', 3, 'end', GREY)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SW:g} {SH:g}" width="{SW:g}mm" height="{SH:g}mm" '
            f'font-family="Helvetica, Arial, sans-serif"><!-- Made by Tools/forge from CAD/Parts/{name}/{name}.json. Edit that, not this file. -->'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9z" fill="{DIM}"/></marker></defs><rect width="{SW:g}" height="{SH:g}" fill="#fff"/>'
            + '\n'.join(o) + '</svg>\n')


# ---------------------------------------------------------------------------------------------------------------------
# the label

def _label_head(w, h, name):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}mm" height="{h:g}mm" font-family="Helvetica, Arial, sans-serif">'
            f'<!-- Made by Tools/forge from CAD/Parts/{name}/{name}.json. Edit that, not this file. -->'
            f'<rect width="{w:g}" height="{h:g}" fill="#fff"/>')


def label_svg(g, repo):
    """One label at full size: draw on it, out to the bleed, and keep the words inside the safe area.
    The symbols (symbols.py) go in the white strip along the bottom, centred."""
    lb = g['spec']['label']
    sy = json.load(open(os.path.join(repo_dir(repo), 'CAD', 'Parts', g['spec']['name'], 'Symbols', 'Symbols.json')))
    (w, h), b, sf, r = lb['size'], lb['bleed'], lb['safe'], lb['radius']
    m = 12
    W, H = w + 2 * m, h + 2 * m + 11.8
    st, tl = sy['strip'], sy['tile']
    ty = m + h - (st + tl) / 2      # the tiles' top: centred in the strip
    if ty + tl > m + h - sf + 1e-6:
        raise SystemExit(f"the label's symbols run {ty + tl - m - h + sf:.2f} past its safe area")
    o = [_label_head(W, H, g['spec']['name'])]
    o.append(f'<g id="artwork"><rect x="{m - b:g}" y="{m - b:g}" width="{w + 2 * b:g}" height="{h + 2 * b:g}" fill="#eef1f5"/></g>')
    o.append(f'<g id="strip"><rect x="{m - b:g}" y="{m + h - st:g}" width="{w + 2 * b:g}" height="{st + b:g}" fill="#fff"/></g>')
    o.append('<g id="guides" fill="none" stroke-width="0.15">'
             f'<rect id="bleed" x="{m - b:g}" y="{m - b:g}" width="{w + 2 * b:g}" height="{h + 2 * b:g}" stroke="#c0392b" stroke-dasharray="1.5 1"/>'
             f'<rect id="trim" x="{m:g}" y="{m:g}" width="{w:g}" height="{h:g}" rx="{r:g}" stroke="#16202c"/>'
             f'<rect id="safe" x="{m + sf:g}" y="{m + sf:g}" width="{w - 2 * sf:g}" height="{h - 2 * sf:g}" rx="{max(r - sf, 0):g}" stroke="#1f5fbf" stroke-dasharray="1.5 1"/>'
             f'<rect id="symbols" x="{m + sf:g}" y="{ty:g}" width="{w - 2 * sf:g}" height="{tl:g}" stroke="#2e7d4f" stroke-dasharray="0.6 0.6"/>'
             f'<path id="centre" d="M{m + w / 2:g} {m + h - st:g}V{m + h:g}" stroke="#2e7d4f" stroke-dasharray="0.6 0.6"/></g>')
    px = lambda v: round(v / 25.4 * 300)
    o.append('<g id="notes" font-size="2.4" fill="#7b8794">'
             f'<text x="{W / 2:g}" y="6.5" text-anchor="middle">AC6502 cartridge label: {w:g} × {h:g} mm (3 × 1½ in), corners R{r:g}</text>'
             f'<text x="{W / 2:g}" y="{m + h + 6:g}" text-anchor="middle" fill="#16202c">Black: cut here, {px(w)} × {px(h)} pixels at 300 dpi</text>'
             f'<text x="{W / 2:g}" y="{m + h + 9.8:g}" text-anchor="middle" fill="#c0392b">Red: run the background out to here, {b:g} mm past the cut</text>'
             f'<text x="{W / 2:g}" y="{m + h + 13.6:g}" text-anchor="middle" fill="#1f5fbf">Blue: keep words and logos inside, {sf:g} mm from the cut</text>'
             f'<text x="{W / 2:g}" y="{m + h + 17.4:g}" text-anchor="middle" fill="#2e7d4f">Green: the symbols, centred, {sy["gap"]:g} mm apart; keep the strip white</text></g>')
    return '\n'.join(o) + '</svg>\n'
