"""The parts' 3D bodies, from a board's STEP model (build123d: Tools/work/venv).

  bodies(step) -> [[label, box, height, profile, round]], one a part in the STEP, in the PCB's frame (x right, y down), mm
    box      the part's box, seen from above
    height   its top above the board's top face
    profile  [[from, to, box]]: the box of each 1 mm band of it above the board, equal bands joined
    round    the box of a round feature at its top (a trimmer's rotor), or None

A board holds many copies of the same model: eighty key switches, forty resistors. Each is measured once, from its surface's
mesh, and placed for every copy turned the same way. Cutting every copy out of the STEP instead took over 20 GB and many minutes.
"""
import math


def grow(o, n):
    return list(n) if o is None else [min(o[0], n[0]), min(o[1], n[1]), max(o[2], n[2]), max(o[3], n[3])]


def clip(poly, z, above):
    """What of a polygon in space lies above (or below) a height."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        pi, qi = (p[2] >= z, q[2] >= z) if above else (p[2] <= z, q[2] <= z)
        if pi:
            out.append(p)
        if pi != qi:
            t = (z - p[2]) / (q[2] - p[2])
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]), z))
    return out


def measure(c, ztop):
    """One part: its box and top, its 1 mm bands above the board's top, and its round feature, where it sits."""
    from build123d import GeomType
    v, tris = c.tessellate(0.01, 0.1)
    v = [(p.X, p.Y, p.Z - ztop) for p in v]
    box = [min(p[0] for p in v), min(p[1] for p in v), max(p[0] for p in v), max(p[1] for p in v)]
    top = max(p[2] for p in v)
    bands = {}
    for t in tris:
        P = [v[i] for i in t]
        lo, hi = min(p[2] for p in P), max(p[2] for p in P)
        for z in range(max(0, math.floor(lo)), math.ceil(hi)):
            q = P if lo >= z and hi <= z + 1 else clip(clip(P, z, True), z + 1, False)
            if q:
                bands[z] = grow(bands.get(z), [min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q)])
    # the upright cylindrical faces within 2.5 mm of the top, at least 1 mm across
    rnd = None
    zt = ztop + top
    for f in c.faces():
        if f.geom_type != GeomType.CYLINDER:
            continue
        b = f.bounding_box()
        if b.max.Z < zt - 2.5 or abs(f.normal_at(f.center()).Z) > 0.01 or max(b.max.X - b.min.X, b.max.Y - b.min.Y) < 1:
            continue
        rnd = grow(rnd, [b.min.X, b.min.Y, b.max.X, b.max.Y])
    return box, top, bands, rnd


def bodies(step):
    from build123d import import_step
    a = import_step(step)
    pcb = [c for c in a.children if c.label.endswith('_PCB')]
    ztop = max(c.bounding_box().max.Z for c in pcb) if pcb else 1.6
    r3 = lambda v: round(v, 3) + 0.0
    known, out = {}, []       # known: {what makes two copies the same: (where the first is, its measurements)}
    for c in a.children:
        if c.label.endswith('_PCB'):
            continue
        T = c.wrapped.Location().Transformation()
        q, p = T.GetRotation(), T.TranslationPart()
        # the same model, turned the same way: its name, its faces, its size and where it sits round its own origin
        b = c.bounding_box()
        same = (c.label, len(c.faces()), *(round(n, 5) + 0.0 for n in (q.X(), q.Y(), q.Z(), q.W())), round(b.min.Z, 3), round(b.max.Z, 3),
                *(round(n, 3) + 0.0 for n in (b.min.X - p.X(), b.min.Y - p.Y(), b.max.X - p.X(), b.max.Y - p.Y())))
        m = known.get(same)
        if m is None:
            m = known[same] = ((p.X(), p.Y()), measure(c, ztop))
        dx, dy = p.X() - m[0][0], p.Y() - m[0][1]
        box, top, bands, rnd = m[1]
        put = lambda b: None if b is None else [r3(b[0] + dx), r3(-(b[3] + dy)), r3(b[2] + dx), r3(-(b[1] + dy))]
        profile = []
        for z in sorted(bands):
            b = put(bands[z])
            if profile and profile[-1][1] == z and profile[-1][2] == b:
                profile[-1][1] = z + 1
            else:
                profile.append([z, z + 1, b])
        out.append([c.label, put(box), r3(top), profile, put(rnd)])
    return out, len(known)
