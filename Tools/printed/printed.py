#!/usr/bin/env python3
"""A printed part's STL, from its data file. The one thing this tool does.

  printed.py PART.json OUT.stl        run it with Tools/work/venv, which has build123d

The data file lists the part's shape as steps, in order. Each step adds a piece, cuts one away, or keeps only what's
inside one (do: add, cut or keep). A piece is a plan (a flat shape seen from above) between two heights:

  z        [bottom, top]
  plan     one of
             {"rect": [x0, y0, x1, y1], "r": radius}            r may be four: at (x0,y0), (x1,y0), (x1,y1), (x0,y1)
             {"circle": [x, y], "d": diameter}                  d_top as well, for a cone (a countersink)
             {"hex": [x, y], "flats": size, "point": degrees}   across its flats; one corner points that way
             {"poly": [[x, y], ...]}
             {"union": [plan, ...]}
           any of them with "less": [plan, ...], plans cut out of it,
           and "round": [[x, y, radius], ...], the corners nearest those points rounded, after that
  at       [[x, y], ...]: the piece is made once at each place, its plan drawn round (0, 0)
  chamfer  {"bottom": size, "top": size}: 45 degrees, all round the piece's bottom or top edge
  round_top  the radius its top edge is rounded with
  what     what the step is, for the drawing and the reader

Millimetres. x to the right, y towards the back, z up, as a slicer and every STL here has them.
"""
import json, math, os, struct, sys


def sketch(plan):
    from build123d import Circle, Polygon, Pos, Sketch, fillet
    if 'union' in plan:
        s = Sketch()
        for p in plan['union']:
            s += sketch(p)
        s = s.clean()
    elif 'rect' in plan:
        x0, y0, x1, y1 = plan['rect']
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        s = Polygon(*corners, align=None)
        r = plan.get('r', 0)
        plan = {**plan, 'round': plan.get('round', []) + [[x, y, q] for (x, y), q in zip(corners, r if isinstance(r, list) else [r] * 4) if q]}
    elif 'circle' in plan:
        s = Sketch() + Pos(*plan['circle']) * Circle(plan['d'] / 2)
    elif 'hex' in plan:
        (x, y), R = plan['hex'], plan['flats'] / math.sqrt(3)
        a = [math.radians(plan.get('point', 0) + 60 * i) for i in range(6)]
        s = Polygon(*[(x + R * math.cos(t), y + R * math.sin(t)) for t in a], align=None)
    else:
        s = Polygon(*[tuple(p) for p in plan['poly']], align=None)    # tuples: it misreads lists
    for p in plan.get('less', []):
        s = s - sketch(p)
    for r in dict.fromkeys(r for _, _, r in plan.get('round', [])):    # the corners of one radius together
        vs = []
        for x, y, q in plan['round']:
            if q == r:
                v = min(s.vertices(), key=lambda v: math.hypot(v.X - x, v.Y - y))
                if math.hypot(v.X - x, v.Y - y) > 0.02:
                    raise SystemExit(f'printed.py: no corner at ({x:g}, {y:g}) to round: the nearest is ({v.X:.3f}, {v.Y:.3f})')
                vs.append(v)
        s = fillet(vs, r)
    return s


def piece(step):
    from build123d import Axis, Cone, Align, Pos, Part, chamfer, extrude, fillet
    z0, z1 = step['z']
    plan = step['plan']
    if 'd_top' in plan:
        p = Pos(*plan['circle'], z0) * Cone(plan['d'] / 2, plan['d_top'] / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    else:
        p = extrude(Pos(0, 0, z0) * sketch(plan), amount=z1 - z0, dir=(0, 0, 1))
    ch = step.get('chamfer', {})
    for end, i in (('bottom', 0), ('top', -1)):
        if ch.get(end):
            p = chamfer(p.faces().sort_by(Axis.Z)[i].edges(), ch[end])
    if step.get('round_top'):
        p = fillet(p.faces().sort_by(Axis.Z)[-1].edges(), step['round_top'])
    if 'at' in step:
        one, p = p, Part()
        for x, y in step['at']:
            p += Pos(x, y, 0) * one
    return p


def solid(data):
    """The part, as a build123d solid."""
    part = None
    for step in data['steps']:
        p = piece(step)
        if part is None:
            part = p
        elif step['do'] == 'add':
            part = part + p
        elif step['do'] == 'cut':
            part = part - p
        elif step['do'] == 'keep':
            part = part & p
        else:
            raise SystemExit(f"printed.py: a step's do is add, cut or keep, not {step['do']!r}")
    n = len(part.solids())
    if n != 1:
        raise SystemExit(f"printed.py: {data['name']} comes out as {n} separate pieces, not one")
    return part


def stl(data):
    """The STL's bytes. Its header names the part, and nothing else, so it changes only when the part does."""
    verts, tris = solid(data).tessellate(0.01, 0.1)
    body = bytearray()
    for a, b, c in tris:
        A, B, C = verts[a], verts[b], verts[c]
        n = (B - A).cross(C - A)
        n = n.normalized() if n.length > 0 else n
        body += struct.pack('<12fH', n.X, n.Y, n.Z, A.X, A.Y, A.Z, B.X, B.Y, B.Z, C.X, C.Y, C.Z, 0)
    return f"{data['name']}: made by Tools/forge".encode()[:80].ljust(80, b' ') + struct.pack('<I', len(tris)) + bytes(body)


def make(ctx):
    """forge: the STL, once the owner has approved the part's drawing; until then the part is left as it is."""
    if not ctx.data.get('approved'):
        return {}
    b = stl(ctx.data)
    out = ctx.spec['outputs'][0].format(**ctx.values)
    return {out.replace('Rev *', f'Rev {r}'): b for r in ctx.data.get('revs', [''])}


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    open(sys.argv[2], 'wb').write(stl(json.load(open(sys.argv[1]))))
