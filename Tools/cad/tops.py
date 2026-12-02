#!/usr/bin/env python3
"""The rules that derive a board's top from its PCB, its STEP model, where the assembly file places the board, the
top's spec (in its data file) and the standards. forge derive runs them (topdata.py) and writes what they give to the
top's data file, for review; nothing else does. Needs build123d and shapely: run it with Tools/work/venv.

  tops.py --report REPO BOARD REV    print the openings and why each is there, as JSON
  tops.py --compare REPO BOARD REV OLD.svg   how the derived top differs from another (one drawn in Fusion)
  add --enclosure to either for the top of the board's enclosure: the board's outline grown by enclosure_grow
  on every side, its corner radius grown to match, with the same openings and holes

The top is drawn as the board sits on the plate, seen from above, with its back-left corner at (0, 0). What goes in it:
  - the board's outline, and a Ø3.2 hole at every M3 mounting hole, except one that holds a printed part to the
    board (the ACE's VGA Adapter), where nothing comes up to the top;
  - an opening round every part that reaches into the top's sheet: its 3D body, cut at the height of the sheet
    (standoff to standoff + sheet), lies inside the outline. The opening goes round the part's whole body;
  - an opening round every part a builder needs to reach: pin headers (not right-angle ones, which plug in from the
    side) and JST XH headers, card slots, box headers
    for ribbon cables (bus and GPIO) and DIP switches, by footprint; a Ø3.3 hole over a reset button; and whatever the assembly file names;
  - a crystal gets a slot with round ends, and keys a window round them;
  - a ZIF socket gets a window along its lever's swing, from the centre of its knob on past the socket's end;
  - a round hole the assembly file names is centred on the round feature at the top of the part's 3D model (a
    trimmer's rotor), or on its body if it has none;
  - each opening is the part's 3D body grown by its kind's margin, then grown again to whole 0.5 mm, centred; an
    opening the assembly file gives an outline goes round that instead (a module's board, a box header);
  - acrylic the assembly file keeps (the keyboard's tab) stays, whatever opening it lies in;
  - openings that would leave less than 3 mm of acrylic between them become one: the narrow acrylic is cut away, and
    each keeps its own shape elsewhere;
  - no opening comes within keep_round_holes of a mounting hole: the screw head and standoff need the acrylic;
  - an opening that would leave less than 3 mm of acrylic at the board's edge runs out through it, as a notch;
  - where a notch meets the board's edge, the acrylic's corner is rounded notch_corner (1 mm).
"""
import json, math, os, sys
CAD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CAD)
import assembly  # noqa: E402
from assembly import repo_dir  # noqa: E402
from shapely.geometry import Point, Polygon, box as sbox  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

# A white page behind the part, as a style and not a shape, so a notch (cut out of the black outline) shows white as
# every opening inside the outline does, and LightBurn imports no extra line. See the README's "The generated files".
BACKGROUND = 'background-color:rgb(255,255,255)'

RULES = [  # (text in the footprint's name, kind): the first that matches
    ('Crystal_HC49', 'crystal'),
    ('_Horizontal', None),        # a right-angle header plugs in from the side: nothing reaches it from above (owner)
    ('SW_Cherry_MX', 'keys'),
    ('PinHeader', 'access'),
    ('JST_XH', 'access'),
    ('Card Slot', 'slot'),        # a cartridge's shell goes down through the top, round the connector (owner, 2026-12-02)
    ('Bus Connector', 'tall'),
    ('GPIO Connector', 'tall'),   # box headers for ribbon cables: the cable's plug comes up through the top (owner)
    ('SW_DIP', 'tall'),
]


step_path = assembly.step_path
from bodies import norm, bodies  # noqa: E402


def grow(o, n):
    return n if o is None else [min(o[0], n[0]), min(o[1], n[1]), max(o[2], n[2]), max(o[3], n[3])]


def band(p, z0, z1=1e9):
    """The box of what of a part lies between z0 and z1 above the board, from its profile; None if nothing does."""
    out = None
    for z, b in p['profile']:
        if z + 1 > z0 + 1e-6 and z < z1 - 1e-6:
            out = grow(out, b)
    return out


def match(parts, bs):
    """Give each footprint the boxes of its STEP children: matched by model name, then by overlap."""
    for p in parts:
        p['body'] = None
        p['profile'] = []
        p['height'] = None
        p['top'] = None
        p['_top_z'] = None
    for label, bb, prof, tb in bs:
        best = None
        for p in parts:
            ref = p['courtyard'] or p['pads']
            if not ref or not any(norm(label)[:12] == norm(m)[:12] for m in p['models']):
                continue
            ox = min(bb[2], ref[2]) - max(bb[0], ref[0])
            oy = min(bb[3], ref[3]) - max(bb[1], ref[1])
            score = max(0, ox) * max(0, oy)
            if best is None or score > best[0]:
                best = (score, p)
        if best is None or best[0] <= 0:
            continue
        p = best[1]
        p['body'] = grow(p['body'], bb[:4])
        p['height'] = max(p['height'] or 0, bb[4])
        p['profile'] += prof
        if tb and (p['_top_z'] is None or bb[4] > p['_top_z']):
            p['top'], p['_top_z'] = tb, bb[4]


def round_out(b, step):
    """A box grown to whole multiples of step on each side, keeping its centre."""
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    w = math.ceil(round((b[2] - b[0]) / step, 6)) * step
    h = math.ceil(round((b[3] - b[1]) / step, 6)) * step
    return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]


class Top:
    def __init__(self, a, q, enclosure=False, raw=False):
        # raw: only the board's own openings and holes, before the rules that join them and run them out through the
        # edge, for an enclosure that holds several boards (groups.py), which applies those to them all at once
        self.a, self.q = a, q
        self.enclosure, self.raw = enclosure, raw
        std = a['_std']
        self.std = std
        spec = q.spec.get('top') or {}
        self.spec = spec
        sh = std['sheet']
        z0 = std['standoff']
        self.z0, self.z1 = z0, z0 + sh
        match(q.data['parts'], bodies(step_path(a['_repo'], q.spec), z0, z0 + sh))
        for p in q.data['parts']:
            p['slice'] = band(p, z0, z0 + sh)
        x0, y0 = q.at
        self.W, self.H = q.box[2] - q.box[0], q.box[3] - q.box[1]
        P = lambda x, y: (q.place(x, y)[0] - x0, q.place(x, y)[1] - y0)
        self.P = P

        def tb(b):
            pts = [P(b[0], b[1]), P(b[2], b[3])]
            return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
        self.tb = tb
        self.outline = Polygon([P(x, y) for x, y in q.data['outlines'][0]])
        self.radius = q.data['radius']
        self.mount = [P(h['x'], h['y']) for h in assembly.top_mount(a, q)]
        # a mounting hole the top leaves out, at (x, y) from the board's back-left corner in its PCB file: the GPIO
        # Helper's centre hole, the D-pad's pivot, which the D-pad's opening goes round
        e = q.data['edge_box']
        for s in spec.get('skip_holes', []):
            sx, sy = P(e[0] + s['at'][0], e[1] + s['at'][1])
            near = [m for m in self.mount if math.hypot(m[0] - sx, m[1] - sy) < 0.5]
            if not near:
                raise SystemExit(f'{q.name} Rev {q.rev}: skip_holes names no mounting hole at {s["at"]}')
            self.mount = [m for m in self.mount if m not in near]
        self.openings, self.holes, self.notes = [], [], []
        self.build()

    def kind_of(self, p):
        for k, v in RULES:
            if k in p['fpid']:
                return v
        return None

    def through(self, p):
        """The box an opening goes round for a part that reaches into the top: the part as it is in the top's sheet,
        so a tab or pin at board level doesn't pull the opening off centre; grown only if something of it above the
        sheet (a ZIF socket's lever, standing up) wouldn't pass through the opening."""
        b = self.tb(p['slice'])
        up = band(p, self.z1)
        m = self.std['openings']['tall']['margin']
        if up:
            u = self.tb(up)
            if u[0] < b[0] - m or u[1] < b[1] - m or u[2] > b[2] + m or u[3] > b[3] + m:
                b = grow(b, u)
        return b

    def lever(self, p, lv):
        """A window for a ZIF socket's lever, whose knob swings out past the socket's end: from the centre of what of
        the part stands above lv['above'] mm (its knob), lv['length'] mm along the socket's long side, away from the
        socket (or towards lv['towards']: back, front, left or right, as the board sits on the plate)."""
        k = self.tb(band(p, lv['above']))
        cx, cy = (k[0] + k[2]) / 2, (k[1] + k[3]) / 2
        towards = lv.get('towards')
        if towards is None:
            b = self.tb(p['body'])
            bx, by = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            if b[2] - b[0] > b[3] - b[1]:
                towards = 'right' if bx < cx else 'left'
            else:
                towards = 'front' if by < cy else 'back'
        L = lv['length']
        box = {'back': [k[0], cy - L, k[2], k[3]], 'front': [k[0], k[1], k[2], cy + L],
               'left': [cx - L, k[1], k[2], k[3]], 'right': [k[0], k[1], cx + L, k[3]]}[towards]
        return box

    def outline_box(self, p, size):
        """A box of size [short, long] centred on the part's pads and lying along them, in place of its 3D body: the
        board of a module that plugs into the part's socket, or the box header a revision should have had."""
        c = self.tb(p['pads'])
        cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        w, h = (size[1], size[0]) if c[2] - c[0] > c[3] - c[1] else (size[0], size[1])
        return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]

    def add(self, refs, kind, box, why, **kw):
        o = self.std['openings']
        if kind == 'keys':
            m = o['keys']
            b = [box[0] - m['margin_x'], box[1] - m['margin_y'], box[2] + m['margin_x'], box[3] + m['margin_y']]
            r = m['radius']
        else:
            m = kw.get('margin', o[kind]['margin'])
            b = [box[0] - m, box[1] - m, box[2] + m, box[3] + m]
            r = o[kind].get('radius')
        b = round_out(b, o['round_to'])
        if kind == 'crystal':
            r = min(b[2] - b[0], b[3] - b[1]) / 2
        self.openings.append({'refs': list(refs), 'kind': kind, 'box': b, 'radius': r, 'why': why})

    def build(self):
        q, spec = self.q, self.spec
        # an entry with revs is for those revisions only (Rev 1.0's pin header where its box header should be)
        mine = lambda xs: [x for x in xs if q.rev in x.get('revs', [q.rev])]
        self.spec_openings = mine(spec.get('openings', []))
        named = {}
        for o in self.spec_openings:
            for r in o.get('refs', []):
                named[r] = o
        holes_named = {h['ref']: h for h in spec.get('holes', [])}
        lever = self.std['openings']['lever']
        levers = {o['lever']['ref'] for o in self.spec_openings if 'lever' in o}
        keys = []
        parts = {p['ref']: p for p in q.data['parts']}
        for p in q.data['parts']:
            if p['side'] != 'F' or p['ref'] in named or p['ref'] in holes_named:
                continue
            body = self.tb(p['body']) if p['body'] else None
            kind = self.kind_of(p)
            reaches = p['slice'] is not None and self.outline.intersection(sbox(*self.tb(p['slice']))).area > 0.01
            if kind == 'keys':
                keys.append(p)
            elif kind and body:
                self.add([p['ref']], kind, body, f"{p['fpid'].split(':')[-1]}" + (', reaches into the top' if reaches else ''))
            elif ('SW_PUSH' in p['fpid'] or 'Tact Switch' in p['fpid']) and 'RESET' in p['value'].upper():
                c = self.tb(p['pads'])
                d = self.std['openings']['reset_button']['hole']
                self.holes.append({'refs': [p['ref']], 'x': (c[0] + c[2]) / 2, 'y': (c[1] + c[3]) / 2, 'd': d,
                                   'why': 'the reset button, under the printed Reset Button'})
            elif reaches:
                self.add([p['ref']], 'tall', self.through(p), f"{p['value']}: {p['height']:.1f} mm tall, reaches into the top")
        # every ZIF socket's lever, by rule
        for p in q.data['parts']:
            if p['side'] == 'F' and p['ref'] not in levers and any('ZIF Socket' in m for m in p['models']) and band(p, lever['above']):
                self.add([p['ref'] + ' lever'], lever['kind'], self.lever(p, lever), "the ZIF socket's lever, which swings out "
                         "past the socket's end, with room round it for fingers, pliers or tweezers", margin=lever['margin'])
        # one window per key; the merge rule below joins keys that sit together into one window
        for p in keys:
            self.add([p['ref']], 'keys', self.tb(p['body']), 'the keys')
        e = q.data['edge_box']
        for o in self.spec_openings:
            if 'lever' in o:
                self.add([o['lever']['ref'] + ' lever'], o['kind'], self.lever(parts[o['lever']['ref']], {**lever, **o['lever']}), o.get('why', 'a lever'),
                         margin=o.get('margin', self.std['openings'][o['kind']]['margin']))
                continue
            if 'cross' in o:
                self.add_cross(o)
                continue
            if o.get('body') == 'through':
                self.add(o['refs'], o['kind'], self.through(parts[o['refs'][0]]), o.get('why', o['kind']))
                continue
            if 'block' in o:
                (bx, by), (bw, bh) = o['block']['at'], o['block']['size']
                self.add([o['block'].get('name', 'block')], o['kind'], self.tb([e[0] + bx, e[1] + by, e[0] + bx + bw, e[1] + by + bh]), o.get('why', ''),
                         margin=o.get('margin', self.std['openings'][o['kind']].get('margin', 0)))
                continue
            if 'zone' in o:
                z = next(z for z in q.data['zones'] if z['name'] == o['zone'])
                self.add([o['zone']], o['kind'], self.tb(z['box']), o.get('why', o['zone']), margin=o.get('margin', self.std['openings'][o['kind']]['margin']))
                continue
            if 'outline' in o:
                bs = [self.outline_box(parts[r], o['outline']) for r in o['refs']]
            else:
                bs = [self.tb(parts[r]['body'] or parts[r]['courtyard']) for r in o['refs']]
            self.add(o['refs'], o['kind'], [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)], o.get('why', o['kind']),
                     margin=o.get('margin', self.std['openings'][o['kind']].get('margin', 0)))
        for h in spec.get('holes', []):
            p = parts[h['ref']]
            if 'pads' in h:
                # a hole over each of the part's drilled pads of that size: a module's own mounting holes
                for x, y, d in p.get('drills', []):
                    if abs(d - h['pads']) < 0.01:
                        hx, hy = self.P(x, y)
                        self.holes.append({'refs': [h['ref']], 'x': hx, 'y': hy, 'd': h.get('d', d), 'why': h.get('why', '')})
                continue
            c = self.tb(p['top'] or p['body'] or p['pads'])
            self.holes.append({'refs': [h['ref']], 'x': (c[0] + c[2]) / 2, 'y': (c[1] + c[3]) / 2, 'd': h['d'], 'why': h.get('why', '')})
        self.follow_placed()
        if self.raw:
            if spec.get('keep'):
                raise SystemExit(f'{q.name} Rev {q.rev}: a top that keeps acrylic in its keyboard window has no enclosure for several boards yet')
            return
        self.clear_holes()
        self.merge()
        self.keep()
        if self.enclosure:
            # an enclosure's top: the edge rules work on its own outline, the board's grown on every side, so an
            # opening at the board's edge runs on out through the enclosure's rim
            self.outline = self.outline.buffer(self.std['top']['enclosure_grow'], quad_segs=64)
        self.to_edge()

    def follow_placed(self):
        """A revision not placed here (a Rev 1.0 beside a placed 1.1) puts each hole over a part where the placed
        revision has it, when the part moved less than 1 mm between them, as assembly.top_mount does for the mounting
        holes: so both revisions' tops have the same holes. The DEV Board 1.0's buttons sit up to 0.23 mm off Rev 1.1's
        lined-up row (owner, 2026-11-30), and the printed Reset Button's flange still presses a switch that far off."""
        q, placed = self.q, assembly.placed_rev(self.a, self.q)
        if placed is None:
            return
        own = {p['ref']: p for p in q.data['parts']}
        theirs = {p['ref']: p for p in placed.data['parts']}
        mid = lambda r, b: r.place((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        for h in self.holes:
            p0, p1 = own.get(h['refs'][0]), theirs.get(h['refs'][0])
            if not (p0 and p1 and p0['pads'] and p1['pads']):
                continue
            (x0, y0), (x1, y1) = mid(q, p0['pads']), mid(placed, p1['pads'])
            if 0 < math.hypot(x1 - x0, y1 - y0) < 1.0:
                h['x'] += x1 - x0
                h['y'] += y1 - y0

    def to_edge(self):
        """An opening that would leave less than merge_below of acrylic between it and the board's edge runs out through
        the edge instead, as a notch: the strip would be too thin to keep. It runs out at its full width, unless that
        would cut into a mounting hole's keep-out, which then keeps its strip."""
        gap = self.std['openings'].get('edge_below', self.std['openings']['merge_below'])
        keep = self.std['top']['keep_round_holes']
        keepout = unary_union([Point(x, y).buffer(keep, quad_segs=32) for x, y in self.mount])
        ob = self.outline.bounds
        far = 5.0
        for o in self.openings:
            s = self.shape(o)
            # each member of a merged opening is measured on its own, so one near an edge runs out through it
            # even when another member already reaches past that edge
            for side, src in [(side, m) for m in (o.get('members') or [None]) for side in range(4)]:
                src = s if src is None else src
                b = src.bounds
                left = side < 2   # sides 0, 1: x0, y0 (towards the back-left); 2, 3: x1, y1
                axis = side % 2
                strip = (b[side] - ob[side]) if left else (ob[side] - b[side])
                if not 0 < strip < gap:
                    continue
                # the opening's full width along that edge: what of it lies within 2 mm of its own side, past any
                # rounded corner it has
                d = 2.0
                if axis == 1:
                    cut = sbox(-1e3, b[1], 1e3, b[1] + d) if left else sbox(-1e3, b[3] - d, 1e3, b[3])
                else:
                    cut = sbox(b[0], -1e3, b[0] + d, 1e3) if left else sbox(b[2] - d, -1e3, b[2], 1e3)
                w = src.intersection(cut).bounds
                if axis == 1:
                    sweep = sbox(w[0], ob[1] - far, w[2], b[1] + d) if left else sbox(w[0], b[3] - d, w[2], ob[3] + far)
                else:
                    sweep = sbox(ob[0] - far, w[1], b[0] + d, w[3]) if left else sbox(b[2] - d, w[1], ob[2] + far, w[3])
                if sweep.intersects(keepout):
                    self.notes.append(f"{'+'.join(o['refs'][:3])}: {strip:.2f} mm of acrylic left at the board's edge, "
                                      f"kept, because a notch would cut into a mounting hole's keep-out")
                    continue
                others = [self.shape(x) for x in self.openings if x is not o]
                left_over = self.outline.difference(unary_union(others + [s, sweep]))
                pieces = list(left_over.geoms) if left_over.geom_type == 'MultiPolygon' else [left_over]
                if sum(1 for p in pieces if any(p.contains(Point(x, y)) for x, y in self.mount)) > 1:
                    self.notes.append(f"{'+'.join(o['refs'][:3])}: {strip:.2f} mm of acrylic left at the board's edge, "
                                      f"kept, because it holds the top together")
                    continue
                s = unary_union([s, sweep])
                self.notes.append(f"{'+'.join(o['refs'][:3])}: would have left {strip:.2f} mm of acrylic at the board's "
                                  f"edge, less than {gap:g} mm, so it runs out through the edge")
            if not s.equals(self.shape(o)):
                o['poly'] = s
                o['box'] = list(s.bounds)

    def clear_holes(self):
        """An opening that comes within keep_round_holes of a mounting hole has that side pulled straight back, when
        that costs less than a quarter of the opening; otherwise geometry() cuts a round bite out of it."""
        R = self.std['top']['keep_round_holes']
        for o in self.openings:
            for x, y in self.mount:
                if not self.shape(o).intersects(Point(x, y).buffer(R, quad_segs=32)):
                    continue
                b = o['box']
                options = []
                if y - R > b[1]:
                    options.append([b[0], b[1], b[2], min(b[3], y - R)])
                if y + R < b[3]:
                    options.append([b[0], max(b[1], y + R), b[2], b[3]])
                if x - R > b[0]:
                    options.append([b[0], b[1], min(b[2], x - R), b[3]])
                if x + R < b[2]:
                    options.append([max(b[0], x + R), b[1], b[2], b[3]])
                area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
                best = max(options, key=area, default=None)
                if best and area(best) >= 0.75 * area(b):
                    o['box'] = best
                    self.notes.append(f"{'+'.join(o['refs'][:3])}: one side pulled back {area(b) and round(max(abs(p - q) for p, q in zip(b, best)), 2)} mm to keep {R} mm round a mounting hole")

    def add_cross(self, o):
        """A cross of two slots with round ends, for a printed D-pad: 'span' end to end, each arm 'arm' wide, centred at
        'at' from the board's back-left corner in its PCB file, its inside corners rounded 'inner_radius'."""
        c = o['cross']
        e = self.q.data['edge_box']
        cx, cy = self.P(e[0] + c['at'][0], e[1] + c['at'][1])
        a, s, r = c['arm'] / 2, c['span'] / 2, c.get('inner_radius', 0)
        g = unary_union([sbox(cx - s + a, cy, cx + s - a, cy).buffer(a, quad_segs=32),
                         sbox(cx, cy - s + a, cx, cy + s - a).buffer(a, quad_segs=32)])
        if r:
            g = g.buffer(r, quad_segs=32).buffer(-r, quad_segs=32)
        self.openings.append({'refs': [c.get('name', 'cross')], 'kind': o['kind'], 'box': list(g.bounds), 'radius': None,
                              'why': o.get('why', ''), 'poly': g})

    def keep(self):
        """Acrylic the assembly file keeps, each a block from the board's back-left corner in its PCB file, is taken
        back out of the keyboard's window (the ACE keyboard's strip and tab, which fill the gaps beside the keys).
        Every corner is rounded as the window's own are, as on Fusion's tops (owner, 2026-12-01): each block's own
        corners, and the window's corners where a block meets the acrylic round the window. Each block is rounded
        into that acrylic on its own, so two blocks that nearly meet (the strip's foot and the tab's corner, 0.45 mm
        apart) keep the window running between them. An opening merged with the keys keeps its own shape."""
        ks = self.spec.get('keep', [])
        if not ks:
            return
        e = self.q.data['edge_box']
        r = self.std['openings']['keys']['radius']
        blocks = [sbox(*self.tb([e[0] + k['at'][0], e[1] + k['at'][1], e[0] + k['at'][0] + k['size'][0],
                                 e[1] + k['at'][1] + k['size'][1]])) for k in ks]
        rounded = [b.buffer(-r, join_style='mitre').buffer(r, quad_segs=32) for b in blocks]
        for o in self.openings:
            s = self.shape(o)
            kinds = o.get('member_kinds') or [o['kind']]
            if 'keys' not in kinds or not any(s.intersects(b) for b in blocks):
                continue
            # the acrylic round the window, in a frame wide enough to hold every block
            x0, y0, x1, y1 = unary_union([s] + blocks).bounds
            frame = sbox(x0 - 4 * r, y0 - 4 * r, x1 + 4 * r, y1 + 4 * r).difference(s)
            cut = unary_union(rounded)
            for b in rounded:   # each block's joints with the frame, rounded: a closing of the frame and that block alone
                joined = frame.union(b)
                cut = unary_union([cut, joined.buffer(r, quad_segs=32).buffer(-r, quad_segs=32).difference(joined)])
            s = s.difference(cut)
            others = [m for m, k in zip(o.get('members') or [], kinds) if k != 'keys']
            if others:
                s = unary_union([s] + others)
            o['poly'] = s
            o['box'] = list(s.bounds)
            self.notes.append(f"{'+'.join(o['refs'][:3])}: keeps acrylic for {', '.join(k.get('name', 'a block') for k in ks)}")

    def shape(self, o):
        if o.get('poly') is not None:
            return o['poly']
        b, r = o['box'], o['radius'] or 0
        return sbox(b[0] + r, b[1] + r, b[2] - r, b[3] - r).buffer(r, quad_segs=32) if r else sbox(*b)

    def merge(self):
        """Openings that would leave less than merge_below of acrylic between them become one: the acrylic narrower
        than that is cut away, and each opening keeps its own shape everywhere else."""
        gap = self.std['openings']['merge_below']
        shapes = [(o, self.shape(o)) for o in self.openings]
        # less than gap: a web of exactly gap stays
        h = (gap - 0.01) / 2
        closed = unary_union([s for _, s in shapes]).buffer(h, quad_segs=32).buffer(-h, quad_segs=32)
        groups = list(closed.geoms) if closed.geom_type == 'MultiPolygon' else [closed]
        out = []
        for g in groups:
            members = [o for o, s in shapes if s.intersects(g)]
            if not members:
                continue   # no openings at all: the union is empty
            if len(members) == 1 and (members[0].get('poly') is not None or self.shape(members[0]).symmetric_difference(g).area < 0.05):
                out.append(members[0])
                continue
            kinds = {o['kind'] for o in members}
            if kinds == {'keys'}:
                # keys that sit together: one window, a rectangle round them all, as the ACE's keyboard has
                box = round_out([min(o['box'][0] for o in members), min(o['box'][1] for o in members),
                                 max(o['box'][2] for o in members), max(o['box'][3] for o in members)], self.std['openings']['round_to'])
                out.append({'refs': [r for o in members for r in o['refs']], 'kind': 'keys', 'box': box,
                            'radius': self.std['openings']['keys']['radius'], 'why': 'the keys'})
                continue
            whys = []
            for o in members:
                if o['why'] not in whys:
                    whys.append(o['why'])
            if 'keys' in kinds:
                # keys merged with something else (the ACE's keyboard header): the keys' one window, with the rest
                ks = [o for o in members if o['kind'] == 'keys']
                kb = round_out([min(o['box'][0] for o in ks), min(o['box'][1] for o in ks),
                                max(o['box'][2] for o in ks), max(o['box'][3] for o in ks)], self.std['openings']['round_to'])
                kr = self.std['openings']['keys']['radius']
                g = unary_union([sbox(kb[0] + kr, kb[1] + kr, kb[2] - kr, kb[3] - kr).buffer(kr, quad_segs=32)] +
                                [self.shape(o) for o in members if o['kind'] != 'keys']).buffer(h, quad_segs=32).buffer(-h, quad_segs=32)
            # an opening keeps no island of acrylic inside it: it would fall out
            g = Polygon(g.exterior) if g.geom_type == 'Polygon' else g
            out.append({'refs': [r for o in members for r in o['refs']], 'kind': kinds.pop() if len(kinds) == 1 else 'merged',
                        'box': list(g.bounds), 'radius': None, 'why': '; '.join(whys), 'poly': g,
                        'members': [self.shape(o) for o in members], 'member_kinds': [o['kind'] for o in members]})
        self.openings = out

    def geometry(self):
        """(material polygon, [opening polygons], [(x, y, d)] round holes), after the keep-out round mounting holes."""
        keep = self.std['top']['keep_round_holes']
        keepout = unary_union([Point(x, y).buffer(keep, quad_segs=32) for x, y in self.mount])
        ops = []
        for o in self.openings:
            s = self.shape(o).simplify(0.01)
            if s.intersects(keepout):
                self.notes.append(f"{'+'.join(o['refs'][:3])}{'…' if len(o['refs']) > 3 else ''}: opening kept {keep} mm clear of a mounting hole")
                s = s.difference(keepout)
            o['poly'] = s
            if not self.outline.buffer(-0.01).contains(s):
                self.notes.append(f"{'+'.join(o['refs'][:3])}: opening reaches the board's edge, a notch in the outline")
            ops.append(s)
        holes = [(x, y, self.std['top']['hole']) for x, y in self.mount] + [(h['x'], h['y'], h['d']) for h in self.holes]
        return self.outline, ops, holes

    def svg(self):
        outline, ops, holes = self.geometry()
        W, H, r = self.W, self.H, self.radius
        if self.enclosure:
            # an enclosure's top: the board's outline grown on every side, its corners rounded to match, with the
            # board's own openings and holes, moved in by the growth
            from shapely.affinity import translate
            g = self.std['top']['enclosure_grow']
            outline = translate(outline, g, g)
            ops = [translate(s, g, g) for s in ops]
            holes = [(x + g, y + g, d) for x, y, d in holes]
            W, H, r = W + 2 * g, H + 2 * g, r + g
        f = lambda v: f'{round(v, 3):g}'
        out = ['<?xml version="1.0" encoding="utf-8"?>',
               (f'<!-- {self.q.name} Rev {self.q.rev}: its enclosure\'s top, seen from above, as the board sits in it. {self.std["sheet"]:g} mm {self.std["material"]}. -->'
                if self.enclosure else
                f'<!-- {self.q.name} Rev {self.q.rev}: its top, as the board sits on the plate, seen from above. {self.std["sheet"]:g} mm {self.std["material"]}. -->'),
               f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(W)}mm" height="{f(H)}mm" viewBox="0 0 {f(W)} {f(H)}" version="1.1" style="{BACKGROUND}">']
        rr = sbox(r, r, W - r, H - r).buffer(r, quad_segs=64)
        notched = [s for s in ops if not outline.buffer(-0.01).contains(s)]
        if abs(rr.symmetric_difference(outline).area) < 1.0 and not notched:
            d = (f'M{f(r)},0 L{f(W - r)},0 A{f(r)},{f(r)} 0 0,1 {f(W)},{f(r)} L{f(W)},{f(H - r)} A{f(r)},{f(r)} 0 0,1 {f(W - r)},{f(H)} '
                 f'L{f(r)},{f(H)} A{f(r)},{f(r)} 0 0,1 0,{f(H - r)} L0,{f(r)} A{f(r)},{f(r)} 0 0,1 {f(r)},0z')
        else:
            shape = outline.difference(unary_union(notched)) if notched else outline
            shape = self.notch_corners(shape, outline, notched)
            g = self.std['top']['enclosure_grow'] if self.enclosure else 0
            shape = self.held(shape, [(x + g, y + g) for x, y in self.mount])
            d = 'M' + ' L'.join(f'{f(x)},{f(y)}' for x, y in list(shape.exterior.coords)[:-1]) + 'z'
        out.append(f'<path d="{d}" fill="rgb(0,0,0)" stroke-linecap="round" stroke-linejoin="round" />')
        white = 'fill="rgb(255,255,255)" stroke="rgb(0,0,0)" stroke-width="0.01" stroke-linecap="round" stroke-linejoin="round"'
        for o, s in zip(self.openings, ops):
            if s in notched:
                continue
            b, rad = o['box'], o['radius'] or 0
            if not self.enclosure and s.equals(self.shape(o)) and rad:
                x0, y0, x1, y1 = b
                d = (f'M{f(x0 + rad)},{f(y0)} L{f(x1 - rad)},{f(y0)} A{f(rad)},{f(rad)} 0 0,1 {f(x1)},{f(y0 + rad)} L{f(x1)},{f(y1 - rad)} '
                     f'A{f(rad)},{f(rad)} 0 0,1 {f(x1 - rad)},{f(y1)} L{f(x0 + rad)},{f(y1)} A{f(rad)},{f(rad)} 0 0,1 {f(x0)},{f(y1 - rad)} '
                     f'L{f(x0)},{f(y0 + rad)} A{f(rad)},{f(rad)} 0 0,1 {f(x0 + rad)},{f(y0)}z')
                out.append(f'<path d="{d}" {white} />')
            else:
                # one path for each piece, in the Shaper style: an opening the kept acrylic splits (the keyboard's
                # right-hand column) is two cut-outs
                polys = list(s.geoms) if s.geom_type == 'MultiPolygon' else [s]
                for p in polys:
                    rings = [p.exterior] + list(p.interiors)
                    d = ' '.join('M' + ' L'.join(f'{f(x)},{f(y)}' for x, y in list(r.coords)[:-1]) + 'z' for r in rings)
                    out.append(f'<path d="{d}" {white} />')
        for x, y, dd in holes:
            rr_ = dd / 2
            out.append(f'<path d="M{f(x - rr_)},{f(y)} a{f(rr_)},{f(rr_)} 0 1,1 {f(2 * rr_)},0 a{f(rr_)},{f(rr_)} 0 1,1 {f(-2 * rr_)},0z" {white} />')
        out.append('</svg>')
        return '\n'.join(out) + '\n'

    def notch_corners(self, shape, outline, notched):
        """Where a notch meets the board's edge, the acrylic's corner is rounded to notch_corner, as Fusion's tops have
        it, instead of the sharp point an opening's own rounded corner leaves at the edge. Only those corners change:
        the corners are found by rounding every convex corner of the acrylic, and only the small pieces that lie where a
        notch crosses the outline are taken off."""
        if not notched:
            return shape
        R = self.std['openings']['notch_corner']
        crossings = outline.exterior.intersection(unary_union([s.boundary for s in notched]))
        if crossings.is_empty:
            return shape
        near = crossings.buffer(2.5 * R, quad_segs=16)
        rounded = shape.buffer(-R, quad_segs=32).buffer(R, quad_segs=32)
        rest = shape.difference(rounded)
        pieces = list(rest.geoms) if hasattr(rest, 'geoms') else [rest]
        off = [p for p in pieces if not p.is_empty and p.intersects(near) and p.area < 2 * R * R]
        if not off:
            return shape
        # taking a piece off leaves a spike of no width along the edge it shared, from the rounded corner back to the
        # sharp one: a path that doubles back on itself, which crosses itself once the SVG rounds it.
        # Shrinking and growing by 0.001 mm, with mitred corners, drops the spike and leaves every real corner.
        e = 0.001
        return shape.difference(unary_union(off)).buffer(-e, join_style=2, mitre_limit=10).buffer(e, join_style=2, mitre_limit=10).simplify(0.001)

    def held(self, shape, mount):
        """A piece of the top that holds no mounting hole would fall out, so it is dropped: the opening round it takes it
        in. Two pieces each with holes would be two tops, which nothing here draws yet."""
        if shape.geom_type != 'MultiPolygon':
            return shape
        kept = [p for p in shape.geoms if any(p.contains(Point(x, y)) for x, y in mount)]
        for p in shape.geoms:
            if p not in kept:
                b = p.bounds
                self.notes.append(f'a piece of acrylic, {b[2] - b[0]:.1f} × {b[3] - b[1]:.1f} mm at ({b[0]:.1f}, {b[1]:.1f}), '
                                  f'would hold no mounting hole and fall out: dropped into the opening round it')
        if len(kept) != 1:
            raise SystemExit(f'{self.q.name} Rev {self.q.rev}: the openings cut its top into {len(kept)} pieces that each hold mounting holes')
        return kept[0]

    def report(self):
        self.svg()
        g = self.std['top']['enclosure_grow'] if self.enclosure else 0
        return {'board': f'{self.q.name} Rev {self.q.rev}' + (' enclosure' if g else ''), 'size': [round(self.W + 2 * g, 3), round(self.H + 2 * g, 3)],
                'openings': [{k: (v if k != 'box' else [round(x + g, 3) for x in v]) for k, v in o.items() if k not in ('poly', 'members')} for o in self.openings],
                'holes': [{'at': [round(h['x'] + g, 3), round(h['y'] + g, 3)], 'd': h['d'], 'refs': h['refs'], 'why': h['why']} for h in self.holes],
                'mount': [[round(x + g, 3), round(y + g, 3)] for x, y in self.mount], 'notes': self.notes}


def compare(t, path):
    """How the generated top differs from another top's SVG (today's, from Fusion): that file is turned and shifted to
    lie on the generated one by the mounting holes first. Returns lines of text."""
    import fusion
    old = fusion.read(path)
    rep = t.report()
    mount = rep['mount']
    best = None
    for rot in (0, 90, 180, 270):
        a_ = math.radians(rot)
        R = lambda x, y: (x * math.cos(a_) - y * math.sin(a_), x * math.sin(a_) + y * math.cos(a_))
        M = [R(h.x, h.y) for h in old.holes if 2.9 <= h.d <= 3.6]
        for mx, my in M[:1] if M else []:
            for gx, gy in mount:
                dx, dy = gx - mx, gy - my
                n = sum(any(math.hypot(x + dx - u, y + dy - v) < 0.6 for u, v in mount) for x, y in M)
                # holes in a rectangle fit several ways round: take the one where the openings overlap most
                ov = 0
                for c in old.cutouts:
                    pts = [R(c.box[0], c.box[1]), R(c.box[2], c.box[3])]
                    b = [min(p[0] for p in pts) + dx, min(p[1] for p in pts) + dy, max(p[0] for p in pts) + dx, max(p[1] for p in pts) + dy]
                    for o in rep['openings']:
                        g = o['box']
                        ov += max(0, min(g[2], b[2]) - max(g[0], b[0])) * max(0, min(g[3], b[3]) - max(g[1], b[1]))
                for h in old.holes:
                    if h.d > 3.6 or h.d < 2.9:
                        x, y = R(h.x, h.y)
                        ov -= min((math.hypot(x + dx - g['at'][0], y + dy - g['at'][1]) for g in rep['holes']), default=0)
                if best is None or (n, ov) > best[0]:
                    best = ((n, ov), rot, dx, dy)
    (n, _), rot, dx, dy = best
    a_ = math.radians(rot)
    T = lambda x, y: (x * math.cos(a_) - y * math.sin(a_) + dx, x * math.sin(a_) + y * math.cos(a_) + dy)

    def tbox(b):
        pts = [T(b[0], b[1]), T(b[2], b[3])]
        return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
    lines = [f"today's top lies on the generated one turned {rot}°, {n} of {len(mount)} mounting holes matched"]
    ob = tbox(old.outline.box)
    gb = [0, 0] + rep['size']
    d = [round(g - o, 2) for g, o in zip(gb, ob)]
    if max(abs(x) for x in d) > 0.05:
        lines.append(f'outline: today {ob[2] - ob[0]:.2f} × {ob[3] - ob[1]:.2f}, generated {rep["size"][0]:g} × {rep["size"][1]:g}; edges move {d} (left, back, right, front)')
    olds = [tbox(c.box) for c in old.cutouts]
    used = set()
    for o in rep['openings']:
        g = o['box']
        ov = [(max(0, min(g[2], b[2]) - max(g[0], b[0])) * max(0, min(g[3], b[3]) - max(g[1], b[1])), i) for i, b in enumerate(olds)]
        ov = [x for x in ov if x[0] > 0]
        name = '+'.join(o['refs'][:4]) + ('…' if len(o['refs']) > 4 else '')
        if not ov:
            lines.append(f"new opening: {name} ({o['why']}), {g[2] - g[0]:g} × {g[3] - g[1]:g}")
            continue
        i = max(ov)[1]
        used.add(i)
        b = olds[i]
        mv = [round(g[0] - b[0], 2), round(g[1] - b[1], 2), round(g[2] - b[2], 2), round(g[3] - b[3], 2)]
        if max(abs(x) for x in mv) > 0.05:
            lines.append(f"{name}: today {b[2] - b[0]:.2f} × {b[3] - b[1]:.2f}, generated {g[2] - g[0]:g} × {g[3] - g[1]:g}; edges move {mv}")
        else:
            lines.append(f"{name}: the same within 0.05 mm")
    for i, b in enumerate(olds):
        if i not in used:
            lines.append(f"today's opening at ({b[0]:.1f}, {b[1]:.1f}), {b[2] - b[0]:.2f} × {b[3] - b[1]:.2f}, isn't in the generated top")
    gh = [(m[0], m[1], t.std['top']['hole'], 'mounting') for m in mount] + [(h['at'][0], h['at'][1], h['d'], '+'.join(h['refs'])) for h in rep['holes']]
    for h in old.holes:
        x, y = T(h.x, h.y)
        m = min(gh, key=lambda g: math.hypot(g[0] - x, g[1] - y))
        dist = math.hypot(m[0] - x, m[1] - y)
        if dist > 0.05 or abs(m[2] - h.d) > 0.01:
            lines.append(f"hole {m[3]}: today Ø{h.d:g} at ({x:.2f}, {y:.2f}), generated Ø{m[2]:g} at ({m[0]:.2f}, {m[1]:.2f}), {dist:.2f} mm apart")
    return lines + [f'note: {x}' for x in rep['notes']]


if __name__ == '__main__':
    import topdata
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    if len(args) < 3 or not ({'--report', '--compare'} & set(sys.argv)):
        sys.exit(__doc__)
    repo, board, rev = args[:3]
    enc = '--enclosure' in sys.argv
    a = assembly.for_board(repo, board)
    data = (f"{repo_dir(repo)}/CAD/Enclosures/{board}/Rev {rev}/Top.json" if enc else
            f"{repo_dir(repo)}/CAD/Tops/{board}/Rev {rev}/{board} Top.json")
    spec = json.load(open(data)).get('spec', {}) if os.path.exists(data) else {}
    t = Top(a, topdata.placed(a, board, rev, spec), enclosure=enc)
    if '--report' in sys.argv:
        print(json.dumps(t.report(), indent=1))
    else:
        print('\n'.join(compare(t, args[3])))
