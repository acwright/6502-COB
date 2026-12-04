"""The pico9918's video adapters as 3D models, and where each sits on the boards that take one. Needs build123d:
Tools/work/venv; forge runs it there.

  make(ctx)                  forge: Models/<name>.step, from Models/<name>.json (kind "adapter model")
  poses(repo)                [Pose]: each adapter each board can take, in its printed holder, in the board's frame
  in_plate(a)                {build: [Pose]}: the adapter each board of a plate's builds is built with, in the plate's frame
  adapters.py REPO           the poses and the fit, and the check's faults: forge check runs it (it needs build123d,
                             so it is a command under Tools/work/venv, not a function in forge's own Python)
  adapters.py DATA.json OUT  a model's STEP, by hand

The pico9918 reaches its video adapter (VGA, HDMI or SCART) by a flat cable, and the adapter is held at the board's back
edge by a printed holder (CAD/Parts/: the VGA Adapter and HDMI SCART Adapter in the ACE Board's and VCS Board's notch, the
Card VGA Adapter and Card HDMI SCART Adapter on the VGA Card 1.1 and the Output Board, the VGA Card 1.0's own two). The
flat cable is left out here.

The model. A data file in Models/ is the adapter as it is built: its board, a rounded rectangle with its mounting holes,
and its parts as simple solids (boxes, rods, hex posts, a D-shaped shell), each with a colour from the data's palette.
Its frame: x across the board, 0 at the middle of its width; y 0 at the socket's edge, the socket pointing +y and the
board running back to y = -depth; z 0 the board's underside. The numbers are measurements, from the pico9918 project's
published Gerbers and placement files where there are some, from the owner's adapter and printed holders where there
aren't; nothing of its artwork is copied (its licence, CERN-OHL-S, differs from this repository's), and a model has no
text. The model's bytes are kept by what they're made from (Tools/forge/kicad.py), and one made again that is the same
STEP in all but OpenCASCADE's order is kept as it was (Tools/forge/same.py), so its bytes stay the same in every
repository that carries it.

Where it sits: adapters.json. The board's frame, because the holder bolts to the board alone: the ACE Board and VCS
Board, on a plate, and the VGA Card, which stands in a Backplane's slot with no place on a plate, are all treated alike,
and in_plate() turns a plate-mounted board's pose into the plate's frame. A Pose's x and y are the PCB file's (mm, y
towards the board's front as KiCad draws it); z is up from the board's top face, as a footprint's 3D model's is; angle
is the model's turn about its own z, in degrees anticlockwise looking down, done before it is moved. So a renderer that
reads the PCB file's frame, y flipped, puts the model at Pos(x, -y, z) * Rot(0, 0, angle), as the hardware's previews do.

Every number of a pose comes from data: the holder's frame on the board from the two holes it bolts to (the board's
measured holes, by reference, against the holder's own cut steps), and the adapter's place in the holder from the
adapter's mounting holes against the holder's holes for them. Every holder's frame has the socket towards +y. Heights:
where the board sits in the holder's frame and what the adapter rests on, from adapters.json, which says where each
comes from. The check builds the board (its measured outline and holes), the holder (Tools/printed/printed.py) and the
adapter as solids and fails on any overlap of more than 0.01 mm³ that adapters.json's misfits don't list with its
volume, on an adapter resting on nothing, and on holes that don't line up.
"""
import base64, collections, glob, hashlib, json, math, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
PLACE_FILE = os.path.join(HERE, 'adapters.json')
TOUCH = 0.05        # mm³: two solids that only touch meet in less than this (a measured outline's arcs are straight segments)
NEAR = 0.15         # mm: a hole lines up with another within this (the holders' holes are 3.2 for M3: 0.1 of play)


# ---------------------------------------------------------------------------------------------------------------------
# the models

def _shape(s):
    """One solid of a part, from its data, in the adapter's frame."""
    from build123d import Box, BuildSketch, Cylinder, Polygon, Pos, Rot, RegularPolygon, extrude, fillet
    k = s['shape']
    if k == 'box':
        x0, y0, z0, x1, y1, z1 = s['box']
        out = Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    elif k == 'rod' and s['axis'] == 'z':
        z0, z1 = s['z']
        out = None
        for x, y in s['at']:
            r = Pos(x, y, (z0 + z1) / 2) * Cylinder(s['d'] / 2, z1 - z0)
            out = r if out is None else out + r
    elif k in ('rod', 'hex') and s['axis'] == 'y':
        y0, y1 = s['y']
        out = None
        for x, z in s['at']:
            with BuildSketch() as sk:
                if k == 'hex':
                    RegularPolygon(s['flats'] / 2 / math.cos(math.pi / 6), 6, rotation=30)
                else:
                    from build123d import Circle
                    Circle(s['d'] / 2)
            r = Pos(x, y1, z) * Rot(90, 0, 0) * extrude(sk.sketch, amount=y1 - y0)
            out = r if out is None else out + r
    elif k == 'dshape':                                    # a D-sub's shell, along y: wide at its top
        y0, y1 = s['y']
        x, z = s['centre']
        t, b, h = s['top'] / 2, s['bottom'] / 2, s['height'] / 2
        with BuildSketch() as sk:
            Polygon((-b, -h), (b, -h), (t, h), (-t, h), align=None)
            if s.get('r'):
                fillet(sk.vertices(), s['r'])
        out = Pos(x, y1, z) * Rot(90, 0, 0) * extrude(sk.sketch, amount=y1 - y0)
    elif k == 'pins':                                      # square pins, upright
        z0, z1 = s['z']
        w = s['size']
        out = None
        for x, y in s['at']:
            p = Pos(x, y, (z0 + z1) / 2) * Box(w, w, z1 - z0)
            out = p if out is None else out + p
    else:
        raise SystemExit(f"an adapter's part is a box, rod, hex, dshape or pins, not {k!r}")
    for c in s.get('less', []):
        out = out - _shape(c)
    return out


def board_solid(d):
    """The adapter's board: its outline, rounded as its data says, with its mounting holes."""
    from build123d import Axis, BuildPart, BuildSketch, Cylinder, Polygon, Pos, extrude, fillet
    B = d['board']
    w, dp, t = B['width'] / 2, B['depth'], B['thickness']
    with BuildSketch() as sk:
        Polygon((-w, -dp), (w, -dp), (w, 0), (-w, 0), align=None)
        for name, near in (('socket_edge', 0), ('far_edge', -dp)):
            r = B['radius'][name]
            if r:
                fillet(sk.vertices().filter_by(lambda v, near=near: abs(v.Y - near) < 1e-6), r)
    out = extrude(sk.sketch, amount=t)
    for x, y, dd in B['holes']:
        out = out - Pos(x, y, t / 2) * Cylinder(dd / 2, t + 0.2)
    return out


def _solids(d):
    """[(colour name, label, solid)] of the whole adapter, in its own frame."""
    out = [(d['board']['colour'], 'board', board_solid(d))]
    for p in d['parts']:
        out.append((p['colour'], p['what'], _shape(p)))
    return out


def solid(d):
    """The whole adapter as one solid, for fitting."""
    from build123d import Compound
    return Compound(children=[s for _, _, s in _solids(d)])


def _step(d):
    from build123d import Color, Compound, export_step
    pal = d['colours']
    kids = []
    for colour, label, s in _solids(d):
        s.color = Color(*pal[colour])
        s.label = label
        kids.append(s)
    whole = Compound(children=kids)
    whole.label = d['name']
    with tempfile.TemporaryDirectory() as tmp:
        export_step(whole, f'{tmp}/m.step')
        return open(f'{tmp}/m.step', 'rb').read()


def step(d):
    """The STEP's bytes, kept by what it's made from: the data, this script and build123d's version."""
    from importlib.metadata import version
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import kicad
    data = hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()
    return base64.b64decode(kicad.kept('adapter-step', [os.path.abspath(__file__)], (data, version('build123d')),
                                       lambda: base64.b64encode(_step(d)).decode()))


def make(ctx):
    """forge: the adapter's STEP beside its data, the one there kept if it's the same model."""
    sys.path.insert(0, os.path.join(TOOLS, 'forge'))
    import same
    rel = ctx.spec['outputs'][0].format(**ctx.values)
    return {rel: same.keep(ctx, rel, step(ctx.data), same.step_same)}


# ---------------------------------------------------------------------------------------------------------------------
# where each adapter sits

Pose = collections.namedtuple('Pose', 'board rev adapter model holder default x y z angle')
_place = None


def place_data():
    global _place
    if _place is None:
        _place = json.load(open(PLACE_FILE))
    return _place


def _json(repo, pattern, what):
    from common import repo_dir
    hits = glob.glob(f'{repo_dir(repo)}/{pattern}')
    if len(hits) != 1:
        raise SystemExit(f'6502-{repo}: no {what} at {pattern}')
    return json.load(open(hits[0]))


def holder_data(repo, name):
    return _json(repo, f'CAD/Parts/*/{name}.json', f'printed part {name!r}')


def model_data(repo, model):
    return _json(repo, f'Models/{model}.json', f'adapter model {model!r}')


def _cut_holes(part, what):
    """The places of the cut step a holder's data names, in its frame, left to right."""
    hits = [s for s in part['steps'] if s['do'] == 'cut' and s.get('what') == what]
    if len(hits) != 1:
        raise SystemExit(f"{part['name']}: {len(hits)} cut steps named {what!r}, not one")
    return sorted((x + hits[0]['plan']['circle'][0], y + hits[0]['plan']['circle'][1]) for x, y in hits[0]['at'])


def _fit(src, dst):
    """The turn and move that put two points src on two points dst: (degrees, (dx, dy), how far off the worse one is)."""
    (a, b), (c, e) = src, dst
    th = math.atan2(e[1] - c[1], e[0] - c[0]) - math.atan2(b[1] - a[1], b[0] - a[0])
    cs, sn = math.cos(th), math.sin(th)
    rot = lambda p: (cs * p[0] - sn * p[1], sn * p[0] + cs * p[1])
    mid_s = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    mid_d = ((c[0] + e[0]) / 2, (c[1] + e[1]) / 2)
    r = rot(mid_s)
    t = (mid_d[0] - r[0], mid_d[1] - r[1])
    off = max(math.dist((rot(p)[0] + t[0], rot(p)[1] + t[1]), q) for p, q in ((a, c), (b, e)))
    return math.degrees(th), t, off


def _turn(deg, p):
    th = math.radians(deg)
    return (math.cos(th) * p[0] - math.sin(th) * p[1], math.sin(th) * p[0] + math.cos(th) * p[1])


def _entries(repo):
    return [e for e in place_data()['boards'] if e['repo'] == repo]


def _pose(repo, e, rev, adapter):
    """A Pose, and the details the check needs: the holder's frame on the board (y up), its data, the adapter's data,
    and how far off each pair of holes is."""
    import boards
    P = place_data()
    q = boards.board(repo, e['board'], rev)
    name = e['holders'][adapter]
    H = P['holders'][name]
    part = holder_data(repo, name)
    model = P['adapters'][adapter]
    md = model_data(repo, model)
    by_ref = {h['ref']: (h['x'], -h['y']) for h in q['holes']}            # the board's frame, y up
    try:
        dst = [by_ref[r] for r in e['holes']]
    except KeyError as k:
        raise SystemExit(f"{e['board']} Rev {rev}: no hole {k} for the {name}")
    th, tt, off_board = _fit(_cut_holes(part, H['to_board']), dst)
    ta, at, off_adapter = _fit(sorted((x, y) for x, y, _ in md['board']['holes']), _cut_holes(part, H['for_adapter']))
    level, at_z = H['board']
    z0 = -(q['thickness'] + at_z) if level == 'under' else -at_z       # the holder's z 0, from the board's top
    x, y = _turn(th, at)
    x, y = x + tt[0], y + tt[1]
    angle = (th + ta) % 360
    pose = Pose(e['board'], rev, adapter, model, name, adapter == e['default'], round(x, 4), round(-y, 4),
                round(z0 + H['seat'], 4), round(angle, 4))
    return pose, dict(holder=(th, tt, z0), part=part, model=md, off=(off_board, off_adapter), turn=ta, board=q)


def poses(repo):
    """[Pose]: every adapter each of this repository's boards can take, in its holder, in the board's frame."""
    return [_pose(repo, e, rev, a)[0] for e in _entries(repo) for rev in e['revs'] for a in e['holders']]


def in_plate(a):
    """{build: [Pose]}: the adapter each board of a plate's builds is built with (its default), in the plate's frame:
    x right and y towards the front from the plate's back-left corner, z up from the plate's underside, as
    hardware.placed's pieces are."""
    import hardware
    out = {}
    for b in a['builds']:
        out[b['name']] = []
        for q in b['_placed']:
            for e in _entries(q.repo):
                if e['board'] == q.name and q.rev in e['revs']:
                    p = _pose(q.repo, e, q.rev, e['default'])[0]
                    x, y = q.place(p.x, p.y)
                    out[b['name']].append(p._replace(x=round(x, 4), y=round(y, 4),
                                                     z=round(p.z + hardware._levels(a, q)['board_top'], 4),
                                                     angle=round((p.angle - q.rot) % 360, 4)))
    return out


def scene(repo, e, rev, adapter):
    """(pose, board, holder, adapter) as solids in the board's frame, y up: z 0 the board's top face."""
    from build123d import Cylinder, BuildSketch, Polygon, Pos, Rot, extrude
    from printed import printed                 # Tools/printed/printed.py
    pose, x = _pose(repo, e, rev, adapter)
    q = x['board']
    with BuildSketch() as sk:
        Polygon(*[(px, -py) for px, py in q['outlines'][0]], align=None)
    brd = Pos(0, 0, -q['thickness']) * extrude(sk.sketch, amount=q['thickness'])
    for h in q['holes']:
        brd = brd - Pos(h['x'], -h['y'], -q['thickness'] / 2) * Cylinder(h['drill'] / 2, q['thickness'] + 0.2)
    th, tt, z0 = x['holder']
    hold = Pos(tt[0], tt[1], z0) * Rot(0, 0, th) * printed.solid(x['part'])
    ad = Pos(pose.x, -pose.y, pose.z) * Rot(0, 0, pose.angle) * solid(x['model'])
    return pose, brd, hold, ad, x


def _vol(a, b):
    v = a & b
    return 0.0 if v is None else sum(s.volume for s in v.solids())


def fit(repo):
    """[(pose, {what: overlap mm³}, rests, holes off (to the board, the adapter's), turn in its holder)]."""
    from build123d import Pos
    out = []
    for e in _entries(repo):
        for rev in e['revs']:
            for adapter in e['holders']:
                pose, brd, hold, ad, x = scene(repo, e, rev, adapter)
                vols = {'holder': _vol(ad, hold), 'board': _vol(ad, brd), 'holder and board': _vol(hold, brd)}
                lower = Pos(0, 0, -0.05) * ad
                rests = _vol(lower, hold) > TOUCH or _vol(lower, brd) > TOUCH
                out.append((pose, vols, rests, x['off'], x['turn']))
    return out


def faults(repo):
    misfits = place_data().get('misfits', [])
    out, seen = [], set()
    try:
        rows = fit(repo)
    except SystemExit as err:
        return [str(err)]
    for pose, vols, rests, off, turn in rows:
        tag = f'{pose.board} Rev {pose.rev}, {pose.adapter} adapter in the {pose.holder}'
        if off[0] > NEAR:
            out.append(f"{tag}: the holder's holes are {off[0]:.2f} mm off the board's")
        if off[1] > NEAR:
            out.append(f"{tag}: the adapter's holes are {off[1]:.2f} mm off the holder's")
        if abs((turn + 180) % 360 - 180) > 0.5:
            out.append(f"{tag}: the adapter is turned {turn:.1f}° in the holder: its socket must point +y")
        if not rests:
            out.append(f'{tag}: rests on nothing')
        for what, v in vols.items():
            known = [m for m in misfits if m['board'] == pose.board and pose.rev in m['revs'] and m['with'] == what
                     and m['adapter'] in (pose.adapter, None)]
            for m in known:
                seen.add(id(m))
            if v <= TOUCH and not known:
                continue
            if not known:
                out.append(f'{tag}: meets the {what} in {v:.2f} mm³' if what != 'holder and board' else
                           f'{tag}: the holder meets the board in {v:.2f} mm³')
            elif abs(v - known[0]['volume']) > max(0.5, 0.02 * known[0]['volume']):
                out.append(f"{tag}: meets the {what} in {v:.2f} mm³, where adapters.json's misfits say {known[0]['volume']}")
    for m in misfits:
        if id(m) not in seen and any(e['board'] == m['board'] for e in _entries(repo)):
            out.append(f"adapters.json: the misfit of the {m['board']}'s {m['adapter']} adapter with the {m['with']} isn't there any more")
    return out


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1].endswith('.json'):
        open(sys.argv[2], 'wb').write(step(json.load(open(sys.argv[1]))))
        sys.exit(0)
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for pose, vols, rests, off, turn in fit(sys.argv[1]):
        print(f"{pose.board} Rev {pose.rev}  {pose.adapter:5} {'default' if pose.default else 'alt.   '} {pose.holder:32} "
              f"at ({pose.x:8.3f}, {pose.y:8.3f}, {pose.z:6.2f}) turned {pose.angle:6.1f}  "
              + '  '.join(f'{k} {v:.2f}' for k, v in vols.items())
              + f"  rests {'yes' if rests else 'NO'}  holes off {off[0]:.3f}/{off[1]:.3f}")
    bad = faults(sys.argv[1])
    for f in bad:
        print('FAULT', f)
    sys.exit(1 if bad else 0)
