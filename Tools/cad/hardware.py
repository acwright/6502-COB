"""The hardware the mounting drawings count, as 3D models, and where each piece goes: the nylon standoffs, screws and
nuts, and the rubber feet, from hardware.json. Needs build123d for the models: Tools/work/venv; forge runs it there.

  make(ctx)                  forge: Models/<model>.step for every piece this repository's plates use
  placed(a)                  {build: [Piece]}: every piece of a plate's builds, where it goes
  check_target(ctx)          forge check: a plate's pieces placed are the pieces its mounting drawing counts
  hardware.py REPO           print each plate's pieces, and their check

A piece goes where its hole's stack puts it, the stack the mounting drawing describes (plate.py gives each hole its
kind, standards.json each kind's stack, a plate's data a board's or a part's own), so the drawing's counts and the
model can't disagree. Its heights are the standards' (the plate's three layers, the 10 mm standoffs, the top's
sheet) and the board's measured thickness; a printed part's screws, nuts and feet sit where its own data's cut steps
put them, its countersink, its nut's place, its foot's place, with its frame placed by hardware.json's parts.

A Piece's place is the plate's frame, as the plate's data has it: x to the right and y towards the front, from the
plate's back-left corner, looking down; z up, from the plate's underside. up is whether the model's own z points up:
a screw whose head is under the plate, pointing up, has up False. angle is its turn about its own z, in degrees
anticlockwise looking down, done before it's turned over: a nut's, so its hex fits its part's trap.
"""
import base64, collections, glob, hashlib, json, math, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
DATA_FILE = os.path.join(HERE, 'hardware.json')
DATA = json.load(open(DATA_FILE))
NEAR = 0.05          # mm: a hole is a board's or a top's within this


def piece(name):
    try:
        return DATA['pieces'][name]
    except KeyError:
        raise SystemExit(f'hardware.json: no piece {name!r}, which a mounting drawing counts')


# ---------------------------------------------------------------------------------------------------------------------
# the models

def _cross(head, depth, top):
    """A cross recess in a screw's head, its floor depth under top."""
    from build123d import Box, Pos
    w, l = 0.12 * head + 0.1, 0.55 * head
    return Pos(0, 0, top - depth / 2) * (Box(w, l, depth) + Box(l, w, depth))


def _solid(p):
    from build123d import (Box, BuildPart, BuildSketch, Cone, Cylinder, Pos, RegularPolygon, extrude, fillet, Axis,
                           Select)
    s, d = p['shape'], p['d']

    def hexagon(flats, h, z0=0):
        with BuildPart() as b:
            with BuildSketch():
                RegularPolygon(flats / 2 / math.cos(math.pi / 6), 6)
            extrude(amount=h)
        return Pos(0, 0, z0) * b.part

    def rod(dia, z0, z1):
        return Pos(0, 0, (z0 + z1) / 2) * Cylinder(dia / 2, z1 - z0)

    if s == 'standoff':
        L, bore = p['length'], min(4, p['length'] / 2 - 0.5)
        out = hexagon(p['flats'], L) - rod(d * 0.85, -0.1, bore)
        if p['male']:
            out = out + rod(d, L - 0.01, L + p['male'])
        else:
            out = out - rod(d * 0.85, L - bore, L + 0.1)
        return out
    if s == 'pan':
        hd, hk = p['head']
        head = rod(hd, 0, hk)
        head = fillet(head.edges().sort_by(Axis.Z)[-1:], hk * 0.45)
        return head - _cross(hd, hk * 0.5, hk) + rod(d, -p['length'], 0.01)
    if s == 'countersunk':
        hd = p['head']
        k = (hd - d) / 2                          # a 90° head
        head = Pos(0, 0, -k / 2) * Cone(d / 2, hd / 2, k)
        return head - _cross(hd, k * 0.7, 0) + rod(d, -p['length'], -k + 0.01)
    if s == 'nut':
        return hexagon(p['flats'], p['height']) - rod(d, -0.1, p['height'] + 0.1)
    if s == 'washer':
        return rod(p['outside'], 0, p['height']) - rod(d, -0.1, p['height'] + 0.1)
    if s == 'foot':
        body = rod(d, -p['height'], 0)
        return fillet(body.edges().sort_by(Axis.Z)[:1], p['height'] * 0.6)
    raise SystemExit(f"hardware.json: a piece's shape is standoff, pan, countersunk, nut, washer or foot, not {s!r}")


def _step(p):
    from build123d import Color, Compound, export_step
    shape = _solid(p)
    shape.color = Color(*DATA['colours'][p.get('colour', 'nylon')])
    shape.label = p['model']
    whole = Compound(children=[shape])
    whole.label = p['model']
    with tempfile.TemporaryDirectory() as tmp:
        export_step(whole, f'{tmp}/m.step')
        return open(f'{tmp}/m.step', 'rb').read()


def step(name):
    """A piece's STEP bytes, kept by what it's made from: its data, its colour, this script and build123d's version."""
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import kicad
    p = piece(name)
    data = hashlib.sha1(json.dumps([p, DATA['colours'][p.get('colour', 'nylon')]], sort_keys=True).encode()).hexdigest()
    return base64.b64decode(kicad.kept('hardware-step', [os.path.abspath(__file__)], (data, version('build123d')),
                                       lambda: base64.b64encode(_step(p)).decode()))


def needed(repo):
    """The pieces this repository's plates count, by name."""
    import assembly
    from drawing import hardware
    out = set()
    for rel in assembly.plates(repo):
        rows, _ = hardware(assembly.load(repo, rel))
        for r in rows:
            out.add(r[0].split(': ', 1)[1] if r[0].startswith('Optional ') else r[0])
    return sorted(out)


def models():
    """Every model name hardware.json makes, so a stale one can be told from another kind's."""
    return {p['model'] for p in DATA['pieces'].values()}


def make(ctx):
    """forge: every piece this repository's plates count, in Models/; one no plate counts any more is removed."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import same
    out = {}
    for name in needed(ctx.repo):
        rel = f"Models/{piece(name)['model']}.step"
        out[rel] = same.keep(ctx, rel, step(name), same.step_same)
    for m in models():
        rel = f'Models/{m}.step'
        if rel not in out and os.path.exists(ctx.path(rel)):
            out[rel] = None
    return out


# ---------------------------------------------------------------------------------------------------------------------
# where each piece goes

Piece = collections.namedtuple('Piece', 'name model x y z up why angle', defaults=(0,))


def _levels(a, q=None):
    std = a['_std']
    P1 = a['plate']['layers'] * std['sheet']
    lv = {'plate_under': 0.0, 'plate_top': P1}
    if q is not None:
        lv['board_under'] = P1 + std['standoff']
        lv['board_top'] = lv['board_under'] + q.data['thickness']
        lv['top_under'] = lv['board_top'] + std['standoff']
        lv['top_face'] = lv['top_under'] + std['sheet']
    return lv


def _part_data(a, name):
    from common import repo_dir
    hits = glob.glob(f"{repo_dir(a['_repo'])}/CAD/Parts/*/{name}.json")
    if len(hits) != 1:
        raise SystemExit(f'{a["_plate"]}: no printed part {name!r} in CAD/Parts/')
    return json.load(open(hits[0]))


def _frame(a, name, q=None):
    try:
        level, off = DATA['parts'][name]['z0']
    except KeyError:
        raise SystemExit(f"hardware.json: parts has no {name!r}: where is its frame?")
    return _levels(a, q)[level] + off


def _steps(a, name, test):
    return [s for s in _part_data(a, name)['steps'] if s['do'] == 'cut' and test(s)]


def _countersink(a, name, head, opening, q=None):
    """Where a countersunk head's flat face sits in a part's countersink that opens up or down: seated in the cone."""
    def opens(s):
        pl = s['plan']
        return 'circle' in pl and 'd_top' in pl and (pl['d_top'] > pl['d']) == (opening == 'up')
    hits = _steps(a, name, opens)
    if len(hits) != 1:
        raise SystemExit(f'{name}: {len(hits)} countersinks opening {opening}, not one')
    s = hits[0]
    z0, z1 = s['z']
    wide, narrow = sorted((s['plan']['d'], s['plan']['d_top']), reverse=True)
    seat = (wide - head) / 2 * (z1 - z0) / ((wide - narrow) / 2)
    f = _frame(a, name, q)
    return f + (z1 - seat if opening == 'up' else z0 + seat)


def _nut(a, name, height, q=None):
    """(underside, angle) of a nut in a part's nut trap, against its end nearer the screw's head (above), its hex turned
    as the trap's is in the part's frame: None if it has none."""
    hits = _steps(a, name, lambda s: 'hex' in s['plan'] and 'nut' in s.get('what', ''))
    if not hits:
        return None
    return _frame(a, name, q) + hits[0]['z'][1] - height, hits[0]['plan'].get('point', 0)


def _top_over(a, q, x, y):
    """Does the board's top have a hole here, for the screw's head to bear on it?"""
    from common import repo_dir
    import assembly
    if not os.path.exists(f"{repo_dir(q.repo)}/CAD/Tops/{q.name}/Rev {q.rev}/{q.name} Top.json"):
        return False
    return any(math.hypot(px - x, py - y) < NEAR for px, py in (q.place(h['x'], h['y']) for h in assembly.top_mount(a, q)))


def _board_at(build, x, y):
    for q in build['_placed']:
        if any(math.hypot(hx - x, hy - y) < NEAR for _, hx, hy, _ in q.holes()):
            return q
    raise SystemExit(f"no board of {build['name']} has a hole at ({x:g}, {y:g})")


def _stack(a, build, h, what, kind):
    """The pieces of one board hole's stack."""
    st = a['_std']['stacks']
    # a support stands under a board with no hole in it: the board it holds up gives the heights
    q = next(q for q in build['_placed'] if q.name == what) if kind == 'support' else _board_at(build, h.x, h.y)
    lv = _levels(a, q)
    own = h.stacks.get(what)
    part = (own or {}).get('part') or (h.spec.get('part') if hasattr(h, 'spec') else None)
    below = own['below'] if own else st[kind]['below']
    above = own['above'] if own else st[kind].get('above', st['above'])
    out = []

    def put(name, z, up, why, angle=0):
        out.append(Piece(name, piece(name)['model'], h.x, h.y, round(z, 4), up, why, angle))

    for name, n in below:
        p = piece(name)
        for _ in range(n):
            if p['shape'] == 'standoff':
                put(name, lv['plate_top'], True, f'{what}: on the plate')
            elif p['shape'] == 'pan':
                put(name, lv['plate_under'], False, f'{what}: up through the plate')
            elif p['shape'] == 'countersunk' and part:
                put(name, _countersink(a, part, p['head'], 'down', q), False, f'{what}: up through the {part}')
            elif p['shape'] == 'nut' and part:
                z, angle = _nut(a, part, p['height'], q)
                put(name, z, True, f'{what}: in the {part}', (angle - q.rot) % 360)    # the part turns with its board
            else:
                raise SystemExit(f"{a['_plate']}: {what}: can't place {name} below the board")
    z = lv['board_top']
    standoffs = [(name, n) for name, n in above if piece(name)['shape'] == 'standoff']
    for name, n in standoffs:
        for _ in range(n):
            put(name, z, True, f'{what}: on the board')
            z += piece(name)['length']
    if standoffs:
        cap = DATA['caps'].get(q.name)
        if cap:
            z += cap['thickness']
        elif _top_over(a, q, h.x, h.y):
            z += a['_std']['sheet']
    for name, n in above:
        p = piece(name)
        if p['shape'] == 'standoff':
            continue
        for _ in range(n):
            if p['shape'] == 'pan' and kind == 'holds_part':
                level, off = DATA['parts'][part]['head']
                put(name, lv[level] + off, True, f'{what}: down into the {part}')
            elif p['shape'] == 'pan':
                put(name, z, True, f'{what}: on top')
            elif p['shape'] == 'countersunk' and kind == 'holds_part':
                put(name, _countersink(a, part, p['head'], 'up', q), True, f'{what}: down through the {part}')
            else:
                raise SystemExit(f"{a['_plate']}: {what}: can't place {name} above the board")
    return out


def _part_hole(a, h, name):
    """A printed part's screw and nut at one plate hole."""
    st = a['_std']['stacks']
    corner = next(p for p in a['printed_parts'] if p['name'] == name)['holes'] == 'corners'
    heads = DATA['parts'].get(name, {}).get('heads', name)
    out = []
    for item, n in st['part']['each']:
        p = piece(item)
        for _ in range(n):
            if p['shape'] == 'countersunk':
                z, up, why = _countersink(a, heads, p['head'], 'up'), True, f'{name}: down through the plate'
            elif p['shape'] == 'nut':
                trap = _nut(a, name, p['height'])
                z, up, why = (-p['height'], True, f'{name}: under the plate') if trap is None else (trap[0], True, f'{name}: in it')
                if trap:
                    angle = trap[1]
                    if corner:                            # a Corner's frame is mirrored onto each corner of the plate
                        import assembly
                        W, H = assembly.plate_size(a)
                        angle = 180 - angle if h.x > W / 2 else angle
                        angle = -angle if h.y < H / 2 else angle
                    angle %= 360
            else:
                raise SystemExit(f"standards.json: can't place a printed part's {item}")
            out.append(Piece(item, p['model'], h.x, h.y, round(z, 4), up, why, angle if p['shape'] == 'nut' and trap else 0))
    return out


def _feet(a, build):
    """A rubber foot in each foot's place of the parts the standards put feet under."""
    import assembly
    st = a['_std']['stacks']['feet']
    W, H = assembly.plate_size(a)
    p = piece(st['row'])
    out = []
    for part in a.get('printed_parts', []):
        if part['name'] not in st['under'] or build not in part['builds']:
            continue
        foot = _steps(a, part['name'], lambda s: 'foot' in s.get('what', '') and 'circle' in s['plan'])
        if len(foot) != 1:
            raise SystemExit(f"{part['name']}: {len(foot)} foot's places, not one")
        u, v = foot[0]['plan']['circle']
        z = _frame(a, part['name']) + foot[0]['z'][1]
        if part['holes'] == 'corners':        # its frame from the plate's corner, inwards
            for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
                sx, sy = (1 if cx == 0 else -1), (1 if cy == 0 else -1)
                out.append(Piece(st['row'], p['model'], cx + sx * u, cy + sy * v, z, True, f"{part['name']}: under it"))
        else:
            cx = sum(x for x, _ in part['holes']) / len(part['holes'])
            cy = sum(y for _, y in part['holes']) / len(part['holes'])
            out.append(Piece(st['row'], p['model'], cx + u, cy - v, z, True, f"{part['name']}: under it"))
    return out


def _on_parts(a, build):
    """The stacks under each part a board holds up on hardware of its own (the LCD), for a board the plate's data lists
    hardware for."""
    out = []
    for q in build['_placed']:
        if not a.get('hardware', {}).get(q.name):
            continue
        lv = _levels(a, q)
        for part in q.data['parts']:
            spec = DATA['on_parts'].get(part['value'])
            if not spec:
                continue
            if part['side'] != 'F':
                raise SystemExit(f"{q.name} {part['ref']}: hardware.json's on_parts stacks on the front only")
            for dx, dy, _ in part['drills']:
                x, y = q.place(dx, dy)
                why = f"{q.name} {part['ref']}, {spec['what']}"
                out.append(Piece(spec['under'], piece(spec['under'])['model'], x, y, lv['board_under'], False, f'{why}: up into its standoff'))
                z = lv['board_top']
                for name in spec['up']:
                    out.append(Piece(name, piece(name)['model'], x, y, round(z, 4), True, f'{why}: on the board'))
                    z += piece(name).get('length', piece(name).get('height'))
                z += spec['thickness']
                out.append(Piece(spec['over'], piece(spec['over'])['model'], x, y, round(z, 4), True, f"{why}: on {spec['what']}"))
    return out


def placed(a):
    """{build name: [Piece]}: every piece of hardware a plate's builds take, where it goes. Optional parts aren't fitted."""
    from plate import holes, positions
    out = {b['name']: [] for b in a['builds']}
    for h in holes(a) + positions(a):
        for build, uses in h.uses.items():
            b = next(b for b in a['builds'] if b['name'] == build)
            for what, kind in uses:
                if kind == 'spare' or what.endswith(' (optional)'):
                    continue
                if kind == 'part':
                    name = next(p['name'] for p in a['printed_parts'] if what.startswith(p['name']))
                    out[build] += _part_hole(a, h, name)
                else:
                    out[build] += _stack(a, b, h, what, kind)
    for b in a['builds']:
        out[b['name']] += _feet(a, b['name']) + _on_parts(a, b)
    return out


def faults(a):
    """The pieces the mounting drawing counts that aren't placed, and the other way round."""
    from drawing import hardware
    rows, _ = hardware(a)
    names = [b['name'] for b in a['builds']]
    got = placed(a)
    out = []
    for i, b in enumerate(names):
        want = collections.Counter({r[0]: int(r[1 + i]) for r in rows if not r[0].startswith('Optional ') and int(r[1 + i])})
        have = collections.Counter(p.name for p in got[b])
        for name in sorted(set(want) | set(have)):
            if want[name] != have[name]:
                out.append(f"{a['_plate']}, {b}: the drawing counts {want[name]} × {name}, {have[name]} placed")
    return out


def check_target(ctx):
    """forge check: one plate's pieces against its mounting drawing's counts."""
    import assembly
    return faults(assembly.load(ctx.repo, ctx.data_path))


if __name__ == '__main__':
    import assembly
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    bad = 0
    for rel in assembly.plates(sys.argv[1]):
        a = assembly.load(sys.argv[1], rel)
        for b, ps in placed(a).items():
            print(f"{a['_plate']}, {b}: {len(ps)} pieces")
            for p in ps:
                print(f"  {p.name:42} ({p.x:7.2f}, {p.y:7.2f}, {p.z:6.2f}) {'up  ' if p.up else 'down'}  {p.why}")
        for f in faults(a):
            print('FAULT', f)
            bad += 1
    sys.exit(1 if bad else 0)
