#!/usr/bin/env python3
"""Enclosure bases: the printed tray a helper board screws into, off the plate, under its enclosure top.
Generated from a data file and the board's measured data, so a base never disagrees with the board it holds.

  geometry(repo, board, spec) the base as drawn: its outline, the board's outline inside its rim, and a boss under
                              every mounting hole, in the base's own frame; and its faults: a listed revision whose
                              outline or holes aren't the first's, or a part on the board's underside
  stl_bytes(repo, board, spec) the STL, with build123d (Tools/work/venv); forge make (parts.py:base) writes it
  hardware(g)                 the hardware that holds the enclosure together, counted from the base's bosses, for its
                              drawing (dimensioned.py) and the renders' model of it

The base, from the bottom up: a floor, the board's outline grown by the wall on every side, its corners rounded by
the board's own radius plus the wall; a rim round the board's outline, as thick as the wall, up to the base's height;
and under each mounting hole a round boss, as wide as the data file gives for the hole's drill, on which the board
rests. The board drops into the rim, its outline the rim's inside. A boss that touches a straight edge of the rim is
joined to it by its own width, a D-shaped pad, and one on a corner's centre and as wide as the corner follows the
corner's curve: as Fusion's bases have them. Each boss's foot is rounded into the floor. Every mounting hole goes
through its boss and the floor, at the board's drill. The numbers are Fusion's bases' (measured 2026-11-30): a 2 mm
floor, a 2 mm wall, 5 mm in all, Ø10 bosses under M3 holes and Ø6 under M2, 1.5 mm high, with a 1 mm round at the
foot. The board must be a rounded rectangle, as every helper is: the base is modelled from true arcs, which OCCT can
round a boss's foot against where the boss meets the rim (a polygon's facets split that edge into pieces it can't).

Nothing may hang below the board but its parts' leads: a part on the underside is a fault, as the base has no
room for one. The board's revisions the data file lists must share the first's outline and holes, so one base fits
them all; each revision's folder gets its own copy, Rev X/Base.stl, once the owner has approved the base's drawing
(the data file's "approved"): changes are made and approved on the drawing before the part is made from it.

The model lies flat, as a slicer expects and as solid.py's do: z up from the base's underside, x to the right and y
towards the back, seen from above as the board is drawn, the origin at the base's front-left corner.
"""
import collections, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards  # noqa: E402

ENCLOSURES = 'CAD/Enclosures'
TOL = 0.01

def _board(repo, board, rev):
    """(outline, holes, underside, box) of one revision, in its own frame (x right, y towards the front, from the
    board's back-left corner): outline [(x, y)], holes [(ref, x, y, drill)], underside [ref] of the parts on its
    back with a 3D model, box (W, H)."""
    d = boards.board(repo, board, rev)
    x0, y0, x1, y1 = d['edge_box']
    outline = [(round(x - x0, 4), round(y - y0, 4)) for x, y in d['outlines'][0]]
    holes = sorted(((h['ref'], round(h['x'] - x0, 4), round(h['y'] - y0, 4), h['drill']) for h in d['holes']),
                   key=lambda h: (h[2], h[1]))
    under = [p['ref'] for p in d['parts'] if p['side'] == 'B' and p['models']]
    return outline, holes, under, (round(x1 - x0, 4), round(y1 - y0, 4)), d['radius']


def geometry(repo, board, spec):
    """{W, H, board_W, board_H, board_R, wall, floor, height, boss_height, foot, corner, bosses, fits, faults}:
    bosses [(ref, x, y, drill, boss, join)], in the base's frame (x right, y towards the front, from the base's
    back-left corner); join is (dx, dy) towards the straight edge of the rim a D-shaped pad joins, or None."""
    from shapely.geometry import Polygon, Point
    faults = []
    revs = spec['revs']
    outline, holes, under, (bw, bh), radius = _board(repo, board, revs[0])
    fits = []
    for rev in revs:
        o, hs, u, box, _ = _board(repo, board, rev)
        if u:
            faults.append(f"{board} Rev {rev} has parts on its underside ({', '.join(u)}): its base has no room for them")
        if rev != revs[0]:
            same_outline = box == (bw, bh) and Polygon(o).symmetric_difference(Polygon(outline)).area < 0.05
            same_holes = len(hs) == len(holes) and all(
                abs(a[1] - b[1]) <= TOL and abs(a[2] - b[2]) <= TOL and a[3] == b[3] for a, b in zip(hs, holes))
            if not (same_outline and same_holes):
                faults.append(f"{board} Rev {rev}'s outline or mounting holes aren't Rev {revs[0]}'s, so one base doesn't fit both")
                continue
        fits.append(rev)
    w, R = spec['wall'], radius
    from shapely.geometry import box as sbox
    rrect = sbox(0, 0, bw, bh).buffer(-R, join_style='mitre').buffer(R, quad_segs=64)
    if Polygon(outline).symmetric_difference(rrect).area > 0.05 * (bw + bh):
        faults.append(f"{board}'s outline isn't a rounded rectangle, which is all bases.py draws")
    bosses = place_bosses(board, holes, bw, bh, R, w, spec, faults, (w, w))
    return {'W': round(bw + 2 * w, 4), 'H': round(bh + 2 * w, 4), 'board_W': bw, 'board_H': bh, 'board_R': R, 'wall': w,
            'floor': spec['floor'], 'height': spec['height'], 'boss_height': spec['boss_height'], 'foot': spec['foot'],
            'foot_into_rim': spec.get('foot_into_rim', False), 'corner': round(R + w, 4), 'bosses': bosses, 'pockets': [(w, w, bw, bh, R)], 'fits': fits, 'faults': faults}


def place_bosses(board, holes, bw, bh, R, w, spec, faults, at):
    """[(ref, x, y, drill, boss, join)] for one board's holes, (x, y) in the board's own frame from its back-left
    corner, its outline bw × bh with corners R: each in the base's frame, the board's corner at `at`. join is (dx, dy)
    towards the straight edge of the rim a D-shaped pad joins, or None. A boss that runs off the base, into the rim,
    or so close that its foot's round runs into the rim is a fault."""
    from shapely.geometry import Point, box as sbox
    rrect = sbox(0, 0, bw, bh).buffer(-R, join_style='mitre').buffer(R, quad_segs=64)
    out = []
    for ref, x, y, d in holes:
        if ref in spec.get('skip_holes', []):
            continue
        key = f'{d:g}'
        if key not in spec['bosses']:
            faults.append(f"{board}'s {ref} is Ø{d:g}, which the enclosure's Base.json gives no boss for")
            continue
        bd = spec['bosses'][key]
        r = bd / 2
        if not rrect.buffer(w - 0.5).contains(Point(x, y).buffer(r + spec['foot'])):
            faults.append(f"{board}'s {ref}: its Ø{bd:g} boss runs off the base")
        # the straight edge the boss touches, if any: (dx, dy) towards it, in the board's frame (y towards the front)
        join = None
        for (dx, dy), dist, along, span in (((-1, 0), x, y, bh), ((1, 0), bw - x, y, bh), ((0, -1), y, x, bw), ((0, 1), bh - y, x, bw)):
            if abs(dist - r) < TOL and R + TOL < along < span - R - TOL:
                join = (dx, dy)
            elif dist < r - TOL and not (abs(dist - R) < TOL and abs(r - R) < TOL):
                faults.append(f"{board}'s {ref}: its Ø{bd:g} boss runs into the rim")
        corner = abs(r - R) < TOL and any(abs(x - cx) < TOL and abs(y - cy) < TOL for cx in (R, bw - R) for cy in (R, bh - R))
        if join is None and not corner and not spec.get('foot_into_rim') and rrect.exterior.distance(Point(x, y)) < r + spec['foot'] - TOL:
            faults.append(f"{board}'s {ref}: its Ø{bd:g} boss comes so close to the rim that its foot's round runs into it")
        out.append((ref, round(x + at[0], 4), round(y + at[1], 4), d, bd, join))
    return out

def standards():
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'standards.json')))


def hardware(g, std=None):
    """The hardware that holds an enclosure together, from its base's geometry (bases.geometry() or groups.py's
    base_geometry()): {rows: [(item, count)], text, below, above, counted, uncounted}. Each boss whose hole is the
    standards' enclosure stack's drill takes that stack, from the bottom up: its 'below' (the screw up through the base
    and the board), then 'above' (the standards' own, if the stack names none: the standoff and the screw on the
    enclosure top). Counted from the bosses, so the count is always the base's as drawn. below and above are the pieces of
    one hole, [(item, count)], under the board and over it, from the bottom up; counted and uncounted are the boss numbers (from 1, as the drawing numbers
    them) that take the stack and that don't, a boss under a hole of another drill."""
    std = std or standards()
    st = std['stacks']['enclosure']
    below, above = st['below'], st.get('above', std['stacks']['above'])
    counted = [i + 1 for i, b in enumerate(g['bosses']) if abs(b[3] - st['drill']) < TOL]
    uncounted = [i + 1 for i, b in enumerate(g['bosses']) if abs(b[3] - st['drill']) >= TOL]
    n = collections.Counter()
    for item, k in below + above:
        n[item] += k * len(counted)
    order = std['hardware_order']
    rows = sorted(n.items(), key=lambda r: order.index(r[0]) if r[0] in order else len(order))
    return {'rows': rows, 'text': st['text'], 'below': below, 'above': above, 'counted': counted, 'uncounted': uncounted}


def solid(g):
    """The base as a build123d part, in the STL's frame (y towards the back, origin at the front-left corner)."""
    from build123d import Align, Circle, Cylinder, Pos, Rectangle, RectangleRounded, Sketch, Torus, extrude
    W, H, w, f = g['W'], g['H'], g['wall'], g['foot']
    floor, top, bh = g['floor'], g['height'], g['boss_height']
    outer = Pos(W / 2, H / 2) * RectangleRounded(W, H, g['corner'])
    inner = Sketch() + [Pos(px + pw / 2, H - py - ph / 2) * RectangleRounded(pw, ph, pr) for px, py, pw, ph, pr in g['pockets']]
    part = extrude(outer, amount=floor) + Pos(0, 0, floor) * extrude(outer - inner, amount=top - floor)
    pads = Sketch()
    for _, x, y, _, bd, join in g['bosses']:
        X, Y, r = x, H - y, bd / 2
        pads += Pos(X, Y) * Circle(r)
        if join:   # a D-shaped pad: the boss and a strip of its width out into the rim
            dx, dy = join[0], -join[1]
            pads += Pos(X + dx * (r + w) / 2, Y + dy * (r + w) / 2) * Rectangle(bd if dy else r + w, r + w if dy else bd)
    part = (part + Pos(0, 0, floor) * extrude(pads, amount=bh)).clean()
    # each boss's foot: the edges on the floor's top that aren't the rim's
    from shapely.geometry import Point, box as sbox
    from shapely.ops import unary_union
    rim = unary_union([sbox(px, H - py - ph, px + pw, H - py).buffer(-pr, join_style='mitre').buffer(pr, quad_segs=64).exterior
                       for px, py, pw, ph, pr in g['pockets']])
    feet = [e for e in part.edges() if abs(e.bounding_box().min.Z - floor) < 1e-6 and abs(e.bounding_box().max.Z - floor) < 1e-6
            and rim.distance(Point(e.center().X, e.center().Y)) > 0.05]
    # a free boss whose foot's round would just reach the rim (the Keypad Helper's, 1 mm from it: a tangent OCCT
    # can't fillet) is rounded 0.01 mm less, as Fusion's bases have it to the eye
    tight, collars = [], []
    for _, x, y, _, bd, join in g['bosses']:
        gap = rim.distance(Point(x, H - y)) - bd / 2
        if not join and 0.05 < gap < f - 0.02 and g['foot_into_rim']:
            # closer than its foot's round: the round is made as a ring and runs into the rim, as Fusion's Rev 1.0 bases have it
            feet = [e for e in feet if Point(e.center().X, e.center().Y).distance(Point(x, H - y)) >= bd / 2 + 0.05]
            collars.append((x, H - y, bd / 2))
            continue
        if not join and 0.05 < gap < f + 0.005:
            near = [e for e in feet if Point(e.center().X, e.center().Y).distance(Point(x, H - y)) < bd / 2 + 0.05]
            tight.append((gap - 0.01, near))
    for _, near in tight:
        feet = [e for e in feet if e not in near]
    if feet:
        part = part.fillet(f, feet)
    for r_, near in tight:
        part = part.fillet(r_, [e for e in part.edges() if abs(e.bounding_box().min.Z - floor) < 1e-6
                                and abs(e.bounding_box().max.Z - floor) < 1e-6 and any((e.center() - n.center()).length < 1e-3 for n in near)])
    for X, Y, r in collars:
        part += Pos(X, Y, floor) * (Cylinder(r + f, f, align=(Align.CENTER, Align.CENTER, Align.MIN)) - Pos(0, 0, f) * Torus(r + f, f))
    part -= extrude(Sketch() + [Pos(x, H - y) * Circle(d / 2) for _, x, y, d, _, _ in g['bosses']], amount=top)
    return part.clean()


def stl_bytes(repo, board, spec):
    """The base's STL as bytes, for forge, which writes it only where it differs. Its header names nothing else."""
    g = geometry(repo, board, spec)
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    p = solid(g)
    if not p.is_valid:
        raise SystemExit(f'{board} base: the solid build123d made is not valid')
    verts, tris = p.tessellate(0.02, 0.2)
    head = b'Base.stl: made by Tools/forge'.ljust(80, b' ')
    body = bytearray()
    for a, b, c in tris:
        A, B, C = verts[a], verts[b], verts[c]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    return head + struct.pack('<I', len(tris)) + bytes(body)
