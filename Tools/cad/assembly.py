#!/usr/bin/env python3
"""Reads a plate's data, CAD/Parts/<Plate>/<Plate>.json, of kind "plate", and places its boards on the plate. A plate is
named after its computer and the kind of build it takes: "KIM Single-Board Plate", "KIM Multi-Board Plate".

  assembly.py           check this repository's plates' data against their boards and today's cut files
  assembly.py --all     the same for every repository

The check: every mounting hole of every board, placed as the data says, lands on a hole of today's plate or
on a position the data lists (a hole that screws to a printed part, or a standoff with no plate hole under it); every
hole of today's plate is used by a board, a printed part or a listed position, of this plate or of the one it shares
its holes with (holes_of), whose cut file is then the same; the boards keep the plate's margin and
the build's gap. Exit 1 on any fault.

Placing a board. Each board's position is its top-left corner, as the computer is used: looking down on the plate,
front edge at the bottom. "rot" turns the board from its PCB file: 0, 90 (clockwise, looking down), 180 or 270
(anticlockwise). Positions are mm in the plate's frame, x to the right and y towards the front.

The geometry of a placed board comes from its PCB through board_dump.py, run with KiCad's Python once per PCB content
by forge/kicad.py.
"""
import glob, json, math, os, subprocess, sys
CAD = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(CAD)
sys.path.insert(0, TOOLS)
sys.path.insert(0, CAD)
from common import K, SCOPE, repo_dir, kicad  # noqa: E402
import fusion  # noqa: E402

TOL = 0.05          # mm: a board hole and a plate hole are the same hole within this
_boards = {}


def board_data(pcb):
    """board_dump.py's JSON for one PCB: KiCad's Python run once per PCB content (forge/kicad.py)."""
    if pcb not in _boards:
        _boards[pcb] = json.loads(kicad.pcb_script(os.path.join(CAD, 'board_dump.py'), pcb))
    return _boards[pcb]

def pcb_path(repo, b):
    r = b.get('repo', repo)
    return f"{repo_dir(r)}/Hardware/{b['board']}/Rev {b['rev']}/{b['board']}.kicad_pcb"


class Placed:
    """One board of a build, read from its PCB and placed on the plate."""

    def __init__(self, repo, b):
        self.spec = b
        self.name = b['board']
        self.rev = b['rev']
        self.repo = b.get('repo', repo)
        self.pcb = pcb_path(repo, b)
        self.data = board_data(self.pcb)
        x0, y0, x1, y1 = self.data['edge_box']
        self.x0, self.y0, self.w, self.h = x0, y0, x1 - x0, y1 - y0
        self.rot = b.get('rot', 0)
        self.at = tuple(b['at'])
        sw, sh = (self.h, self.w) if self.rot in (90, 270) else (self.w, self.h)
        self.box = (self.at[0], self.at[1], self.at[0] + sw, self.at[1] + sh)

    def place(self, x, y):
        """A point in the PCB file's frame -> the plate's frame."""
        u, v = x - self.x0, y - self.y0
        if self.rot == 180:
            u, v = self.w - u, self.h - v
        elif self.rot == 90:
            u, v = self.h - v, u
        elif self.rot == 270:
            u, v = v, self.w - u
        elif self.rot:
            raise ValueError(f'{self.name}: rot must be 0, 90, 180 or 270')
        return (self.at[0] + u, self.at[1] + v)

    def holes(self):
        """[(ref, x, y, drill)] on the plate, the mounting holes only (M3). A board whose holes' references mean
        nothing to a builder (REF**) says hide_refs, and its holes are named by the board alone."""
        hide = self.spec.get('hide_refs')
        return [('' if hide else h['ref'], *self.place(h['x'], h['y']), h['drill']) for h in self.data['holes'] if 2.9 <= h['drill'] <= 3.6]

    def what(self, ref):
        """How the drawing names one of this board's holes."""
        return f'{self.name} {ref}' if ref else self.name

    def outline(self):
        """The board's outline on the plate, as a shapely polygon."""
        from shapely.geometry import Polygon
        return Polygon([self.place(x, y) for x, y in self.data['outlines'][0]])


def standards():
    return json.load(open(os.path.join(CAD, 'standards.json')))


def plates(repo):
    """The repository's plates' data files: CAD/Parts/<Plate>/<Plate>.json, of kind "plate"."""
    root = repo_dir(repo)
    return [os.path.relpath(p, root) for p in sorted(glob.glob(f'{root}/CAD/Parts/*/*.json'))
            if os.path.basename(p)[:-5] == os.path.basename(os.path.dirname(p)) and json.load(open(p)).get('kind') == 'plate']


def for_board(repo, board):
    """The plate that places a board."""
    for rel in plates(repo):
        a = load(repo, rel)
        if any(q.name == board for q in [q for b in a['builds'] for q in b['_placed']] + a['_alternatives']):
            return a
    raise SystemExit(f"{board}: on no plate in CAD/Parts/, whose data place every board a top is made for")


def for_build(repo, build):
    """The plate that a build goes on."""
    for rel in plates(repo):
        if any(b['name'] == build for b in json.load(open(f'{repo_dir(repo)}/{rel}'))['builds']):
            return load(repo, rel)
    raise SystemExit(f'{repo}: no plate in CAD/Parts/ has a build named {build!r}')


def load(repo, rel, other=True):
    """A plate's data, its boards placed. other: load the plate it shares its holes with too, as _other."""
    path = f'{repo_dir(repo)}/{rel}'
    a = json.load(open(path))
    a['_data'] = rel
    a['_plate'] = os.path.basename(rel)[:-5]
    n = a.get('holes_of')
    a['_other'] = load(repo, f'CAD/Parts/{n}/{n}.json', other=False) if n and other else None
    std = standards()
    a['plate'] = {**std['plate'], **a.get('plate', {})}
    a['_std'] = std
    a['_repo'] = repo
    a['_path'] = path
    for build in a['builds']:
        build['_placed'] = [Placed(repo, b) for b in build['boards']]
    # an alternative fits in a placed board's place, on the same holes (the ACE CF Adapter for the ACE SD Adapter):
    # it isn't drawn on the plate, but it has a top
    a['_alternatives'] = []
    for alt in a.get('alternatives', []):
        q = next(q for b in a['builds'] for q in b['_placed'] if q.name == alt['in_place_of'])
        # at its own back-left corner where it gives one: a revision whose outline sits a little off its holes
        # (the Keypad LCD Helper 1.0's) has its corner elsewhere, its holes in the same place
        a['_alternatives'].append(Placed(repo, {**alt, 'at': alt.get('at', q.spec['at']), 'rot': q.spec.get('rot', 0)}))
    # a board that isn't on the plate (the DEV LCD Board, on a bus cable; an enclosure's board): placed as drawn, for its top
    a['_off_plate'] = [Placed(repo, {**b, 'at': [0, 0], 'rot': b.get('rot', 0)}) for b in a.get('off_plate', [])]
    a['_alternatives'] += a['_off_plate']
    return a


def position_at(a, x, y):
    """The listed position (name, spec) at a plate point, or None."""
    return next(((k, v) for k, v in a.get('positions', {}).items() if math.hypot(x - v['at'][0], y - v['at'][1]) < TOL), None)


def top_mount(a, q):
    """A board's mounting holes that its top has a hole for, in the PCB's frame: all but those at a position that
    holds a part to the board (the ACE's VGA Adapter), where nothing comes up to the top. A revision not placed here (a
    Rev 1.0 beside a placed 1.1, whose top is derived as the placed one is) takes the placed revision's hole within 1 mm of each of its own, so a hole moved
    a fraction of a millimetre between revisions is still known."""
    placed = next((r for b in a['builds'] for r in b['_placed'] if r.name == q.name), None)
    out = []
    for h in q.data['holes']:
        if not 2.9 <= h['drill'] <= 3.6:
            continue
        x, y = q.place(h['x'], h['y'])
        if placed is not None and placed is not q:
            near = min(((math.hypot(px - x, py - y), px, py) for _, px, py, _ in placed.holes()), default=None)
            if near and near[0] < 1.0:
                x, y = near[1], near[2]
        p = position_at(a, x, y)
        if p and 'holds_part' in p[1]['builds'].values():
            continue
        out.append(h)
    return out


def plate_size(a):
    """The plate: every build's boards, with the margin all round."""
    m = a['plate']['margin']
    boxes = [p.box for b in a['builds'] for p in b['_placed']]
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    return (round(x1 + m, 3), round(y1 + m, 3))


def today_plate(a):
    """Today's cut file (CAD/Parts/<Plate>/<Plate>.svg): its holes turned into the plate's frame as used. Fusion's exports are sometimes
    turned 180° and sometimes not, so the way round that puts the most board holes on plate holes is taken."""
    p = fusion.read(f"{repo_dir(a['_repo'])}/CAD/Parts/{a['_plate']}/{a['_plate']}.svg")
    board = [(x, y) for b in a['builds'] for q in b['_placed'] for _, x, y, _ in q.holes()]
    best = None
    for turned in (0, 180):
        hs = [((p.w - h.x, p.h - h.y) if turned else (h.x, h.y)) + (h.d,) for h in p.holes]
        n = sum(any(math.hypot(x - hx, y - hy) < TOL for hx, hy, _ in hs) for x, y in board)
        if best is None or n > best[0]:
            best = (n, turned, hs)
    return p, best[1], best[2]


def check(a):
    faults, notes = [], []
    repo = a['_repo']
    W, H = plate_size(a)
    p, turned, plate = today_plate(a)
    notes.append(f'{repo}: plate {W:g} × {H:g} from the boards and the {a["plate"]["margin"]} mm margin; today\'s {a["_plate"]}.svg is '
                 f'{p.w:g} × {p.h:g}, drawn turned {turned}° from the view as used')
    if abs(W - p.w) > TOL or abs(H - p.h) > TOL:
        faults.append(f"{repo}: the boards and margin make a {W:g} × {H:g} plate; today's is {p.w:g} × {p.h:g}")
    used = {i: [] for i in range(len(plate))}
    listed = {k: v for k, v in a.get('positions', {}).items()}

    def on_plate(x, y):
        return next((i for i, (hx, hy, _) in enumerate(plate) if math.hypot(x - hx, y - hy) < TOL), None)
    for build in a['builds']:
        m, gap = a['plate']['margin'], build.get('gap', a['plate']['gap'])
        gap_y = build.get('gap_y', gap)
        for q in build['_placed']:
            bx0, by0, bx1, by1 = q.box
            if bx0 < m - TOL or by0 < m - TOL or bx1 > W - m + TOL or by1 > H - m + TOL:
                faults.append(f"{repo} {build['name']}: {q.name} is inside the {m} mm margin")
            for ref, x, y, d in q.holes():
                i = on_plate(x, y)
                if i is not None:
                    used[i].append(f"{build['name']}: {q.what(ref)}")
                    continue
                pos = next((k for k, v in listed.items() if math.hypot(x - v['at'][0], y - v['at'][1]) < TOL), None)
                if pos is None:
                    faults.append(f"{repo} {build['name']}: {q.name} {ref} at ({x:.3f}, {y:.3f}) is on no plate hole and no listed position")
                elif build['name'] not in listed[pos]['builds']:
                    faults.append(f"{repo} {build['name']}: {q.name} {ref} is on {pos}, which doesn't list this build")
        # neighbours: the build's gap between boards side by side or one behind the other
        ps = build['_placed']
        for i, q in enumerate(ps):
            for r in ps[i + 1:]:
                a0, b0 = q.box, r.box
                if a0[0] < b0[2] and b0[0] < a0[2] and a0[1] < b0[3] and b0[1] < a0[3]:
                    # one board in the other's cut-out (the ACE's storage adapter): their outlines mustn't meet
                    if q.outline().intersection(r.outline()).area > 0.01:
                        faults.append(f"{repo} {build['name']}: {q.name} and {r.name} overlap")
                    continue
                if a0[1] < b0[3] and b0[1] < a0[3]:
                    g, want = max(b0[0] - a0[2], a0[0] - b0[2]), gap        # side by side
                elif a0[0] < b0[2] and b0[0] < a0[2]:
                    g, want = max(b0[1] - a0[3], a0[1] - b0[3]), gap_y      # one behind the other
                else:
                    continue
                if g < 0:
                    faults.append(f"{repo} {build['name']}: {q.name} and {r.name} overlap")
                elif abs(g - want) > TOL and g < want + 20:
                    faults.append(f"{repo} {build['name']}: {g:.3f} mm between {q.name} and {r.name}, not {want}")
    for alt in a['_alternatives']:
        if alt in a['_off_plate']:
            continue
        q = next(q for b in a['builds'] for q in b['_placed'] if q.name == alt.spec['in_place_of'])
        mine = sorted((round(x, 2), round(y, 2)) for _, x, y, _ in alt.holes())
        theirs = sorted((round(x, 2), round(y, 2)) for _, x, y, _ in q.holes())
        if len(mine) != len(theirs) or any(math.hypot(m[0] - t[0], m[1] - t[1]) > TOL for m, t in zip(mine, theirs)):
            faults.append(f"{repo}: {alt.name} Rev {alt.rev} doesn't have {q.name}'s holes, so it can't take its place")
    for part in a.get('printed_parts', []):
        holes = part['holes'] if part['holes'] != 'corners' else corner_holes(a, W, H)
        for x, y in holes:
            i = on_plate(x, y)
            if i is None:
                faults.append(f"{repo}: {part['name']} hole ({x}, {y}) is on no plate hole")
            else:
                used[i].append(part['name'])
    for s in a.get('supports', []):
        i = on_plate(*s['at'])
        if i is None:
            faults.append(f"{repo}: the support at {tuple(s['at'])} is on no plate hole")
        else:
            used[i].append('support')
        for b in a['builds']:
            if b['name'] in s['builds'] and not any(q.box[0] < s['at'][0] < q.box[2] and q.box[1] < s['at'][1] < q.box[3] for q in b['_placed']):
                faults.append(f"{repo}: no board of {b['name']} rests on the support at {tuple(s['at'])}")
    o = a['_other']
    if o:
        import plate as P
        n = o['_plate']
        if o.get('holes_of') != a['_plate']:
            faults.append(f"{repo}: {a['_plate']} has {n}'s holes, but {n} doesn't have its")
        if plate_size(o) != (W, H):
            faults.append(f"{repo}: {a['_plate']} is {W:g} × {H:g} and {n}, whose holes it has, isn't")
        for h in P.holes(o):
            i = on_plate(h.x, h.y)
            if i is None:
                faults.append(f"{repo}: {n}'s hole at ({h.x:g}, {h.y:g}) isn't in {a['_plate']}.svg")
            else:
                used[i].append(n)
    for i, u in used.items():
        if not u:
            x, y, d = plate[i]
            faults.append(f"{repo}: today's plate hole at ({x:.3f}, {y:.3f}) is used by nothing in {a['_data']}")
    own = {}
    for part in a.get('printed_parts', []):
        if 'hole' in part and part['holes'] != 'corners':
            for x, y in part['holes']:
                own[(round(x, 2), round(y, 2))] = part['hole']
    for i, (x, y, d) in enumerate(plate):
        want = next((v for (px, py), v in own.items() if math.hypot(x - px, y - py) < TOL), a['plate']['hole'])
        if abs(d - want) > 0.01:
            notes.append(f"{repo}: today's plate hole at ({x:g}, {y:g}) is Ø{d:g}, not Ø{want:g}: {', '.join(used[i])}")
    return faults, notes, plate, used

def step_path(repo, b):
    r = b.get('repo', repo)
    return f"{repo_dir(r)}/CAD/Models/{b['board']}/Rev {b['rev']}/{b['board']}.step"


def placed_rev(a, q):
    """For a revision not placed here (a Rev 1.0 beside a placed 1.1), the placed revision, placed in a build or as an
    alternative; None for the placed revision itself."""
    placed = next((r for b in a['builds'] for r in b['_placed'] if r.name == q.name), None) or \
        next((r for r in a['_alternatives'] if r.name == q.name), None)
    return None if placed is None or placed is q or placed.rev == q.rev else placed

def corner_holes(a, W, H):
    c = a['plate']['corner_hole']
    return [(c, c), (W - c, c), (c, H - c), (W - c, H - c)]


if __name__ == '__main__':
    bad = 0
    n = 0
    for a in [load(r, p) for r in SCOPE for p in plates(r)]:
        n += 1
        faults, notes, plate, used = check(a)
        for x in notes:
            print(x)
        if '-v' in sys.argv:
            for i, (x, y, d) in enumerate(plate):
                print(f'  ({x:7.3f}, {y:7.3f}) Ø{d:g}: {"; ".join(used[i])}')
        for x in faults:
            print('FAULT', x)
        bad += len(faults)
    print(f'{n} plates checked, {bad} faults')
    sys.exit(1 if bad else 0)
