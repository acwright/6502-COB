"""The base plate, from its data file: its outline, its holes, and what uses each hole in each build.

  holes(a)        [Hole]: every plate hole, numbered in reading order (back to front, then left to right)
  positions(a)    [Hole]: the listed board holes with no plate hole under them (S1, S2), numbered after the plate's
  svg(a)          the cut file's text: drawn as the computer is used, seen from above, in millimetres
  flat(a)         its shape, for its STL (flat.py)

A Hole has x, y, d (None for a listed position), its number or name, and uses: {build name: [(what, kind)]}, where
kind is 'screwed' (a board screws to the plate here), 'resting' (a standoff stands on the plate, no plate hole),
'on_part' (the board screws to a printed part), 'holds_part' (a printed part bolts to the board, with nothing to the
plate or the top), 'part' (a printed part screws to the plate), 'support' (a standoff on the plate that a board rests
on, with no hole in the board) or 'spare' (a hole nothing goes in). A board that
goes together its own way (the ACE SD Adapter, two boards stacked) has its stack in Hole.stacks, by the same what, and
so does a board's corner hole under a Corner's foot (standards.json's under_corner, at the plate's corner_board_hole).
"""
import math
from assembly import TOL, plate_size, corner_holes
from flat import Flat, path


class Hole:
    def __init__(self, x, y, d):
        # to 0.01 mm: a board's edge can sit a few micrometres off its holes (the COB Backplane Helper's does), and
        # that shouldn't reach the plate
        self.x, self.y, self.d = round(x, 2), round(y, 2), d
        self.name = ''
        self.uses = {}
        self.stacks = {}
        self.added = None

    def use(self, build, what, kind, stack=None):
        self.uses.setdefault(build, []).append((what, kind))
        if stack:
            self.stacks[what] = stack


def _find(hs, x, y):
    return next((h for h in hs if math.hypot(h.x - x, h.y - y) < TOL), None)


def holes(a):
    """Every plate hole: one under each screwed board hole, and each printed part's holes."""
    return layout(a)[0]


def positions(a):
    """The listed positions, with what uses each in each build."""
    return layout(a)[1]


def layout(a):
    """(plate holes, listed positions), worked out once for each loaded plate."""
    if '_layout' not in a:
        a['_layout'] = _layout(a)
    return a['_layout']


def _layout(a):
    d = a['plate']['hole']
    W, H = plate_size(a)
    out = []
    pos = []
    for name, spec in a.get('positions', {}).items():
        p = Hole(spec['at'][0], spec['at'][1], None)
        p.name = name
        p.spec = spec
        pos.append(p)
    for build in a['builds']:
        for q in build['_placed']:
            for ref, x, y, _ in q.holes():
                p = _find(pos, x, y)
                if p:
                    kind = p.spec['builds'][build['name']]
                    part = next((pp for pp in a.get('printed_parts', []) if pp['name'] == p.spec.get('part')), {})
                    p.use(build['name'], q.what(ref), kind, part.get('stack'))    # a part's own screws, if it lists them
                    continue
                h = _find(out, x, y)
                if h is None:
                    h = Hole(x, y, d)
                    out.append(h)
                h.use(build['name'], q.what(ref), 'screwed', q.spec.get('stack'))
    for part in a.get('printed_parts', []):
        pts = corner_holes(a, W, H) if part['holes'] == 'corners' else part['holes']
        for x, y in pts:
            h = _find(out, x, y)
            if h is None:
                h = Hole(x, y, part.get('hole', d))
                out.append(h)
            for b in part['builds']:
                h.use(b, part['name'] + (' (optional)' if part.get('optional') else ''), 'spare' if part.get('spare') else 'part')
    # a board's corner hole under a Corner, on its foot: a countersunk screw up through the Corner's floor, under the foot
    c = a['plate']['corner_board_hole']
    for part in a.get('printed_parts', []):
        if part['holes'] != 'corners':
            continue
        for x, y in [(c, c), (W - c, c), (c, H - c), (W - c, H - c)]:
            h = _find(out, x, y)
            for build, uses in (h.uses.items() if h else []):
                for what, kind in uses:
                    if kind == 'screwed' and what not in h.stacks:
                        h.stacks[what] = {**a['_std']['stacks']['under_corner'], 'above': a['_std']['stacks']['above']}
    for s in a.get('supports', []):
        h = _find(out, *s['at'])
        if h is None:
            h = Hole(*s['at'], d)
            out.append(h)
        for b in s['builds']:
            h.use(b, s['what'], 'support')
    for x, y in a.get('same_holes_as', {}).get('its_own', []):    # the other plate's holes that no build here uses
        if _find(out, x, y) or _find(pos, x, y):
            raise SystemExit(f"{a['_plate']}: same_holes_as lists a hole at ({x:g}, {y:g}) that this plate already has")
        out.append(Hole(x, y, d))
    for add in a['plate'].get('added', []):
        h = _find(out, *add['at'])
        if h:
            h.added = add['note']
    out.sort(key=lambda h: (h.y, h.x))
    for i, h in enumerate(out):
        h.name = str(i + 1)
    return out, pos


def layers(a):
    """The plate's layers in words: "white, black and white, from the bottom"."""
    c = a['plate']['colours']
    return (', '.join(c[:-1]) + ' and ' + c[-1] if len(c) > 1 else c[0]) + ', from the bottom'


def _f(v):
    return f'{round(v, 4):g}'


def outline_d(a):
    W, H = plate_size(a)
    r = a['plate']['radius']
    return (f'M{_f(r)},0 L{_f(W - r)},0 A{_f(r)},{_f(r)} 0 0,1 {_f(W)},{_f(r)} L{_f(W)},{_f(H - r)} '
            f'A{_f(r)},{_f(r)} 0 0,1 {_f(W - r)},{_f(H)} L{_f(r)},{_f(H)} A{_f(r)},{_f(r)} 0 0,1 0,{_f(H - r)} '
            f'L0,{_f(r)} A{_f(r)},{_f(r)} 0 0,1 {_f(r)},0z')


def flat(a):
    """One layer of the plate."""
    W, H = plate_size(a)
    return Flat(W, H, path(outline_d(a)), [], [(h.x, h.y, h.d) for h in holes(a)], a['_std']['sheet'])


def svg(a):
    """The cut file: the outline black, the holes white, as LightBurn takes it; in millimetres, drawn as the computer is used and seen from above."""
    W, H = plate_size(a)
    out = [f'<?xml version="1.0" encoding="utf-8"?>',
           f'<!-- Made by Tools/forge from {a["_data"]} and its boards\' measured data, CAD/Boards. Edit that, not this file. -->',
           f'<!-- The plate as the computer is used, seen from above: front edge at the bottom. One 3 mm layer; cut {a["plate"]["layers"]}. -->',
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{_f(W)}mm" height="{_f(H)}mm" viewBox="0 0 {_f(W)} {_f(H)}" version="1.1" style="background-color:rgb(255,255,255)">',
           f'<path d="{outline_d(a)}" fill="rgb(0,0,0)" stroke-linecap="round" stroke-linejoin="round" />']
    for h in holes(a):
        rr = h.d / 2
        out.append(f'<path d="M{_f(h.x - rr)},{_f(h.y)} a{_f(rr)},{_f(rr)} 0 1,1 {_f(2 * rr)},0 a{_f(rr)},{_f(rr)} 0 1,1 {_f(-2 * rr)},0z" '
                   f'fill="rgb(255,255,255)" stroke="rgb(0,0,0)" stroke-width="0.01" stroke-linecap="round" stroke-linejoin="round" />')
    out.append('</svg>')
    return '\n'.join(out) + '\n'

