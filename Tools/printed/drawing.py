#!/usr/bin/env python3
"""A printed part's dimensioned drawing, as SVG, from its data file. The one thing this tool does.

  drawing.py PART.json OUT.svg        run it with Tools/work/venv, which has build123d

The part from above and from below, two sections, and every step of the data file as a numbered row. The views are
projected and cut from the solid printed.py makes, so the drawing shows what is printed. The ordinates are the edges and
centers the steps name. The data file's "sections" says where the two sections go, {"y": .., "x": ..}; without it they go through
the first hole.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import printed  # noqa: E402

INK, DIM, GRAY, FAINT, FILL = '#16202c', '#1f5fbf', '#7b8794', '#c9d1da', '#dfe5ec'
G = lambda v: f'{round(v, 3) + 0.0:g}'
esc = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;')


def wrap(s, width):
    lines, ln = [], ''
    for w in s.split():
        if ln and len(ln) + len(w) + 1 > width:
            lines.append(ln)
            ln = w
        else:
            ln = (ln + ' ' + w).strip()
    return lines + ([ln] if ln else [])


def spread(vals, sep):
    """Label places for sorted ordinates: each at its own value, crowded ones pushed apart round their middle."""
    out = list(vals)
    for _ in range(200):
        moved = False
        for i in range(1, len(out)):
            gap = out[i] - out[i - 1]
            if gap < sep - 1e-6:
                d = (sep - gap) / 2
                out[i - 1] -= d
                out[i] += d
                moved = True
        if not moved:
            break
    return out


def points(e):
    from build123d import GeomType
    n = 1 if e.geom_type == GeomType.LINE else max(8, min(64, math.ceil(e.length / 0.2)))
    return [(q.X, q.Y, q.Z) for q in (e.position_at(i / n) for i in range(n + 1))]


def view(part, side):
    """The edges seen from above (1) or below (-1), as polylines of x and y, in the part's frame for both."""
    vis, _ = part.project_to_viewport((0, 0, 500 * side), (0, 1, 0), (0, 0, 0))
    return sorted([(round(x * side, 3) + 0.0, round(y, 3) + 0.0) for x, y, _ in points(e)] for e in vis)


def cut(part, axis, at):
    """The part cut at y (or x): [[ring]] of (x (or y), z)."""
    from build123d import Plane, section
    pl = Plane(origin=(at, 0, 0), z_dir=(1, 0, 0)) if axis == 'x' else Plane(origin=(0, at, 0), z_dir=(0, 1, 0))
    out = []
    for f in section(part, section_by=pl).faces():
        rings = []
        for w in [f.outer_wire()] + list(f.inner_wires()):
            es = [points(e) for e in w.order_edges()]
            r = []
            for i, q in enumerate(es):
                ref = r[-1] if r else None
                if ref is None and len(es) > 1:
                    n = es[1]
                    if min(math.dist(q[0], n[0]), math.dist(q[0], n[-1])) < min(math.dist(q[-1], n[0]), math.dist(q[-1], n[-1])):
                        q = q[::-1]
                elif ref is not None and math.dist(q[0], ref) > math.dist(q[-1], ref):
                    q = q[::-1]
                r += q
            rings.append([(round(y if axis == 'x' else x, 3) + 0.0, round(z, 3) + 0.0) for x, y, z in r])
        out.append(rings)
    return sorted(out)


def extent(plan):
    """(the x ordinates, the y ordinates, the box) a plan gives."""
    if 'union' in plan:
        es = [extent(p) for p in plan['union'] + plan.get('less', [])]
        xs, ys = sorted({v for e in es for v in e[0]}), sorted({v for e in es for v in e[1]})
        bs = [extent(p)[2] for p in plan['union']]
        return xs, ys, [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]
    if 'rect' in plan:
        x0, y0, x1, y1 = plan['rect']
        return [x0, x1], [y0, y1], [x0, y0, x1, y1]
    if 'poly' in plan:
        xs, ys = [p[0] for p in plan['poly']], [p[1] for p in plan['poly']]
        return sorted(set(xs)), sorted(set(ys)), [min(xs), min(ys), max(xs), max(ys)]
    x, y = plan.get('circle') or plan['hex']
    r = (max(plan['d'], plan.get('d_top', 0)) if 'd' in plan else plan['flats']) / 2
    return [x], [y], [x - r, y - r, x + r, y + r]


def middles(plan):
    """The middle of each side of a plan's shapes: where a number on the drawing can point."""
    if 'union' in plan:
        return [m for p in plan['union'] for m in middles(p)]
    if 'poly' in plan:
        ps = plan['poly']
        return [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(ps, ps[1:] + ps[:1])]
    x0, y0, x1, y1 = extent(plan)[2]
    out = [(x1, (y0 + y1) / 2), (x0, (y0 + y1) / 2), ((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)]
    if 'hex' in plan:
        (x, y), r = plan['hex'], plan['flats'] / 2
        a = [math.radians(plan.get('point', 0) + 30 + 60 * i) for i in range(6)]
        return [(x + r * math.cos(t), y + r * math.sin(t)) for t in a]
    if 'd_top' in plan:
        x, y = plan['circle']
        out += [(x + sx * plan['d'] / 2, y) for sx in (1, -1)]
    return out


def on_edge(p, lines):
    """True when a point lies on one of the edges drawn."""
    for ln in lines:
        for (ax, ay), (bx, by) in zip(ln, ln[1:]):
            L2 = (bx - ax) ** 2 + (by - ay) ** 2
            u = 0 if L2 == 0 else max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / L2))
            if math.hypot(ax + u * (bx - ax) - p[0], ay + u * (by - ay) - p[1]) < 0.06:
                return True
    return False


def words(plan):
    """A plan, in words for the table."""
    if 'union' in plan:
        s = ' + '.join(words(p) for p in plan['union'])
        if plan.get('less'):
            s += ', less ' + ' and '.join(words(p) for p in plan['less'])
    elif 'rect' in plan:
        x0, y0, x1, y1 = plan['rect']
        r = plan.get('r', 0)
        s = f'{G(x1 - x0)} × {G(y1 - y0)}'
        if r:
            s += f', R{G(r)}' if not isinstance(r, list) else ', ' + ' and '.join(f'R{G(q)}' for q in dict.fromkeys(r) if q) + ' at ' + \
                ('one corner' if sum(1 for q in r if q) == 1 else f'{sum(1 for q in r if q)} corners')
    elif 'circle' in plan:
        s = f"Ø{G(plan['d'])}" + (f" to Ø{G(plan['d_top'])}" if 'd_top' in plan else '')
    elif 'hex' in plan:
        s = f"hexagon, {G(plan['flats'])} across flats"
    else:
        x0, y0, x1, y1 = extent(plan)[2]
        s = f'shape {G(x1 - x0)} × {G(y1 - y0)}, {len(plan["poly"])} corners'
    rr = [q for _, _, q in plan.get('round', [])]
    if rr:
        s += ', corners rounded ' + ' and '.join(f'R{G(q)}' for q in dict.fromkeys(rr))
    return s


def svg(data):
    part = printed.solid(data)
    bb = part.bounding_box()
    x0, y0, z0, x1, y1, z1 = bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z
    W, H, D = x1 - x0, y1 - y0, z1 - z0
    inside = lambda v, a, b: a - 1e-3 <= v <= b + 1e-3
    xs, ys, zs = {x0, x1}, {y0, y1}, {z0, z1}
    anchors = []      # for each step, where its number may point: the middles of its shapes' sides
    for s in data['steps']:
        ex, ey, _ = extent(s['plan'])
        at = s.get('at', [[0, 0]])
        xs |= {round(v + p[0], 3) for v in ex for p in at if inside(v + p[0], x0, x1)}
        ys |= {round(v + p[1], 3) for v in ey for p in at if inside(v + p[1], y0, y1)}
        zs |= {round(v, 3) for v in s['z']}
        anchors.append([(q[0] + p[0], q[1] + p[1]) for q in middles(s['plan']) for p in at] if s['do'] != 'keep' else [])
    first = next((s for s in data['steps'] if s['do'] == 'cut' and 'circle' in s['plan']), data['steps'][0])
    fx, fy, fb = extent(first['plan'])
    off = first.get('at', [[0, 0]])[0]
    where = {'y': (fb[1] + fb[3]) / 2 + off[1], 'x': (fb[0] + fb[2]) / 2 + off[0], **data.get('sections', {})}
    near = lambda vs, eps: [v for i, v in enumerate(sorted(vs)) if i == 0 or v - sorted(vs)[i - 1] > eps]
    xs, ys, zs = near({round(v, 3) for v in xs}, 0.005), near({round(v, 3) for v in ys}, 0.005), near({round(v, 3) for v in zs}, 0.005)

    tall = H > 1.6 * W      # a long part: its views stand side by side
    k = next(s for s in (10, 8, 6, 5, 4, 3, 2.5, 2, 1.5, 1) if W * s <= (60 if tall else 118) and H * s <= (175 if tall else 118) or s == 1)
    o = []
    A = o.append

    def t(x, y, s, size=3, anchor='start', fill=INK, weight='normal', rot=None):
        tr = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot is not None else ''
        A(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size:g}" text-anchor="{anchor}" fill="{fill}" font-weight="{weight}"{tr}>{esc(s)}</text>')

    def line(xa, ya, xb, yb, c=INK, w=0.2, extra=''):
        A(f'<line x1="{xa:.2f}" y1="{ya:.2f}" x2="{xb:.2f}" y2="{yb:.2f}" stroke="{c}" stroke-width="{w:g}"{extra}/>')

    def ordinates(vals, P, at, edge, across, size=2.7):
        """Each value's witness line and its number: across at y = at, or up the side at x = at."""
        ps = sorted((P(v), v) for v in vals)
        for (p, v), q in zip(ps, spread([p for p, _ in ps], size + 0.5)):
            d = 1 if at > edge else -1
            if across:
                A(f'<polyline points="{p:.2f},{edge + d:.2f} {p:.2f},{at - 5 * d:.2f} {q:.2f},{at - 2 * d:.2f} {q:.2f},{at:.2f}" fill="none" stroke="{DIM}" stroke-width="0.12"/>')
                t(q + 0.9, at + d * 0.8, G(v), size, 'end' if d > 0 else 'start', DIM, rot=-90)
            else:
                A(f'<polyline points="{edge + d:.2f},{p:.2f} {at - 5 * d:.2f},{p:.2f} {at - 2 * d:.2f},{q:.2f} {at:.2f},{q:.2f}" fill="none" stroke="{DIM}" stroke-width="0.12"/>')
                t(at + d * 0.8, q + 0.9, G(v), size, 'start' if d > 0 else 'end', DIM)

    L, TT = 34, 54
    ox, oy = L, TT
    ox2 = L + W * k + 62
    X, Y = (lambda x: ox + (x - x0) * k), (lambda y: oy + (y1 - y) * k)
    X2 = lambda x: ox2 + (x1 - x) * k       # from below, turned over left to right
    edges = {side: view(part, side) for side in (1, -1)}
    seen = {}       # each step's number goes on the first view that shows it: {step: (side, its place)}
    for i, ps in enumerate(anchors):
        for side in ((1, -1) if data['steps'][i]['z'][1] > 0.3 * z0 + 0.7 * z1 or data['steps'][i]['z'][0] > z0 + 1e-3 else (-1, 1)):
            ok = [p for p in ps if on_edge(p, edges[side])]
            if ok and i not in seen:
                seen[i] = (side, max(ok, key=lambda p: p[0] * side))
    for title, side, XX in (('From above', 1, X), ('From below', -1, X2)):
        left = min(XX(x0), XX(x1))
        t(left, oy - 20, title, 4.2, weight='bold')
        A(f'<g stroke="{INK}" stroke-width="0.28" fill="none" stroke-linecap="round" stroke-linejoin="round">')
        for p in edges[side]:
            A('<polyline points="' + ' '.join(f'{XX(x):.2f},{Y(y):.2f}' for x, y in p) + '"/>')
        A('</g>')
        ordinates(xs, XX, oy + H * k + 10, oy + H * k, True)
        # the steps' numbers, down the right
        right = left + W * k
        pts = [(Y(p[1]), XX(p[0]), i) for i, (sd, p) in seen.items() if sd == side]
        pts.sort()
        for (py, px, i), q in zip(pts, spread([p[0] for p in pts], 6.2)):
            line(px, py, right + 12, q, GRAY, 0.14)
            A(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="0.5" fill="{GRAY}"/><circle cx="{right + 14.6:.2f}" cy="{q:.2f}" r="2.6" fill="{DIM}"/>')
            t(right + 14.6, q + 1.05, i + 1, 2.9, 'middle', '#fff', 'bold')
    ordinates(ys, Y, ox - 10, ox, False)
    for axis, lab in (('y', 'A'), ('x', 'B')):      # where the sections go
        v = where[axis]
        if axis == 'y':
            line(ox - 4, Y(v), ox + W * k + 4, Y(v), '#c0392b', 0.2, ' stroke-dasharray="4 1.2 0.8 1.2"')
            t(ox + W * k + 4.6, Y(v) - 1.2, lab, 3.4, fill='#c0392b', weight='bold')
        else:
            line(X(v), oy - 4, X(v), oy + H * k + 4, '#c0392b', 0.2, ' stroke-dasharray="4 1.2 0.8 1.2"')
            t(X(v) + 1, oy - 5, lab, 3.4, fill='#c0392b', weight='bold')

    # the sections
    sy = oy + H * k + 52
    ks = next(s for s in (10, 8, 6, 5, 4, 3, 2.5, 2, 1.5, 1) if max(W, H) * s <= max(130, W * k) or s == 1)
    sx2 = L + max(W * ks + 62, 128)        # room for the first section's title
    for axis, lab, sx, lo, n in (('y', 'A', L, x0, W), ('x', 'B', sx2, y0, H)):
        t(sx, sy - 8, f'Section {lab}: cut at {axis} = {G(where[axis])}, seen from the {"front" if axis == "y" else "right"}', 4.2, weight='bold')
        P = lambda v: sx + (v - lo) * ks
        Z = lambda z: sy + (z1 - z) * ks
        for rings in cut(part, axis, where[axis]):
            A('<path d="' + ' '.join('M' + ' L'.join(f'{P(a):.2f},{Z(b):.2f}' for a, b in r) + 'z' for r in rings) +
              f'" fill="{FILL}" fill-rule="evenodd" stroke="{INK}" stroke-width="0.28" stroke-linejoin="round"/>')
        ordinates(zs, Z, sx - 10, sx, False)
    bottom = max(sy + D * ks, oy + H * k) + 16

    # the steps
    RX = max(ox2 + W * k, sx2 + H * ks) + 34
    ry = TT - 20
    t(RX, ry, 'How it is made up, in order', 4.2, weight='bold')
    ry += 7
    cols = (0, 9, 24, 112, 208)
    for c, q in zip(cols, ('No.', '', 'What it is', 'Shape', 'Heights')):
        t(RX + c, ry, q, 3, weight='bold')
    line(RX, ry + 1.4, RX + 232, ry + 1.4)
    ry += 6
    for i, s in enumerate(data['steps']):
        sh = words(s['plan'])
        at = s.get('at')
        if at:
            sh = f'{len(at)} × ' + sh + ', at ' + ', '.join(f'({G(x)}, {G(y)})' for x, y in at)
        elif 'circle' in s['plan'] or 'hex' in s['plan']:
            x, y = s['plan'].get('circle') or s['plan']['hex']
            sh += f', at ({G(x)}, {G(y)})'
        c = s.get('chamfer', {})
        if c:
            sh += '; chamfered 45°, ' + ' and '.join(f'{G(v)} at its {e}' for e, v in c.items())
        if s.get('round_top'):
            sh += f"; top edge rounded R{G(s['round_top'])}"
        a, b = wrap(s['what'], 54), wrap(sh, 62)
        do = {'add': 'add', 'cut': 'cut out', 'keep': 'trim to'}[s['do']]
        t(RX, ry, i + 1, 3, weight='bold')
        t(RX + cols[1], ry, do, 3, fill=GRAY)
        for j, q in enumerate(a):
            t(RX + cols[2], ry + j * 4.2, q[:1].upper() + q[1:] if j == 0 else q)
        for j, q in enumerate(b):
            t(RX + cols[3], ry + j * 4.2, q)
        t(RX + cols[4], ry, f"{G(s['z'][0])} to {G(s['z'][1])}")
        ry += 4.2 * max(len(a), len(b)) + 2
    ry += 6
    t(RX, ry, 'Notes', 4.2, weight='bold')
    ry += 6
    for q in [f'3D-printed, one piece, {G(W)} × {G(H)} × {G(D)} overall.',
              f"Measured {data['frame']}. x to the right, y towards the back, z up.",
              'The section lines A and B are red; the numbers on the views are the rows above.'] + data.get('notes', []):
        for j, ln in enumerate(wrap(q, 118)):
            t(RX, ry, ln)
            ry += 4.4
    ry += 6
    ok = data.get('approved')
    for a, b in (('Part', data['name']), ('Data', 'the part\'s own .json, which its STL is made from'), ('Scale', f'views {G(k)}:1, sections {G(ks)}:1'),
                 ('Status', f'Approved by the owner, {ok}' if ok else 'Draft, for the owner’s approval')):
        t(RX, ry, a, 3, fill=GRAY)
        t(RX + 18, ry, b, 3, weight='bold' if a == 'Status' else 'normal')
        ry += 5
    SW, SH = RX + 244, max(bottom, ry) + 20
    t(12, 15, f"{data['name']}: dimensioned drawing", 7, weight='bold')
    t(12, 22.5, data['what'] + ' All dimensions in mm.', 3.6, fill=GRAY)
    line(12, SH - 11, SW - 12, SH - 11)
    t(12, SH - 6, f"AC6502 · {data['name']} Drawing.svg", 3, fill=GRAY)
    t(SW - 12, SH - 6, '© 2026 A.C. Wright Design', 3, 'end', GRAY)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SW:.2f} {SH:.2f}" width="{SW:.2f}mm" height="{SH:.2f}mm" '
            f'font-family="Helvetica, Arial, sans-serif"><!-- Made by Tools/forge from the part\'s data file. Edit that, not this file. -->'
            f'<rect width="{SW:.2f}" height="{SH:.2f}" fill="#fff"/>' + '\n'.join(o) + '</svg>\n')


def make(ctx):
    """forge: the drawing, SVG and PNG."""
    import subprocess
    s = svg(ctx.data)
    png = subprocess.run(['rsvg-convert', '-w', '3200', '-b', 'white'], input=s.encode(), capture_output=True, check=True).stdout
    return {o.format(**ctx.values): (png if o.endswith('.png') else s) for o in ctx.spec['outputs']}


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    open(sys.argv[2], 'w').write(svg(json.load(open(sys.argv[1]))))
