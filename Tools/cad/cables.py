"""The cables inside each computer: the survey, a 3D model of a cable from its ends and its route, and its fit. The
survey and every number are cables.json's. Needs build123d for the models and the fit: Tools/work/venv.

  cables.py REPO               the repository's cables, as cables.json has them, and each modelled one's route and length
  cables.py REPO --fit         each modelled cable built as solids with everything near it: the overlaps, in mm³
  cables.py REPO ID OUT.stpZ   one cable's model, gzipped STEP, in its frame
  model(c)                     [(colour, label, solid)]: a cable, in its frame
  scene(c)                     [(label, solid)]: what it is fitted against, in the same frame

A cable is made from its two ends and a few hints, so a moved connector moves the cable. Two kinds of cable:

- A ribbon (kind 'ribbon 1.27'): N wires side by side, each its own round-edged strip (pitch wide, the kind's thickness,
  its ends semicircles), coloured by its scheme from wire 1, the wire on pin 1. At each end an IDC plug, a black block
  in the box header with its polarising key on the even-numbered pins' side, where the header's notch is. Route
  'under': the ribbon lies folded back over each plug's top, leaves it toward the end's 'leave' side (left, right,
  back or front, as the plate is seen), goes down just past the header's shroud to bend radius above the board, runs
  to the board's edge, wraps round it, and goes down to the plate; between the two ends it lies on the plate, under
  whatever is between. Every bend is 'bend' (the centre line's radius, at least half the cable's thickness plus
  'clear'), and a bend round an edge has that edge at its centre, so the cable clears it by 'clear'.
- A flat flexible cable (kind 'ffc 0.5'): one thin strip (the kind's pitch × (ways + 1) wide), a stiffener on its top
  at each end. Route 'ffc': from a module's flat-cable socket (a: module, the footprint's reference) to the video
  adapter's (b: adapter, 'default': Tools/cad/adapters.py's pose), facing each other. It goes in each socket at 'slot'
  above the socket's base, as far as the socket's depth less 0.3, runs level from the first socket to 'drop' + 'arrive'
  before the second, goes down (or up) to the second's slot over 'drop', and in straight over 'arrive'.

The frames: 'board' is a board's PCB frame with y flipped (x, -y), z up from its top face, as a footprint's 3D model's
is, so a renderer puts the model at the PCB's origin; 'plate' is the plate's frame with y flipped (x, -y), z up from the
plate's underside, as Tools/cad/hardware.py's pieces are. Each wire is the same sweep, moved across the cable: every
bend of a ribbon is about an axis across it, so the path is a polyline in one plane, filleted.

The fit (--fit) builds the cable as one strip its full width, its plugs, and everything near it as solids: the boards
(measured outlines and holes), every part's measured profile in 1 mm bands (an envelope, larger than the part), the
plate's layers, the Corners, the tops, the hardware Tools/cad/hardware.py places, the module and the adapter and its
holder. A cable's ends sit in their sockets: the FFC's overlap with its two sockets is reported apart, as 'in its
socket'; a plug is not fitted against its own header, which it sits in. Lead tails under a board aren't measured.
"""
import copy, gzip, json, math, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
DATA_FILE = os.path.join(HERE, 'cables.json')
DATA = json.load(open(DATA_FILE))
TOUCH = 0.01        # mm³: less than this is touching
LEAVE = {'left': (-1, 0), 'right': (1, 0), 'back': (0, -1), 'front': (0, 1)}       # the plate's frame, y to the front


def cables(repo):
    return [c for c in DATA['cables'] if c['repo'] == repo]


def cable(cid):
    for c in DATA['cables']:
        if c['id'] == cid:
            return c
    raise SystemExit(f'cables.json: no cable {cid!r}')


def _kind(c):
    return DATA['kinds'][c['kind']]


# ---------------------------------------------------------------------------------------------------------------------
# the ends

def _plate(c):
    import assembly
    m = c['model']
    a = assembly.load(c['repo'], f"CAD/Parts/{m['plate']}/{m['plate']}.json")
    b = next(b for b in a['builds'] if b['name'] == m['build'])
    return a, b


def _header(a, b, end, c):
    """A box header on a placed board, in the plate's frame (y to the front): its pins' centre, its long axis, the side
    of its even row, its shroud's box and the board's outline, and the heights."""
    import hardware
    q = next(q for q in b['_placed'] if q.name == end['board'])
    part = next((p for p in q.data['parts'] if p['ref'] == end['ref']), None)
    if part is None:
        raise SystemExit(f"{c['id']}: {q.name} Rev {q.rev} has no {end['ref']}")
    x0, y0, x1, y1 = part['pads']
    cx, cy = q.place((x0 + x1) / 2, (y0 + y1) / 2)
    p1 = q.place(part['x'], part['y'])
    corners = [q.place(x, y) for x in part['body'][0::2] for y in part['body'][1::2]]
    pads = [q.place(x, y) for x in (x0, x1) for y in (y0, y1)]
    along = (1, 0) if max(p[0] for p in pads) - min(p[0] for p in pads) > max(p[1] for p in pads) - min(p[1] for p in pads) else (0, 1)
    L = LEAVE[end['leave']]
    if abs(L[0] * along[0] + L[1] * along[1]) > 1e-9:
        raise SystemExit(f"{c['id']}: {end['ref']} can't be left toward the {end['leave']}: that is along its pins")
    even = 1 if (cx - p1[0]) * L[0] + (cy - p1[1]) * L[1] > 0 else -1            # the even row, along L
    sign = 1 if (p1[0] - cx) * along[0] + (p1[1] - cy) * along[1] > 0 else -1    # pin 1's end, along the pins
    lv = hardware._levels(a, q)
    return dict(q=q, part=part, centre=(cx, cy), along=along, leave=L, even=even, pin1=sign,
                shroud=max(x * L[0] + y * L[1] for x, y in corners),
                edge=max(x * L[0] + y * L[1] for x, y in q.outline().exterior.coords),
                board_top=lv['board_top'], plate_top=lv['plate_top'])


def _model_offset(pcb, ref, model):
    """The z offset KiCad's footprint ref gives a model named model, from the PCB file (where chips.py seated it)."""
    t = open(pcb).read()
    i = t.find(f'(property "Reference" "{ref}"')
    if i < 0:
        raise SystemExit(f'{pcb}: no {ref}')
    s, e = t.rfind('\n\t(footprint ', 0, i), t.find('\n\t(footprint ', i)
    m = re.search(re.escape(model) + r'"\s*\(offset\s*\(xyz ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)\)', t[s:e if e > 0 else None])
    if not m:
        raise SystemExit(f'{pcb}: {ref} has no model {model}')
    return tuple(float(v) for v in m.groups())


def _turn(deg, p):
    th = math.radians(deg)
    return (math.cos(th) * p[0] - math.sin(th) * p[1], math.sin(th) * p[0] + math.cos(th) * p[1])


def _socket(c, at, solids):
    """A flat cable socket in the board's frame (x, -y): its face (the lever's outer side, where the cable comes out),
    the way out, its depth, its width, the height of its base, and its socket and lever as solids (when solids)."""
    import boards
    from common import repo_dir
    m = c['model']
    q = boards.board(c['repo'], m['board'], m['rev'])
    if 'module' in at:
        part = next(p for p in q['parts'] if p['ref'] == at['module'])
        name = next(os.path.basename(x)[:-5] for x in part['models'] if 'Module' in x)
        d = json.load(open(f"{repo_dir(c['repo'])}/Models/{name}.json"))
        pcb = f"{repo_dir(c['repo'])}/Hardware/{m['board']}/Rev {m['rev']}/{m['board']}.kicad_pcb"
        seat = _model_offset(pcb, at['module'], f'{name}.step')[2]
        top = d['board']['z'] + d['board']['thickness']
        sock = next(p for p in d['parts'] if p['what'] == 'flat cable socket')
        lever = next(p for p in d['parts'] if p['what'] == "flat cable socket's lever")
        boxes = [(*s['box'][:2], top + s['z'][0], *s['box'][2:], top + s['z'][1]) for s in (sock, lever)]
        place = dict(x=part['x'], y=part['y'], z=seat, angle=part['rot'])
        what = f"{at['module']}'s flat cable socket"
    else:
        import adapters
        e = next(e for e in adapters._entries(c['repo']) if e['board'] == m['board'] and m['rev'] in e['revs'])
        pose = adapters._pose(c['repo'], e, m['rev'], e['default'] if at['adapter'] == 'default' else at['adapter'])[0]
        d = adapters.model_data(c['repo'], pose.model)
        sock = next(p for p in d['parts'] if p['what'] == "the flat cable's socket")
        lever = next(p for p in d['parts'] if p['what'] == "the flat cable socket's lever")
        boxes = [tuple(s['box']) for s in (sock, lever)]
        place = dict(x=pose.x, y=pose.y, z=pose.z, angle=pose.angle)
        what = f"the {pose.adapter} adapter's flat cable socket"
    (sx0, sy0, sz0, sx1, sy1, _), (lx0, ly0, _, lx1, ly1, _) = boxes
    sc = ((sx0 + sx1) / 2, (sy0 + sy1) / 2)
    lc = ((lx0 + lx1) / 2, (ly0 + ly1) / 2)
    out = (lc[0] - sc[0], lc[1] - sc[1])
    n = math.hypot(*out)
    out = (round(out[0] / n), round(out[1] / n))
    if abs(out[0]) + abs(out[1]) != 1:
        raise SystemExit(f"{c['id']}: {what}'s lever isn't square to it")
    xs, ys = (min(sx0, lx0), max(sx1, lx1)), (min(sy0, ly0), max(sy1, ly1))
    if out[1]:
        face = (sc[0], ys[1] if out[1] > 0 else ys[0])
        depth, width = ys[1] - ys[0], sx1 - sx0
    else:
        face = (xs[1] if out[0] > 0 else xs[0], sc[1])
        depth, width = xs[1] - xs[0], sy1 - sy0
    fx, fy = _turn(place['angle'], face)
    ox, oy = _turn(place['angle'], out)
    r = dict(what=what, face=(place['x'] + fx, -place['y'] + fy), out=(ox, oy), depth=depth, width=width,
             base=place['z'] + sz0)
    if solids:
        from build123d import Box, Pos, Rot
        r['solids'] = [Pos(place['x'], -place['y'], place['z']) * Rot(0, 0, place['angle']) *
                       (Pos((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2) * Box(b[3] - b[0], b[4] - b[1], b[5] - b[2]))
                       for b in boxes]
    return r


# ---------------------------------------------------------------------------------------------------------------------
# the routes: (points, the axis across the cable, its middle's place on that axis), in the cable's frame

def _under(c):
    """A ribbon between two box headers on a plate, under the boards between them."""
    a, b = _plate(c)
    m, k, P = c['model'], _kind(c), DATA['plug']
    t, R, clear = k['thickness'], m['bend'], m.get('clear', 0.1)
    if R < t / 2 + clear:
        raise SystemExit(f"{c['id']}: a bend of {R} is tighter than the cable's half thickness and its clearance")
    ends = [_header(a, b, m[e], c) for e in ('a', 'b')]
    for h in ends:
        if h['along'] != ends[0]['along']:
            raise SystemExit(f"{c['id']}: its two headers' pins don't run the same way, so the ribbon would twist")
    al = ends[0]['along']
    across = [h['centre'][0] * al[0] + h['centre'][1] * al[1] for h in ends]
    if abs(across[0] - across[1]) > 0.5:
        raise SystemExit(f"{c['id']}: its headers are {abs(across[0] - across[1]):.2f} mm apart across the cable; the ribbon would have to turn")
    if ends[0]['pin1'] != ends[1]['pin1']:
        raise SystemExit(f"{c['id']}: pin 1 is at opposite ends of its two headers: the ribbon would twist")
    pw = P['width']

    def side(h):
        L, (cx, cy) = h['leave'], h['centre']
        u0 = cx * L[0] + cy * L[1]
        pt = lambda u, z: (cx + L[0] * (u - u0), cy + L[1] * (u - u0), z)
        z_top = h['board_top'] + P['floor'] + P['height'] + t / 2 + clear
        u_down = h['shroud'] + t / 2 + clear
        z_low = h['board_top'] + R
        u_edge = h['edge'] + R
        z_plate = h['plate_top'] + t / 2 + clear
        return [pt(u0 - pw / 2, z_top), pt(u_down, z_top), pt(u_down, z_low), pt(u_edge, z_low), pt(u_edge, z_plate)]

    A, B = side(ends[0]), side(ends[1])
    pts = A + B[::-1]
    pts = [(x, -y, z) for x, y, z in pts]                    # the plate's frame, y flipped
    w = (al[0], -al[1], 0)
    return pts, w, 0.0, ends


def _ffc(c):
    """A flat cable between two facing sockets on a board."""
    m, k = c['model'], _kind(c)
    A, B = _socket(c, m['a'], False), _socket(c, m['b'], False)
    o = A['out']
    if (round(B['out'][0] + o[0], 6), round(B['out'][1] + o[1], 6)) != (0, 0):
        raise SystemExit(f"{c['id']}: its two sockets don't face each other")
    w = (-o[1], o[0])
    cross = [s['face'][0] * w[0] + s['face'][1] * w[1] for s in (A, B)]
    mid = sum(cross) / 2
    u = [s['face'][0] * o[0] + s['face'][1] * o[1] for s in (A, B)]
    if u[1] <= u[0]:
        raise SystemExit(f"{c['id']}: its sockets face away from each other")
    za, zb = A['base'] + m['slot'], B['base'] + m['slot']
    insert = [s['depth'] - 0.3 for s in (A, B)]
    pt = lambda uu, z: (o[0] * uu + w[0] * mid, o[1] * uu + w[1] * mid, z)
    v1 = u[1] - m['arrive'] - m['drop']
    if v1 - u[0] < k['stiffener']['out'] + m['bend']:
        raise SystemExit(f"{c['id']}: the sockets are too close for the drop and the stiffener")
    pts = [pt(u[0] - insert[0], za), pt(v1, za), pt(u[1] - m['arrive'], zb), pt(u[1] + insert[1], zb)]
    return pts, (w[0], w[1], 0), mid, dict(sockets=(A, B), cross=cross, insert=insert)


def route(c):
    r = c.get('model', {}).get('route')
    if r == 'under':
        return _under(c)
    if r == 'ffc':
        return _ffc(c)
    raise SystemExit(f"{c['id']}: no model")


# ---------------------------------------------------------------------------------------------------------------------
# the solids

def _path(pts, R):
    from build123d import BuildLine, FilletPolyline, Polyline
    with BuildLine() as ln:
        FilletPolyline(*pts, radius=R) if len(pts) > 2 else Polyline(*pts)
    return ln.wire()


def _sweep(path, pts, w, width, thick, round_ends):
    """One strip, width across w, swept along path: its edges round (a slot) or square."""
    from build123d import BuildSketch, Plane, Rectangle, SlotOverall, Vector, sweep
    start = Vector(*pts[0])
    d = (Vector(*pts[1]) - start).normalized()
    with BuildSketch(Plane(origin=start, x_dir=Vector(*w), z_dir=d)) as sk:
        SlotOverall(width, thick) if round_ends else Rectangle(width, thick)
    return sweep(sk.sketch.faces()[0], path=path)


def _box_along(p0, p1, w, width, thick, lift):
    """A box from p0 along to p1, width across w, thick, lifted by lift on the side away from the board (a stiffener)."""
    from build123d import Box, Location, Plane, Vector
    a, b = Vector(*p0), Vector(*p1)
    d = (b - a).normalized()
    n = d.cross(Vector(*w))
    n = n if n.Z >= 0 else -n
    pl = Plane(origin=(a + b) * 0.5 + n * lift, x_dir=Vector(*w), z_dir=d)
    return Location(pl) * Box(width, thick, (b - a).length)


def _plug(h, ways):
    """The IDC plug in its header, in the plate's frame y flipped."""
    from build123d import Box, Pos
    P = DATA['plug']
    length = ways / 2 * 2.54 + P['length_extra']
    (cx, cy), al, L = h['centre'], h['along'], h['leave']
    z0 = h['board_top'] + P['floor']
    sx, sy = (length, P['width']) if al == (1, 0) else (P['width'], length)
    body = Pos(cx, -cy, z0 + P['height'] / 2) * Box(sx, sy, P['height'])
    kl, kd, kh = P['key']
    ex, ey = L[0] * h['even'], L[1] * h['even']
    off = P['width'] / 2 + kd / 2
    ksx, ksy = (kl, kd) if al == (1, 0) else (kd, kl)
    key = Pos(cx + ex * off, -(cy + ey * off), z0 + kh / 2) * Box(ksx, ksy, kh)
    return body + key


def model(c):
    """[(colour name, label, solid)] of the cable, in its frame."""
    from build123d import Pos, Vector
    k = _kind(c)
    pts, w, mid, info = route(c)
    m = c['model']
    path = _path(pts, m['bend'])
    out = []
    if c['kind'].startswith('ribbon'):
        n, p, t = c['ways'], k['pitch'], k['thickness']
        one = _sweep(path, pts, w, p, t, True)
        ends = info
        # wire 1 at pin 1's end: w is the headers' pins' way in the plate's frame, y flipped, so pin 1's side of the
        # pins' centre is its side of the strip's middle
        sgn = ends[0]['pin1']
        scheme = DATA['schemes'][c['colours']]
        for i in range(n):
            off = sgn * (n / 2 - 0.5 - i) * p
            # the strip's centre is on the first point's line; moved across to its wire's place as a copy of its own
            # (a located copy shares its shape, and a STEP's colour is the shape's, so every wire would be one colour)
            sh = Vector(*w) * off
            s = Pos(sh.X, sh.Y, sh.Z) * copy.deepcopy(one)
            out.append((scheme[i % len(scheme)], f'wire {i + 1}', s))
        for h in ends:
            out.append(('plug', f"plug in {h['q'].name} {h['part']['ref']}", _plug(h, n)))
    else:
        n = c['ways']
        width, t = (n + 1) * k['pitch'], k['thickness']
        out.append((DATA['schemes'][c['colours']][0], 'flat cable', _sweep(path, pts, w, width, t, False)))
        st = k['stiffener']
        for (p0, p1), ins in ((pts[:2], info['insert'][0]), (pts[:-3:-1], info['insert'][1])):
            a, b = Vector(*p0), Vector(*p1)
            e = a + (b - a).normalized() * (ins + st['out'])
            out.append(('stiffener', 'stiffener', _box_along(tuple(a), tuple(e), w, width, st['thickness'], t / 2 + st['thickness'] / 2)))
    return out


def length(c):
    pts, *_ = route(c)
    return _path(pts, c['model']['bend']).length


def stpz(c):
    """The cable's model as gzipped STEP bytes."""
    from build123d import Color, Compound, export_step
    kids = []
    for colour, label, s in model(c):
        s.color = Color(*DATA['colours'][colour])
        s.label = label
        kids.append(s)
    whole = Compound(children=kids)
    whole.label = c['id']
    with tempfile.TemporaryDirectory() as tmp:
        export_step(whole, f'{tmp}/m.step')
        return gzip.compress(open(f'{tmp}/m.step', 'rb').read(), mtime=0)


# ---------------------------------------------------------------------------------------------------------------------
# what a cable is fitted against

def _board_solid(outline, holes, z0, z1):
    from build123d import BuildSketch, Cylinder, Polygon, Pos, extrude
    with BuildSketch() as sk:
        Polygon(*outline, align=None)
    s = Pos(0, 0, z0) * extrude(sk.sketch, amount=z1 - z0)
    for x, y, d in holes:
        s = s - Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0 + 0.2)
    return s


def _bands(part, xy, z0, box=None):
    """A part's measured profile, its 1 mm bands, as boxes in the frame xy maps a PCB point into; None for a part
    more than 3 mm from box, a bounding box."""
    from build123d import Box, Pos
    if box is not None and part['body']:
        (ax, ay), (bx, by) = xy(*part['body'][:2]), xy(*part['body'][2:])
        if (max(ax, bx) < box.min.X - 3 or min(ax, bx) > box.max.X + 3 or max(ay, by) < box.min.Y - 3 or
                min(ay, by) > box.max.Y + 3 or z0 > box.max.Z + 3):
            return None
    out = None
    for z, (x0, y0, x1, y1) in part['profile']:
        top = min(z + 1, part['height'])
        if top <= z:
            continue
        (ax, ay), (bx, by) = xy(x0, y0), xy(x1, y1)
        b = Pos((ax + bx) / 2, (ay + by) / 2, z0 + (z + top) / 2) * Box(abs(bx - ax), abs(by - ay), top - z)
        out = b if out is None else out + b
    return out


def _flat_solid(fl):
    from build123d import BuildPart, BuildSketch, Circle, Locations, Mode, Polygon, extrude
    import solid as solidmod
    with BuildPart() as part:
        with BuildSketch():
            for outer, inner in solidmod.area(fl.outline, fl.h):
                Polygon(*outer, align=None)
                for r in inner:
                    Polygon(*r, align=None, mode=Mode.SUBTRACT)
            for x, y, d in fl.holes:
                with Locations((x, fl.h - y)):
                    Circle(d / 2, mode=Mode.SUBTRACT)
            for cut in fl.cuts:
                for o, _ in solidmod.area(cut, fl.h):
                    Polygon(*o, align=None, mode=Mode.SUBTRACT)
        extrude(amount=fl.thick)
    return part.part


def _top(repo, name, rev, board_holes, z):
    """A board's top, placed by matching its holes to the board's (in the same 2D frame, y to the front): flipped y."""
    from build123d import Pos
    from common import repo_dir
    import topdata
    f = f'{repo_dir(repo)}/CAD/Tops/{name}/Rev {rev}/{name} Top.json'
    if not os.path.exists(f):
        return None
    t = json.load(open(f))
    best = None
    tx, ty = t['holes'][0]['at']
    for bx, by in board_holes:
        ox, oy = bx - tx, by - ty
        n = sum(any(math.hypot(hx + ox - px, hy + oy - py) < 0.05 for px, py in board_holes) for hx, hy in (h['at'] for h in t['holes']))
        if best is None or n > best[0]:
            best = (n, ox, oy)
    if best[0] < min(3, len(t['holes'])):
        raise SystemExit(f'{name} Rev {rev}: its top lines up with its board on {best[0]} holes, not 3')
    fl = topdata.flat(t)
    return Pos(best[1], -(fl.h + best[2]), z) * _flat_solid(fl)


def _near(s, box, grow=3):
    b = s.bounding_box()
    return not (b.max.X < box.min.X - grow or b.min.X > box.max.X + grow or b.max.Y < box.min.Y - grow or
                b.min.Y > box.max.Y + grow or b.max.Z < box.min.Z - grow or b.min.Z > box.max.Z + grow)


def scene(c, near=None):
    """[(label, solid)] of what the cable must clear, in its frame; only what is within 3 mm of near's bounding box."""
    m = c['model']
    out = []
    nb = near.bounding_box() if near is not None else None
    if m['frame'] == 'plate':
        import assembly, hardware, plate as platemod
        from printed import printed
        from build123d import Plane, Pos, Rot, mirror
        from common import repo_dir
        a, b = _plate(c)
        W, H = assembly.plate_size(a)
        pl = _flat_solid(platemod.flat(a))
        out += [(f'the plate, layer {i + 1}', Pos(0, -H, i * a['_std']['sheet']) * pl) for i in range(a['plate']['layers'])]
        for q in b['_placed']:
            lv = hardware._levels(a, q)
            xy = lambda x, y, q=q: (q.place(x, y)[0], -q.place(x, y)[1])
            outline = [xy(x, y) for x, y in q.data['outlines'][0]]
            out.append((f'{q.name}', _board_solid(outline, [(*xy(h['x'], h['y']), h['drill']) for h in q.data['holes']],
                                                 lv['board_under'], lv['board_top'])))
            ends = [m[e]['ref'] for e in ('a', 'b') if m[e]['board'] == q.name]
            for p in q.data['parts']:
                s = _bands(p, xy, lv['board_top'], nb)
                if s is not None:
                    out.append((f"{q.name} {p['ref']}" + (' (its own header)' if p['ref'] in ends else ''), s))
            top = _top(q.repo, q.name, q.rev, [q.place(h['x'], h['y']) for h in q.data['holes']], lv['top_under'])
            if top is not None:
                out.append((f'{q.name} top', top))
        for p in hardware.placed(a)[b['name']]:
            s = Rot(0, 0, p.angle) * hardware._solid(hardware.piece(p.name))
            if not p.up:
                s = Rot(180, 0, 0) * s
            out.append((f'{p.name} ({p.why})', Pos(p.x, -p.y, p.z) * s))
        corner = printed.solid(json.load(open(f"{repo_dir(c['repo'])}/CAD/Parts/Corner/Corner.json")))
        for mx, my, X, Y in ((False, False, 0, -H), (True, False, W, -H), (False, True, 0, 0), (True, True, W, 0)):
            s = corner
            s = mirror(s, Plane.YZ) if mx else s
            s = mirror(s, Plane.XZ) if my else s
            out.append(('a Corner', Pos(X, Y, 0) * s))
    else:
        import adapters, boards, modules
        from build123d import Pos, Rot
        q = boards.board(c['repo'], m['board'], m['rev'])
        xy = lambda x, y: (x, -y)
        e = next(e for e in adapters._entries(c['repo']) if e['board'] == m['board'] and m['rev'] in e['revs'])
        pose, brd, hold, ad, x = adapters.scene(c['repo'], e, m['rev'], e['default'])
        out.append((m['board'], brd))
        out.append((f'the {pose.holder}', hold))
        for colour, label, s in adapters._solids(x['model']):
            if 'flat cable' not in label:
                out.append((f'the {pose.adapter} adapter: {label}', Pos(pose.x, -pose.y, pose.z) * Rot(0, 0, pose.angle) * s))
        mod = m['a']['module']
        for p in q['parts']:
            if p['ref'] == mod:
                continue
            s = _bands(p, xy, 0, nb)
            if s is not None:
                out.append((f"{m['board']} {p['ref']}", s))
        part = next(p for p in q['parts'] if p['ref'] == mod)
        name = next(os.path.basename(x)[:-5] for x in part['models'] if 'Module' in x)
        from common import repo_dir
        d = json.load(open(f"{repo_dir(c['repo'])}/Models/{name}.json"))
        pcb = f"{repo_dir(c['repo'])}/Hardware/{m['board']}/Rev {m['rev']}/{m['board']}.kicad_pcb"
        seat = _model_offset(pcb, mod, f'{name}.step')[2]
        for colour, label, s in modules._solids(d):
            if 'flat cable' not in label:
                out.append((f'{mod}, the module: {label}', Pos(part['x'], -part['y'], seat) * Rot(0, 0, part['rot']) * s))
        for p in q['parts']:
            if p['ref'] == mod:      # its socket, under the module: the profile's bands up to the module's seat
                s = _bands(dict(p, height=min(p['height'], seat)), xy, 0)
                out.append((f"{m['board']} {mod}'s socket", s))
        top = _top(c['repo'], m['board'], m['rev'], [(h['x'], h['y']) for h in q['holes']], 10)
        if top is not None:
            out.append((f"{m['board']} top", top))
    if near is not None:
        box = near.bounding_box()
        out = [(l, s) for l, s in out if s is not None and _near(s, box)]
    return out


def _vol(a, b):
    v = a & b
    return 0.0 if v is None else sum(s.volume for s in v.solids())


def fit(c):
    """{what: overlap mm³} of the cable's strip and its plugs with everything near; and, for an FFC, its ends in
    their sockets."""
    from build123d import Compound
    k = _kind(c)
    pts, w, mid, info = route(c)
    m = c['model']
    path = _path(pts, m['bend'])
    out = {}
    if c['kind'].startswith('ribbon'):
        strip = _sweep(path, pts, w, c['ways'] * k['pitch'], k['thickness'], False)
        plugs = [(f"the plug in {h['q'].name} {h['part']['ref']}", _plug(h, c['ways']), f"{h['q'].name} {h['part']['ref']}") for h in info]
        near = Compound(children=[strip] + [p for _, p, _ in plugs])
        sc = scene(c, near)
        for label, s in sc:
            v = _vol(strip, s)
            if v > TOUCH:
                out[f'the ribbon and {label}'] = v
            for pl, ps, own in plugs:
                if label.startswith(own) and label.endswith('(its own header)'):
                    continue
                v = _vol(ps, s)
                if v > TOUCH:
                    out[f'{pl} and {label}'] = v
    else:
        body = [s for col, label, s in model(c)]
        near = Compound(children=body)
        for label, s in scene(c, near):
            v = sum(_vol(b, s) for b in body)
            if v > TOUCH:
                out[f'the flat cable and {label}'] = v
        for at in (m['a'], m['b']):
            sk = _socket(c, at, True)
            v = sum(_vol(b, s) for b in body for s in sk['solids'])
            out[f"in its socket: {sk['what']}"] = v
    return out


def _report(repo, do_fit):
    for c in cables(repo):
        ends = ' to '.join(f"{e.get('board')} {e.get('rev', '')} {e.get('ref') or ''}".replace('  ', ' ').strip() for e in c['ends'])
        print(f"{c['id']}: {c['kind']}, {c['ways']} ways, {c.get('count', 1)} of it; {'page build' if c['page'] else 'other build'}; {ends or 'no cable'}")
        if c.get('model'):
            pts, w, mid, info = route(c)
            print(f"  modelled in the {c['model']['frame']}'s frame: {len(pts)} points, {length(c):.1f} mm along its centre line")
            for p in pts:
                print(f"    ({p[0]:8.2f}, {p[1]:8.2f}, {p[2]:6.2f})")
            if c['kind'].startswith('ffc'):
                print(f"  its sockets are {abs(info['cross'][0] - info['cross'][1]):.2f} mm apart across it; it runs between them")
            if do_fit:
                for k, v in fit(c).items():
                    print(f'  {v:9.3f} mm³  {k}')


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) == 3:
        open(args[2], 'wb').write(stpz(cable(args[1])))
        sys.exit(0)
    if not args or len(args) > 2:
        sys.exit(__doc__)
    _report(args[0], '--fit' in args)
