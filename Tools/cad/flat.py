"""A flat part's shape, as points: what its STL is extruded from and its mock-up drawn with. Each part's own code gives its shape from
its data; nothing reads a cut file back in.

  Flat(w, h, outline, cuts, holes, thick)    outline and each cut: a closed list of points; holes: [(x, y, diameter)];
                                             mm, x right, y down, from the back-left corner, as the cut file is drawn
  path(d)       the points of an SVG path of M, L, A and a, its arcs in chords of at most 0.05 mm: for an outline a part's code
                already writes as a path
"""
import math, re
from collections import namedtuple

Flat = namedtuple('Flat', 'w h outline cuts holes thick')
STEP = 0.05   # mm, the longest chord


def _num(s):
    return [float(v) for v in re.findall(r'-?[\d.]+(?:e-?\d+)?', s)]


def _arc(p0, r, large, sweep, p1):
    """The arc's centre, start angle and turn."""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = (x0 - x1) / 2, (y0 - y1) / 2
    d2 = dx * dx + dy * dy
    r = max(r, math.sqrt(d2))
    k = math.sqrt(max(0.0, (r * r - d2) / d2)) if d2 else 0
    if large == sweep:
        k = -k
    cx, cy = (x0 + x1) / 2 + k * dy, (y0 + y1) / 2 - k * dx
    a0, a1 = math.atan2(y0 - cy, x0 - cx), math.atan2(y1 - cy, x1 - cx)
    da = a1 - a0
    if sweep and da < 0:
        da += 2 * math.pi
    if not sweep and da > 0:
        da -= 2 * math.pi
    return cx, cy, r, a0, da


def path(d):
    """An SVG path's points."""
    pts = []
    cur = start = None
    for c, args in re.findall(r'([MLAaz])([^MLAaz]*)', d):
        a = _num(args)
        if c in 'ML':
            for j in range(0, len(a), 2):
                cur = (a[j], a[j + 1])
                if c == 'M' and j == 0:
                    start = cur
                pts.append(cur)
        elif c in 'Aa':
            for j in range(0, len(a), 7):
                rx, _, _, large, sweep, x, y = a[j:j + 7]
                end = (cur[0] + x, cur[1] + y) if c == 'a' else (x, y)
                cx, cy, r, a0, da = _arc(cur, rx, int(large), int(sweep), end)
                n = max(2, int(math.ceil(abs(da) * r / STEP)))
                for s in range(1, n + 1):
                    t = a0 + da * s / n
                    pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
                cur = end
        elif c == 'z':
            cur = start
    return pts
