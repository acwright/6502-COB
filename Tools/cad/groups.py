"""An enclosure for several boards together: one printed base they all screw into, and one laser-cut top over them,
off the plate. The KIM's Keypad LCD Helper and Keypad Helper share one, so the keypad can be used away from the KIM's
plate (with the COB and the Keypad Card, for example).

Its data is CAD/Enclosures/<name>/Base.json, of kind "group enclosure base": the build, of a plate's data, whose
layout it keeps, and each board with the revisions it holds. The boards sit as that build places them; "gap", if
given, closes them up front to back to that many mm between one board's outline and the next's, in the build's order
(the keypad's: 2 mm, as the old Fusion enclosure had them, where the plate has 5). CAD/Enclosures/<name>/Top.json beside it is the top's data, as every top's is.

  frame(a, spec)            each board revision placed in the enclosure's frame, the pocket each board drops into,
                            and the faults: a board not in the build, revisions whose holes differ, a part on a
                            board's underside, a revision's outline outside its pocket
  base_geometry(a, spec)    the base, as bases.py's geometry() gives one board's: a pocket per board in one rim
  GroupTop(a, spec)         the top, by tops.py's rules applied to every board revision at once: each opening is
                            the union of the revisions' own, so one top fits every pairing of revisions

The frame: x to the right and y towards the front, seen from above, from the back-left corner of the boards' area
(the box round every revision's outline). A board's pocket is the box round its revisions' outlines, its corners
rounded by the board's radius: the Keypad LCD Helper 1.0, 100.26 × 64.68 and a little off its holes, drops in beside
Rev 1.1's place, which then has 0.26 mm to spare.
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import assembly  # noqa: E402
from assembly import repo_dir  # noqa: E402

KIND = 'group enclosure base'
TOL = 0.05


def is_group(repo, name):
    p = f'{repo_dir(repo)}/CAD/Enclosures/{name}/Base.json'
    return os.path.exists(p) and json.load(open(p)).get('kind') == KIND


def load_spec(repo, name):
    return json.load(open(f'{repo_dir(repo)}/CAD/Enclosures/{name}/Base.json'))


def arranged(repo, spec):
    """The enclosure's boards where its own layout puts them."""
    return assembly.arrange(repo, json.loads(json.dumps(spec['layout'])))


def top_spec(repo, board, rev):
    """The board's own top's spec (CAD/Tops/<board>/Rev X/<board> Top.json): its openings named by hand and extra
    holes, which the enclosure's top follows."""
    p = f'{repo_dir(repo)}/CAD/Tops/{board}/Rev {rev}/{board} Top.json'
    return json.load(open(p)).get('spec', {}) if os.path.exists(p) else {}


def frame(a, spec):
    """{members: [(q, dx, dy)] each revision placed, its board's placed revision first; W, H: the boards' area;
    pockets: {board: (x0, y0, x1, y1, R)}; faults}. dx, dy move a point from the board's own placed frame (its
    back-left corner as placed) into the enclosure's."""
    from shapely.geometry import Polygon, box as sbox
    faults = []
    placed = {q.name: q for q in a['builds'][0]['_placed']}
    qs = []
    for board, revs in spec['boards'].items():
        if board not in placed:
            raise SystemExit(f"{spec['name']}: its layout doesn't place the {board}")
        for rev in sorted(revs, key=lambda r: r != placed[board].rev):
            # as the build places it; another revision where an alternative puts it (its own corner, on the same
            # holes), or else in the placed revision's place
            src = placed[board] if rev == placed[board].rev else \
                next((q for q in a['_alternatives'] if q.name == board and q.rev == rev), placed[board])
            s = {k: v for k, v in src.spec.items() if k not in ('top', 'in_place_of')}
            qs.append(assembly.Placed(a['_repo'], {**s, 'rev': rev, 'top': top_spec(a['_repo'], board, rev)}))
    if 'gap' in spec:
        # the boards closed up (or opened out) front to back, in the build's order, to this gap between one board's
        # outline and the next's (every revision's): the build gives the order and the left-right places
        end = None
        for board in sorted(spec['boards'], key=lambda b: min(q.outline().bounds[1] for q in qs if q.name == b)):
            mine = [q for q in qs if q.name == board]
            top = min(q.outline().bounds[1] for q in mine)
            shift = 0 if end is None else end + spec['gap'] - top
            if shift:
                for i, q in enumerate(qs):
                    if q.name == board:
                        qs[i] = assembly.Placed(a['_repo'], {**q.spec, 'at': [q.at[0], round(q.at[1] + shift, 4)]})
            end = max(q.outline().bounds[3] for q in qs if q.name == board)
    x0 = min(q.outline().bounds[0] for q in qs)
    y0 = min(q.outline().bounds[1] for q in qs)
    x1 = max(q.outline().bounds[2] for q in qs)
    y1 = max(q.outline().bounds[3] for q in qs)
    members = [(q, round(q.at[0] - x0, 4), round(q.at[1] - y0, 4)) for q in qs]
    x1, y1 = round(x1 - x0, 3) + x0, round(y1 - y0, 3) + y0
    pockets = {}
    for board in spec['boards']:
        mine = [(q, dx, dy) for q, dx, dy in members if q.name == board]
        b = [min(q.outline().bounds[0] for q, _, _ in mine) - x0, min(q.outline().bounds[1] for q, _, _ in mine) - y0,
             max(q.outline().bounds[2] for q, _, _ in mine) - x0, max(q.outline().bounds[3] for q, _, _ in mine) - y0]
        R = round(mine[0][0].data['radius'], 2)
        b = [round(v, 3) for v in b]
        pockets[board] = tuple(b) + (R,)
        shape = sbox(*b).buffer(-R, join_style='mitre').buffer(R, quad_segs=64)
        first = sorted((round(x - x0, 4), round(y - y0, 4), h['drill']) for h in mine[0][0].data['holes']
                       for x, y in [mine[0][0].place(h['x'], h['y'])])
        for q, dx, dy in mine:
            o = Polygon([(x - x0, y - y0) for x, y in q.outline().exterior.coords])
            if not shape.buffer(0.02).contains(o):
                faults.append(f'{board} Rev {q.rev}: its outline lies outside its pocket in the base')
            under = [p['ref'] for p in q.data['parts'] if p['side'] == 'B' and p['models']]
            if under:
                faults.append(f"{board} Rev {q.rev} has parts on its underside ({', '.join(under)}): the base has no room for them")
            hs = sorted((round(x - x0, 4), round(y - y0, 4), h['drill']) for h in q.data['holes']
                        for x, y in [q.place(h['x'], h['y'])])
            if len(hs) != len(first) or any(math.hypot(a_[0] - b_[0], a_[1] - b_[1]) > TOL or a_[2] != b_[2]
                                             for a_, b_ in zip(hs, first)):
                faults.append(f"{board} Rev {q.rev}'s mounting holes aren't Rev {mine[0][0].rev}'s, so one base doesn't fit both")
    radii = {p[4] for p in pockets.values()}
    if len(radii) != 1:
        faults.append(f"{spec['name']}: its boards' corners differ ({', '.join(f'R{r:g}' for r in sorted(radii))}), and the base has one outline")
    return {'members': members, 'W': round(x1 - x0, 4), 'H': round(y1 - y0, 4), 'pockets': pockets,
            'origin': (x0, y0), 'faults': faults}


def base_geometry(a, spec):
    """The base, as bases.geometry() gives one board's, with a pocket for each board: {W, H, wall, floor, height,
    boss_height, foot, corner, bosses, pockets, fits, faults}, in the base's frame (from its back-left corner).
    Each board's bosses are under its placed revision's holes, which every revision it lists shares."""
    import bases
    f = frame(a, spec)
    faults = list(f['faults'])
    w = spec['wall']
    R = max(p[4] for p in f['pockets'].values())
    bosses, pockets, fits = [], [], []
    for board, (px0, py0, px1, py1, pr) in f['pockets'].items():
        q, dx, dy = next(m for m in f['members'] if m[0].name == board)
        # the holes in the pocket's frame, from its back-left corner
        holes = sorted(((h['ref'], round(q.place(h['x'], h['y'])[0] - q.at[0] + dx - px0, 4),
                         round(q.place(h['x'], h['y'])[1] - q.at[1] + dy - py0, 4), h['drill']) for h in q.data['holes']),
                       key=lambda h: (h[2], h[1]))
        bosses += [(f'{board} {ref}', x, y, d, bd, j) for ref, x, y, d, bd, j in
                   bases.place_bosses(board, holes, px1 - px0, py1 - py0, pr, w, spec, faults, (px0 + w, py0 + w))]
        pockets.append((round(px0 + w, 4), round(py0 + w, 4), round(px1 - px0, 4), round(py1 - py0, 4), pr))
        fits.append(f"{board} Rev " + ' and '.join(sorted({m[0].rev for m in f['members'] if m[0].name == board}, reverse=True)))
    return {'W': round(f['W'] + 2 * w, 4), 'H': round(f['H'] + 2 * w, 4), 'wall': w, 'floor': spec['floor'],
            'height': spec['height'], 'boss_height': spec['boss_height'], 'foot': spec['foot'], 'foot_into_rim': spec.get('foot_into_rim', False), 'corner': round(R + w, 4),
            'bosses': bosses, 'pockets': pockets, 'fits': fits, 'faults': faults}


def stl_bytes(a, spec):
    """The base's STL, as bases.stl_bytes makes one board's."""
    import bases
    import struct
    g = base_geometry(a, spec)
    if g['faults']:
        raise SystemExit('\n'.join(g['faults']))
    p = bases.solid(g)
    if not p.is_valid:
        raise SystemExit(f"{spec['name']} base: the solid build123d made is not valid")
    verts, tris = p.tessellate(0.02, 0.2)
    head = b'Base.stl: made by Tools/forge'.ljust(80, b' ')
    body = bytearray()
    for a_, b_, c_ in tris:
        A, B, C = verts[a_], verts[b_], verts[c_]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    return head + struct.pack('<I', len(tris)) + bytes(body)


# ---------------------------------------------------------------------------------------------------------------------
# the top

import tops  # noqa: E402


class GroupTop(tops.Top):
    """The enclosure's top: tops.py's rules applied to all its boards at once. Each board revision's own openings and
    holes (its parts, its top's spec) are found in its own frame and moved into the enclosure's; then the rules that
    join openings, keep the mounting holes' acrylic and run openings out through the edge are applied to them all,
    on the enclosure's outline (the boards' area grown by enclosure_grow). A part's openings from two revisions
    overlap, and the merge rule makes them one: the union, which fits both."""

    def __init__(self, a, spec):
        from shapely.affinity import translate
        from shapely.geometry import box as sbox
        from types import SimpleNamespace
        self.a, self.std, self.enclosure = a, a['_std'], True
        f = frame(a, spec)
        if f['faults']:
            raise SystemExit('\n'.join(f['faults']))
        self.frame = f
        self.W, self.H = f['W'], f['H']
        self.radius = max(p[4] for p in f['pockets'].values())
        self.q = SimpleNamespace(name=spec['name'], rev='')
        self.spec = {}
        self.openings, self.holes, self.mount, self.notes = [], [], [], []
        self.parts = []      # (board top, dx, dy), for the covers
        for q, dx, dy in f['members']:
            t = tops.Top(a, q, raw=True)
            self.parts.append((t, dx, dy))
            tag = lambda r: f'{q.name}|{r}'
            for o in t.openings:
                o = dict(o, refs=[tag(r) for r in o['refs']], box=[o['box'][0] + dx, o['box'][1] + dy, o['box'][2] + dx, o['box'][3] + dy])
                if o.get('poly') is not None:
                    o['poly'] = translate(o['poly'], dx, dy)
                self.openings.append(o)
            for h in t.holes:
                x, y = h['x'] + dx, h['y'] + dy
                if not any(math.hypot(x - g['x'], y - g['y']) < TOL and g['d'] == h['d'] for g in self.holes):
                    self.holes.append(dict(h, refs=[tag(r) for r in h['refs']], x=x, y=y))
            for x, y in t.mount:
                x, y = x + dx, y + dy
                if not any(math.hypot(x - mx, y - my) < TOL for mx, my in self.mount):
                    self.mount.append((x, y))
        R = self.radius
        self.outline = sbox(0, 0, self.W, self.H).buffer(-R, join_style='mitre').buffer(R, quad_segs=64)
        self.clear_holes()
        self.merge()
        for o in self.openings:
            o['refs'] = list(dict.fromkeys(o['refs']))
        self.outline = self.outline.buffer(self.std['top']['enclosure_grow'], quad_segs=64)
        self.to_edge()

    def covers(self, acrylic):
        """[(kind, 'board|ref', shape)]: mockup.problems() for each board revision, its acrylic moved into the board's
        frame and the parts it marks moved back; one entry a part."""
        import mockup
        from shapely.affinity import translate
        out, seen = [], set()
        for t, dx, dy in self.parts:
            for kind, ref, s in mockup.problems(t, translate(acrylic, -dx, -dy)):
                key = f'{t.q.name}|{ref}'
                if key not in seen:
                    seen.add(key)
                    out.append((kind, key, translate(s, dx, dy)))
        return out
