#!/usr/bin/env python3
"""Enclosure bases (CAD.md C19): the printed tray a helper board screws into, off the plate, under its enclosure top.
Generated from a data file and the board's PCB, so a base never disagrees with the board it holds.

  bases(repo)                 [(board, spec)] for every CAD/Enclosures/<board>/Base.json in the repository
  geometry(repo, board, spec) the base as drawn: its outline, the board's outline inside its rim, and a boss under
                              every mounting hole, in the base's own frame
  inputs(repo, board, spec)   the sha1 of everything the base is made from, which its STL's header carries
  check(repo)                 [fault]: a listed revision whose outline or holes aren't the first's, a part on the
                              board's underside, or an STL out of date with its data
  bases.py REPO BOARD OUT.stl writes the STL, with build123d: run it with the venv that setup.sh makes (make.py does)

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

Nothing may hang below the board but its parts' leads: a part on the underside fails the check, as the base has no
room for one. The board's revisions the data file lists must share the first's outline and holes, so one base fits
them all; each revision's folder gets its own copy, Rev X/Base.stl, once the owner has approved the base's drawing
(CAD/Drawings/Drawings.json, "bases"): changes are made and approved on the drawing before the part is made from it
(CAD.md C8).

The model lies flat, as a slicer expects and as solid.py's do: z up from the base's underside, x to the right and y
towards the back, seen from above as the board is drawn, the origin at the base's front-left corner.
"""
import hashlib, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assembly import board_data, pcb_path  # noqa: E402
from common import repo_dir  # noqa: E402

ENCLOSURES = 'CAD/Enclosures'
TOL = 0.01


def bases(repo):
    out = []
    root = f'{repo_dir(repo)}/{ENCLOSURES}'
    for board in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        p = f'{root}/{board}/Base.json'
        if os.path.exists(p):
            spec = json.load(open(p))
            if spec.get('kind') == 'enclosure base':
                out.append((board, spec))
    return out


def data_path(repo, board):
    return f'{repo_dir(repo)}/{ENCLOSURES}/{board}/Base.json'


def stl_path(repo, board, rev):
    return f'{repo_dir(repo)}/{ENCLOSURES}/{board}/Rev {rev}/Base.stl'


def _board(repo, board, rev):
    """(outline, holes, underside, box) of one revision, in its own frame (x right, y towards the front, from the
    board's back-left corner): outline [(x, y)], holes [(ref, x, y, drill)], underside [ref] of the parts on its
    back with a 3D model, box (W, H)."""
    d = board_data(pcb_path(repo, {'board': board, 'rev': rev}))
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
    bosses = []
    for ref, x, y, d in holes:
        key = f'{d:g}'
        if key not in spec['bosses']:
            faults.append(f"{board}'s {ref} is Ø{d:g}, which {ENCLOSURES}/{board}/Base.json gives no boss for")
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
        if join is None and not corner and rrect.exterior.distance(Point(x, y)) < r + spec['foot'] - TOL:
            faults.append(f"{board}'s {ref}: its Ø{bd:g} boss comes so close to the rim that its foot's round runs into it")
        bosses.append((ref, round(x + w, 4), round(y + w, 4), d, bd, join))
    return {'W': round(bw + 2 * w, 4), 'H': round(bh + 2 * w, 4), 'board_W': bw, 'board_H': bh, 'board_R': R, 'wall': w,
            'floor': spec['floor'], 'height': spec['height'], 'boss_height': spec['boss_height'], 'foot': spec['foot'],
            'corner': round(R + w, 4), 'bosses': bosses, 'fits': fits, 'faults': faults}


def inputs(repo, board, spec):
    """The sha1 of everything the base is made from: its data file, this file, and every listed revision's PCB."""
    h = hashlib.sha1(open(data_path(repo, board), 'rb').read())
    h.update(open(os.path.abspath(__file__), 'rb').read())
    for rev in spec['revs']:
        h.update(open(pcb_path(repo, {'board': board, 'rev': rev}), 'rb').read())
    return h.hexdigest()


def stl_source(path):
    """The inputs sha1 a base's STL carries in its header; None for one missing or not made here (Fusion's)."""
    try:
        head = open(path, 'rb').read(80).decode('ascii', 'replace')
    except OSError:
        return None
    return head.split('sha1 ')[1].split()[0] if 'Tools/cad/bases.py' in head and 'sha1 ' in head else None


def approved(repo, board, rev):
    """The date the owner approved this revision's base drawing, from Drawings.json; None while it's a draft."""
    p = f'{repo_dir(repo)}/CAD/Drawings/Drawings.json'
    if not os.path.exists(p):
        return None
    return json.load(open(p)).get('bases', {}).get(f'{board}/Rev {rev}', {}).get('approved')


def drawn(repo, board, rev):
    """True when Drawings.json lists this revision's base drawing, approved or not."""
    p = f'{repo_dir(repo)}/CAD/Drawings/Drawings.json'
    return os.path.exists(p) and f'{board}/Rev {rev}' in json.load(open(p)).get('bases', {})


def check(repo):
    bad = []
    for board, spec in bases(repo):
        g = geometry(repo, board, spec)
        bad += [f'{repo}: {x}' for x in g['faults']]
        want = inputs(repo, board, spec)
        for rev in spec['revs']:
            if approved(repo, board, rev) and stl_source(stl_path(repo, board, rev)) != want:
                bad.append(f"{repo}: {os.path.relpath(stl_path(repo, board, rev), repo_dir(repo))} is missing or out of date "
                           f"with its data: run Tools/cad/make.py")
    return bad


def solid(g):
    """The base as a build123d part, in the STL's frame (y towards the back, origin at the front-left corner)."""
    from build123d import Circle, GeomType, Pos, Rectangle, RectangleRounded, Sketch, extrude
    W, H, w, f = g['W'], g['H'], g['wall'], g['foot']
    floor, top, bh = g['floor'], g['height'], g['boss_height']
    outer = Pos(W / 2, H / 2) * RectangleRounded(W, H, g['corner'])
    inner = Pos(W / 2, H / 2) * RectangleRounded(g['board_W'], g['board_H'], g['board_R'])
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
    R = g['board_R']
    rim = sbox(w, w, W - w, H - w).buffer(-R, join_style='mitre').buffer(R, quad_segs=64).exterior
    feet = [e for e in part.edges() if abs(e.bounding_box().min.Z - floor) < 1e-6 and abs(e.bounding_box().max.Z - floor) < 1e-6
            and rim.distance(Point(e.center().X, e.center().Y)) > 0.05]
    part = part.fillet(f, feet)
    part -= extrude(Sketch() + [Pos(x, H - y) * Circle(d / 2) for _, x, y, d, _, _ in g['bosses']], amount=top)
    return part.clean()


def main(repo, board, out):
    spec = dict(bases(repo))[board]
    g = geometry(repo, board, spec)
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    p = solid(g)
    if not p.is_valid:
        raise SystemExit(f'{board} base: the solid build123d made is not valid')
    verts, tris = p.tessellate(0.02, 0.2)
    head = f'Tools/cad/bases.py, inputs sha1 {inputs(repo, board, spec)}'.encode().ljust(80, b' ')
    body = bytearray()
    for a, b, c in tris:
        A, B, C = verts[a], verts[b], verts[c]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(head + struct.pack('<I', len(tris)) + bytes(body))
    print(f'{board} base: volume {p.volume:.1f} mm³, {len(tris)} triangles')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
